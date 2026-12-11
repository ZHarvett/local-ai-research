"""T-109 S2: the endpoint TOML, the recording bridge and the endpoint attempt (D20).

Without Docker: config parsing, usage accounting, the bridge against the stub (streaming and
non-streaming, a tool call, the key injection) and the attempt with a fake container that
really speaks to the bridge. One docker-marked test runs the pinned dsh on the spike task
against the stub through `run unit --endpoint` and keeps its record in data/bench/runs/stub/.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import threading
from pathlib import Path

import pytest
from stub_openai import MODEL, StubOpenAI, reply, tool_call
from test_run import (
    TASK,
    bench_root,  # noqa: F401  (the T-108 root fixture, reused below)
    mk_deps,
    mk_events,
)

from smallbench import cli
from smallbench.endpoint.bridge import EndpointBridge, response_usage, usage_totals
from smallbench.endpoint.config import load_endpoint
from smallbench.endpoint.run import run_endpoint_unit
from smallbench.run import record, unit
from smallbench.run.harbor import AgentResult

ROOT = Path(__file__).resolve().parents[2]
KEY = "sk-stub-test-key"


def endpoint_file(root: Path, base_url: str, *, context_tokens=32768, server_config=None) -> Path:
    text = (
        f'base_url = "{base_url}"\nmodel = "{MODEL}"\n'
        f'api_key_env = "STUB_API_KEY"\ncontext_tokens = {context_tokens}\n'
    )
    if server_config:
        text += f'\n[llama_server]\nconfig = "{server_config}"\n'
    path = root / "endpoint.toml"
    path.write_text(text, encoding="utf-8")
    return path


def unix_request(sock: Path, request: bytes) -> bytes:
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(30)
        s.connect(str(sock))
        s.sendall(request)
        out = b""
        while chunk := s.recv(65536):
            out += chunk
    return out


def chat_request(sock: Path, *, stream: bool, tools: bool = True) -> bytes:
    """What the container sends: the Step 0 template's dummy key, never the real one.

    tools=True is dsh's main-loop request; tools=False is its auxiliary (title) request.
    """
    body = json.dumps(
        {
            "model": MODEL,
            "stream": stream,
            "messages": [{"role": "user", "content": "fix it"}],
            "tools": [{"type": "function", "function": {"name": "bash", "parameters": {}}}]
            if tools
            else [],
        }
    ).encode()
    head = (
        "POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1\r\n"
        "Authorization: Bearer sk-local-dummy\r\nContent-Type: application/json\r\n"
        f"Content-Length: {len(body)}\r\n\r\n"
    ).encode()
    return unix_request(sock, head + body)


@pytest.fixture
def endpoint_root(request):
    root = request.getfixturevalue("bench_root")
    (root / "configs/machine.toml").write_text('[server]\nhost = "127.0.0.1"\nport = 8080\n')
    return root


@pytest.fixture(autouse=True)
def stub_key(monkeypatch):
    monkeypatch.setenv("STUB_API_KEY", KEY)


# --------------------------------------------------------------------- the TOML (D20)


def test_load_endpoint_reads_the_named_keys(tmp_path):
    ep = load_endpoint(endpoint_file(tmp_path, "http://127.0.0.1:9/v1/"), tmp_path)
    assert ep.base_url == "http://127.0.0.1:9/v1"  # the trailing slash is dropped
    assert (ep.model, ep.api_key_env, ep.context_tokens) == (MODEL, "STUB_API_KEY", 32768)
    assert not ep.starts_server and ep.server_config is None
    assert ep.api_key() == KEY


@pytest.mark.parametrize(
    "body",
    [
        'model = "m"\napi_key_env = "K"\ncontext_tokens = 100\n',  # no base_url
        'base_url = "http://h/v1"\napi_key_env = "K"\ncontext_tokens = 100\n',  # no model
        'base_url = "http://h/v1"\nmodel = "m"\ncontext_tokens = 100\n',  # no api_key_env
        'base_url = "http://h/v1"\nmodel = "m"\napi_key_env = "K"\n',  # no context_tokens
        'base_url = "ftp://h/v1"\nmodel = "m"\napi_key_env = "K"\ncontext_tokens = 100\n',
        'base_url = "http://h/v1"\nmodel = "m"\napi_key_env = "K"\ncontext_tokens = 0\n',
        'base_url = "http://h/v1"\nmodel = "m"\napi_key_env = "K"\ncontext_tokens = "65536"\n',
    ],
)
def test_load_endpoint_rejects_incomplete_or_invalid_files(tmp_path, body):
    path = tmp_path / "bad.toml"
    path.write_text(body)
    with pytest.raises(ValueError):
        load_endpoint(path, tmp_path)


def test_llama_server_table_names_a_config_smallbench_starts(tmp_path):
    cfg = tmp_path / "configs/bench/server/tuned-64k.toml"
    cfg.parent.mkdir(parents=True)
    cfg.write_text("parallel = 1\n")
    ep = load_endpoint(
        endpoint_file(tmp_path, "http://h/v1", server_config="configs/bench/server/tuned-64k.toml"),
        tmp_path,
    )
    assert ep.starts_server and ep.server_config == cfg


def test_llama_server_table_needs_an_existing_config(tmp_path):
    with pytest.raises(ValueError, match="does not exist"):
        load_endpoint(endpoint_file(tmp_path, "http://h/v1", server_config="nope.toml"), tmp_path)
    path = tmp_path / "empty-table.toml"
    path.write_text('base_url = "http://h/v1"\n\n[llama_server]\n')
    with pytest.raises(ValueError, match="config"):
        load_endpoint(path, tmp_path)


def test_missing_key_environment_is_an_error(tmp_path, monkeypatch):
    monkeypatch.delenv("STUB_API_KEY")
    ep = load_endpoint(endpoint_file(tmp_path, "http://h/v1"), tmp_path)
    with pytest.raises(ValueError, match="STUB_API_KEY"):
        ep.api_key()


# --------------------------------------------------------------------- usage accounting


def test_response_usage_from_a_json_body_and_an_sse_stream():
    usage = {"prompt_tokens": 10, "completion_tokens": 2}
    assert response_usage(json.dumps({"usage": usage}).encode()) == usage
    stream = (
        b'data: {"choices": [{"delta": {"content": "hi"}}]}\n\n'
        b'data: {"choices": [], "usage": null}\n\n'
        b'data: {"choices": [], "usage": {"prompt_tokens": 5}}\n\n'
        b"data: [DONE]\n\n"
    )
    assert response_usage(stream) == {"prompt_tokens": 5}  # the last non-null usage
    assert response_usage(b"data: [DONE]\n\n") is None
    assert response_usage(b"gateway timeout") is None
    assert response_usage(b"{not json") is None


def test_usage_totals_are_new_prompt_completion_and_cached_tokens():
    records = [
        {
            "usage": {
                "prompt_tokens": 100,
                "completion_tokens": 20,
                "prompt_tokens_details": {"cached_tokens": 40},
            }
        },
        {"usage": {"prompt_tokens": 200, "completion_tokens": 5}},
        {"usage": None},
    ]
    assert usage_totals(records) == {
        "steps": 2,
        "input_tokens": 260,
        "output_tokens": 25,
        "cache_read_tokens": 40,
    }


@pytest.mark.parametrize(
    "base_url,path,want",
    [
        ("http://h/v1", "/v1/chat/completions", "/v1/chat/completions"),
        ("http://h", "/v1/chat/completions", "/v1/chat/completions"),
        ("http://h/v1/", "/v1/models", "/v1/models"),
        ("https://h:8443/api/v1", "/v1/chat/completions", "/api/v1/chat/completions"),
    ],
)
def test_target_maps_the_container_path_onto_base_url(base_url, path, want):
    assert EndpointBridge(base_url, "k").target(path) == want


# --------------------------------------------------------------------- the bridge


def test_bridge_streams_and_records_usage_and_injects_the_key(tmp_path):
    script = [
        reply(
            "",
            prompt=100,
            completion=20,
            cached=40,
            tool_calls=[tool_call("bash", {"command": "echo hi"})],
        ),
        reply("All done.", prompt=200, completion=5, cached=150),
    ]
    with StubOpenAI(script) as stub:
        bridge = EndpointBridge(stub.base_url, KEY, timeout_s=30)
        sock = tmp_path / "bridge.sock"
        server = bridge.serve(sock)
        try:
            assert b'"ok"' in unix_request(sock, b"GET /health HTTP/1.1\r\nHost: x\r\n\r\n")
            plain = chat_request(sock, stream=False)
            streamed = chat_request(sock, stream=True)
        finally:
            server.close()
        assert not sock.exists()
        assert b'"tool_calls"' in plain and b"echo hi" in plain
        assert b"text/event-stream" in streamed and b"data: [DONE]" in streamed
        assert streamed.count(b"data: {") >= 4  # several deltas, not one buffered body
        assert [r["status"] for r in bridge.requests] == [200, 200]
        assert [r["stream"] for r in bridge.requests] == [False, True]
        first = bridge.requests[0]
        assert (first["prompt_n"], first["cache_n"], first["prompt_total"]) == (60, 40, 100)
        assert first["predicted_n"] == 20 and first["time_ms"] >= 0
        assert first["prompt_ms"] is None and first["predicted_ms"] is None
        assert usage_totals(bridge.requests) == stub.usage_totals()
        assert all(s["authorization"] == f"Bearer {KEY}" for s in stub.served)
        assert KEY not in json.dumps(bridge.requests)  # R19: no key in anything stored
        assert stub.served[0]["model"] == MODEL


def test_bridge_records_an_unreachable_endpoint(tmp_path):
    bridge = EndpointBridge("http://127.0.0.1:1/v1", KEY, timeout_s=2)
    sock = tmp_path / "bridge.sock"
    server = bridge.serve(sock)
    try:
        reply_bytes = chat_request(sock, stream=False)
    finally:
        server.close()
    assert b"502" in reply_bytes.splitlines()[0]
    assert bridge.requests[0]["status"] == 502
    assert bridge.requests[0]["usage"] is None
    assert bridge.requests[0]["error"]
    assert usage_totals(bridge.requests) == {
        "steps": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
    }


def test_a_scripted_tool_call_reaches_the_main_loop_not_the_title_request(tmp_path):
    script = [
        reply("", prompt=10, completion=1, tool_calls=[tool_call("bash", {"command": "echo"})])
    ]
    with StubOpenAI(script) as stub:
        bridge = EndpointBridge(stub.base_url, KEY, timeout_s=30)
        sock = tmp_path / "bridge.sock"
        server = bridge.serve(sock)
        try:
            auxiliary = chat_request(sock, stream=False, tools=False)
            main = chat_request(sock, stream=False)
        finally:
            server.close()
        assert b'"tool_calls"' not in auxiliary and b'"tool_calls"' in main
        assert stub.served[0]["usage"] == stub.default["usage"]
        assert usage_totals(bridge.requests) == stub.usage_totals()


# --------------------------------------------------------------------- the attempt


class StubTrial:
    """A fake container that really speaks to the bridge, as dsh does; no Docker."""

    def __init__(self, root: Path, *, requests=1, exit_code=0, events=None, patch="", wait=False):
        self.root = root
        self.requests, self.exit_code, self.patch = requests, exit_code, patch
        self.events = events if events is not None else mk_events(2)
        self.wait = wait
        self.starts, self.configs, self.finishes, self.stop_calls = [], [], 0, 0
        self.srv = None
        self.sock = root / "attempt.sock"
        self._stop = threading.Event()

    def start(self, **kw):
        self.starts.append(kw)
        self.srv = kw["bridge"](self.sock)
        return "cid-fake"

    def container_started_at(self):
        return unit._now()

    def run_dsh(self, cid, cap_s, problem, config):
        self.configs.append(config)
        start = unit._now()
        for _ in range(self.requests):
            chat_request(self.sock, stream=True)
        if self.wait:
            self._stop.wait(10)
        return AgentResult(self.exit_code, self.events, "", self.patch, start, unit._now())

    def stop_agent(self, cid):
        self.stop_calls += 1
        self._stop.set()

    def finish(self):
        self.finishes += 1
        if self.srv is not None:
            self.srv.close()
            self.srv = None


def endpoint_deps(root, trial, **kw):
    return mk_deps(
        root,
        trial=trial,
        lock=kw.pop("lock", lambda r: pytest.fail("an endpoint run took the GPU lock")),
        idle_check=kw.pop("idle_check", lambda: pytest.fail("an endpoint run ran the idle gate")),
        env_diffs=kw.pop(
            "env_diffs", lambda b: pytest.fail("an endpoint run ran the identity gate")
        ),
        **kw,
    )


def the_record(deps, campaign="stub", arm="S", index=0, attempt=1):
    path = deps.runs_dir / campaign / f"{TASK}__{arm}__{index}__a{attempt}.json"
    return json.loads(path.read_text())


def test_endpoint_run_starts_no_server_and_writes_no_ledger(endpoint_root):
    with StubOpenAI([reply("Done.", prompt=100, completion=20, cached=40)]) as stub:
        ep = load_endpoint(endpoint_file(endpoint_root, stub.base_url), endpoint_root)
        trial = StubTrial(endpoint_root)
        deps = endpoint_deps(endpoint_root, trial)
        assert run_endpoint_unit("stub", TASK, "S", 0, ep, deps=deps) == 0
        rec = the_record(deps)
        assert record.check_record(rec) == []
        assert rec["outcome"] == "unresolved"  # the stub made no change: empty patch (R8)
        assert rec["eval"] == {"skipped": "empty patch (R8: unresolved)"}
        assert rec["usage_totals"] == stub.usage_totals()
        assert rec["requests"][0]["usage"]["prompt_tokens"] == 100
        assert rec["props"] is None and rec["ledger_id"] is None and rec["run_dir"] is None
        assert rec["endpoint"] == {
            "base_url": stub.base_url,
            "model": MODEL,
            "api_key_env": "STUB_API_KEY",
            "context_tokens": 32768,
        }
        assert deps.server.launches == [] and deps.server.stops == []
        assert not deps.ledger_path.exists()
        assert trial.finishes >= 1
        config = trial.configs[0]
        assert "contextWindow: 32768" in config and "maxTokens: 8192" in config
        assert "http://127.0.0.1:8080/v1" in config and MODEL in config
        assert (deps.transcripts_dir / "stub" / f"{TASK}__S__0__a1.patch").exists()


def test_endpoint_request_cap_stops_the_agent(endpoint_root):
    with StubOpenAI([reply("x", prompt=10, completion=1)]) as stub:
        ep = load_endpoint(endpoint_file(endpoint_root, stub.base_url), endpoint_root)
        trial = StubTrial(endpoint_root, wait=True)
        deps = endpoint_deps(endpoint_root, trial, limits={"max_requests": 1})
        assert run_endpoint_unit("stub", TASK, "S", 0, ep, deps=deps) == 0
        assert trial.stop_calls == 1
        rec = the_record(deps)
        assert rec["limit_hit"] == "request-cap" and rec["outcome"] == "unresolved"
        assert rec["usage_totals"] == stub.usage_totals()


def test_endpoint_time_cap_is_unresolved(endpoint_root):
    with StubOpenAI([reply("x", prompt=10, completion=1)]) as stub:
        ep = load_endpoint(endpoint_file(endpoint_root, stub.base_url), endpoint_root)
        trial = StubTrial(endpoint_root, exit_code=124)
        deps = endpoint_deps(endpoint_root, trial)
        assert run_endpoint_unit("stub", TASK, "S", 0, ep, deps=deps) == 0
        rec = the_record(deps)
        assert rec["limit_hit"] == "time-cap" and rec["outcome"] == "unresolved"


def test_endpoint_harness_crash_is_an_infrastructure_error(endpoint_root):
    ep = load_endpoint(endpoint_file(endpoint_root, "http://127.0.0.1:1/v1"), endpoint_root)
    trial = StubTrial(endpoint_root, requests=0, exit_code=1, events="")
    deps = endpoint_deps(endpoint_root, trial)
    assert run_endpoint_unit("stub", TASK, "S", 0, ep, deps=deps) == 4
    rec = the_record(deps)
    assert rec["outcome"] == "infrastructure-error" and rec["infra_kind"] == "harness-start"
    assert rec["ledger_id"] is None and not deps.ledger_path.exists()
    assert record.check_record(rec) == []


def test_endpoint_run_refuses_the_milestone_campaign(endpoint_root):
    ep = load_endpoint(endpoint_file(endpoint_root, "http://127.0.0.1:1/v1"), endpoint_root)
    with pytest.raises(ValueError, match="milestone"):
        run_endpoint_unit("milestone", TASK, "S", 0, ep)


def test_second_attempt_gets_its_own_file(endpoint_root):
    with StubOpenAI([reply("Done.", prompt=10, completion=1)]) as stub:
        ep = load_endpoint(endpoint_file(endpoint_root, stub.base_url), endpoint_root)
        deps = endpoint_deps(endpoint_root, StubTrial(endpoint_root))
        assert run_endpoint_unit("stub", TASK, "S", 0, ep, deps=deps) == 0
        deps.trial = StubTrial(endpoint_root)
        assert run_endpoint_unit("stub", TASK, "S", 0, ep, deps=deps) == 0
        first, second = the_record(deps), the_record(deps, attempt=2)
        assert first["attempt"] == 1 and second["attempt"] == 2
        assert first["recorded_utc"] <= second["recorded_utc"]
        deps.trial = StubTrial(endpoint_root)
        assert run_endpoint_unit("stub", TASK, "S", 0, ep, deps=deps) == 2  # D14: at most 2


# --------------------------------------------------------------------- the CLI


def test_cli_refuses_endpoint_with_campaign_milestone(tmp_path, capsys):
    ep = endpoint_file(tmp_path, "http://127.0.0.1:1/v1")
    code = cli.main(
        [
            "run",
            "unit",
            "--campaign",
            "milestone",
            "--task",
            TASK,
            "--arm",
            "S",
            "--index",
            "0",
            "--endpoint",
            str(ep),
        ]
    )
    assert code == 2
    assert "milestone" in capsys.readouterr().err


def test_cli_dispatches_the_two_endpoint_modes(monkeypatch, tmp_path):
    from smallbench.commands import run as run_cmd

    seen = {}

    def fake_endpoint(*a, **kw):
        seen["endpoint"] = (a, kw)
        return 0

    def fake_unit(*a, **kw):
        seen["unit"] = (a, kw)
        return 0

    monkeypatch.setattr(run_cmd, "run_endpoint_unit", fake_endpoint)
    monkeypatch.setattr(run_cmd.unit, "run_unit", fake_unit)
    argv = ["run", "unit", "--campaign", "stub", "--task", TASK, "--arm", "S", "--index", "0"]
    assert cli.main([*argv, "--endpoint", str(endpoint_file(tmp_path, "http://h/v1"))]) == 0
    assert "endpoint" in seen and "unit" not in seen
    cfg = tmp_path / "server.toml"
    cfg.write_text("parallel = 1\n")
    ep = endpoint_file(tmp_path, "http://h/v1", server_config=str(cfg))
    assert cli.main([*argv, "--endpoint", str(ep)]) == 0
    assert seen["unit"][1]["server_config"] == cfg


def test_llama_server_table_keeps_the_t108_path(endpoint_root):
    cfg = endpoint_root / "configs/bench/server/tuned-64k.toml"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text("parallel = 1\n")
    ep = load_endpoint(
        endpoint_file(endpoint_root, "http://h/v1", server_config=str(cfg)), endpoint_root
    )
    deps = mk_deps(endpoint_root)
    assert unit.run_unit("smoke", TASK, "T", 0, deps=deps, server_config=ep.server_config) == 0
    assert deps.server.launches[0]["config"] == str(cfg)
    assert deps.ledger_path.exists()  # the ledger, the lock and /props stay as T-108
    rec = the_record(deps, campaign="smoke", arm="T")
    assert rec["props"]["n_ctx_slot"] == 65536 and rec["ledger_id"]
    assert "endpoint" not in rec


def test_container_ready_keeps_the_records_whole_second_precision(endpoint_root):
    # docker's StartedAt carries nanoseconds and 'Z', the other five fields whole seconds.
    # Mixing the two made the first stub run's record fail check-record's ordering rule
    # ('.' sorts after '+', so a same-second container_ready looked later than agent_start).
    with StubOpenAI([reply("Done.", prompt=10, completion=1)]) as stub:
        ep = load_endpoint(endpoint_file(endpoint_root, stub.base_url), endpoint_root)
        trial = StubTrial(endpoint_root)
        trial.container_started_at = lambda: unit._now().replace("+00:00", ".188761185Z")
        deps = endpoint_deps(endpoint_root, trial)
        assert run_endpoint_unit("stub", TASK, "S", 0, ep, deps=deps) == 0
        rec = the_record(deps)
        assert "." not in rec["timestamps"]["container_ready"]
        assert rec["timestamps"]["container_ready"].endswith("+00:00")
        assert record.check_record(rec) == []


# --------------------------------------------------------------------- end to end (Docker)


@pytest.mark.docker
def test_dsh_on_the_spike_task_against_the_stub(tmp_path):
    spike = json.loads((ROOT / "data/bench/sources/spike-task.json").read_text())["instance_id"]
    # --out-root keeps every artifact in tmp_path: the suite never writes the repo's data/ (T-239)
    out = tmp_path / "out"
    runs = out / "data/bench/runs/stub"
    index = 0
    script = [
        reply(
            "",
            prompt=120,
            completion=30,
            tool_calls=[
                tool_call(
                    "bash",
                    {"command": "echo stub-tool-call", "description": "T-109 stub tool call"},
                )
            ],
        ),
        reply("Stub run complete; no change was made.", prompt=240, completion=12, cached=100),
    ]
    with StubOpenAI(script) as stub:
        ep = tmp_path / "endpoint.toml"
        ep.write_text(
            f'base_url = "{stub.base_url}"\nmodel = "{MODEL}"\n'
            'api_key_env = "STUB_API_KEY"\ncontext_tokens = 65536\n'
        )
        p = subprocess.run(
            [
                "uv",
                "run",
                "python",
                "-m",
                "smallbench",
                "run",
                "unit",
                "--campaign",
                "stub",
                "--task",
                spike,
                "--arm",
                "S",
                "--index",
                str(index),
                "--cap-minutes",
                "5",
                "--endpoint",
                str(ep),
                "--out-root",
                str(out),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=900,
            env={**os.environ, "STUB_API_KEY": KEY},
        )
        assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-3000:]
        assert stub.served, "dsh never reached the stub"
        assert all(s["authorization"] == f"Bearer {KEY}" for s in stub.served)
        assert any(s["tools"] for s in stub.served), "no main-loop request reached the stub"
    name = f"{spike}__S__{index}__a1"
    rec = json.loads((runs / f"{name}.json").read_text())
    assert record.check_record(rec) == []
    assert rec["outcome"] == "unresolved"
    assert rec["usage_totals"] == stub.usage_totals()
    assert rec["ledger_id"] is None and rec["props"] is None
    assert rec["endpoint"]["base_url"] == stub.base_url
    assert rec["requests"] and all(r["status"] == 200 for r in rec["requests"])
    events = (out / "data/bench/transcripts/stub" / f"{name}.events.jsonl").read_text()
    assert "stub-tool-call" in events  # the tool-call reply reached dsh and was executed

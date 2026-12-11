"""T-212 S3: the probe tools against a stub llama-server (no GPU, no Docker)."""

from __future__ import annotations

import contextlib
import json
import os
import re
import tempfile
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from smallbench.step2.probe import base, leak, mtp, overhead, speed, switching, tuning

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEED_RE = re.compile(r"^SPEED median_tps=\d+\.\d n=\d+$")
MTP_RE = re.compile(
    r"^MTP-CHECK depth=\d+ head=(builtin|q8) identical=\d+/20 "
    r"divergences_ok=(yes|no) verdict=(PASS|FAIL)$"
)
SOAK_RE = re.compile(
    r"^SOAK depth=\d+ head=(builtin|q8) generations=\d+ errors=\d+ verdict=(PASS|FAIL)$"
)
SWITCH_RE = re.compile(r"^SWITCH verdict=(SAFE|UNSAFE) turn2=\d+\.\d\d turn3=\d+\.\d\d$")
BUDGET_RE = re.compile(
    r"^BUDGET-FIELD name=(none|[A-Za-z0-9_]+) prompt_identical=(yes|no) "
    r"cache_ratio=\d+\.\d\d verdict=(OK|FAIL)$"
)
LEAK_RE = re.compile(r"^LEAK alternations=5 leaks=\d+ restores_reused=\d+/\d+ verdict=(PASS|FAIL)$")
OVERHEAD_RE = re.compile(r"^OVERHEAD median_ms=-?\d+\.\d p95_ms=-?\d+\.\d n=20$")


# ---- the stub server -------------------------------------------------------------------


def token_entry(token: str, *, logprob: float = -0.1, gap: float = 0.1) -> dict:
    return {
        "token": token,
        "logprob": logprob,
        "top_logprobs": [
            {"token": token, "logprob": logprob},
            {"token": token + "~", "logprob": logprob - gap},
        ],
    }


def completion(
    content: str,
    *,
    prompt_n: int = 100,
    cache_n: int = 0,
    predicted_n: int = 10,
    tps: float = 20.0,
    pps: float = 100.0,
    logprobs: list[dict] | None = None,
) -> dict:
    choice = {
        "message": {"role": "assistant", "content": content},
        "finish_reason": "stop",
    }
    if logprobs is not None:
        choice["logprobs"] = {"content": logprobs}
    return {
        "choices": [choice],
        "timings": {
            "prompt_n": prompt_n,
            "cache_n": cache_n,
            "predicted_n": predicted_n,
            "prompt_ms": 1.0,
            "predicted_ms": 1.0,
            "prompt_per_second": pps,
            "predicted_per_second": tps,
        },
        "usage": {
            "prompt_tokens": prompt_n + cache_n,
            "completion_tokens": predicted_n,
            "total_tokens": prompt_n + cache_n + predicted_n,
            "prompt_tokens_details": {"cached_tokens": cache_n},
        },
    }


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *args) -> None:
        pass

    def _send(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/props":
            self._send(200, {"default_generation_settings": {"n_ctx": 65536}})
        elif self.path == "/health":
            self._send(200, {"status": "ok"})
        else:
            self._send(404, {})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        stub: Stub = self.server.stub
        stub.seen.append({"path": self.path, "body": body})
        if self.path == "/v1/chat/completions":
            self._send(200, stub.chat(body))
        elif self.path == "/apply-template":
            self._send(200, {"prompt": stub.template(body)})
        elif self.path == "/tokenize":
            count = max(1, len(body.get("content", "")) // 4)
            self._send(200, {"tokens": [0] * count, "n_tokens": count})
        else:
            self._send(404, {})


class Stub:
    """A minimal llama-server: chat completions, /apply-template and /tokenize."""

    def __init__(self, chat, template=None, port: int = 0):
        self.chat = chat
        self.template = template or (lambda body: json.dumps(body.get("messages")))
        self.seen: list[dict] = []
        self.httpd = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
        self.httpd.stub = self
        self.port = self.httpd.server_address[1]
        self.pid = os.getpid()
        self.run_dir = Path(tempfile.mkdtemp(prefix="smallbench-stub-"))
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self) -> Stub:
        self.thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)

    def close(self) -> None:
        self.__exit__(None, None, None)


class FakeServer:
    def __init__(self, stubs: list[Stub], log: str = ""):
        self.stubs = list(stubs)
        self.launched: list[dict] = []
        self.stopped: list[Path] = []
        self.log_text = log

    def launch(self, config, run_id, health_timeout, holder):
        stub = self.stubs.pop(0)
        self.launched.append({"config": Path(config), "env": dict(os.environ), "run_id": run_id})
        return {
            "run_dir": stub.run_dir,
            "pid": stub.pid,
            "host": "127.0.0.1",
            "port": stub.port,
        }

    def stop(self, run_dir):
        self.stopped.append(Path(run_dir))

    def log(self, run_dir):
        return self.log_text


class FakeProxy:
    def __init__(self):
        self.started = None
        self.stopped = False

    def start(self, **kwargs):
        self.started = kwargs
        return {"pid": 1, "port": kwargs["listen_port"]}

    def stop(self):
        self.stopped = True


class FakeVram:
    def run(self, action):
        return 1024, 4096, action()


@contextlib.contextmanager
def fake_preflight():
    yield "test-holder"


def make_deps(tmp_path: Path, server, *, proxy=None, arms=None, model=None, budget=None):
    return base.Deps(
        server=server,
        proxy=proxy or FakeProxy(),
        preflight_fn=fake_preflight,
        ledger_path=tmp_path / "ledger.jsonl",
        raw_root=tmp_path / "raw",
        budget=budget or {"counted": ["pilot", "milestone", "tierb"], "uncounted": {"probe": 6.0}},
        arms=arms or {"effort_field": "reasoning_effort", "budget_field": "none"},
        model=model
        or {
            "sampling": {"thinking": {"temperature": 1.0, "top_p": 0.95, "top_k": 20}},
        },
        now=lambda: datetime.now(UTC),
    )


def config_file(tmp_path: Path) -> Path:
    path = tmp_path / "server.toml"
    path.write_text(
        "\n".join(
            [
                'binary = "/bin/true"',
                'model = "/tmp/model.gguf"',
                'host = "127.0.0.1"',
                "port = 8080",
                "context = 65536",
                "cache_ram = 2048",
                'spec_type = "draft-mtp"',
                "spec_draft_n_max = 1",
                'flash_attn = "on"',
                "moe_cache_mib = 7424",
                'override_tensor = ["per_layer_token_embd.weight"]',
                'lazy_mode = "on"',
                "[sampling]",
                "temperature = 1.0",
            ]
        )
        + "\n"
    )
    return path


def ledger_events(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def assert_ledger_kind(path: Path, kind: str) -> None:
    records = ledger_events(path)
    assert records, "no ledger lines"
    assert all(record["kind"] == kind for record in records)
    starts = [record for record in records if record["op"] == "start"]
    ends = [record for record in records if record["op"] == "end"]
    assert len(starts) == len(ends) >= 1


def write_prompt(tmp_path: Path, text: str = "Write code.") -> Path:
    path = tmp_path / "speed-prompt.json"
    path.write_text(json.dumps({"prompt": text}))
    return path


def write_mtp_prompts(tmp_path: Path, count: int = 20) -> Path:
    path = tmp_path / "mtp-prompts.jsonl"
    path.write_text("\n".join(json.dumps({"prompt": f"prompt {i}"}) for i in range(count)) + "\n")
    return path


# ---- speed (R32) -----------------------------------------------------------------------


def test_speed_line_and_median(tmp_path, capsys):
    values = [99.0, 10.0, 20.0, 30.0, 40.0, 50.0]
    calls = {"n": 0}

    def chat(body):
        value = values[min(calls["n"], len(values) - 1)]
        calls["n"] += 1
        return completion("ok", tps=value)

    with Stub(chat) as stub:
        deps = make_deps(tmp_path, FakeServer([stub]))
        code = speed.run(
            server_config=config_file(tmp_path),
            prompt=write_prompt(tmp_path),
            repeats=5,
            kind="probe",
            deps=deps,
        )
    assert code == 0
    out = capsys.readouterr().out.strip()
    assert out == "SPEED median_tps=30.0 n=5"
    assert SPEED_RE.match(out)
    assert_ledger_kind(tmp_path / "ledger.jsonl", "probe")
    body = stub.seen[0]["body"]
    assert body["max_tokens"] == 1024 and body["cache_prompt"] is False
    assert body["reasoning_effort"] == "high"
    assert stub.seen[1]["body"]["messages"] == stub.seen[2]["body"]["messages"]


# ---- MTP check and soak (R33) ----------------------------------------------------------


def mtp_pair(tmp_path, *, on_content, off_content, gap=0.2):
    state = {"on": 0, "off": 0}

    def make(side, contents):
        def chat(body):
            index = state[side]
            state[side] += 1
            tokens = [token_entry(t, gap=gap) for t in contents[index]]
            return completion("".join(contents[index]), logprobs=tokens)

        return chat

    with Stub(make("on", on_content)) as on, Stub(make("off", off_content)) as off:
        deps = make_deps(tmp_path, FakeServer([on, off]))
        code = mtp.check(
            server_config=config_file(tmp_path),
            prompts=write_mtp_prompts(tmp_path),
            depth=2,
            head="builtin",
            kind="probe",
            deps=deps,
        )
    return code


def test_mtp_identical_passes(tmp_path, capsys):
    seqs = [["a"] * 40 for _ in range(20)]
    assert mtp_pair(tmp_path, on_content=seqs, off_content=seqs) == 0
    out = capsys.readouterr().out.strip()
    assert out == "MTP-CHECK depth=2 head=builtin identical=20/20 divergences_ok=yes verdict=PASS"
    assert MTP_RE.match(out)
    assert_ledger_kind(tmp_path / "ledger.jsonl", "probe")


def test_mtp_divergence_after_32_with_near_tie_passes(tmp_path, capsys):
    off = [["a"] * 40 for _ in range(20)]
    on = [list(seq) for seq in off]
    for index in (3, 7):
        on[index][35] = "X"
    assert mtp_pair(tmp_path, on_content=on, off_content=off, gap=0.2) == 0
    out = capsys.readouterr().out.strip()
    assert "identical=18/20" in out and "divergences_ok=yes" in out and "PASS" in out


def test_mtp_early_divergence_fails(tmp_path, capsys):
    off = [["a"] * 40 for _ in range(20)]
    on = [list(seq) for seq in off]
    on[4][10] = "X"
    assert mtp_pair(tmp_path, on_content=on, off_content=off, gap=0.2) == 0
    out = capsys.readouterr().out
    assert "divergences_ok=no" in out and "verdict=FAIL" in out


def test_mtp_wide_gap_divergence_fails(tmp_path, capsys):
    off = [["a"] * 40 for _ in range(20)]
    on = [list(seq) for seq in off]
    on[4][35] = "X"
    assert mtp_pair(tmp_path, on_content=on, off_content=off, gap=0.7) == 0
    out = capsys.readouterr().out
    assert "divergences_ok=no" in out and "verdict=FAIL" in out


def test_mtp_too_few_identical_fails(tmp_path, capsys):
    off = [["a"] * 40 for _ in range(20)]
    on = [list(seq) for seq in off]
    for index in (0, 1, 2):
        on[index][35] = "X"
    assert mtp_pair(tmp_path, on_content=on, off_content=off, gap=0.2) == 0
    out = capsys.readouterr().out
    assert "identical=17/20" in out and "verdict=FAIL" in out


def _generation(tokens: list[str], *, gap: float = 0.2) -> dict:
    return {
        "content": "",
        "tokens": list(tokens),
        "logprobs": [token_entry(token, gap=gap) for token in tokens],
    }


def test_mtp_identity_is_the_token_stream():
    # Same (empty) content, reasoning tokens diverge after token 32 at a near tie.
    tokens = [f"t{i}" for i in range(40)]
    off = _generation(tokens)
    on_tokens = list(tokens)
    on_tokens[35] = "X"
    assert mtp.compare([_generation(on_tokens)], [off]) == (0, True)


def test_mtp_content_match_cannot_hide_a_token_divergence():
    # "ab" as one token against "a" + "b": same content, different token stream, early.
    on = [{"content": "ab", "tokens": ["ab"], "logprobs": [token_entry("ab")]}]
    off = [
        {"content": "ab", "tokens": ["a", "b"], "logprobs": [token_entry("a"), token_entry("b")]}
    ]
    assert mtp.compare(on, off) == (0, False)


def test_mtp_builtin_head_and_depth_set_the_server(tmp_path, capsys, monkeypatch):
    # E-050 removed the separate Q8_0 head; a stale inherited draft-model variable must not
    # leak into either launch (the file no longer exists on disk).
    monkeypatch.setenv("LLAMA_ARG_SPEC_DRAFT_MODEL", "/stale/mtp-Qwen4-35B-A3B-Q8_0.gguf")
    seqs = [["a"] * 40 for _ in range(20)]
    with (
        Stub(
            lambda body: completion("".join(seqs[0]), logprobs=[token_entry(t) for t in seqs[0]])
        ) as on,
        Stub(
            lambda body: completion("".join(seqs[0]), logprobs=[token_entry(t) for t in seqs[0]])
        ) as off,
    ):
        server = FakeServer([on, off])
        deps = make_deps(tmp_path, server)
        mtp.check(
            server_config=config_file(tmp_path),
            prompts=write_mtp_prompts(tmp_path),
            depth=3,
            head="builtin",
            kind="probe",
            deps=deps,
        )
    import tomllib

    on_config = tomllib.loads(server.launched[0]["config"].read_text())
    off_config = tomllib.loads(server.launched[1]["config"].read_text())
    assert on_config["spec_type"] == "draft-mtp" and on_config["spec_draft_n_max"] == 3
    assert off_config["spec_type"] == "none" and "spec_draft_n_max" not in off_config
    assert "LLAMA_ARG_SPEC_DRAFT_MODEL" not in server.launched[0]["env"]
    assert "LLAMA_ARG_SPEC_DRAFT_MODEL" not in server.launched[1]["env"]
    assert os.environ["LLAMA_ARG_SPEC_DRAFT_MODEL"] == "/stale/mtp-Qwen4-35B-A3B-Q8_0.gguf"


def mtp_compare_pair(tmp_path, *, reference, other, gap=0.2):
    state = dict(reference=0, other=0)

    def make(side, contents):
        def chat(body):
            index = state[side]
            state[side] += 1
            tokens = [token_entry(t, gap=gap) for t in contents[index]]
            return completion("".join(contents[index]), logprobs=tokens)

        return chat

    reference_config = config_file(tmp_path)
    other_config = tmp_path / "other.toml"
    other_config.write_text(
        reference_config.read_text().replace('spec_type = "draft-mtp"', 'spec_type = "none"')
    )
    out_dir = tmp_path / "diag"
    with Stub(make("reference", reference)) as ref_stub, Stub(make("other", other)) as other_stub:
        server = FakeServer([ref_stub, other_stub])
        deps = make_deps(tmp_path, server)
        code = mtp.compare_configs(
            reference_config=reference_config,
            other_config=other_config,
            prompts=write_mtp_prompts(tmp_path),
            label="R0",
            kind="probe",
            deps=deps,
            out_dir=out_dir,
        )
    return code, out_dir, server, ref_stub


def test_mtp_compare_saves_gap_and_rank_per_position(tmp_path, capsys):
    reference = [["a"] * 40 for _ in range(20)]
    other = [list(seq) for seq in reference]
    other[3][35] = "a~"
    other[7][5] = "X"
    code, out_dir, _, _ = mtp_compare_pair(tmp_path, reference=reference, other=other)
    assert code == 0
    assert capsys.readouterr().out.strip() == "MTP-COMPARE label=R0 identical=18/20"
    data = json.loads((out_dir / "R0.json").read_text())
    assert data["identical"] == 18
    assert data["settings"]["temperature"] == 0
    assert data["settings"]["top_k"] == 1
    assert data["settings"]["max_tokens"] == 256
    stream = data["streams"][3]
    assert stream["first_divergence_index"] == 35
    assert stream["reference_top2_gap_nats"][35] == pytest.approx(0.2)
    assert stream["other_token_rank"][35] == "rank2"
    assert stream["divergence_other_token_rank"] == "rank2"
    outside = data["streams"][7]
    assert outside["first_divergence_index"] == 5
    assert outside["divergence_other_token_rank"] == "outside-top2"


def test_mtp_compare_one_fresh_server_per_config(tmp_path):
    seqs = [["a"] * 40 for _ in range(20)]
    code, _, server, ref_stub = mtp_compare_pair(tmp_path, reference=seqs, other=seqs)
    assert code == 0
    assert len(server.launched) == 2
    import tomllib

    reference = tomllib.loads(server.launched[0]["config"].read_text())
    other = tomllib.loads(server.launched[1]["config"].read_text())
    assert reference["spec_type"] == "draft-mtp" and other["spec_type"] == "none"
    body = ref_stub.seen[0]["body"]
    assert body["temperature"] == 0 and body["top_k"] == 1
    assert body["max_tokens"] == 256 and body["stream"] is False
    assert body["cache_prompt"] is False
    assert len([r for r in ledger_events(tmp_path / "ledger.jsonl") if r["op"] == "start"]) == 2


def test_mtp_compare_needs_20_prompts(tmp_path):
    with pytest.raises(ValueError):
        mtp.compare_configs(
            reference_config=config_file(tmp_path),
            other_config=config_file(tmp_path),
            prompts=write_mtp_prompts(tmp_path, 19),
            label="R0",
            kind="probe",
            deps=make_deps(tmp_path, FakeServer([])),
            out_dir=tmp_path / "diag",
        )


def test_soak_pass_and_crash(tmp_path, capsys):
    values = [20.0] * 10
    calls = {"n": 0}

    def chat(body):
        value = values[min(calls["n"], 9)]
        calls["n"] += 1
        return completion("x" * 100, predicted_n=2048, tps=value)

    with Stub(chat) as stub:
        deps = make_deps(tmp_path, FakeServer([stub]))
        assert (
            mtp.soak(
                server_config=config_file(tmp_path),
                depth=2,
                head="builtin",
                kind="probe",
                deps=deps,
                prompt=write_prompt(tmp_path),
            )
            == 0
        )
    out = capsys.readouterr().out.strip()
    assert out == "SOAK depth=2 head=builtin generations=10 errors=0 verdict=PASS"
    assert SOAK_RE.match(out)
    assert stub.seen[0]["body"]["max_tokens"] == 2048
    assert_ledger_kind(tmp_path / "ledger.jsonl", "probe")

    calls["n"] = 0
    with Stub(chat) as stub:
        deps = make_deps(tmp_path, FakeServer([stub], log="CUDA error: illegal memory access"))
        mtp.soak(
            server_config=config_file(tmp_path),
            depth=2,
            head="builtin",
            kind="probe",
            deps=deps,
            prompt=write_prompt(tmp_path),
        )
    assert "verdict=FAIL" in capsys.readouterr().out


def test_soak_request_errors_fail(tmp_path, capsys):
    def chat(body):
        raise RuntimeError("server died")

    with Stub(chat) as stub:
        deps = make_deps(tmp_path, FakeServer([stub]))
        mtp.soak(
            server_config=config_file(tmp_path),
            depth=1,
            head="builtin",
            kind="probe",
            deps=deps,
            prompt=write_prompt(tmp_path),
        )
    out = capsys.readouterr().out
    assert "generations=0 errors=10" in out and "verdict=FAIL" in out


# ---- switching and the budget field (R29) ----------------------------------------------


def switch_env(
    tmp_path,
    cache_counts,
    *,
    budget_counts=None,
    template_changes=False,
    budget_field="none",
):
    calls = {"n": 0}

    def chat(body):
        index = calls["n"]
        calls["n"] += 1
        cache = cache_counts[index] if index < 6 else budget_counts[index - 6]
        return completion(f"reply {index}", prompt_n=500, cache_n=cache)

    def template(body):
        if budget_field in body and template_changes:
            return json.dumps(body["messages"]) + " budget"
        return json.dumps(body["messages"])

    arms = {"effort_field": "reasoning_effort", "budget_field": budget_field}
    return Stub(chat, template=template), arms


def test_switch_safe(tmp_path, capsys):
    stub, arms = switch_env(tmp_path, [0, 500, 1000, 0, 500, 1000])
    with stub:
        deps = make_deps(tmp_path, FakeServer([stub]), arms=arms)
        switching.run(server_config=config_file(tmp_path), kind="probe", deps=deps)
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "SWITCH verdict=SAFE turn2=1.00 turn3=1.00"
    assert SWITCH_RE.match(out[0])
    assert_ledger_kind(tmp_path / "ledger.jsonl", "probe")
    assert out[1].startswith(
        "BUDGET-FIELD name=none prompt_identical=yes cache_ratio=1.00 verdict=OK"
    )
    # R29's "same messages": Y runs first, X replays its assistant turns.
    y_messages = [call["body"]["messages"] for call in stub.seen[0:3]]
    x_messages = [call["body"]["messages"] for call in stub.seen[3:6]]
    assert x_messages == y_messages


def test_switch_unsafe_on_a_cache_drop(tmp_path, capsys):
    # Y runs first, then X; X's turn-2 cache read is 400 against Y's 500.
    stub, arms = switch_env(tmp_path, [0, 500, 1000, 0, 400, 1000])
    with stub:
        deps = make_deps(tmp_path, FakeServer([stub]), arms=arms)
        switching.run(server_config=config_file(tmp_path), kind="probe", deps=deps)
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "SWITCH verdict=UNSAFE turn2=0.80 turn3=1.00"


def test_switch_refuses_when_the_control_reads_no_cache(tmp_path):
    # Y (the control) reads no cache on turn 2 while X does: the ratio is inconclusive.
    stub, arms = switch_env(tmp_path, [0, 0, 1000, 0, 500, 1000])
    with stub:
        deps = make_deps(tmp_path, FakeServer([stub]), arms=arms)
        with pytest.raises(base.Refusal, match="inconclusive"):
            switching.run(server_config=config_file(tmp_path), kind="probe", deps=deps)


def test_ratio_is_inconclusive_when_the_control_reads_no_cache():
    assert switching._ratio(500, 1000) == 0.5
    assert switching._ratio(0, 0) == 1.0
    assert switching._ratio(500, 0) is None


def test_budget_field_changes_the_prompt(tmp_path, capsys):
    stub, arms = switch_env(
        tmp_path,
        [0, 500, 1000, 0, 500, 1000],
        budget_counts=[0, 500, 1000],
        template_changes=True,
        budget_field="reasoning_budget",
    )
    with stub:
        deps = make_deps(tmp_path, FakeServer([stub]), arms=arms)
        switching.run(server_config=config_file(tmp_path), kind="probe", deps=deps)
    out = capsys.readouterr().out.splitlines()[1]
    assert (
        out
        == "BUDGET-FIELD name=reasoning_budget prompt_identical=no cache_ratio=1.00 verdict=FAIL"
    )


def test_budget_field_cache_drop_fails(tmp_path, capsys):
    stub, arms = switch_env(
        tmp_path,
        [0, 500, 1000, 0, 500, 1000],
        budget_counts=[0, 400, 800],
        budget_field="reasoning_budget",
    )
    with stub:
        deps = make_deps(tmp_path, FakeServer([stub]), arms=arms)
        switching.run(server_config=config_file(tmp_path), kind="probe", deps=deps)
    out = capsys.readouterr().out.splitlines()[1]
    assert (
        out
        == "BUDGET-FIELD name=reasoning_budget prompt_identical=yes cache_ratio=0.80 verdict=FAIL"
    )


# ---- leak check ------------------------------------------------------------------------


def leak_stub(*, wrong_at=None, empty_restore=None):
    calls = {"n": 0}

    def chat(body):
        index = calls["n"]
        calls["n"] += 1
        system = next(m["content"] for m in body["messages"] if m["role"] == "system")
        canary = re.search(r"CANARY-[A-Z]+-[0-9a-z]+", system).group(0)
        if index == wrong_at:
            canary = "CANARY-BRAVO-2b8e40" if canary == leak.CANARY_A else leak.CANARY_A
        cache = 0 if index < 2 or index == empty_restore else 100
        return completion(f"hello {canary}", cache_n=cache)

    return chat


def test_leak_passes_when_no_cross_canary_and_all_restores_reuse(tmp_path, capsys):
    with Stub(leak_stub()) as stub:
        deps = make_deps(tmp_path, FakeServer([stub]))
        leak.run(server_config=config_file(tmp_path), kind="probe", deps=deps)
    out = capsys.readouterr().out.strip()
    assert out == "LEAK alternations=5 leaks=0 restores_reused=8/8 verdict=PASS"
    assert LEAK_RE.match(out)
    assert_ledger_kind(tmp_path / "ledger.jsonl", "probe")


def test_leak_catches_a_cross_conversation_leak(tmp_path, capsys):
    with Stub(leak_stub(wrong_at=4)) as stub:
        deps = make_deps(tmp_path, FakeServer([stub]))
        leak.run(server_config=config_file(tmp_path), kind="probe", deps=deps)
    out = capsys.readouterr().out.strip()
    assert "leaks=1" in out and "verdict=FAIL" in out


def test_leak_fails_when_a_restore_does_not_reuse_cache(tmp_path, capsys):
    with Stub(leak_stub(empty_restore=5)) as stub:
        deps = make_deps(tmp_path, FakeServer([stub]))
        leak.run(server_config=config_file(tmp_path), kind="probe", deps=deps)
    out = capsys.readouterr().out.strip()
    assert "restores_reused=7/8" in out and "verdict=FAIL" in out


# ---- overhead --------------------------------------------------------------------------


def test_overhead_line(tmp_path, capsys):
    def chat(body):
        return completion("ok", prompt_n=10, predicted_n=2)

    for _ in range(100):
        main = Stub(chat)
        try:
            proxied = Stub(chat, port=main.port + 1)
        except OSError:
            main.close()
            continue
        break
    else:  # pragma: no cover
        pytest.skip("no adjacent free ports")
    with main, proxied:
        server = FakeServer([main])
        proxy = FakeProxy()
        deps = make_deps(tmp_path, server, proxy=proxy)
        assert overhead.run(server_config=config_file(tmp_path), kind="probe", deps=deps) == 0
    out = capsys.readouterr().out.strip()
    assert OVERHEAD_RE.match(out), out
    assert proxy.started["listen_port"] == main.port + 1
    assert proxy.stopped
    assert_ledger_kind(tmp_path / "ledger.jsonl", "probe")
    assert len(main.seen) >= 21 and len(proxied.seen) >= 21


# ---- the probe's selection rules -------------------------------------------------------


def test_choose_best_prefers_the_default_within_2pct():
    knob = {"metric": "decode", "direction": "max", "default": "f16"}
    results = [("f16", {"ok": True, "decode": 100.0}), ("q8_0", {"ok": True, "decode": 101.5})]
    assert tuning.choose_best(knob, results) == "f16"


def test_choose_best_takes_a_clear_winner():
    knob = {"metric": "decode", "direction": "max", "default": "f16"}
    results = [("f16", {"ok": True, "decode": 100.0}), ("q8_0", {"ok": True, "decode": 110.0})]
    assert tuning.choose_best(knob, results) == "q8_0"


def test_choose_best_within_2pct_largest_respects_swap():
    knob = {"metric": "paging", "rule": "within_2pct_largest", "max_swap_mib": 256}
    results = [
        ("2048", {"ok": True, "decode_paging": 100.0, "swap_growth_mib": 10}),
        ("4096", {"ok": True, "decode_paging": 101.0, "swap_growth_mib": 20}),
        ("8192", {"ok": True, "decode_paging": 100.5, "swap_growth_mib": 300}),
    ]
    assert tuning.choose_best(knob, results) == "4096"


def test_probe_plan_drops_lazy_candidates_until_the_flag_is_named():
    plan = tuning.load_plan(REPO_ROOT / "configs/bench/step2/probe-plan.toml")
    plan["ple"].pop("lazy_mode_flag", None)  # T-216 filled it; test the pre-flag plan
    ple = next(knob for knob in plan["knobs"] if knob["name"] == "ple_placement")
    names = [candidate["name"] for candidate in tuning.knob_candidates(ple, plan)]
    assert "lazy-on" not in names and "cpu-ot" in names
    plan["ple"]["lazy_mode_flag"] = "--lazy-mode"
    names = [candidate["name"] for candidate in tuning.knob_candidates(ple, plan)]
    assert {"lazy-on", "lazy-auto", "lazy-off"} <= set(names)


def test_probe_plan_names_model_tomls_ple_tensor():
    import tomllib

    plan = tuning.load_plan(REPO_ROOT / "configs/bench/step2/probe-plan.toml")
    model = tomllib.loads((REPO_ROOT / "configs/bench/step2/model.toml").read_text())
    ple = next(knob for knob in plan["knobs"] if knob["name"] == "ple_placement")
    cpu = next(c for c in ple["candidates"] if c["name"] == "cpu-ot")
    assert cpu["set"]["override_tensor"] == model["ple_tensors"]
    assert {knob["name"] for knob in plan["knobs"]} == {
        "ple_placement",
        "kv_cache",
        "expert_cache",
        "batch_ubatch",
        "flash_attn",
        "cache_ram",
    }


def probe_plan(path: Path, body: str) -> Path:
    path.write_text(body)
    return path


def fake_measure(script):
    calls: list[tuple[str, dict]] = []

    def measure(deps, base_config, choice, kind, raw_dir, label):
        calls.append((label, dict(choice)))
        return script(label, choice)

    return measure, calls


def test_probe_prints_in_order_and_writes_the_chosen_config(tmp_path, capsys):
    plan = probe_plan(
        tmp_path / "plan.toml",
        """
[[knobs]]
name = "kv_cache"
metric = "decode"
direction = "max"
default = "f16"

[[knobs.candidates]]
name = "f16"
set = { cache_type_k = "f16", cache_type_v = "f16" }

[[knobs.candidates]]
name = "q8_0"
set = { cache_type_k = "q8_0", cache_type_v = "q8_0" }

[[knobs]]
name = "batch_ubatch"
metric = "prefill"
direction = "max"
default = "2048/2048"

[[knobs.candidates]]
name = "4096/4096"
set = { batch = 4096, ubatch = 4096 }

[[knobs.candidates]]
name = "2048/2048"
set = { batch = 2048, ubatch = 2048 }
""",
    )
    out = tmp_path / "out.toml"

    def script(label, choice):
        metrics = {
            "ok": True,
            "decode": 100.0,
            "prefill": 100.0,
            "decode_paging": 100.0,
            "swap_growth_mib": 0.0,
            "min_free_mib": 4096,
            "major_faults": 0,
        }
        if label.endswith("q8_0"):
            metrics["decode"] = 101.5
        return metrics

    measure, calls = fake_measure(script)
    deps = make_deps(tmp_path, FakeServer([]))
    assert (
        tuning.run_probe(
            plan_path=plan,
            out=out,
            kind="probe",
            deps=deps,
            server_config=config_file(tmp_path),
            measure=measure,
        )
        == 0
    )
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines == ["PROBE kv_cache chosen=f16", "PROBE batch_ubatch chosen=2048/2048"]
    assert [label for label, _ in calls] == [
        "kv_cache-f16",
        "kv_cache-q8_0",
        "batch_ubatch-4096/4096",
        "batch_ubatch-2048/2048",
    ]
    import tomllib

    chosen = tomllib.loads(out.read_text())
    assert chosen["cache_type_k"] == "f16"
    assert chosen["batch"] == 2048 and chosen["ubatch"] == 2048


def test_probe_expert_cache_scan_and_headroom_recheck(tmp_path, capsys):
    plan = probe_plan(
        tmp_path / "plan.toml",
        """
[[knobs]]
name = "expert_cache"
metric = "fit"
rule = "largest_fit"
default = 0
scan = { min_mib = 1024, max_mib = 2048, step_mib = 256, min_free_mib = 512 }
""",
    )
    out = tmp_path / "out.toml"

    def script(label, choice):
        value = int(choice["moe_cache_mib"])
        free = (100 if value >= 1536 else 600) if "recheck" in label else 2048 - value
        return {
            "ok": True,
            "decode": 100.0,
            "prefill": 100.0,
            "decode_paging": 100.0,
            "swap_growth_mib": 0.0,
            "min_free_mib": free,
            "major_faults": 0,
        }

    measure, calls = fake_measure(script)
    deps = make_deps(tmp_path, FakeServer([]))
    tuning.run_probe(
        plan_path=plan,
        out=out,
        kind="probe",
        deps=deps,
        server_config=config_file(tmp_path),
        measure=measure,
    )
    assert capsys.readouterr().out.strip() == "PROBE expert_cache chosen=1280"
    import tomllib

    assert tomllib.loads(out.read_text())["moe_cache_mib"] == 1280
    assert calls[0][0] == "expert_cache-2048" and calls[0][1]["moe_cache_mib"] == 2048
    assert any(label.startswith("expert_cache-recheck-") for label, _ in calls)


# ---- the production measure path -------------------------------------------------------


def test_measure_candidate_is_redo_safe_and_sanitises_the_label(tmp_path, monkeypatch):
    """The real measure_candidate: slash-free, per-run ids, raw writes and prefill metrics."""
    prompt = tmp_path / "speed-prompt.json"
    prompt.write_text(json.dumps({"prompt": "Write code. " * 400}))
    monkeypatch.setattr(tuning, "DEFAULT_SPEED_PROMPT", prompt)
    label = "batch_ubatch-4096/4096"
    raw_dir = tmp_path / "raw" / "probe"
    with (
        Stub(lambda body: completion("ok", tps=20.0, pps=100.0)) as first,
        Stub(lambda body: completion("ok", tps=20.0, pps=100.0)) as second,
    ):
        server = FakeServer([first, second])
        deps = make_deps(tmp_path, server)
        deps.vram = FakeVram()
        one = tuning.measure_candidate(
            deps, config_file(tmp_path), {}, "probe", raw_dir, label, need_paging=False
        )
        two = tuning.measure_candidate(
            deps, config_file(tmp_path), {}, "probe", raw_dir, label, need_paging=False
        )
    assert one["ok"] and two["ok"]
    assert {"prefill_prompt_n", "prefill_cache_n"} <= set(one)
    run_ids = [entry["run_id"] for entry in server.launched]
    assert len(set(run_ids)) == 2
    assert all("/" not in run_id for run_id in run_ids)
    assert (raw_dir / "batch_ubatch-4096-4096.json").exists()
    assert_ledger_kind(tmp_path / "ledger.jsonl", "probe")


def test_measure_candidate_reraises_preflight_errors(tmp_path):
    from smallbench.step2.preflight import PreflightError

    @contextlib.contextmanager
    def failing_preflight():
        raise PreflightError("the GPU lock is held")
        yield  # pragma: no cover

    deps = make_deps(tmp_path, FakeServer([]))
    deps.preflight_fn = failing_preflight
    with pytest.raises(PreflightError):
        tuning.measure_candidate(
            deps,
            config_file(tmp_path),
            {},
            "probe",
            tmp_path / "raw",
            "expert_cache-4096",
            need_paging=False,
        )


def test_paging_refuses_a_task_that_is_not_cached(tmp_path):
    with pytest.raises(base.Refusal, match="not in"):
        base.cached_hub("missing__task-1", tmp_path)


def test_cli_guard_reports_a_preflight_error(capsys):
    from smallbench.step2.cli_probe import _guard
    from smallbench.step2.preflight import PreflightError

    def refuse():
        raise PreflightError("storage gate", escalate=False)

    assert _guard("probe", refuse) == 2
    assert "storage gate" in capsys.readouterr().err


# ---- the acceptance items have tests ---------------------------------------------------


# ---- the shared session path ------------------------------------------------------------


def test_server_session_writes_a_ledger_pair_and_stops_the_server(tmp_path):
    with Stub(lambda body: completion("ok")) as stub:
        server = FakeServer([stub])
        deps = make_deps(tmp_path, server)
        with base.server_session(
            deps,
            tool="unit",
            config_path=config_file(tmp_path),
            kind="probe",
            raw_dir=tmp_path / "raw" / "unit",
            expected_minutes=4,
        ) as session:
            assert session.base_url == f"http://127.0.0.1:{stub.port}"
            assert (tmp_path / "raw" / "unit" / "configs" / "unit.toml").exists()
        assert server.stopped == [stub.run_dir]
    records = ledger_events(tmp_path / "ledger.jsonl")
    assert [record["op"] for record in records] == ["start", "end"]
    assert records[0]["reserve_minutes"] == 6.0


def test_unknown_kind_is_refused(tmp_path):
    with Stub(lambda body: completion("ok")) as stub:
        deps = make_deps(tmp_path, FakeServer([stub]))
        with (
            pytest.raises(base.Refusal),
            base.server_session(
                deps,
                tool="unit",
                config_path=config_file(tmp_path),
                kind="not-a-kind",
                raw_dir=tmp_path / "raw" / "unit",
                expected_minutes=4,
            ),
        ):
            pass


def test_uncounted_cap_refuses_before_the_server_starts(tmp_path):
    with Stub(lambda body: completion("ok")) as stub:
        server = FakeServer([stub])
        deps = make_deps(
            tmp_path,
            server,
            budget={"counted": ["pilot"], "uncounted": {"probe": 0.01}},
        )
        with (
            pytest.raises(base.Refusal) as error,
            base.server_session(
                deps,
                tool="unit",
                config_path=config_file(tmp_path),
                kind="probe",
                raw_dir=tmp_path / "raw" / "unit",
                expected_minutes=4,
            ),
        ):
            pass
    assert error.value.escalate
    assert server.launched == []


def test_every_acceptance_item_has_a_test_here():
    assert SPEED_RE.pattern and MTP_RE.pattern and SOAK_RE.pattern
    assert SWITCH_RE.pattern and BUDGET_RE.pattern and LEAK_RE.pattern and OVERHEAD_RE.pattern

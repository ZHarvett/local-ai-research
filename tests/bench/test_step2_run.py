"""T-209 S5: the Step 2 executor, its record and its pre-flight, with fakes (no GPU, no Docker)."""

from __future__ import annotations

import contextlib
import json
from pathlib import Path

from smallbench import ledger
from smallbench.run.harbor import AgentResult
from smallbench.step2 import budget as budget_mod
from smallbench.step2 import loader, preflight, record, run
from smallbench.step2.proxy import ProxyError
from smallpc.harness import ServerProps


class Clock:
    def __init__(self):
        self.n = 0

    def __call__(self) -> str:
        self.n += 1
        return f"2026-12-09T10:00:{self.n:02d}+00:00"


def proxy_entries() -> list[dict]:
    return [
        {
            "request_id": "r1",
            "path": "/v1/chat/completions",
            "kind": "main",
            "turn_class": "first",
            "timings": {
                "prompt_n": 400,
                "cache_n": 0,
                "predicted_n": 30,
                "prompt_ms": 10.0,
                "predicted_ms": 5.0,
            },
            "usage": {
                "prompt_tokens": 400,
                "completion_tokens": 30,
                "prompt_tokens_details": {"cached_tokens": 0},
            },
            "effort": "high",
            "budget": None,
            "t_first_reasoning_delta": 0.1,
            "t_first_non_reasoning_delta": 1.0,
            "t_last_delta": 1.5,
            "upstream_status": 200,
            "response_body": [json.dumps({"choices": [{"delta": {"reasoning_content": "think"}}]})],
        },
        {
            "request_id": "r2",
            "path": "/v1/chat/completions",
            "kind": "other",
            "turn_class": "other",
            "timings": {
                "prompt_n": 0,
                "cache_n": 50,
                "predicted_n": 4,
                "prompt_ms": 1.0,
                "predicted_ms": 1.0,
            },
            "usage": {
                "prompt_tokens": 50,
                "completion_tokens": 4,
                "prompt_tokens_details": {"cached_tokens": 50},
            },
            "upstream_status": 200,
            "response_body": {"choices": [{"message": {"content": "title"}}]},
        },
        {
            "request_id": "r3",
            "path": "/v1/chat/completions",
            "kind": "main",
            "turn_class": "success",
            "timings": {
                "prompt_n": 900,
                "cache_n": 600,
                "predicted_n": 20,
                "prompt_ms": 8.0,
                "predicted_ms": 4.0,
            },
            "usage": {
                "prompt_tokens": 1500,
                "completion_tokens": 20,
                "prompt_tokens_details": {"cached_tokens": 600},
            },
            "effort": "high",
            "budget": 2048,
            "t_first_reasoning_delta": 0.2,
            "t_first_non_reasoning_delta": 0.9,
            "t_last_delta": 1.1,
            "upstream_status": 200,
            "response_body": [json.dumps({"choices": [{"delta": {"reasoning_content": "more"}}]})],
        },
    ]


class FakeServer:
    def __init__(self, ctx=65536):
        self.ctx = ctx
        self.events = []

    def launch(self, config, run_id, health_timeout, holder):
        self.events.append("server.start")
        return {"run_dir": Path(config).parent, "pid": 111, "host": "127.0.0.1", "port": 8080}

    def props(self, base_url):
        return ServerProps(self.ctx, 1, 1, "qwen4", "/m")

    def props_raw(self, base_url):
        return {"chat_template": "template"}

    def stop(self, run_dir):
        self.events.append("server.stop")

    def log(self, run_dir):
        return ""

    def tokenize(self, base_url, text):
        return len(text.split())


class FakeProxy:
    def __init__(self, events, log_path_ref, fail=False, dead=False):
        self.events = events
        self.log_path_ref = log_path_ref
        self.fail = fail
        self.dead = dead

    def start(self, **kwargs):
        if self.fail:
            raise ProxyError("no health")
        self.events.append(("proxy.start", kwargs["listen_port"]))
        path = Path(kwargs["log_path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(json.dumps(e) for e in proxy_entries()) + "\n")
        return {"pid": 222, "port": kwargs["listen_port"]}

    def alive(self):
        return not self.dead

    def stop(self):
        self.events.append("proxy.stop")


class FakeTrial:
    def __init__(self, events, clock, patch="diff --git a/x b/x\n+1\n"):
        self.events = events
        self.clock = clock
        self.patch = patch

    def start(self, image, attempt_dir, cap_s, hub_env, port, job_name):
        self.events.append(("agent.start", port))
        return "cid"

    def container_started_at(self):
        return self.clock()

    def run_dsh(self, cid, cap_s, problem, config):
        self.events.append("agent.run")
        return AgentResult(
            exit_code=0,
            events=json.dumps(
                {"type": "status", "phase": "turn_end", "reason": {"kind": "completed"}}
            )
            + "\n",
            debug="",
            patch=self.patch,
            agent_start=self.clock(),
            agent_end=self.clock(),
            session_logs={"session.jsonl": b""},
        )

    def finish(self):
        pass

    def stop_agent(self, cid):
        pass


class FakeMgr:
    def ensure(self, image, image_id):
        return {"name": "img", "image_id": image_id or "sha256:made"}


class FakeSampler:
    def __init__(self, out, pidfile):
        self.rows = []

    def start(self):
        pass

    def stop(self):
        pass


class FakeCpu:
    def __init__(self, pids):
        pass

    def start(self):
        pass

    def stop(self):
        pass

    def summary(self):
        return {"mean": 0.0, "p95": 0.0, "samples": 0}


class FakeTimer:
    def __init__(self, delay, fn):
        pass

    def start(self):
        pass

    def cancel(self):
        pass


def make_root(tmp_path: Path) -> Path:
    root = tmp_path
    server = root / "configs/bench/step2/server/qwen4-64k.toml"
    server.parent.mkdir(parents=True)
    (root / "configs/bench/step2").mkdir(parents=True, exist_ok=True)
    binary = root / "bin/llama-server"
    binary.parent.mkdir(parents=True)
    binary.write_text("x")
    server.write_text(
        f'binary = "{binary}"\nmodel = "{root}/models/main.gguf"\n'
        'spec_type = "draft-mtp"\nspec_draft_n_max = 1\nport = 8080\n'
    )
    (root / "configs/bench/step2/model.toml").write_text(
        f'[[files]]\npath = "models/main.gguf"\nsha256 = "{"a" * 64}"\n'
    )
    policy = root / "effortctl/policies/passthrough.toml"
    policy.parent.mkdir(parents=True)
    policy.write_text("effort_field = 'none'\n")
    return root


def test_read_model_sha_matches_the_main_file_in_a_multi_file_pin(tmp_path):
    root = make_root(tmp_path)
    (root / "configs/bench/step2/model.toml").write_text(
        f'[[files]]\npath = "models/main.gguf"\nrepo = "a/b"\nrevision = "r1"\n'
        f'sha256 = "{"a" * 64}"\n'
        f'[[files]]\npath = "models/table.gguf"\nrepo = "c/d"\nrevision = "r2"\n'
        f'sha256 = "{"b" * 64}"\n'
    )
    server = root / "configs/bench/step2/server/qwen4-64k.toml"
    assert run._read_model_sha(root, server) == "a" * 64


def deps(
    tmp_path,
    *,
    proxy=None,
    server=None,
    trial=None,
    preflight_fn=None,
    ledger_path=None,
    budget=None,
    kind_ledger_seconds=0.0,
):
    root = make_root(tmp_path)
    clock = Clock()
    events = []
    server = server or FakeServer()
    server.events = events
    trial = trial or FakeTrial(events, clock)
    log_ref = {}
    proxy = proxy or FakeProxy(events, log_ref)
    arms = {
        "effort_level": "high",
        "reattach_reasoning": False,
        "enforce_effort": False,
        "strip_sampling": False,
        "effort_field": "",
        "budget_field": "",
        "arms": {
            "B": {
                "server_config": "configs/bench/step2/server/qwen4-64k.toml",
                "harness": "dsh",
                "harness_version": "0.2.1-rc.5",
                "proxy_mode": "passthrough",
                "policy": "effortctl/policies/passthrough.toml",
            },
            "E": {
                "server_config": "configs/bench/step2/server/qwen4-64k.toml",
                "harness": "dsh",
                "harness_version": "0.2.1-rc.5",
                "proxy_mode": "policy",
                "policy": "effortctl/policies/passthrough.toml",
            },
        },
    }
    hub = root / "hub"
    (hub / "tests").mkdir(parents=True)
    (hub / "tests/config.json").write_text(json.dumps({"problem_statement": "fix it"}))
    (hub / "task.toml").write_text("[verifier]\ntimeout_sec = 60\n")
    task = loader.Step2Task("t1", "img", "sha256:src", hub, "fix it", {}, 60)
    led = ledger_path or (root / "data/bench/gpu-ledger-step2.jsonl")

    @contextlib.contextmanager
    def default_preflight(leftover=None):
        if leftover is not None and leftover.exists():
            raise preflight.PreflightError(f"leftover run directory: {leftover}", escalate=False)
        events.append("preflight")
        yield "holder"

    return run.Deps(
        root=root,
        server=server,
        proxy=proxy,
        trial=trial,
        mgr=FakeMgr(),
        limits={"pilot_cap_minutes": 45, "overhead_minutes": 6, "max_requests": 200},
        arms=arms,
        budget=budget or {"counted": ["pilot", "milestone", "tierb"], "uncounted": {"recon": 4.0}},
        ledger_path=led,
        runs_dir=root / "data/bench/runs",
        transcripts_dir=root / "data/bench/transcripts",
        load_task=lambda campaign, task_id: task,
        preflight_fn=preflight_fn or default_preflight,
        sampler_factory=FakeSampler,
        cpu_factory=FakeCpu,
        timer=FakeTimer,
        mem_total=lambda: 16000.0,
        commit=lambda root: "deadbeef",
        model_line=lambda root: "deepseek-v4.1-flash-1017",
        sha256=lambda path: "b" * 64,
        tokenize=lambda base, text: len(text.split()),
        compress=lambda raw, dest: None,
        eval_fn=lambda *a: {"resolved": True},
        now=clock,
    ), events


def test_proxy_in_the_path_and_every_r22_field(tmp_path):
    d, events = deps(tmp_path)
    code = run.run_unit("s2-milestone", "t1", "B", 0, kind="milestone", deps=d)
    assert code == 0
    assert events == [
        "preflight",
        "server.start",
        ("proxy.start", 8081),
        ("agent.start", 8081),
        "agent.run",
        "proxy.stop",
        "server.stop",
    ]
    rec = json.loads(next((tmp_path / "data/bench/runs/s2-milestone").glob("*.json")).read_text())
    assert record.check_record(rec) == []
    assert rec["turn_end_reason"] == {"kind": "completed"}
    for value in ({"kind": "max-tokens"}, "completed", None):
        assert record.check_record({**rec, "turn_end_reason": value}) == []
    assert record.check_record({**rec, "turn_end_reason": {"kind": 1}})
    assert rec["proxy_mode"] == "passthrough"
    assert rec["requests"][0]["request_id"] == "r1"
    assert rec["requests"][0]["cache_n"] == 0
    assert rec["requests"][2]["cache_n"] == 600
    assert rec["requests"][0]["reasoning_tokens"] == 1
    assert rec["ledger_kind"] == "milestone"
    assert record.check_dir(tmp_path / "data/bench/runs/s2-milestone") == (0, [])


def test_check_dir_skips_non_record_json(tmp_path):
    (tmp_path / "s1-results.json").write_text("{}")
    assert record.check_dir(tmp_path) == (0, [])


def test_props_below_context_stops_before_the_proxy(tmp_path):
    d, events = deps(tmp_path, server=FakeServer(ctx=65535))
    code = run.run_unit("s2-milestone", "t1", "E", 0, kind="milestone", deps=d)
    assert code == 3
    assert not any(
        e == "proxy.start" or isinstance(e, tuple) and e[0] == "proxy.start" for e in events
    )
    rec = json.loads(next((tmp_path / "data/bench/runs/s2-milestone").glob("*.json")).read_text())
    assert rec["outcome"] == "infrastructure-error"
    assert rec["infra_kind"] == "props-context"


def test_proxy_failure_is_an_infrastructure_error(tmp_path):
    d, events = deps(tmp_path, proxy=FakeProxy([], {}, fail=True))
    code = run.run_unit("s2-milestone", "t1", "E", 0, kind="milestone", deps=d)
    assert code == 4
    rec = json.loads(next((tmp_path / "data/bench/runs/s2-milestone").glob("*.json")).read_text())
    assert rec["infra_kind"] == "proxy"


def test_dead_proxy_during_the_run_is_an_infrastructure_error(tmp_path):
    d, events = deps(tmp_path, proxy=FakeProxy([], {}, dead=True))
    code = run.run_unit("s2-milestone", "t1", "E", 0, kind="milestone", deps=d)
    assert code == 4
    rec = json.loads(next((tmp_path / "data/bench/runs/s2-milestone").glob("*.json")).read_text())
    assert rec["infra_kind"] == "proxy"


def test_leftover_run_directory_is_refused(tmp_path):
    d, events = deps(tmp_path)
    leftover = d.root / "data/bench/cache/runs/s2-milestone/t1__B__0__a1"
    leftover.mkdir(parents=True)
    code = run.run_unit("s2-milestone", "t1", "B", 0, kind="milestone", deps=d)
    assert code == 2
    assert events == []


def test_ledger_kind_and_reservation(tmp_path):
    d, events = deps(tmp_path)
    assert run.run_unit("s2-milestone", "t1", "B", 0, kind="milestone", deps=d) == 0
    lines = [json.loads(x) for x in d.ledger_path.read_text().splitlines()]
    start = next(line for line in lines if line["op"] == "start")
    assert start["kind"] == "milestone"
    assert start["reserve_minutes"] == 51.0
    end = next(line for line in lines if line["op"] == "end")
    assert end["kind"] == "milestone"
    assert ledger.total_seconds(d.ledger_path, counted=True, counted_kinds=d.budget["counted"]) > 0


def test_uncounted_kind_over_its_cap_refuses(tmp_path):
    d, events = deps(
        tmp_path, budget={"counted": ["pilot", "milestone", "tierb"], "uncounted": {"recon": 4.0}}
    )
    ledger.add("old recon", 4 * 3600.0, path=d.ledger_path, kind="recon")
    code = run.run_unit("s2-milestone", "t1", "B", 0, kind="recon", deps=d)
    assert code == 3
    assert events == []


def test_newest_record_wins_for_a_tierb_manifest(tmp_path):
    root = tmp_path
    sets = root / "data/bench/sets"
    sets.mkdir(parents=True)
    (sets / "tierb.json").write_text(
        json.dumps(
            {
                "records": "data/bench/admission/tierb-records.jsonl",
                "tasks": [
                    {
                        "id": "t1",
                        "repository": "o/r",
                        "image": "tierimg",
                        "image_id": "sha256:entry",
                        "hub_dir": str(root / "hub"),
                    }
                ],
            }
        )
    )
    records = root / "data/bench/admission/tierb-records.jsonl"
    records.parent.mkdir(parents=True)
    records.write_text(
        "\n".join(
            [
                json.dumps({"task": "t1", "status": "rejected"}),
                json.dumps({"task": "t1", "status": "admitted", "image_id": "sha256:new"}),
            ]
        )
        + "\n"
    )
    hub = root / "hub"
    (hub / "tests").mkdir(parents=True)
    (hub / "tests/config.json").write_text(json.dumps({"problem_statement": "bug"}))
    (hub / "task.toml").write_text("[verifier]\ntimeout_sec = 30\n")
    task = loader.load_campaign_task("s2-tierb", "t1", root, hub=lambda *a: hub)
    assert task.image == "tierimg"
    assert task.image_id == "sha256:new"


def test_upstream_classes():
    assert record.classify_upstream(200, None, "main") == "ok"
    assert record.classify_upstream(502, None, "main") == "infrastructure"
    assert record.classify_upstream(500, None, "main") == "infrastructure"
    assert (
        record.classify_upstream(400, "the prompt exceeds the context window", "main")
        == "context_overflow"
    )
    assert (
        record.classify_upstream(400, "unknown reasoning_effort field", "main")
        == "configuration_error"
    )
    assert record.classify_upstream(404, "nope", "other") == "other_error"


def test_requests_pair_by_id_not_by_order():
    entries = proxy_entries()
    reqs = record.build_requests(entries)
    assert [r["request_id"] for r in reqs] == ["r1", "r2", "r3"]
    assert reqs[1]["kind"] == "other" and reqs[1]["cache_n"] == 50
    assert reqs[2]["turn_class"] == "success" and reqs[2]["cache_n"] == 600
    assert reqs[0]["status_class"] == "ok"


def test_build_requests_classifies_from_the_logged_body():
    prompt = "You are now acting as a compaction engine for this AI coding assistant. Condense"
    title = "Create a concise title for an AI coding-assistant session"
    entries = [
        {
            "request_id": "c",
            "path": "/v1/chat/completions",
            "kind": "main",
            "turn_class": "other",
            "request_body": {
                "messages": [
                    {"role": "developer", "content": "system"},
                    {"role": "assistant", "content": "reply"},
                    {"role": "user", "content": prompt},
                ]
            },
            "upstream_status": 200,
        },
        {
            "request_id": "t",
            "path": "/v1/chat/completions",
            "kind": "main",
            "turn_class": "first",
            "request_body": {
                "messages": [
                    {"role": "developer", "content": title},
                    {"role": "user", "content": "Generate the session title"},
                ]
            },
            "upstream_status": 200,
        },
    ]
    reqs = record.build_requests(entries)
    assert [(r["kind"], r["turn_class"]) for r in reqs] == [
        ("compaction", "compaction"),
        ("other", "first"),
    ]


def test_preflight_writes_the_busy_flag_and_refreshes_it(tmp_path):
    flag = tmp_path / "data/bench/cache/gpu-busy"

    @contextlib.contextmanager
    def lock(root):
        yield "h"

    d = preflight.Deps(
        root=tmp_path,
        idle_check=lambda: (True, "4, 8"),
        storage_check=lambda: [],
        lock=lock,
        running=lambda: False,
    )
    with preflight.preflight(deps=d):
        assert flag.exists()
        first = flag.read_text()
    assert flag.exists()
    assert first


def test_uncounted_cap_check():
    budget = {"uncounted": {"recon": 4.0}}
    ok, reason = budget_mod.check_uncounted("recon", 3.5 * 3600.0, 51.0, budget)
    assert not ok and "uncounted cap" in reason
    ok, _ = budget_mod.check_uncounted("recon", 1.0 * 3600.0, 51.0, budget)
    assert ok

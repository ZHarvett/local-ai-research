"""T-108 S3: the run executor with a fake server, fake harness and fake container.

No GPU, no Docker: every R8/R17 outcome, both D14 limits, the watchdog, the ledger
contract, the record schema and attempt numbering are exercised against fakes.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import subprocess
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from smallbench.images.manager import DockerError, StorageError
from smallbench.run import env, record, unit
from smallbench.run.harbor import AgentResult
from smallbench.run.unit import (
    Deps,
    ServerError,
    link_violations,
    parse_link_sample,
    telemetry_summary,
    usage_totals,
)
from smallpc.harness import ServerProps

TASK = "owner__repo-1"


def mk_events(steps=2, total=62000):
    lines = []
    for i in range(1, steps + 1):
        lines.append(
            {
                "type": "status",
                "phase": "step_end",
                "turn": 1,
                "step": i,
                "usage": {
                    "inputTokens": 10 * i,
                    "outputTokens": i,
                    "totalTokens": total + i,
                    "cacheReadTokens": 10 * i - 5,
                },
            }
        )
    lines.append({"type": "status", "phase": "turn_end", "turn": 1, "reason": "max-tokens"})
    return "\n".join(json.dumps(e) for e in lines) + "\n"


def mk_log(n=2):
    lines = []
    for i in range(n):
        lines += [
            f"slot 0: id 0 | task {i} | new prompt, n_ctx_slot = 65536, n_keep = 0, task.n_tokens = {100 + i}",
            f"slot 0: id 0 | task {i} | prompt eval time = 10.0 ms / 50 tokens",
            f"slot 0: id 0 | task {i} |        eval time = 20.0 ms / {30 + i} tokens",
            f"slot 0: id 0 | task {i} |       total time = 30.0 ms / {80 + i} tokens",
            f"slot 0: id 0 | task {i} | stop processing: n_tokens = {80 + i}, truncated = 0",
        ]
    return "\n".join(lines)


def zstd_compress(data: bytes) -> bytes:
    """Stdlib zstd on 3.14+, else the zstd CLI, mirroring dsh.decode_session_log."""
    try:
        from compression import zstd
    except ImportError:
        return subprocess.run(["zstd", "-c"], input=data, capture_output=True, check=True).stdout
    return zstd.compress(data)


def mk_session_log(*types):
    rows = [{"type": "session", "version": 4, "seq": 0}]
    rows += [{"type": t, "seq": i, "time": 0, "data": {}} for i, t in enumerate(types, 1)]
    return {
        "--testbed--/s1/session.v3.jsonl.zstd": zstd_compress(
            "".join(json.dumps(r) + "\n" for r in rows).encode()
        )
    }


class FakeServer:
    def __init__(self, *, healthy=True, n_ctx=65536, log=None, ledger_path=None):
        self.launches, self.stops = [], []
        self.healthy, self.n_ctx = healthy, n_ctx
        self.log_text = log if log is not None else mk_log(2)
        self.ledger_path = ledger_path
        self.start_line_seen = None

    def launch(self, config, run_id, health_timeout_s, holder):
        self.launches.append(
            {
                "config": str(config),
                "run_id": run_id,
                "health_timeout_s": health_timeout_s,
                "holder": holder,
            }
        )
        if self.ledger_path is not None and self.ledger_path.exists():
            rows = [json.loads(x) for x in self.ledger_path.read_text().splitlines()]
            self.start_line_seen = [r for r in rows if r["kind"] == "start"]
        if not self.healthy:
            # launch-server.sh stops the server itself on a health timeout (its lines 135-136)
            self.stops.append("self: health timeout")
            raise ServerError("no healthy /health within the timeout; server stopped")
        return {"run_dir": Path("/tmp/fake-run"), "pid": 4242, "host": "127.0.0.1", "port": 8080}

    def props(self, base_url):
        return ServerProps(self.n_ctx, self.n_ctx, 1, "model", None)

    def stop(self, run_dir):
        self.stops.append(str(run_dir))

    def log(self, run_dir):
        return self.log_text


class FakeTrial:
    def __init__(
        self,
        *,
        start_error=None,
        exit_code=0,
        events=None,
        patch="diff --git a/f b/f\n+fix\n",
        agent_delay=0.03,
        wait_for_stop=False,
        session_logs="default",
    ):
        self.starts, self.finishes, self.stop_agent_calls = [], 0, 0
        self.start_error, self.exit_code = start_error, exit_code
        self.events = events if events is not None else mk_events(2)
        self.patch, self.agent_delay, self.wait_for_stop = patch, agent_delay, wait_for_stop
        self.session_logs = (
            mk_session_log("compaction/start", "compaction/summary")
            if session_logs == "default"
            else session_logs
        )
        self._stop = threading.Event()
        self.problems_seen = []

    def start(self, **kw):
        self.starts.append(kw)
        if self.start_error:
            raise self.start_error
        return "cid-fake"

    def container_started_at(self):
        return unit._now()

    def run_dsh(self, cid, cap_s, problem, config):
        self.problems_seen.append(problem)
        start = unit._now()
        if self.wait_for_stop:
            self._stop.wait(5)
        else:
            time.sleep(self.agent_delay)
        return AgentResult(
            self.exit_code, self.events, "dbg", self.patch, start, unit._now(), self.session_logs
        )

    def stop_agent(self, cid):
        self.stop_agent_calls += 1
        self._stop.set()

    def finish(self):
        self.finishes += 1


class FakeEvalRunner:
    def __init__(self, resolved=True, start_error=None):
        self.resolved, self.start_error = resolved, start_error
        self.execs, self.stops = [], []

    def start(self, image):
        if self.start_error:
            raise self.start_error
        return "eval-cid"

    def exec(self, cid, cmd):
        self.execs.append(cmd)
        return (0, "")

    def cp_to(self, cid, src, dst):
        pass

    def read_file(self, cid, remote):
        return json.dumps(
            {
                "resolved": self.resolved,
                "fail_to_pass": {"t1": "PASSED" if self.resolved else "FAILED"},
                "pass_to_pass": {"t2": "PASSED"},
                "fail_to_pass_ok": self.resolved,
                "pass_to_pass_ok": True,
            }
        )

    def stop(self, cid):
        self.stops.append(cid)


class FakeMgr:
    def __init__(self, error=None):
        self.error, self.calls = error, []

    def ensure(self, name, expected_id=None):
        self.calls.append((name, expected_id))
        if self.error:
            raise self.error
        return {"name": name, "image_id": expected_id or "sha256:fake"}


class FakeSampler:
    def __init__(self, out=None, pidfile=None):
        self.rows = [
            {"gpu_mem_used_mib": 15000.0, "majflt": 10, "server_vmswap_kib": 0, "pswpin": 100},
            {"gpu_mem_used_mib": 15500.0, "majflt": 14, "server_vmswap_kib": 4, "pswpin": 103},
        ]
        self.started = self.stopped = False

    def start(self):
        self.started = True
        return self

    def stop(self):
        self.stopped = True


@pytest.fixture
def bench_root(tmp_path):
    # render_dsh reads the unchanged Step 0 template and policy from the run root
    real = Path(__file__).resolve().parents[2]
    (tmp_path / "configs/harness").mkdir(parents=True)
    for rel in ("configs/harness.toml", "configs/harness/dsh.cordis.patch.yml.tmpl"):
        (tmp_path / rel).write_bytes((real / rel).read_bytes())
    (tmp_path / "data/bench/sources").mkdir(parents=True)
    (tmp_path / "data/bench/sources/spike-task.json").write_text(
        json.dumps(
            {
                "instance_id": TASK,
                "docker_image": "img:latest",
                "image_id": "sha256:fake",
            }
        )
    )
    hub = tmp_path / "data/bench/cache/hub" / TASK
    (hub / "tests").mkdir(parents=True)
    (hub / "tests/test.sh").write_text("#!/bin/bash\n")
    (hub / "tests/parser.py").write_text("")
    (hub / "tests/config.json").write_text(json.dumps({"problem_statement": "fix the bug"}))
    (hub / "task.toml").write_text("[verifier]\ntimeout_sec = 3000\n[environment]\ncpus = 1\n")
    (tmp_path / "configs/bench").mkdir(parents=True)
    (tmp_path / "configs/bench/arms.toml").write_text(
        '[arms.S]\nserver_config = "configs/bench/server/stock-64k.toml"\n'
        '[arms.T]\nserver_config = "configs/bench/server/tuned-64k.toml"\n'
    )
    return tmp_path


def mk_deps(root, **kw):
    limits = {
        "smoke_cap_minutes": 20,
        "pilot_cap_minutes": 45,
        "overhead_minutes": 5,
        "max_requests": 200,
    }
    limits.update(kw.pop("limits", {}))
    return Deps(
        root=root,
        server=kw.pop("server", None) or FakeServer(),
        trial=kw.pop("trial", None) or FakeTrial(),
        eval_runner=kw.pop("eval_runner", None) or FakeEvalRunner(),
        mgr=kw.pop("mgr", None) or FakeMgr(),
        limits=limits,
        ledger_path=root / "ledger.jsonl",
        runs_dir=root / "runs",
        transcripts_dir=root / "transcripts",
        baseline={"kernel": "k", "nvidia_driver": "d", "libcudart_sha256": "s"},
        sampler_factory=FakeSampler,
        link_query=kw.pop("link_query", None) or (lambda: "4, 8, 70.00 W, P1"),
        link_interval_s=0.01,
        request_poll_s=0.01,
        idle_check=kw.pop("idle_check", None) or (lambda: (True, "4, 8")),
        env_diffs=kw.pop("env_diffs", None) or (lambda b: []),
        storage_check=kw.pop("storage_check", None) or (lambda: []),
        lock=kw.pop("lock", None) or (lambda root: contextlib.nullcontext("123")),
        mem_total=lambda: 16384.0,
        commit=lambda root: "c" * 40,
        model_line=lambda root: "test-model",
        **kw,
    )


def run(deps, **kw):
    return unit.run_unit("smoke", TASK, kw.pop("arm", "T"), kw.pop("index", 0), deps=deps, **kw)


def the_record(deps, arm="T", attempt=1):
    f = deps.runs_dir / "smoke" / f"{TASK}__{arm}__0__a{attempt}.json"
    return json.loads(f.read_text())


def ledger_rows(deps):
    if not deps.ledger_path.exists():
        return []
    return [json.loads(x) for x in deps.ledger_path.read_text().splitlines()]


# --------------------------------------------------------------------- outcomes (R8, R17)


def test_resolved_run_writes_record_transcript_and_ledger(bench_root):
    deps = mk_deps(bench_root)
    assert run(deps) == 0
    rec = the_record(deps)
    assert record.check_record(rec) == []
    assert rec["outcome"] == "resolved" and rec["infra_kind"] is None
    assert rec["limit_hit"] is None and rec["escalate"] is False
    assert rec["cap_minutes"] == 20 and rec["overhead_minutes"] == 5
    assert rec["arm"] == "T" and rec["attempt"] == 1 and rec["campaign"] == "smoke"
    ts = rec["timestamps"]
    assert all(ts[k] for k in record.TIMESTAMPS)
    vals = [ts[k] for k in record.TIMESTAMPS]
    assert vals == sorted(vals)  # the six R11 timestamps in order
    assert rec["agent_seconds"] >= 0
    assert rec["props"]["n_ctx_slot"] == 65536 and rec["props"]["total_slots"] == 1
    assert len(rec["requests"]) == 2
    assert rec["requests"][0]["usage"]["totalTokens"] == 62001  # step usage matched
    assert rec["request_totals"]["all"]["predicted_n"] == 61
    assert rec["max_context_tokens"] == 62002
    # E-024: compaction counts from the copied session log, prompt eval from the requests
    assert rec["compaction_events"] == 1 and rec["compaction_completed"] == 1
    assert rec["max_prompt_eval_ms"] == 10.0
    assert rec["telemetry"]["peak_vram_mib"] == 15500.0
    assert rec["telemetry"]["min_free_vram_mib"] == 884.0
    assert rec["telemetry"]["majflt_growth"] == 4
    assert rec["telemetry"]["vmswap_growth_kib"] == 4
    assert rec["telemetry"]["pswpin_growth"] == 3
    assert rec["patch_sha256"] == hashlib.sha256(b"diff --git a/f b/f\n+fix\n").hexdigest()
    assert rec["commit"] == "c" * 40 and rec["executor_model"] == "test-model"
    assert rec["eval"]["resolved"] is True
    assert all(s["counted"] and (s["gen"], s["width"]) == (4, 8) for s in rec["link_samples"])
    # ledger: one start (reservation cap + O) and one end
    rows = ledger_rows(deps)
    assert [r["kind"] for r in rows] == ["start", "end"]
    assert rows[0]["reserve_minutes"] == 25 and rows[0]["campaign"] == "smoke"
    assert rows[1]["id"] == rows[0]["id"] and rows[1]["seconds"] >= 0
    # server stopped, trial finished, transcripts written (gitignored names)
    assert deps.server.stops and deps.trial.finishes >= 1
    tdir = deps.transcripts_dir / "smoke"
    name = f"{TASK}__T__0__a1"
    assert (tdir / f"{name}.events.jsonl").exists()
    assert (tdir / f"{name}.patch").read_text() == "diff --git a/f b/f\n+fix\n"
    assert (tdir / f"{name}.debug.log").exists()
    assert (tdir / f"{name}.sessions" / "--testbed--__s1__session.v3.jsonl.zstd").exists()
    # the agent text is the problem statement only (R15 d)
    assert deps.trial.problems_seen == ["fix the bug"]
    # check-record accepts the directory
    assert record.check_dir(deps.runs_dir / "smoke") == (0, [])


def test_unresolved_when_evaluation_fails(bench_root):
    deps = mk_deps(bench_root, eval_runner=FakeEvalRunner(resolved=False))
    assert run(deps) == 0
    assert the_record(deps)["outcome"] == "unresolved"


def test_empty_patch_is_unresolved_without_an_evaluation_container(bench_root):
    ev = FakeEvalRunner()
    deps = mk_deps(bench_root, trial=FakeTrial(patch=""), eval_runner=ev)
    assert run(deps) == 0
    rec = the_record(deps)
    assert rec["outcome"] == "unresolved" and rec["eval"]["skipped"]
    assert ev.execs == []  # R8 names the empty patch; no fresh container needed


def test_missing_or_unreadable_session_log_is_an_infrastructure_error(bench_root):
    deps = mk_deps(bench_root, trial=FakeTrial(session_logs={}))
    assert run(deps) == 4
    rec = the_record(deps)
    assert rec["outcome"] == "infrastructure-error" and rec["infra_kind"] == "session-log"
    assert record.check_record(rec) == []
    assert deps.server.stops and deps.trial.finishes >= 1  # stopped and torn down
    bad = {"a/s/session.v3.jsonl.zstd": b"not zstd"}
    deps = mk_deps(bench_root, trial=FakeTrial(session_logs=bad))
    assert run(deps) == 4
    assert the_record(deps, attempt=2)["infra_kind"] == "session-log"


def test_harness_crash_is_unresolved_not_infrastructure(bench_root):
    deps = mk_deps(bench_root, trial=FakeTrial(exit_code=1), eval_runner=FakeEvalRunner(False))
    assert run(deps) == 0
    rec = the_record(deps)
    assert rec["outcome"] == "unresolved" and rec["dsh_exit_code"] == 1


def test_time_cap_is_unresolved_even_if_tests_would_pass(bench_root):
    deps = mk_deps(bench_root, trial=FakeTrial(exit_code=124), eval_runner=FakeEvalRunner(True))
    assert run(deps) == 0
    rec = the_record(deps)
    assert rec["limit_hit"] == "time-cap" and rec["outcome"] == "unresolved"


def test_request_cap_stops_the_agent(bench_root):
    server = FakeServer(log=mk_log(5))
    trial = FakeTrial(wait_for_stop=True)
    deps = mk_deps(bench_root, server=server, trial=trial, limits={"max_requests": 2})
    assert run(deps) == 0
    rec = the_record(deps)
    assert rec["limit_hit"] == "request-cap" and rec["outcome"] == "unresolved"
    assert trial.stop_agent_calls == 1


@pytest.mark.parametrize(
    "kind,kwargs",
    [
        ("image-load", {"mgr": FakeMgr(error=DockerError("pull failed after retries"))}),
        ("server-health", {"server": FakeServer(healthy=False)}),
        ("container", {"trial": FakeTrial(start_error=DockerError("container failed"))}),
        ("harness-start", {"trial": FakeTrial(exit_code=127, events="")}),
        ("props-context", {"server": FakeServer(n_ctx=32768)}),
        ("container", {"eval_runner": FakeEvalRunner(start_error=DockerError("eval failed"))}),
    ],
)
def test_infrastructure_errors_stop_server_and_close_ledger(bench_root, kind, kwargs):
    deps = mk_deps(bench_root, **kwargs)
    rc = run(deps)
    rec = the_record(deps)
    assert rec["outcome"] == "infrastructure-error" and rec["infra_kind"] == kind
    assert record.check_record(rec) == []
    if kind == "image-load":
        assert rc == 4
        assert ledger_rows(deps) == []  # no GPU use was logged
        assert deps.server.launches == []
        return
    assert rc == (3 if kind == "props-context" else 4)
    rows = ledger_rows(deps)
    assert [r["kind"] for r in rows] == ["start", "end"]  # the end line always written
    assert deps.server.stops  # the server always stopped
    if kind == "props-context":
        assert rec["escalate"] is True
        assert deps.trial.starts == []  # R11: the run is not started
        assert rec["timestamps"]["agent_start"] is None
    if kind == "server-health":
        assert deps.server.launches[0]["health_timeout_s"] == (5 - 2) * 60  # O - 2 minutes


def test_watchdog_stops_the_server_at_cap_plus_o(bench_root):
    trial = FakeTrial(agent_delay=0.6)
    deps = mk_deps(
        bench_root, trial=trial, limits={"smoke_cap_minutes": 0.002, "overhead_minutes": 0.002}
    )
    t0 = time.monotonic()
    assert run(deps) == 4
    rec = the_record(deps)
    assert rec["infra_kind"] == "watchdog"
    assert deps.server.stops  # the watchdog stopped it
    assert time.monotonic() - t0 < 5


def test_link_violation_is_infrastructure_and_escalates(bench_root):
    deps = mk_deps(
        bench_root, link_query=lambda: "3, 8, 70.00 W, P1", trial=FakeTrial(agent_delay=0.05)
    )
    assert run(deps) == 3
    rec = the_record(deps)
    assert rec["infra_kind"] == "link" and rec["escalate"] is True
    assert rec["link_samples"] and all(s["counted"] for s in rec["link_samples"])


def test_idle_link_gate_stops_before_any_gpu_time(bench_root):
    deps = mk_deps(bench_root, idle_check=lambda: (False, "3, 8"))
    assert run(deps) == 3
    assert ledger_rows(deps) == [] and deps.server.launches == []
    assert not (deps.runs_dir / "smoke").exists()


def test_frozen_identity_gate_stops_before_any_gpu_time(bench_root):
    deps = mk_deps(bench_root, env_diffs=lambda b: ["kernel: differs"])
    assert run(deps) == 3
    assert ledger_rows(deps) == [] and deps.server.launches == []


def test_storage_gate_stops_before_any_gpu_time(bench_root):
    deps = mk_deps(bench_root, storage_check=lambda: ["root fs free 1.0 GB < 10 GB"])
    assert run(deps) == 3
    assert ledger_rows(deps) == [] and deps.server.launches == []
    assert deps.mgr.calls == []  # stopped before the image step
    assert not (deps.runs_dir / "smoke").exists()


def test_storage_gate_runs_after_the_idle_link_check(bench_root, capsys):
    deps = mk_deps(
        bench_root,
        idle_check=lambda: (False, "3, 8"),
        storage_check=lambda: ["root fs free 1.0 GB < 10 GB"],
    )
    assert run(deps) == 3
    out = capsys.readouterr().out
    assert "idle link" in out and "storage gate" not in out


def test_manager_storage_error_escalates(bench_root):
    deps = mk_deps(bench_root, mgr=FakeMgr(error=StorageError("root fs free 1.0 GB < 10 GB")))
    assert run(deps) == 3
    rec = the_record(deps)
    assert rec["outcome"] == "infrastructure-error" and rec["infra_kind"] == "image-load"
    assert rec["escalate"] is True and "storage gate" in rec["infra_detail"]
    assert record.check_record(rec) == []
    assert ledger_rows(deps) == [] and deps.server.launches == []


def test_busy_gpu_lock_exits_75(bench_root):
    @contextlib.contextmanager
    def busy(root):
        raise BlockingIOError("held")
        yield

    deps = mk_deps(bench_root, lock=busy)
    assert run(deps) == 75
    assert ledger_rows(deps) == []


def test_ledger_start_line_exists_before_the_server_starts(bench_root):
    server = FakeServer(ledger_path=bench_root / "ledger.jsonl")
    deps = mk_deps(bench_root, server=server)
    assert run(deps) == 0
    assert server.start_line_seen and len(server.start_line_seen) == 1
    assert server.start_line_seen[0]["reserve_minutes"] == 25


def test_second_attempt_gets_its_own_file_and_the_first_is_unchanged(bench_root):
    deps = mk_deps(bench_root)
    assert run(deps) == 0
    first = (deps.runs_dir / "smoke" / f"{TASK}__T__0__a1.json").read_bytes()
    deps2 = mk_deps(bench_root, eval_runner=FakeEvalRunner(resolved=False))
    assert run(deps2) == 0
    assert (deps.runs_dir / "smoke" / f"{TASK}__T__0__a1.json").read_bytes() == first
    rec2 = the_record(deps, attempt=2)
    assert rec2["attempt"] == 2 and rec2["outcome"] == "unresolved"
    assert run(mk_deps(bench_root)) == 2  # attempts 1 and 2 both exist: no third


# --------------------------------------------------------------------- pure helpers


def test_parse_link_sample_counting():
    s = parse_link_sample("4, 8, 77.99 W, P1", "t")
    assert s["counted"] and s["gen"] == 4 and s["width"] == 8 and s["power_w"] == 77.99
    assert parse_link_sample("4, 8, 43.34 W, P1", "t")["counted"]  # pstate counts
    assert parse_link_sample("4, 8, 60.00 W, P8", "t")["counted"]  # power counts
    assert not parse_link_sample("1, 8, 10.00 W, P8", "t")["counted"]
    assert not parse_link_sample("4, 8, [N/A], P8", "t")["counted"]
    assert parse_link_sample("junk", "t") is None


def test_link_violations_ramp_exception():
    def s(gen, width, power, pstate, counted):
        return {"gen": gen, "width": width, "power_w": power, "pstate": pstate, "counted": counted}

    samples = [
        s(1, 8, 10.0, "P8", False),  # idle, uncounted
        s(3, 8, 70.0, "P1", True),  # ramp: directly after an uncounted sample, exempt
        s(3, 8, 70.0, "P1", True),  # a second counted violation is a violation
        s(4, 8, 70.0, "P1", True),  # fine
    ]
    assert link_violations(samples) == [2]
    assert link_violations([s(3, 8, 70.0, "P1", True)]) == [0]  # no ramp before it
    assert link_violations([]) == []


def test_telemetry_summary_and_usage_totals():
    rows = [
        {"gpu_mem_used_mib": 100.0, "majflt": 5, "server_vmswap_kib": 0, "pswpin": 10},
        {"gpu_mem_used_mib": 200.0, "majflt": 9, "server_vmswap_kib": 8, "pswpin": 12},
    ]
    t = telemetry_summary(rows, 16384.0)
    assert t["peak_vram_mib"] == 200.0 and t["min_free_vram_mib"] == 16184.0
    assert t["majflt_growth"] == 4 and t["vmswap_growth_kib"] == 8 and t["pswpin_growth"] == 2
    assert telemetry_summary([], None)["peak_vram_mib"] is None
    u = usage_totals(
        [
            {"inputTokens": 5, "outputTokens": 2, "cacheReadTokens": 3},
            {"inputTokens": 7, "outputTokens": 1},
        ]
    )
    assert u == {"steps": 2, "input_tokens": 12, "output_tokens": 3, "cache_read_tokens": 3}


def good_record(**kw):
    rec = {
        "schema": 1,
        "campaign": "smoke",
        "task": TASK,
        "arm": "T",
        "index": 0,
        "attempt": 1,
        "block_position": None,
        "cap_minutes": 20,
        "overhead_minutes": 5,
        "timestamps": {k: f"2026-11-24T12:00:0{i}+00:00" for i, k in enumerate(record.TIMESTAMPS)},
        "agent_seconds": 60.0,
        "outcome": "resolved",
        "infra_kind": None,
        "escalate": False,
        "limit_hit": None,
        "requests": [],
        "request_totals": {},
        "max_context_tokens": 100,
        "props": {"n_ctx_slot": 65536, "total_slots": 1},
        "telemetry": {},
        "link_samples": [],
        "commit": "c" * 40,
        "executor_model": "m",
        "patch_sha256": "a" * 64,
        "ledger_id": "id",
        "server_seconds": 100.0,
        "image_id": "sha256:x",
        "dsh_exit_code": 0,
        "eval": {"resolved": True},
        "run_dir": "/tmp/x",
        "recorded_utc": "2026-11-24T12:01:00+00:00",
    }
    rec.update(kw)
    return rec


def test_check_record_rejects_schema_violations():
    assert record.check_record(good_record()) == []
    missing = good_record()
    del missing["commit"]
    assert any("commit" in e for e in record.check_record(missing))
    assert record.check_record(good_record(outcome="maybe"))
    assert record.check_record(good_record(outcome="infrastructure-error"))  # no kind
    assert record.check_record(good_record(limit_hit="time-cap"))  # resolved + limit (R8)
    assert record.check_record(good_record(props={"n_ctx_slot": 32768}))  # B3
    assert any(
        "compaction_events" in e for e in record.check_record(good_record(compaction_events="1"))
    )
    ts = good_record()["timestamps"]
    ts["agent_start"], ts["agent_end"] = ts["agent_end"], ts["agent_start"]
    assert any("order" in e for e in record.check_record(good_record(timestamps=ts)))
    assert record.check_record(good_record(attempt=3))
    ok_infra = good_record(
        outcome="infrastructure-error",
        infra_kind="server-health",
        timestamps={k: None for k in record.TIMESTAMPS},
        agent_seconds=None,
    )
    assert record.check_record(ok_infra) == []


def test_check_record_orders_mixed_precision_timestamps_by_whole_seconds():
    """E-020: container_ready is docker StartedAt (nanoseconds, Z); the other five R11
    fields are whole seconds. Within one second . sorts after +, so string order was wrong."""
    rec = good_record()
    ts = rec["timestamps"]
    ts["server_start"] = "2026-11-24T13:46:51+00:00"
    ts["server_ready"] = "2026-11-24T13:46:51+00:00"
    ts["container_ready"] = "2026-11-24T13:46:52.188761185Z"
    ts["agent_start"] = "2026-11-24T13:46:52+00:00"
    ts["agent_end"] = "2026-11-24T13:46:53+00:00"
    ts["evaluation_end"] = "2026-11-24T13:47:06+00:00"
    assert record.check_record(rec) == []
    ts["container_ready"] = "2026-11-24T13:46:54.188761185Z"
    assert any("order" in e for e in record.check_record(rec))


def test_write_record_never_overwrites_and_check_dir(bench_root, tmp_path):
    d = tmp_path / "recs"
    rec = good_record()
    p = record.write_record(d, rec)
    assert p.name == f"{TASK}__T__0__a1.json"
    with pytest.raises(FileExistsError):
        record.write_record(d, rec)
    assert record.next_attempt(d, TASK, "T", 0) == 2
    record.write_record(d, good_record(attempt=2))
    with pytest.raises(FileExistsError):
        record.next_attempt(d, TASK, "T", 0)
    assert record.check_dir(d) == (0, [])
    (d / "broken.json").write_text("{not json")
    code, problems = record.check_dir(d)
    assert code == 1 and problems


def test_cli_check_record(bench_root):
    from smallbench.cli import main

    deps = mk_deps(bench_root)
    assert run(deps) == 0
    assert main(["run", "check-record", str(deps.runs_dir / "smoke")]) == 0
    (deps.runs_dir / "smoke" / "bad.json").write_text("{}")
    assert main(["run", "check-record", str(deps.runs_dir / "smoke")]) == 1


# ------------------------------------------------- Harbor trial discovery (smoke-run fix)


def test_wait_container_lowercases_the_mixed_case_trial_id(monkeypatch, tmp_path):
    from smallbench.run import harbor

    seen = []

    class P:
        stdout = "35840df20a1f\n"

    def fake_run(args, **kw):
        seen.append(args)
        return P()

    monkeypatch.setattr(harbor.subprocess, "run", fake_run)
    t = harbor.HarborTrial(tmp_path)
    # Harbor's trial id is mixed-case; Docker lowercases container names
    assert t._wait_container("probe-task__BZGss2N") == "35840df20a1f"
    assert seen[0] == ["docker", "ps", "-q", "--filter", "name=probe-task__bzgss2n"]


def test_wait_trial_dir_picks_the_trial_subdir_not_a_sibling(tmp_path):
    from smallbench.run import harbor

    job = tmp_path / "job"
    job.mkdir()
    (job / "artifacts").mkdir()  # a non-trial sibling
    (job / "probe-task__AbC123").mkdir()
    t = harbor.HarborTrial(tmp_path)
    assert t._wait_trial_dir(job).name == "probe-task__AbC123"


# ------------------------------------------------- E-022 storage gate (env)


def gate_problems(dev=61, root_free=10e9, data_free=20e9):
    devs = {env.CONTAINERD_ROOT: dev, env.DATA_ROOT: 61}
    free = {Path("/"): root_free, env.DATA_ROOT: data_free}
    return env.storage_gate(
        stat=lambda p: SimpleNamespace(st_dev=devs[p]), disk_free=free.__getitem__
    )


def test_storage_gate_passes_at_the_thresholds():
    assert gate_problems() == []  # exactly 10 GB root / 20 GB data free passes


def test_storage_gate_device_mismatch():
    problems = gate_problems(dev=7)
    assert len(problems) == 1 and "containerd" in problems[0]


def test_storage_gate_missing_containerd_dir():
    def stat(p):
        if p == env.CONTAINERD_ROOT:
            raise FileNotFoundError(2, "No such file or directory", str(p))
        return SimpleNamespace(st_dev=61)

    problems = env.storage_gate(stat=stat, disk_free=lambda p: 100e9)
    assert len(problems) == 1 and "containerd device check" in problems[0]


def test_storage_gate_free_space_failures():
    problems = gate_problems(root_free=9.9e9, data_free=19.9e9)
    assert len(problems) == 2
    assert any(p.startswith("/ free") for p in problems)
    assert any(p.startswith("/mnt/data free") for p in problems)


def test_storage_gate_unreadable_mount():
    def free(p):
        if p == env.DATA_ROOT:
            raise FileNotFoundError(2, "No such file or directory", str(p))
        return 100e9

    problems = env.storage_gate(stat=lambda p: SimpleNamespace(st_dev=61), disk_free=free)
    assert len(problems) == 1 and "free-space check" in problems[0]


# ------------------------------------------- run loader: newest admission record (T-124)

OTHER = "owner__repo-2"


def _admission_rec(task, verdict, image_id):
    return {"task": task, "verdict": verdict, "image_id": image_id}


@pytest.fixture
def loader_rows(bench_root, monkeypatch):
    """Fixture admission rows for load_run_task; the real task/hub come from bench_root."""

    def install(rows):
        monkeypatch.setattr(unit, "read_records", lambda: rows)
        monkeypatch.setattr(
            unit, "load_tasks", lambda: [SimpleNamespace(id=OTHER, image="img:other")]
        )
        monkeypatch.setattr(
            unit,
            "ensure_hub",
            lambda task_id, cache_root: bench_root / "data/bench/cache/hub" / TASK,
        )

    return install


def test_loader_takes_newest_admitted_record(bench_root, loader_rows):
    loader_rows(
        [_admission_rec(OTHER, "rejected", None), _admission_rec(OTHER, "admitted", "sha256:new")]
    )
    assert unit.load_run_task(OTHER, "milestone", bench_root)["image_id"] == "sha256:new"


def test_loader_single_admitted_record_unchanged(bench_root, loader_rows):
    loader_rows([_admission_rec(OTHER, "admitted", "sha256:only")])
    assert unit.load_run_task(OTHER, "milestone", bench_root)["image_id"] == "sha256:only"


def test_loader_refuses_newest_rejected_record(bench_root, loader_rows):
    loader_rows(
        [_admission_rec(OTHER, "admitted", "sha256:old"), _admission_rec(OTHER, "rejected", None)]
    )
    with pytest.raises(ValueError, match="has no admitted record"):
        unit.load_run_task(OTHER, "milestone", bench_root)


def test_loader_two_admitted_records_loads_newest(bench_root, loader_rows):
    loader_rows(
        [
            _admission_rec(OTHER, "admitted", "sha256:a1"),
            _admission_rec(OTHER, "admitted", "sha256:a2"),
        ]
    )
    assert unit.load_run_task(OTHER, "milestone", bench_root)["image_id"] == "sha256:a2"

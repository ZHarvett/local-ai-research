"""T-210 S5: the series runner, watchdog and state with a fake clock and executor (no GPU)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from smallbench.step2 import record, series, sessions, watchdog

REPO = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 12, 9, 10, 0, 0, tzinfo=UTC)


class Clock:
    def __init__(self):
        self.t = NOW

    def __call__(self) -> datetime:
        return self.t

    def advance(self, minutes: float) -> None:
        self.t += timedelta(minutes=minutes)


def copy_file(root: Path, rel: str) -> None:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text((REPO / rel).read_text(encoding="utf-8"), encoding="utf-8")


def write_set(root: Path, name: str, ids: list[str]) -> None:
    path = root / "data/bench/sets" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tasks = [
        {"id": task, "repository": "x/y", "image_id": f"sha256:{i:064x}"}
        for i, task in enumerate(ids)
    ]
    path.write_text(json.dumps({"tasks": tasks, "sha256": "test"}) + "\n", encoding="utf-8")


DEV = [f"dev-{i}" for i in range(10)]
MILESTONE = [f"task-{i}" for i in range(12)]
TIERB = ["tb-0", "tb-1"]

FIXED_BUDGET = """\
hard_cap_hours = 80.0
soft_target_hours = 65.0
pilot_max_hours = 20.0
counted = ["pilot", "milestone", "tierb"]

[uncounted]
recon = 4.0
scouting = 4.0
gate = 1.0
probe = 6.0
devsmoke = 9.0
policy = 9.0
setup = 0.5
quant = 30.0
"""


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    for rel in (
        "configs/bench/step2/series.toml",
        "configs/bench/step2/limits.toml",
        "configs/bench/step2/budget.toml",
        "configs/bench/step2/arms.toml",
        "configs/bench/step2/server/qwen4-64k.toml",
        "configs/bench/step2/model.toml",
        "configs/harness.toml",
    ):
        copy_file(tmp_path, rel)
    (tmp_path / "configs/bench/step2/budget.toml").write_text(FIXED_BUDGET, encoding="utf-8")
    (tmp_path / "docs/recon").mkdir(parents=True, exist_ok=True)
    (tmp_path / "docs/recon/executor-model.txt").write_text("test-model\n", encoding="utf-8")
    write_set(tmp_path, "dev", DEV)
    write_set(tmp_path, "milestone", MILESTONE)
    write_set(tmp_path, "tierb", TIERB)
    (tmp_path / "data/bench/runs").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data/bench/cache").mkdir(parents=True, exist_ok=True)
    return tmp_path


def valid_record(
    campaign: str,
    task: str,
    arm: str,
    index: int,
    attempt: int,
    *,
    outcome: str = "resolved",
    status_class: str = "ok",
    server_seconds: float = 60.0,
) -> dict:
    stamps = [f"2026-12-09T10:00:{n:02d}+00:00" for n in range(1, 7)]
    return {
        "schema": record.SCHEMA,
        "campaign": campaign,
        "task": task,
        "arm": arm,
        "index": index,
        "attempt": attempt,
        "block_position": 0,
        "cap_minutes": 20,
        "overhead_minutes": 6,
        "timestamps": dict(zip(record.TIMESTAMPS, stamps, strict=True)),
        "agent_seconds": 600.0,
        "outcome": outcome,
        "infra_kind": None,
        "escalate": False,
        "limit_hit": None,
        "proxy_mode": "passthrough",
        "policy": None,
        "policy_sha256": None,
        "arms": {},
        "mtp": None,
        "model_sha256": None,
        "server_sha256": None,
        "chat_template_sha256": None,
        "server_health_seconds": 1.0,
        "requests": [
            {
                "request_id": "r1",
                "kind": "main",
                "status_class": status_class,
                "prompt_n": 10,
                "cache_n": 0,
            }
        ],
        "dsh_usages": [],
        "request_totals": {},
        "max_context_tokens": 10,
        "turn_end_reason": None,
        "compaction_events": 0,
        "compaction_completed": 0,
        "props": {"n_ctx_slot": 65536},
        "telemetry": {},
        "cpu_outside_run": {},
        "link_samples": [],
        "commit": "abc",
        "executor_model": "test-model",
        "patch_sha256": None,
        "patch_bytes": 0,
        "proxy_log_sha256": None,
        "ledger_id": None,
        "ledger_kind": "milestone",
        "server_seconds": server_seconds,
        "image_id": None,
        "dsh_exit_code": 0,
        "eval": {"resolved": outcome == "resolved"},
        "run_dir": None,
        "recorded_utc": "2026-12-09T10:00:10+00:00",
    }


def infra_record(campaign: str, task: str, arm: str, index: int, attempt: int) -> dict:
    rec = valid_record(campaign, task, arm, index, attempt, outcome="infrastructure-error")
    rec["infra_kind"] = "proxy"
    rec["timestamps"] = dict.fromkeys(record.TIMESTAMPS)
    rec["agent_seconds"] = None
    rec["props"] = None
    rec["requests"] = []
    return rec


def write_rec(root: Path, rec: dict) -> None:
    record.write_record(root / "data/bench/runs" / rec["campaign"], rec)


class FakeSampler:
    def __init__(self, path: Path, samples: list[str] | None = None):
        self.path = Path(path)
        self.samples = samples if samples is not None else ["4, 8, 77.99 W, P1"] * 20
        self.started = False
        self.stopped = False

    def start(self) -> None:
        self.started = True
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lines = [f"2026-12-09T10:00:00Z\t{sample}" for sample in self.samples]
        self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def stop(self) -> None:
        self.stopped = True


class FakeWatchdog:
    def __init__(self, trigger=None):
        self.trigger = trigger
        self.started = False
        self.stopped = False

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True


class FakeExecutor:
    """Writes a record per call; ``actions`` maps a unit key to its sequence."""

    def __init__(self, root: Path, actions: dict | None = None, ledger_add_hours: float = 0.0):
        self.root = root
        self.actions = {key: list(value) for key, value in (actions or {}).items()}
        self.ledger_add_hours = ledger_add_hours
        self.calls: list[tuple] = []

    def __call__(self, campaign, task, arm, index, cap, position, kind):
        self.calls.append((campaign, task, arm, index))
        key = (campaign, task, arm, index)
        queue = self.actions.get(key, ["valid"])
        action = queue.pop(0) if len(queue) > 1 else queue[0]
        attempt = record.next_attempt(self.root / "data/bench/runs" / campaign, task, arm, index)
        if action == "rc3":
            return 3
        if action == "infra":
            write_rec(self.root, infra_record(campaign, task, arm, index, attempt))
            code = 4
        elif action == "config":
            rec = valid_record(
                campaign, task, arm, index, attempt, status_class="configuration_error"
            )
            write_rec(self.root, rec)
            code = 0
        elif action == "context":
            rec = valid_record(campaign, task, arm, index, attempt, status_class="context_overflow")
            write_rec(self.root, rec)
            code = 0
        elif action == "infra-status":
            rec = valid_record(campaign, task, arm, index, attempt, status_class="infrastructure")
            write_rec(self.root, rec)
            code = 0
        else:
            write_rec(self.root, valid_record(campaign, task, arm, index, attempt))
            code = 0
        if self.ledger_add_hours:
            add_ledger(self.root, "milestone", self.ledger_add_hours * 3600.0)
        return code


def add_ledger(root: Path, kind: str, seconds: float, when: str = "2026-12-09T10:00:01+00:00"):
    path = root / "data/bench/gpu-ledger-step2.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "time": when,
                    "kind": kind,
                    "op": "add",
                    "what": "test",
                    "campaign": None,
                    "seconds": seconds,
                    "executor_model": "test-model",
                }
            )
            + "\n"
        )


def add_ledger_session(root: Path, seconds: float, kind: str = "milestone"):
    path = root / "data/bench/gpu-ledger-step2.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "time": "2026-12-09T10:00:01+00:00",
                    "kind": kind,
                    "op": "start",
                    "id": "s1",
                    "what": "test",
                    "campaign": "s2-milestone",
                    "reserve_minutes": 51,
                    "executor_model": "test-model",
                }
            )
            + "\n"
        )
        handle.write(
            json.dumps(
                {
                    "time": "2026-12-09T11:00:00+00:00",
                    "kind": kind,
                    "op": "end",
                    "id": "s1",
                    "seconds": seconds,
                    "executor_model": "test-model",
                }
            )
            + "\n"
        )


def deps_factory(
    root: Path,
    clock: Clock,
    executor,
    *,
    identity=None,
    sampler=None,
    watchdog_factory=None,
    budget=None,
):
    return series.Deps(
        data_root=root,
        code_root=root,
        clock=clock,
        sleep=lambda _seconds: None,
        executor=executor,
        process_problems=lambda: [],
        preflight=lambda: None,
        identity=identity or (lambda full: (True, "match", {})),
        git=lambda args: "",
        link_sampler=sampler
        or FakeSampler(root / "data/bench/cache/step2-series/s2-devsmoke/link.csv"),
        sunshine=lambda: {"running": False, "udp": False, "on_gpu": False},
        watchdog_factory=watchdog_factory or (lambda ctx, cap: FakeWatchdog()),
        heartbeat_interval_s=9999,
        budget=budget or {},
    )


def state(root: Path, name: str) -> dict:
    return sessions.read_status(root, name)


# --------------------------------------------------------------------------- plans


def test_plan_orders_and_pilot(repo: Path):
    paths = series.write_plan("s2-measured", code_root=repo, data_root=repo)
    assert [p.parent.name for p in paths] == ["s2-milestone", "s2-tierb"]
    milestone = json.loads(paths[0].read_text())
    assert len(milestone["blocks"]) == len(MILESTONE)
    assert [b["pilot"] for b in milestone["blocks"][:9]] == [True] * 8 + [False]
    assert milestone["blocks"][0]["cap_minutes"] == 45
    first = milestone["blocks"][0]["arm_order"]
    seed0 = "B" if __import__("random").Random(series.SEED).randrange(2) == 0 else "E"
    assert first == [
        [seed0, 0],
        ["E" if seed0 == "B" else "B", 0],
        ["E" if seed0 == "B" else "B", 1],
        [seed0, 1],
    ]
    tierb = json.loads(paths[1].read_text())
    assert [b["task"] for b in tierb["blocks"]] == TIERB


def test_dev_plan_scope_is_ten(repo: Path):
    assert "blocks=0/10 " in series.status_line("s2-devsmoke", code_root=repo, data_root=repo)
    plan = series.ensure_plan(
        "s2-devsmoke", series.load_series(repo)["s2-devsmoke"], code_root=repo, data_root=repo
    )
    assert len(plan["blocks"]) == 10


def test_arm_order_one_per_arm(repo: Path):
    first = series.arm_order(0, 1)
    assert len(first) == 2 and [u[1] for u in first] == [0, 0]


# --------------------------------------------------------------------------- status


def test_status_line_format(repo: Path):
    line = series.status_line("s2-devsmoke", code_root=repo, data_root=repo)
    assert line == (
        "STEP2 s2-devsmoke NOT-STARTED blocks=0/10 runs=0 excluded=0 "
        "counted_hours=0.00 uncounted_hours=0.00 reason=none"
    )
    with pytest.raises(KeyError):
        series.status_line("nope", code_root=repo, data_root=repo)


def test_status_counts_runs_and_excluded(repo: Path):
    write_rec(repo, valid_record("s2-devsmoke", DEV[0], "B", 0, 1))
    write_rec(repo, infra_record("s2-devsmoke", DEV[1], "B", 0, 1))
    write_rec(repo, infra_record("s2-devsmoke", DEV[1], "B", 0, 2))
    sessions.write_status(repo, "s2-devsmoke", excluded_units=[[DEV[1], "B", 0]])
    line = series.status_line("s2-devsmoke", code_root=repo, data_root=repo)
    assert "blocks=2/10" in line
    assert "runs=3" in line
    assert "excluded=1" in line


# --------------------------------------------------------------------------- R24 / R23


def test_r24_uncommitted_and_committed():
    def git(lines):
        def call(args):
            if args[0] == "status":
                return lines.get("status", "")
            return lines.get("diff", "")

        return call

    assert series.r24_reason(Path("/x"), None, git=git({"status": " M src/a.py"}))
    assert series.r24_reason(Path("/x"), None, git=git({"status": " M docs/x.md"})) is None
    assert series.r24_reason(Path("/x"), "abc", git=git({"diff": "src/a.py"}))
    assert series.r24_reason(Path("/x"), "abc", git=git({"diff": "docs/x.md"})) is None


def test_model_entries_covers_exactly_the_files_list(tmp_path):
    (tmp_path / "main.gguf").write_bytes(b"x")
    (tmp_path / "table.gguf").write_bytes(b"y")
    cfg = {
        "files": [
            {"path": "main.gguf", "repo": "a/b", "revision": "r1"},
            {"path": "table.gguf", "repo": "c/d", "revision": "r2"},
        ],
        "mtp_head": {"path": "main.gguf"},  # an old key: E-050 removed it from the config
    }
    entries = series._model_entries(tmp_path, cfg, full=False)
    assert [e["path"] for e in entries] == ["main.gguf", "table.gguf"]


def test_r23_light_check_catches_model_mtime():
    baseline = {
        "kernel": "k",
        "model_files": [
            {"path": "m.gguf", "sha256": "same", "bytes": 1, "mtime_ns": 1, "inode": 2}
        ],
    }
    current = {
        "kernel": "k",
        "model_files": [
            {"path": "m.gguf", "sha256": "same", "bytes": 1, "mtime_ns": 9, "inode": 2}
        ],
    }
    assert series.identity_diffs(baseline, current, full=True) == []
    assert series.identity_diffs(baseline, current, full=False)


def test_session_escalates_on_identity_mismatch(repo: Path):
    clock = Clock()
    calls = []

    def identity(full):
        calls.append(full)
        return (len(calls) == 1, "match" if len(calls) == 1 else "differs: model", {})

    executor = FakeExecutor(repo)
    deps = deps_factory(repo, clock, executor, identity=identity)
    series.run_session("s2-devsmoke", deps)
    assert state(repo, "s2-devsmoke")["status"] == "ESCALATE"
    assert state(repo, "s2-devsmoke")["reason"] == "escalate-identity"


# --------------------------------------------------------------------------- stop requests


def test_stop_block_before_a_block(repo: Path):
    clock = Clock()
    sessions.write_stop(repo, "s2-devsmoke", "block")
    # run_session clears the stale request at start; write it from the executor instead.
    executor = FakeExecutor(repo)

    def run(*args):
        sessions.write_stop(repo, "s2-devsmoke", "block")
        return FakeExecutor.__call__(executor, *args)

    sampler = FakeSampler(repo / "data/bench/cache/step2-series/s2-devsmoke/link.csv")
    deps = deps_factory(repo, clock, run, sampler=sampler)
    series.run_session("s2-devsmoke", deps)
    assert state(repo, "s2-devsmoke")["status"] == "STOPPED"
    assert state(repo, "s2-devsmoke")["reason"] == "stop-request"
    assert len(executor.calls) == 1  # the block finished, then the stop
    assert sampler.stopped


def test_stop_soon_mid_block(repo: Path):
    clock = Clock()
    executor = FakeExecutor(repo)

    def run(*args):
        sessions.write_stop(repo, "s2-devsmoke", "run")
        return FakeExecutor.__call__(executor, *args)

    deps = deps_factory(repo, clock, run)
    series.run_session("s2-devsmoke", deps)
    assert state(repo, "s2-devsmoke")["status"] == "STOPPED"
    assert state(repo, "s2-devsmoke")["reason"] == "stop-request"
    # A dev block is one run, so stop-soon and stop both end after one run.
    assert len(executor.calls) == 1


def prepare_measured_block(repo: Path) -> dict:
    """A measured series with the pilot done, so the next block is a 4-run milestone block."""
    series.write_plan("s2-measured", code_root=repo, data_root=repo)
    write_scope(repo, cap=20)
    complete_pilot(repo)
    sessions.write_status(repo, "s2-measured", status="STOPPED", reason="stop-request")
    plan = json.loads((repo / "data/bench/runs/s2-milestone/plan.json").read_text())
    return plan["blocks"][8]


def test_stop_finishes_the_current_measured_block(repo: Path):
    clock = Clock()
    block = prepare_measured_block(repo)
    executor = FakeExecutor(repo)
    stop_written = []

    def run(campaign, task, arm, index, cap, position, kind):
        if task == block["task"] and not stop_written:
            stop_written.append(True)
            sessions.write_stop(repo, "s2-measured", "block")
        return FakeExecutor.__call__(executor, campaign, task, arm, index, cap, position, kind)

    series.run_session("s2-measured", deps_factory(repo, clock, run))
    expected = [("s2-milestone", block["task"], arm, index) for arm, index in block["arm_order"]]
    assert [c for c in executor.calls if c[1] == block["task"]] == expected
    assert state(repo, "s2-measured")["status"] == "STOPPED"
    assert state(repo, "s2-measured")["reason"] == "stop-request"


def test_stop_soon_then_resume_remaining_units_in_plan_order(repo: Path):
    clock = Clock()
    block = prepare_measured_block(repo)
    executor = FakeExecutor(repo)
    stop_written = []

    def run(campaign, task, arm, index, cap, position, kind):
        if task == block["task"] and not stop_written:
            stop_written.append(True)
            sessions.write_stop(repo, "s2-measured", "run")
        return FakeExecutor.__call__(executor, campaign, task, arm, index, cap, position, kind)

    series.run_session("s2-measured", deps_factory(repo, clock, run))
    planned = [("s2-milestone", block["task"], arm, index) for arm, index in block["arm_order"]]
    assert [c for c in executor.calls if c[1] == block["task"]] == planned[:1]
    status = state(repo, "s2-measured")
    assert status["status"] == "STOPPED" and status["reason"] == "stop-request"
    assert status["block_interrupted"]["task"] == block["task"]

    resumed = FakeExecutor(repo)
    series.run_session("s2-measured", deps_factory(repo, clock, resumed))
    assert [c for c in resumed.calls if c[1] == block["task"]] == planned[1:]


def test_partial_block_resumes_in_plan_order(repo: Path):
    clock = Clock()
    series.write_plan("s2-measured", code_root=repo, data_root=repo)
    sessions.write_status(repo, "s2-measured", status="STOPPED", reason="stop-request")
    (repo / "data/bench/runs/s2-measured").mkdir(parents=True, exist_ok=True)
    (repo / "data/bench/runs/s2-measured/scope.json").write_text(
        json.dumps(
            {
                "campaign": "s2-measured",
                "cap_minutes": 20,
                "tierb_runs_per_arm": 2,
                "rule": "R26",
                "decision": None,
                "set_utc": "2026-12-09T10:00:00Z",
            }
        )
    )
    plan = json.loads((repo / "data/bench/runs/s2-milestone/plan.json").read_text())
    order = plan["blocks"][0]["arm_order"]
    write_rec(repo, valid_record("s2-milestone", MILESTONE[0], order[0][0], order[0][1], 1))
    executor = FakeExecutor(repo)
    deps = deps_factory(repo, clock, executor)
    series.run_session("s2-measured", deps)
    first_task_calls = [c for c in executor.calls if c[1] == MILESTONE[0]]
    assert first_task_calls == [
        ("s2-milestone", MILESTONE[0], arm, index) for arm, index in order[1:]
    ]


# --------------------------------------------------------------------------- R25 / R26


def test_interim_after_eight_pilot_blocks(repo: Path):
    clock = Clock()
    series.write_plan("s2-measured", code_root=repo, data_root=repo)
    sessions.write_status(repo, "s2-measured", status="STOPPED", reason="stop-request")
    plan = json.loads((repo / "data/bench/runs/s2-milestone/plan.json").read_text())
    for block in plan["blocks"][:8]:
        for arm, index in block["arm_order"]:
            write_rec(repo, valid_record("s2-milestone", block["task"], arm, index, 1))
    executor = FakeExecutor(repo)
    deps = deps_factory(repo, clock, executor)
    series.run_session("s2-measured", deps)
    assert state(repo, "s2-measured")["status"] == "INTERIM"
    assert state(repo, "s2-measured")["reason"] == "interim"
    assert executor.calls == []


def test_interim_before_a_block_past_twenty_hours(repo: Path):
    clock = Clock()
    series.write_plan("s2-measured", code_root=repo, data_root=repo)
    sessions.write_status(repo, "s2-measured", status="STOPPED", reason="stop-request")
    add_ledger(repo, "pilot", 19.5 * 3600.0)
    executor = FakeExecutor(repo)
    deps = deps_factory(repo, clock, executor)
    series.run_session("s2-measured", deps)
    assert state(repo, "s2-measured")["status"] == "INTERIM"
    assert executor.calls == []


def write_scope(repo: Path, cap: float = 20, tierb: int = 2) -> None:
    path = repo / "data/bench/runs/s2-measured/scope.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "campaign": "s2-measured",
                "cap_minutes": cap,
                "tierb_runs_per_arm": tierb,
                "rule": "R26",
                "decision": None,
                "set_utc": "2026-12-09T10:00:00Z",
            }
        )
    )


def complete_pilot(repo: Path) -> None:
    plan = json.loads((repo / "data/bench/runs/s2-milestone/plan.json").read_text())
    for block in plan["blocks"][:8]:
        for arm, index in block["arm_order"]:
            write_rec(repo, valid_record("s2-milestone", block["task"], arm, index, 1))


def test_hard_cap_stops_with_budget(repo: Path):
    clock = Clock()
    series.write_plan("s2-measured", code_root=repo, data_root=repo)
    write_scope(repo, cap=20)
    sessions.write_status(repo, "s2-measured", status="STOPPED", reason="stop-request")
    add_ledger(repo, "milestone", 79.2 * 3600.0)
    executor = FakeExecutor(repo)
    deps = deps_factory(repo, clock, executor)
    series.run_session("s2-measured", deps)
    assert state(repo, "s2-measured")["status"] == "BUDGET"
    assert state(repo, "s2-measured")["reason"] == "budget"
    assert executor.calls == []


def test_pause_threshold_stops_with_budget(repo: Path):
    clock = Clock()
    series.write_plan("s2-measured", code_root=repo, data_root=repo)
    write_scope(repo, cap=20)
    complete_pilot(repo)
    sessions.write_status(repo, "s2-measured", status="STOPPED", reason="stop-request")
    pilot_path = repo / "data/bench/analysis/s2-pilot.json"
    pilot_path.parent.mkdir(parents=True, exist_ok=True)
    pilot_path.write_text(json.dumps({"per_cap": {"20": {"block_hours": 1.0}}}))
    add_ledger(repo, "milestone", 78.0 * 3600.0)
    executor = FakeExecutor(repo)
    deps = deps_factory(repo, clock, executor)
    series.run_session("s2-measured", deps)
    assert state(repo, "s2-measured")["status"] == "BUDGET"
    assert executor.calls == []


def test_uncounted_cap(repo: Path):
    clock = Clock()
    sessions.write_status(repo, "s2-devsmoke", status="STOPPED", reason="stop-request")
    add_ledger(repo, "devsmoke", 8.9 * 3600.0)
    executor = FakeExecutor(repo)
    deps = deps_factory(repo, clock, executor)
    series.run_session("s2-devsmoke", deps)
    status = state(repo, "s2-devsmoke")
    assert status["status"] == "ESCALATE"
    assert status["reason"] == "escalate-uncounted-cap"
    assert executor.calls == []


def test_infra_error_reruns_once(repo: Path):
    clock = Clock()
    series.write_plan("s2-measured", code_root=repo, data_root=repo)
    write_scope(repo, cap=20)
    complete_pilot(repo)
    sessions.write_status(repo, "s2-measured", status="STOPPED", reason="stop-request")
    plan = json.loads((repo / "data/bench/runs/s2-milestone/plan.json").read_text())
    first_arm, first_index = plan["blocks"][8]["arm_order"][0]
    executor = FakeExecutor(
        repo, actions={("s2-milestone", MILESTONE[8], first_arm, first_index): ["infra", "valid"]}
    )
    deps = deps_factory(repo, clock, executor)
    series.run_session("s2-measured", deps)
    first_unit = (first_arm, first_index)
    assert (
        len([c for c in executor.calls if c[1] == MILESTONE[8] and (c[2], c[3]) == first_unit]) == 2
    )
    assert state(repo, "s2-measured")["status"] == "COMPLETE"


def test_second_infra_error_excludes_and_stops(repo: Path, capsys):
    clock = Clock()
    series.write_plan("s2-measured", code_root=repo, data_root=repo)
    write_scope(repo, cap=20)
    complete_pilot(repo)
    sessions.write_status(repo, "s2-measured", status="STOPPED", reason="stop-request")
    plan = json.loads((repo / "data/bench/runs/s2-milestone/plan.json").read_text())
    first_arm, first_index = plan["blocks"][8]["arm_order"][0]
    executor = FakeExecutor(
        repo,
        actions={("s2-milestone", MILESTONE[8], first_arm, first_index): ["infra", "infra"]},
    )
    deps = deps_factory(repo, clock, executor)
    series.run_session("s2-measured", deps)
    status = state(repo, "s2-measured")
    assert status["status"] == "STOPPED"
    assert status["reason"] == "infra-errors"
    assert [MILESTONE[8], first_arm, first_index] in status["excluded_units"]
    assert (
        f"SESSION-STOP series=s2-measured status=STOPPED reason=infra-errors "
        f"branch=infra-excluded unit={MILESTONE[8]}/{first_arm}/{first_index} attempt=2"
    ) in capsys.readouterr().out


def test_three_consecutive_infra_errors_stop(repo: Path, capsys):
    clock = Clock()
    series.write_plan("s2-measured", code_root=repo, data_root=repo)
    write_scope(repo, cap=20)
    complete_pilot(repo)
    sessions.write_status(repo, "s2-measured", status="STOPPED", reason="stop-request")
    add_ledger(repo, "milestone", 77.9 * 3600.0)
    plan = json.loads((repo / "data/bench/runs/s2-milestone/plan.json").read_text())
    first_three = plan["blocks"][8]["arm_order"][:3]
    executor = FakeExecutor(
        repo,
        actions={
            ("s2-milestone", MILESTONE[8], arm, index): ["infra"] for arm, index in first_three
        },
        ledger_add_hours=2.0,
    )
    deps = deps_factory(repo, clock, executor)
    series.run_session("s2-measured", deps)
    assert state(repo, "s2-measured")["status"] == "STOPPED"
    assert state(repo, "s2-measured")["reason"] == "infra-errors"
    assert "branch=infra-consecutive" in capsys.readouterr().out


def test_incomplete_blocks_stop_is_distinct_and_logged():
    """The old series.py:1413 fall-through is its own stop, not an R17 infra stop."""
    blocks = [{"task": "t", "campaign": "c", "position": 0, "arm_order": [["E", 0]]}]
    stop = series._incomplete_blocks_stop(blocks, {}, [], None)
    assert (stop.status, stop.reason) == ("STOPPED", "incomplete-blocks")
    line = series._stop_line("s", stop.status, stop.reason, stop.branch, stop.unit, stop.attempt)
    assert "branch=incomplete-blocks unit=t/E/0 attempt=0" in line


def test_recorded_sequence_reruns_the_infra_attempt(repo: Path):
    """E-067 S1(b): five complete dev blocks, then one infrastructure attempt; a2 runs."""
    clock = Clock()
    for task in DEV[:5]:
        write_rec(repo, valid_record("s2-devpolicy", task, "E", 0, 1))
    executor = FakeExecutor(repo, actions={("s2-devpolicy", DEV[5], "E", 0): ["infra", "valid"]})
    deps = deps_factory(repo, clock, executor)
    series.run_session("s2-devpolicy", deps)
    assert len([call for call in executor.calls if call[1] == DEV[5]]) == 2
    assert state(repo, "s2-devpolicy")["status"] == "COMPLETE"


# --------------------------------------------------------------------------- upstream classes


def test_upstream_classes(repo: Path):
    infra = valid_record("c", "t", "B", 0, 1, status_class="infrastructure")
    config = valid_record("c", "t", "B", 0, 1, status_class="configuration_error")
    overflow = valid_record("c", "t", "B", 0, 1, status_class="context_overflow")
    assert series.is_infra_attempt(infra)
    assert not series.is_infra_attempt(overflow)
    assert series.has_configuration_error(config)
    assert not series.has_configuration_error(infra)


def test_configuration_error_escalates(repo: Path):
    clock = Clock()
    executor = FakeExecutor(repo, actions={("s2-devsmoke", DEV[0], "B", 0): ["config"]})
    deps = deps_factory(repo, clock, executor)
    series.run_session("s2-devsmoke", deps)
    assert state(repo, "s2-devsmoke")["status"] == "ESCALATE"
    assert state(repo, "s2-devsmoke")["reason"] == "escalate-config"


def test_infra_status_class_gets_a_rerun(repo: Path):
    clock = Clock()
    executor = FakeExecutor(
        repo, actions={("s2-devsmoke", DEV[0], "B", 0): ["infra-status", "valid"]}
    )
    deps = deps_factory(repo, clock, executor)
    series.run_session("s2-devsmoke", deps)
    assert len([c for c in executor.calls if c[1] == DEV[0]]) == 2


def test_executor_refusal_stops_the_dev_series(repo: Path):
    clock = Clock()
    calls = []

    def refuse(campaign, task, arm, index, cap, position, kind):
        calls.append((campaign, task))
        return 2

    series.run_session("s2-devsmoke", deps_factory(repo, clock, refuse))
    status = state(repo, "s2-devsmoke")
    assert status["status"] == "ESCALATE"
    assert status["reason"] == "escalate-config"
    assert calls == [("s2-devsmoke", DEV[0])]


def test_executor_refusal_stops_the_measured_series(repo: Path):
    clock = Clock()
    prepare_measured_block(repo)
    calls = []

    def refuse(campaign, task, arm, index, cap, position, kind):
        calls.append((campaign, task))
        return 2

    series.run_session("s2-measured", deps_factory(repo, clock, refuse))
    status = state(repo, "s2-measured")
    assert status["status"] == "ESCALATE"
    assert status["reason"] == "escalate-config"
    assert len(calls) == 1


def test_context_overflow_is_not_an_error(repo: Path):
    clock = Clock()
    executor = FakeExecutor(repo, actions={("s2-devsmoke", DEV[0], "B", 0): ["context"]})
    deps = deps_factory(repo, clock, executor)
    series.run_session("s2-devsmoke", deps)
    assert len([c for c in executor.calls if c[1] == DEV[0]]) == 1


# --------------------------------------------------------------------------- watchdog and R12


def test_watchdog_triggers_and_agent_stall():
    cap, w, g = 20.0, 10.0, 2.0
    base = dict(
        phase="starting",
        server_alive=True,
        proxy_alive=True,
        progress_age_s=0,
        agent_elapsed_s=None,
        root_free_gb=100,
        data_free_gb=100,
    )
    assert (
        watchdog.evaluate(
            watchdog.Snapshot(**base), cap_minutes=cap, no_progress_minutes=w, grace_minutes=g
        )
        is None
    )
    assert (
        watchdog.evaluate(
            watchdog.Snapshot(**{**base, "progress_age_s": 601}),
            cap_minutes=cap,
            no_progress_minutes=w,
            grace_minutes=g,
        )
        == "no-progress"
    )
    agent = {**base, "phase": "agent", "progress_age_s": 5000, "agent_elapsed_s": 100}
    assert (
        watchdog.evaluate(
            watchdog.Snapshot(**agent), cap_minutes=cap, no_progress_minutes=w, grace_minutes=g
        )
        is None
    )
    assert (
        watchdog.evaluate(
            watchdog.Snapshot(**{**agent, "agent_elapsed_s": 23 * 60}),
            cap_minutes=cap,
            no_progress_minutes=w,
            grace_minutes=g,
        )
        == "agent-cap"
    )
    assert (
        watchdog.evaluate(
            watchdog.Snapshot(**{**base, "server_alive": False}),
            cap_minutes=cap,
            no_progress_minutes=w,
            grace_minutes=g,
        )
        == "server-died"
    )
    assert (
        watchdog.evaluate(
            watchdog.Snapshot(**{**base, "proxy_started": True, "proxy_alive": False}),
            cap_minutes=cap,
            no_progress_minutes=w,
            grace_minutes=g,
        )
        == "proxy-died"
    )
    # Before the proxy starts (the model is loading) a missing proxy is not a death; the
    # attempt is bounded by launch-server's health timeout and no-progress W instead.
    assert (
        watchdog.evaluate(
            watchdog.Snapshot(**{**base, "proxy_started": False, "proxy_alive": False}),
            cap_minutes=cap,
            no_progress_minutes=w,
            grace_minutes=g,
        )
        is None
    )
    assert (
        watchdog.evaluate(
            watchdog.Snapshot(**{**agent, "proxy_started": True, "proxy_alive": False}),
            cap_minutes=cap,
            no_progress_minutes=w,
            grace_minutes=g,
        )
        == "proxy-died"
    )
    assert (
        watchdog.evaluate(
            watchdog.Snapshot(**{**base, "root_free_gb": 5}),
            cap_minutes=cap,
            no_progress_minutes=w,
            grace_minutes=g,
        )
        == "storage"
    )


def test_watchdog_calls_abort_once():
    aborts = []
    snapshot = watchdog.Snapshot(
        phase="starting",
        server_alive=False,
        proxy_alive=True,
        progress_age_s=0,
        agent_elapsed_s=None,
        root_free_gb=100,
        data_free_gb=100,
    )
    wd = watchdog.Watchdog(
        lambda: snapshot,
        abort=aborts.append,
        cap_minutes=20,
        no_progress_minutes=10,
        grace_minutes=2,
    )
    assert wd.poll() == "server-died"
    assert wd.poll() == "server-died"
    assert aborts == ["server-died"]


def test_session_stops_on_no_progress(repo: Path):
    clock = Clock()
    executor = FakeExecutor(repo)
    deps = deps_factory(
        repo, clock, executor, watchdog_factory=lambda ctx, cap: FakeWatchdog("no-progress")
    )
    series.run_session("s2-devsmoke", deps)
    assert state(repo, "s2-devsmoke")["status"] == "STOPPED"
    assert state(repo, "s2-devsmoke")["reason"] == "watchdog-no-progress"


def test_session_reruns_on_server_death(repo: Path):
    clock = Clock()
    calls = {"n": 0}

    def factory(ctx, cap):
        calls["n"] += 1
        return FakeWatchdog("server-died" if calls["n"] == 1 else None)

    executor = FakeExecutor(repo, actions={("s2-devsmoke", DEV[0], "B", 0): ["infra", "valid"]})
    deps = deps_factory(repo, clock, executor, watchdog_factory=factory)
    series.run_session("s2-devsmoke", deps)
    assert len([c for c in executor.calls if c[1] == DEV[0]]) == 2
    assert state(repo, "s2-devsmoke")["status"] == "COMPLETE"


def test_short_session_link_unverified_without_escalate(repo: Path):
    clock = Clock()
    sampler = FakeSampler(
        repo / "data/bench/cache/step2-series/s2-devsmoke/link.csv", ["4, 8, 10 W, P8"] * 5
    )
    deps = deps_factory(repo, clock, FakeExecutor(repo), sampler=sampler)
    series.run_session("s2-devsmoke", deps)
    status = state(repo, "s2-devsmoke")
    assert status["status"] == "COMPLETE"
    assert status["link_unverified"] is True
    assert status["short_session"] is True


def test_long_session_with_few_samples_escalates(repo: Path):
    clock = Clock()
    add_ledger_session(repo, 1000.0)
    sampler = FakeSampler(
        repo / "data/bench/cache/step2-series/s2-devsmoke/link.csv", ["4, 8, 77.99 W, P1"] * 5
    )
    deps = deps_factory(repo, clock, FakeExecutor(repo), sampler=sampler)
    series.run_session("s2-devsmoke", deps)
    assert state(repo, "s2-devsmoke")["status"] == "ESCALATE"
    assert state(repo, "s2-devsmoke")["reason"] == "escalate-link"
    # Long session: link-unverified by the 20-sample rule, not the short-session rule.
    assert state(repo, "s2-devsmoke").get("short_session") is False


def test_link_violation_escalates(repo: Path):
    clock = Clock()
    sampler = FakeSampler(
        repo / "data/bench/cache/step2-series/s2-devsmoke/link.csv", ["3, 8, 77.99 W, P1"] * 20
    )
    deps = deps_factory(repo, clock, FakeExecutor(repo), sampler=sampler)
    series.run_session("s2-devsmoke", deps)
    assert state(repo, "s2-devsmoke")["status"] == "ESCALATE"
    assert state(repo, "s2-devsmoke")["reason"] == "escalate-link"


# --------------------------------------------------------------------------- set-scope


def measure_plan(repo: Path) -> None:
    series.write_plan("s2-measured", code_root=repo, data_root=repo)


def test_set_scope_writes_schema_and_moves_interim(repo: Path):
    measure_plan(repo)
    sessions.write_status(repo, "s2-measured", status="INTERIM", reason="interim")
    pilot = repo / "data/bench/analysis/s2-pilot.json"
    pilot.parent.mkdir(parents=True, exist_ok=True)
    pilot.write_text(json.dumps({"verdict": "SET", "cap_minutes": 20.0, "tierb_runs_per_arm": 1}))
    scope = series.set_scope(
        "s2-measured",
        cap_minutes=20,
        tierb_runs_per_arm=1,
        rule="R26",
        code_root=repo,
        data_root=repo,
    )
    assert scope["cap_minutes"] == 20.0 and scope["tierb_runs_per_arm"] == 1
    assert scope["rule"] == "R26" and scope["decision"] is None
    status = state(repo, "s2-measured")
    assert status["status"] == "STOPPED" and status["reason"] == "interim"


def test_set_scope_refusals(repo: Path):
    measure_plan(repo)
    with pytest.raises(ValueError, match="candidate"):
        series.set_scope(
            "s2-measured",
            cap_minutes=25,
            tierb_runs_per_arm=1,
            rule="R26",
            code_root=repo,
            data_root=repo,
        )
    with pytest.raises(ValueError, match="1 or 2"):
        series.set_scope(
            "s2-measured",
            cap_minutes=20,
            tierb_runs_per_arm=3,
            rule="R26",
            code_root=repo,
            data_root=repo,
        )
    with pytest.raises(ValueError, match="exactly one"):
        series.set_scope(
            "s2-measured", cap_minutes=20, tierb_runs_per_arm=1, code_root=repo, data_root=repo
        )
    with pytest.raises(ValueError, match="E-NNN"):
        series.set_scope(
            "s2-measured",
            cap_minutes=20,
            tierb_runs_per_arm=1,
            decision="X-1",
            code_root=repo,
            data_root=repo,
        )
    with pytest.raises(ValueError, match="SET"):
        series.set_scope(
            "s2-measured",
            cap_minutes=20,
            tierb_runs_per_arm=1,
            rule="R26",
            code_root=repo,
            data_root=repo,
        )
    write_scope(repo)
    with pytest.raises(ValueError, match="already exists"):
        series.set_scope(
            "s2-measured",
            cap_minutes=20,
            tierb_runs_per_arm=1,
            decision="E-001",
            code_root=repo,
            data_root=repo,
        )


def test_reduce_to_done(repo: Path):
    measure_plan(repo)
    write_scope(repo)
    sessions.write_status(repo, "s2-measured", status="STOPPED", reason="stop-request")
    plan = json.loads((repo / "data/bench/runs/s2-milestone/plan.json").read_text())
    complete = plan["blocks"][0]
    for arm, index in complete["arm_order"]:
        write_rec(repo, valid_record("s2-milestone", complete["task"], arm, index, 1))
    partial = plan["blocks"][1]
    first_arm, first_index = partial["arm_order"][0]
    write_rec(repo, valid_record("s2-milestone", partial["task"], first_arm, first_index, 1))
    reduced = series.set_scope(
        "s2-measured", reduce_to_done=True, decision="E-007", code_root=repo, data_root=repo
    )
    assert reduced["decision"] == "E-007"
    assert reduced["blocks"]["s2-milestone"] == [complete["task"]]
    status = state(repo, "s2-measured")
    assert status["status"] == "COMPLETE" and status["reason"] == "complete"
    excluded = status["excluded_units"]
    assert [partial["task"], first_arm, first_index] not in excluded
    assert len(excluded) == 3
    assert series.verify("s2-measured", code_root=repo, data_root=repo)[0] == 0


def test_reduce_to_done_refusals(repo: Path):
    measure_plan(repo)
    sessions.write_status(repo, "s2-measured", status="INTERIM", reason="interim")
    with pytest.raises(ValueError, match="BUDGET or STOPPED"):
        series.set_scope(
            "s2-measured", reduce_to_done=True, decision="E-001", code_root=repo, data_root=repo
        )
    with pytest.raises(ValueError, match="E-NNN"):
        series.set_scope(
            "s2-measured", reduce_to_done=True, decision=None, code_root=repo, data_root=repo
        )


# --------------------------------------------------------------------------- verify


def test_verify_complete(repo: Path):
    measure_plan(repo)
    write_scope(repo, cap=20, tierb=1)
    sessions.write_status(repo, "s2-measured", status="COMPLETE", reason="complete")
    plan = json.loads((repo / "data/bench/runs/s2-milestone/plan.json").read_text())
    for block in plan["blocks"]:
        for arm, index in block["arm_order"]:
            write_rec(repo, valid_record("s2-milestone", block["task"], arm, index, 1))
    tierb = json.loads((repo / "data/bench/runs/s2-tierb/plan.json").read_text())
    for block in tierb["blocks"]:
        for arm, index in block["arm_order"][:2]:
            write_rec(repo, valid_record("s2-tierb", block["task"], arm, index, 1))
    code, problems = series.verify("s2-measured", code_root=repo, data_root=repo)
    assert code == 0, problems


def test_verify_fails_on_missing_unit(repo: Path):
    measure_plan(repo)
    write_scope(repo, cap=20, tierb=1)
    sessions.write_status(repo, "s2-measured", status="COMPLETE", reason="complete")
    code, problems = series.verify("s2-measured", code_root=repo, data_root=repo)
    assert code == 1 and problems


# --------------------------------------------------------------------------- reset-stale


def test_reset_stale_marks_interrupted(repo: Path):
    attempt = repo / "data/bench/cache/runs/s2-milestone/task-0__B__0__a1"
    attempt.mkdir(parents=True)
    sessions.write_status(
        repo,
        "s2-measured",
        status="RUNNING",
        reason="none",
        current={"campaign": "s2-milestone", "task": "task-0", "attempt_dir": str(attempt)},
    )
    result = series.reset_stale(
        "s2-measured", code_root=repo, data_root=repo, processes=lambda: [], gpu_free=lambda: True
    )
    assert result["reason"] == "interrupted"
    status = state(repo, "s2-measured")
    assert status["status"] == "STOPPED" and status["reason"] == "interrupted"
    assert status["interrupted"]["task"] == "task-0"
    assert not attempt.exists()


def test_reset_stale_refusals(repo: Path):
    sessions.write_status(repo, "s2-measured", status="RUNNING")
    with pytest.raises(RuntimeError, match="still running"):
        series.reset_stale(
            "s2-measured",
            code_root=repo,
            data_root=repo,
            processes=lambda: ["a llama-server"],
            gpu_free=lambda: True,
        )
    with pytest.raises(RuntimeError, match="GPU lock"):
        series.reset_stale(
            "s2-measured",
            code_root=repo,
            data_root=repo,
            processes=lambda: [],
            gpu_free=lambda: False,
        )


@pytest.mark.parametrize(
    "word", ["NOT-STARTED", "STOPPED", "INTERIM", "COMPLETE", "ESCALATE", "BUDGET"]
)
def test_reset_stale_refuses_every_non_running_state(repo: Path, word: str):
    if word != "NOT-STARTED":
        sessions.write_status(repo, "s2-measured", status=word, reason="x")
    with pytest.raises(RuntimeError, match="not STOPPED-by-crash RUNNING"):
        series.reset_stale(
            "s2-measured",
            code_root=repo,
            data_root=repo,
            processes=lambda: [],
            gpu_free=lambda: True,
        )


# --------------------------------------------------------------------------- final status always written


def test_final_status_written_on_every_exit(repo: Path):
    clock = Clock()
    series.write_plan("s2-measured", code_root=repo, data_root=repo)
    sessions.write_status(repo, "s2-measured", status="STOPPED", reason="stop-request")
    executor = FakeExecutor(repo)
    sampler = FakeSampler(repo / "data/bench/cache/step2-series/s2-measured/link.csv")
    deps = deps_factory(repo, clock, executor, sampler=sampler)
    series.run_session("s2-measured", deps)
    status = state(repo, "s2-measured")
    assert status["status"] in series.STATUSES
    assert status["status"] != "RUNNING"
    assert sampler.stopped
    summary = sessions.newest_summary(repo, "s2-measured")
    assert summary is not None and summary.read_text().splitlines()[0].startswith(
        "STEP2 s2-measured "
    )


def test_measured_series_refuses_an_absent_baseline(repo: Path):
    clock = Clock()
    measure_plan(repo)
    executor = FakeExecutor(repo)
    deps = deps_factory(repo, clock, executor, identity=lambda full: (True, "absent", {}))
    series.run_session("s2-measured", deps)
    assert state(repo, "s2-measured")["status"] == "ESCALATE"
    assert state(repo, "s2-measured")["reason"] == "escalate-identity"
    assert executor.calls == []


def test_watchdog_ignores_the_expected_post_run_stops():
    base = dict(
        phase="post",
        server_alive=False,
        proxy_alive=False,
        progress_age_s=0,
        agent_elapsed_s=None,
        root_free_gb=100,
        data_free_gb=100,
    )
    args = dict(cap_minutes=20, no_progress_minutes=10, grace_minutes=2)
    assert watchdog.evaluate(watchdog.Snapshot(**base), **args) is None
    assert (
        watchdog.evaluate(watchdog.Snapshot(**{**base, "progress_age_s": 601}), **args)
        == "no-progress"
    )


# --------------------------------------------------------------- real processes (T-241 S1)


SLEEP_CODE = "import time; time.sleep(60)"


def test_the_launch_wrappers_are_not_another_session():
    """systemd-inhibit and uv carry the pattern in their argv; they are our ancestors."""
    child = "import smallbench.step2.series as s; print(' '.join(s._real_process_problems()))"
    wrapper = (
        "import subprocess, sys\n"
        f"r = subprocess.run([sys.executable, '-c', {child!r}], capture_output=True, text=True)\n"
        "sys.stdout.write(r.stdout)\n"
        "sys.stderr.write(r.stderr)\n"
        "raise SystemExit(r.returncode)\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", wrapper, "smallbench step2 series run"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    assert "another session" not in done.stdout


def test_a_matching_process_that_is_not_an_ancestor_is_reported():
    proc = subprocess.Popen([sys.executable, "-c", SLEEP_CODE, "smallbench step2 series run"])
    try:
        time.sleep(0.3)
        assert "another session" in series._real_process_problems()
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def test_the_other_process_checks_are_unchanged(tmp_path: Path):
    admission = subprocess.Popen([sys.executable, "-c", SLEEP_CODE, "smallbench admit run"])
    proxy = subprocess.Popen([sys.executable, "-c", SLEEP_CODE, "effortctl serve"])
    server = tmp_path / "llama-server"
    shutil.copy(shutil.which("sleep"), server)
    server.chmod(0o755)
    named = subprocess.Popen([str(server), "60"])
    try:
        time.sleep(0.3)
        problems = series._real_process_problems()
        assert "an admission job" in problems
        assert "a llama-server" in problems
        assert "an effortctl proxy" in problems
    finally:
        for proc in (admission, proxy, named):
            proc.terminate()
            proc.wait(timeout=10)

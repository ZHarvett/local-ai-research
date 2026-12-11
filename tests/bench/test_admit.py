"""T-107 S4: admission — every R15 check rejects a task built to fail it, sets, resume, status."""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

import pytest

from smallbench.admit import checks, job
from smallbench.admit.checks import (
    ContainerRunner,
    check_agent_text,
    eval_run,
)
from smallbench.images import ImageManager, SsdCapError
from smallbench.images.manager import StorageError
from smallbench.tasks.loader import Task

STATUS_RE = (
    r"ADMISSION (NOT-STARTED|RUNNING|STOPPED|COMPLETE) processed=[0-9]+ admitted=[0-9]+ "
    r"dev=[0-9]+ milestone=[0-9]+ rejected=[0-9]+ reason=[A-Za-z0-9_-]+"
)


def mk_task(i, repo="owner/repo", **kw):
    fields = {
        "id": f"owner__repo-{i}",
        "source": "SWE-rebench",
        "repository": repo,
        "pr_number": i,
        "created_at": "2026-01-01 00:00:00",
        "image": "img:latest",
        "licence": "MIT",
        "agent_text": "problem statement",
        "fail_to_pass": ["t1"],
        "pass_to_pass": ["t2"],
        "base_commit": "base",
        "reference_patch": "diff --git a/f b/f\n+short\n",
    }
    fields.update(kw)
    return Task(**fields)


def nop_report(f2p="FAILED", p2p="PASSED"):
    ok = {"PASSED", "XFAIL"}
    return {
        "fail_to_pass": {"t1": f2p},
        "pass_to_pass": {"t2": p2p},
        "fail_to_pass_ok": f2p in ok,
        "pass_to_pass_ok": p2p in ok,
        "resolved": False,
    }


def sol_report(resolved=True):
    return {
        "fail_to_pass": {"t1": "PASSED" if resolved else "FAILED"},
        "pass_to_pass": {"t2": "PASSED"},
        "fail_to_pass_ok": resolved,
        "pass_to_pass_ok": True,
        "resolved": resolved,
    }


class FakeRunner:
    """Fake container runner: reports are scripted per role (no-change / solution)."""

    def __init__(
        self, nop_reports=None, sol_reports=None, version="0.2.1-rc.5", head="base", ionice=True
    ):
        self.nop_reports = (
            nop_reports if nop_reports is not None else [nop_report() for _ in range(3)]
        )
        self.sol_reports = (
            sol_reports if sol_reports is not None else [sol_report() for _ in range(3)]
        )
        self.version = version
        self.head = head
        self.ionice = ionice
        self.started = []
        self.stopped = []
        self.execs = []
        self._role = {}
        self._count = {"nop": 0, "sol": 0}

    def start(self, image, mounts=()):
        cid = f"c{len(self.started)}"
        self.started.append((image, mounts))
        self._role[cid] = "probe"
        return cid

    def exec(self, cid, cmd):
        self.execs.append((cid, cmd))
        if "rev-parse" in cmd:
            return 0, self.head + "\n"
        if "bin.js --version" in cmd:
            return 0, self.version + "\n"
        if "command -v ionice" in cmd:
            return (0 if self.ionice else 1), ""
        if "solve.sh" in cmd:
            self._role[cid] = "sol"
            return 0, ""
        if "eval-test.sh" in cmd:
            if self._role[cid] == "probe":
                self._role[cid] = "nop"
            return 0, ""
        return 0, ""

    def cp_to(self, cid, src, dst):
        pass

    def read_file(self, cid, remote):
        role = self._role[cid]
        i = self._count[role]
        self._count[role] += 1
        return json.dumps((self.nop_reports if role == "nop" else self.sol_reports)[i])

    def stop(self, cid):
        self.stopped.append(cid)


class FakeMgr:
    def __init__(self, info=None):
        self.limits = {"image_max_gb": 10}
        self.info = info or {
            "name": "img:latest",
            "image_id": "sha256:x",
            "size_bytes": 1_000_000_000,
            "registry_digest": "sha256:d",
        }
        self.saved = []
        self.removed = []

    def ensure(self, name, expected_id=None):
        return self.info

    def save_archive(self, image_id):
        self.saved.append(image_id)
        return {"file": f"{image_id}.tar.zst", "sha256": "s", "bytes": 1}

    def remove(self, ref):
        self.removed.append(ref)


def make_hub(root: Path, task_id: str) -> Path:
    d = root / task_id
    (d / "tests").mkdir(parents=True, exist_ok=True)
    (d / "solution").mkdir(exist_ok=True)
    (d / "tests" / "test.sh").write_text("#!/bin/bash\n")
    (d / "tests" / "parser.py").write_text("")
    (d / "tests" / "config.json").write_text("{}")
    (d / "solution" / "solve.sh").write_text("#!/bin/bash\n")
    (d / "task.toml").write_text("[verifier]\ntimeout_sec = 60\n")
    return d


def admit(task, runner=None, mgr=None, tmp_path=None):
    hub_root = (tmp_path or Path("/tmp")) / "hub"
    make_hub(hub_root, task.id)
    return job.admit_one(
        task,
        mgr or FakeMgr(),
        runner or FakeRunner(),
        hub_root,
        2,
        evidence_root=(tmp_path or Path("/tmp")) / "ev",
    )


# -- R15 d: agent text ------------------------------------------------------


def test_check_d_clean_task():
    assert check_agent_text(mk_task(1))["pass"]


def test_check_d_rejects_leaked_solution_line():
    line = "abcdefghijklmnopqrstuv"  # 22 chars
    t = mk_task(1, agent_text=f"intro {line} outro", reference_patch=f"diff\n+{line}\n")
    result = check_agent_text(t)
    assert not result["pass"] and result["leak_count"] == 1
    assert result["leak_line_numbers"] == [1]  # line numbers only, no patch text (D17)


def test_check_d_short_lines_and_headers_do_not_leak():
    t = mk_task(
        1,
        agent_text="short diff --git a/f b/f",
        reference_patch="diff --git a/f b/f\n+++ b/f\n+short\n",
    )
    assert check_agent_text(t)["pass"]


# -- R15 a/b/c/e/g: each check rejects a task built to fail it --------------


def test_admit_happy_path(tmp_path):
    checks_, info, verdict = admit(mk_task(1), tmp_path=tmp_path)
    assert verdict == "admitted"
    assert all(checks_[c]["pass"] for c in "abcdefg")
    assert info["image_id"] == "sha256:x"


def test_r15a_rejects_task_whose_f2p_passes_unchanged(tmp_path):
    runner = FakeRunner(nop_reports=[nop_report(f2p="PASSED")] * 3)
    checks_, _, verdict = admit(mk_task(1), runner=runner, tmp_path=tmp_path)
    assert verdict == "rejected" and not checks_["a"]["pass"]


def test_r15b_rejects_task_whose_solution_fails(tmp_path):
    runner = FakeRunner(sol_reports=[sol_report(resolved=False)] * 3)
    checks_, _, verdict = admit(mk_task(1), runner=runner, tmp_path=tmp_path)
    assert verdict == "rejected" and not checks_["b"]["pass"]


def test_r15c_rejects_flaky_task(tmp_path):
    # F2P all FAILED in every run (a holds), but a P2P test flips in run 3
    runner = FakeRunner(nop_reports=[nop_report(), nop_report(), nop_report(p2p="FAILED")])
    checks_, _, verdict = admit(mk_task(1), runner=runner, tmp_path=tmp_path)
    assert checks_["a"]["pass"] and not checks_["c"]["pass"]
    assert verdict == "rejected"


def test_r15e_rejects_wrong_dsh_version(tmp_path):
    checks_, _, verdict = admit(mk_task(1), runner=FakeRunner(version="9.9.9"), tmp_path=tmp_path)
    assert verdict == "rejected" and not checks_["e"]["pass"]


def test_r15f_rejects_missing_digest(tmp_path):
    mgr = FakeMgr(info={**FakeMgr().info, "registry_digest": None})
    checks_, _, verdict = admit(mk_task(1), mgr=mgr, tmp_path=tmp_path)
    assert verdict == "rejected" and not checks_["f"]["pass"]


def test_r15g_rejects_wrong_base_commit(tmp_path):
    checks_, _, verdict = admit(mk_task(1), runner=FakeRunner(head="other"), tmp_path=tmp_path)
    assert verdict == "rejected" and not checks_["g"]["pass"]


def test_containers_stopped_after_checks(tmp_path):
    runner = FakeRunner()
    admit(mk_task(1), runner=runner, tmp_path=tmp_path)
    assert len(runner.started) == 7  # 1 probe + 6 evaluation containers
    assert sorted(runner.stopped) == [f"c{i}" for i in range(7)]


# -- container hardening and priority settings ------------------------------


def test_container_start_flags(monkeypatch):
    captured = {}

    class P:
        returncode = 0
        stdout = "cid\n"
        stderr = ""

    monkeypatch.setattr(
        checks.subprocess, "run", lambda args, **kw: captured.update(args=args) or P()
    )
    ContainerRunner(blkio=True).start("img", mounts=((Path("/x"), "/opt/x"),))
    a = captured["args"]
    assert a[a.index("--network") + 1] == "none"
    assert a[a.index("--cpus") + 1] == "2"
    assert a[a.index("--cpu-shares") + 1] == "256"
    assert a[a.index("--blkio-weight") + 1] == "100"
    assert a[a.index("--label") + 1] == "smallbench=admit"
    assert "/x:/opt/x:ro" in a
    assert a[-3:] == ["img", "sleep", "infinity"]


def test_eval_commands_run_under_nice_and_ionice(tmp_path):
    runner = FakeRunner()
    hub = make_hub(tmp_path / "hub", "owner__repo-1")
    eval_run(runner, "img", hub, solve=False, timeout_sec=60)
    eval_cmds = [cmd for _, cmd in runner.execs if "eval-test.sh" in cmd]
    assert eval_cmds and "nice -n 10" in eval_cmds[0] and "ionice -c 3" in eval_cmds[0]
    runner2 = FakeRunner(ionice=False)
    eval_run(runner2, "img", hub, solve=False, timeout_sec=60)
    cmd2 = next(cmd for _, cmd in runner2.execs if "eval-test.sh" in cmd)
    assert "nice -n 10" in cmd2 and "ionice" not in cmd2


# -- the job: sets, limits, resume ------------------------------------------


def run_job(
    tmp_path,
    tasks,
    mgr=None,
    runner_factory=None,
    busy=lambda: False,
    candidates=None,
    sleep=lambda s: None,
):
    tmp_path.mkdir(parents=True, exist_ok=True)
    records = tmp_path / "records.jsonl"
    state = tmp_path / "state.json"
    cands = tmp_path / "candidates.json"
    cands.write_text(
        json.dumps(candidates if candidates is not None else [{"id": t.id} for t in tasks])
    )
    hub_root = tmp_path / "hub"
    for t in tasks:
        make_hub(hub_root, t.id)
    reason = job.run(
        records_path=records,
        state_path=state,
        candidates_path=cands,
        mgr=mgr or FakeMgr(),
        runner_factory=runner_factory or (lambda: FakeRunner()),
        hub_root=hub_root,
        sleep=sleep,
        tasks={t.id: t for t in tasks},
        evidence_root=tmp_path / "ev",
        busy=busy,
    )
    return reason, records, state, cands


def test_dev_fills_first_then_milestone(tmp_path):
    tasks = [mk_task(i, repo=f"owner/repo{i}") for i in range(12)]
    reason, records, _, _ = run_job(tmp_path, tasks)
    rows = job.read_records(records)
    assert reason == "end-of-list"
    assert [r["set"] for r in rows] == ["dev"] * 10 + ["milestone"] * 2


def test_repository_limits_and_offer_to_next_set(tmp_path):
    tasks = [mk_task(i, repo="owner/repo") for i in range(8)]
    _, records, _, _ = run_job(tmp_path, tasks)
    rows = job.read_records(records)
    assert [r["set"] for r in rows] == [
        "dev",
        "dev",
        "milestone",
        "milestone",
        "milestone",
        None,
        None,
        None,
    ]
    assert all(r["verdict"] == "admitted" for r in rows)


def test_stop_at_dev_and_milestone_targets(tmp_path, monkeypatch):
    monkeypatch.setattr(job, "DEV_TARGET", 1)
    monkeypatch.setattr(job, "MILESTONE_TARGET", 1)
    tasks = [mk_task(i, repo=f"owner/repo{i}") for i in range(5)]
    reason, records, _, _ = run_job(tmp_path, tasks)
    assert reason == "limits"
    assert len(job.read_records(records)) == 2


def test_stop_at_processed_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(job, "PROCESSED_CAP", 2)
    tasks = [mk_task(i, repo=f"owner/repo{i}") for i in range(5)]
    reason, records, _, _ = run_job(tmp_path, tasks)
    assert reason == "processed-cap"
    assert len(job.read_records(records)) == 2


def test_resume_skips_processed_tasks(tmp_path):
    tasks = [mk_task(0), mk_task(1, repo="other/repo")]
    records = tmp_path / "records.jsonl"
    first = {
        "time": "t",
        "task": tasks[0].id,
        "repository": "owner/repo",
        "verdict": "admitted",
        "set": "dev",
        "checks": {c: {"pass": True} for c in "abcdefg"},
        "licence": "MIT",
        "minutes": 1.0,
    }
    job.append_record(first, records)
    before = records.read_text()
    started = []

    def factory():
        r = FakeRunner()
        started.append(r)
        return r

    reason, records, _, _ = run_job(tmp_path, tasks, runner_factory=factory)
    assert reason == "end-of-list"
    rows = job.read_records(records)
    assert len(rows) == 2 and rows[0] == first
    assert records.read_text().startswith(before)  # append-only: first line untouched
    assert len(started) == 1  # only the unprocessed task ran containers


def test_rejected_task_image_removed_admitted_archived(tmp_path):
    mgr = FakeMgr()
    run_job(tmp_path, [mk_task(0)], mgr=mgr)
    assert mgr.saved == ["sha256:x"] and mgr.removed == []
    mgr2 = FakeMgr()
    run_job(
        tmp_path / "b",
        [mk_task(1)],
        mgr=mgr2,
        runner_factory=lambda: FakeRunner(sol_reports=[sol_report(False)] * 3),
    )
    assert mgr2.removed == ["img:latest"] and mgr2.saved == []


def test_ssd_cap_stops_job_without_record(tmp_path):
    class CapMgr(FakeMgr):
        def ensure(self, name, expected_id=None):
            raise SsdCapError("ssd-cap")

    reason, records, state, cands = run_job(tmp_path, [mk_task(0)], mgr=CapMgr())
    assert reason == "ssd-cap"
    assert job.read_records(records) == []
    line = job.status(records_path=records, state_path=state, candidates_path=cands)
    assert "STOPPED" in line and "reason=ssd-cap" in line


def test_sleeps_while_night_runs(tmp_path):
    calls = iter([True, True, False])
    sleeps = []
    reason, _, _, _ = run_job(tmp_path, [mk_task(0)], busy=lambda: next(calls), sleep=sleeps.append)
    assert reason == "end-of-list"
    assert sleeps == [30, 30]


# -- status and verify -------------------------------------------------------


def test_status_not_started(tmp_path):
    line = job.status(
        records_path=tmp_path / "r.jsonl",
        state_path=tmp_path / "s.json",
        candidates_path=tmp_path / "c.json",
    )
    assert (
        line
        == "ADMISSION NOT-STARTED processed=0 admitted=0 dev=0 milestone=0 rejected=0 reason=none"
    )


def test_status_running(tmp_path):
    state = tmp_path / "s.json"
    state.write_text(json.dumps({"pid": os.getpid(), "started": "t"}))
    line = job.status(
        records_path=tmp_path / "r.jsonl", state_path=state, candidates_path=tmp_path / "c.json"
    )
    assert "RUNNING" in line and "reason=running" in line
    assert re.fullmatch(STATUS_RE, line)


def test_status_formats(tmp_path, monkeypatch):
    monkeypatch.setattr(job, "DEV_TARGET", 1)
    monkeypatch.setattr(job, "MILESTONE_TARGET", 1)
    tasks = [mk_task(0), mk_task(1, repo="other/repo")]
    _, records, state, cands = run_job(tmp_path, tasks)
    line = job.status(records_path=records, state_path=state, candidates_path=cands)
    assert re.fullmatch(STATUS_RE, line)
    assert "COMPLETE" in line and "reason=limits" in line
    assert job.verify(records_path=records, state_path=state, candidates_path=cands) == 0


def test_verify_fails_on_bad_set_record(tmp_path, monkeypatch):
    monkeypatch.setattr(job, "DEV_TARGET", 1)
    monkeypatch.setattr(job, "MILESTONE_TARGET", 1)
    tasks = [mk_task(0), mk_task(1, repo="other/repo")]
    _, records, state, cands = run_job(tmp_path, tasks)
    rows = job.read_records(records)
    rows[1]["checks"]["a"]["pass"] = False  # a milestone record that fails R15
    records.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    assert job.verify(records_path=records, state_path=state, candidates_path=cands) == 1


def test_verify_fails_when_not_complete(tmp_path):
    assert (
        job.verify(
            records_path=tmp_path / "r.jsonl",
            state_path=tmp_path / "s.json",
            candidates_path=tmp_path / "c.json",
        )
        == 1
    )


def test_heartbeat_prints_operation(capsys):
    with job.Heartbeat(interval=0.02) as hb:
        hb.op = "admit x"
        time.sleep(0.07)
    out = capsys.readouterr().out
    assert "HEARTBEAT" in out and "op=admit x" in out


def test_records_append_only(tmp_path):
    p = tmp_path / "r.jsonl"
    job.append_record({"task": "a"}, p)
    job.append_record({"task": "b"}, p)
    assert [json.loads(line)["task"] for line in p.read_text().splitlines()] == ["a", "b"]


# -- E-022 rule 3: newest-record-per-task accounting -------------------------


def mk_record(task_id, verdict, set_=None, repo="owner/repo", **kw):
    r = {
        "time": "t",
        "task": task_id,
        "repository": repo,
        "verdict": verdict,
        "set": set_,
        "checks": {c: {"pass": verdict == "admitted"} for c in "abcdefg"},
        "licence": "MIT",
        "minutes": 1.0,
    }
    r.update(kw)
    return r


def test_latest_records_newest_wins():
    old = mk_record("a", "rejected", reason="error: no space left on device")
    new = mk_record("a", "admitted", "milestone", rerun="E-022")
    assert job.latest_records([old, new]) == [new]
    assert job.latest_records([]) == []


def test_status_and_verify_count_newest_per_task(tmp_path, monkeypatch):
    monkeypatch.setattr(job, "DEV_TARGET", 1)
    monkeypatch.setattr(job, "MILESTONE_TARGET", 1)
    records = tmp_path / "r.jsonl"
    job.append_record(mk_record("a", "rejected", reason="error: no space left on device"), records)
    job.append_record(mk_record("b", "admitted", "dev"), records)
    job.append_record(mk_record("a", "admitted", "milestone", rerun="E-022"), records)
    state, cands = tmp_path / "s.json", tmp_path / "c.json"
    cands.write_text(json.dumps([{"id": "a"}, {"id": "b"}]))
    line = job.status(records_path=records, state_path=state, candidates_path=cands)
    assert "COMPLETE" in line
    assert "processed=2 admitted=2 dev=1 milestone=1 rejected=0" in line
    assert job.verify(records_path=records, state_path=state, candidates_path=cands) == 0
    assert len(job.read_records(records)) == 3  # append-only: the original rows stay


def test_rerun_rows_do_not_count_against_processed_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(job, "PROCESSED_CAP", 2)
    tasks = [mk_task(i, repo=f"owner/repo{i}") for i in range(3)]
    _, records, state, cands = run_job(tmp_path, tasks)
    line = job.status(records_path=records, state_path=state, candidates_path=cands)
    assert "processed=2" in line and "reason=processed-cap" in line
    first = job.read_records(records)[0]
    job.append_record(
        {
            **first,
            "verdict": "rejected",
            "set": None,
            "rerun": "E-022",
            "checks": {c: {"pass": False} for c in "abcdefg"},
        },
        records,
    )
    line = job.status(records_path=records, state_path=state, candidates_path=cands)
    assert "processed=2" in line and "COMPLETE" in line  # the re-run row adds no slot
    assert job.verify(records_path=records, state_path=state, candidates_path=cands) == 0


def test_verify_fails_on_newest_bad_set_record(tmp_path, monkeypatch):
    monkeypatch.setattr(job, "DEV_TARGET", 1)
    monkeypatch.setattr(job, "MILESTONE_TARGET", 1)
    records = tmp_path / "r.jsonl"
    job.append_record(mk_record("a", "rejected"), records)
    job.append_record(mk_record("b", "admitted", "dev"), records)
    bad = mk_record("a", "admitted", "milestone", rerun="E-022")
    bad["checks"]["a"]["pass"] = False
    job.append_record(bad, records)
    state, cands = tmp_path / "s.json", tmp_path / "c.json"
    cands.write_text(json.dumps([{"id": "a"}, {"id": "b"}]))
    assert job.verify(records_path=records, state_path=state, candidates_path=cands) == 1


def test_storage_gate_stops_job_without_record(tmp_path):
    class GateMgr(FakeMgr):
        def ensure(self, name, expected_id=None):
            raise StorageError("root fs free 1.0 GB < 10 GB")

    reason, records, state, cands = run_job(tmp_path, [mk_task(0)], mgr=GateMgr())
    assert reason == "storage-gate"
    assert job.read_records(records) == []  # no rejection recorded for a storage failure
    line = job.status(records_path=records, state_path=state, candidates_path=cands)
    assert "STOPPED" in line and "reason=storage-gate" in line


# -- real docker (excluded in CI) --------------------------------------------


@pytest.mark.docker
def test_real_spike_task_passes_r15(tmp_path):
    from smallbench.admit.checks import HUB_CACHE
    from smallbench.tasks.loader import load_tasks

    task = load_tasks()[0]
    assert task.id == "pandas-dev__pandas-64104"
    spike = json.loads(
        (Path(__file__).resolve().parents[2] / "data/bench/sources/spike-task.json").read_text()
    )
    mgr = ImageManager(root=tmp_path)  # the repo's image index stays untouched (T-239)
    checks_, info, verdict = job.admit_one(
        task, mgr, ContainerRunner(), HUB_CACHE, 2, evidence_root=tmp_path
    )
    assert verdict == "admitted", checks_
    assert all(checks_[c]["pass"] for c in "abcdefg")
    assert info["registry_digest"] == spike["registry_digest"]
    assert info["size_bytes"] == spike["uncompressed_bytes"]
    archive = mgr.save_archive(info["image_id"])  # already saved by the spike: no re-save
    assert archive["bytes"] == spike["archive"]["bytes"]
    assert archive["sha256"] == spike["archive"]["sha256"]


@pytest.mark.docker
def test_real_container_priority_and_no_network(tmp_path):
    from smallbench.admit.checks import blkio_supported
    from smallbench.tasks.loader import load_tasks

    task = load_tasks()[0]
    info = ImageManager(root=tmp_path).ensure(task.image)
    runner = ContainerRunner(blkio=True)
    cid = runner.start(info["name"])
    try:
        rc, out = runner.exec(cid, "cat /sys/fs/cgroup/cpu.weight")
        assert rc == 0 and 0 < int(out.strip()) < 100  # --cpu-shares 256, below default 100
        rc, out = runner.exec(cid, "cat /sys/fs/cgroup/cpu.max")
        assert rc == 0 and out.split()[0] == "200000"  # --cpus 2
        rc, out = runner.exec(cid, "nice -n 10 cat /proc/self/stat")
        assert rc == 0 and out.split()[18] == "10"  # nice value of the test process
        if blkio_supported():
            rc, out = runner.exec(cid, "cat /sys/fs/cgroup/io.weight")
            assert rc == 0 and "100" in out  # --blkio-weight 100
        rc, out = runner.exec(cid, "cat /proc/net/dev")
        assert rc == 0 and "eth0" not in out  # --network none: loopback only
    finally:
        runner.stop(cid)

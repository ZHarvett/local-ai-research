"""T-102 kit fixes for unattended running: one test per problem, temp state only.

Problems 1-7 each have a test that failed before its fix (the failing output is
recorded in docs/recon/T-102-kit-fixes.md); problem 8 confirms the judgement
escalation -> decision -> resume round trip. Loop tests drive scripts/wf-loop.sh
through the WF_LOOP_* knobs with the fake claude from test_wf_loop.py; command
tests drive scripts/_wf.py with WF_REPO, as test_wf_unblock.py does. Nothing here
touches the live .workflow/ state or the real machine lock.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from conftest import REPO

try:
    from test_wf_loop import (
        accept_review_code,
        calls,
        make_fixture,
        mutation,
        prompts,
        run_loop,
        set_status_code,
        task,
    )
except ModuleNotFoundError:  # T-122 pattern: works under `pytest tests/...` too
    from tests.test_wf_loop import (
        accept_review_code,
        calls,
        make_fixture,
        mutation,
        prompts,
        run_loop,
        set_status_code,
        task,
    )

WF = REPO / "scripts" / "_wf.py"
LOOP = REPO / "scripts" / "wf-loop.sh"
EXAMPLE_PLAN = REPO / "workflow-kit" / "templates" / "plan-example.md"

BRIEF = """# Escalation E-NNN

## What happened
Fixture problem.

## Why it cannot proceed
Fixture reason.

## Options
A. Do the fixture thing.

## Recommendation
A.

## What is blocked and what can proceed
The fixture task is blocked; nothing else.

## The exact question
Which fixture option?
"""

REPLY = "DECISION E-001\n\nOption A ratified.\n"

ACCEPTED_REPORT = "# Review T-001 (cycle 1)\n\n## Task verdict\n\naccepted\n"


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def dead_pid() -> int:
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    proc.wait()
    return proc.pid


def run_wf(repo: Path, *args: str, machine_lock: Path | None = None) -> subprocess.CompletedProcess:
    env = {
        **os.environ,
        "WF_REPO": str(repo),
        "WF_SESSION_PID": "0",
        "WF_MACHINE_LOCK": str(machine_lock or repo / "machine.lock"),
    }
    env.pop("WF_CONFIG", None)
    return subprocess.run(
        [sys.executable, str(WF), *args], cwd=repo, env=env, capture_output=True, text=True
    )


def read_state(repo: Path) -> dict:
    return json.loads((repo / ".workflow" / "state.json").read_text(encoding="utf-8"))


def make_plan_repo(tmp_path: Path, plan_text: str | None = None) -> Path:
    """Throwaway git repo with the example plan imported into fresh state."""
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    (repo / "PLAN.md").write_text(plan_text or EXAMPLE_PLAN.read_text(), encoding="utf-8")
    proc = run_wf(repo, "init-from-plan", "PLAN.md")
    assert proc.returncode == 0, proc.stderr
    return repo


def finish_t001(repo: Path) -> None:
    """Claim, run and finish T-001 (light, review none) so it is done with S1 recorded."""
    (repo / "data").mkdir(exist_ok=True)
    (repo / "data" / "name.txt").write_text("world\n", encoding="utf-8")
    for args in (
        ("claim", "T-001"),
        ("start", "T-001"),
        ("step-done", "T-001", "S1"),
        ("accept", "T-001"),
        ("done", "T-001"),
    ):
        proc = run_wf(repo, *args)
        assert proc.returncode == 0, proc.stderr


def change_t001_card(repo: Path) -> None:
    text = (repo / "PLAN.md").read_text(encoding="utf-8")
    old = 'write the single line "world" to data/name.txt (redo-safe)'
    assert old in text
    (repo / "PLAN.md").write_text(
        text.replace(old, 'write the single line "earth" to data/name.txt (redo-safe)'),
        encoding="utf-8",
    )


def loop_fixture(tmp_path, tasks, *, events=None, dispositions=None, plan=False, claims=None, **kw):
    """test_wf_loop.make_fixture plus optional events, PLAN.md and claims.json."""
    repo, env = make_fixture(tmp_path, tasks, **kw)
    if plan:
        (repo / "PLAN.md").write_text(EXAMPLE_PLAN.read_text(), encoding="utf-8")
        git(repo, "add", "PLAN.md")
        git(
            repo,
            "-c",
            "user.name=fixture",
            "-c",
            "user.email=fixture@example.com",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-qm",
            "plan",
        )
    if events is not None or dispositions is not None:
        path = Path(env["WF_LOOP_STATE_FILE"])
        state = json.loads(path.read_text(encoding="utf-8"))
        if events is not None:
            state["events"] = events
        if dispositions is not None:
            state["review_dispositions"] = dispositions
        path.write_text(json.dumps(state), encoding="utf-8")
    if claims is not None:
        path = repo / ".git" / "workflow" / "claims.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(claims), encoding="utf-8")
    return repo, env


def opened_event(cycle: int) -> dict:
    return {
        "event": "review-opened",
        "task": "T-001",
        "detail": f"cycle {cycle}",
        "ts": "t",
        "seq": 0,
    }


def verdict_event(verdict: str, cycle: int) -> dict:
    return {
        "event": "review-verdict",
        "task": "T-001",
        "detail": f"{verdict} (cycle {cycle}, 1 findings)",
        "ts": "t",
        "seq": 1,
    }


# ------------------------------------------- problem 1: bookkeeping dirty tree


def test_loop_commits_bookkeeping_churn_and_continues(tmp_path):
    repo, env = make_fixture(tmp_path, {"T-001": task()})
    code = (
        set_status_code("T-001", "done")
        + r"""
        from pathlib import Path
        repo = Path(os.environ["WF_LOOP_REPO"])
        (repo / "reviews" / "T-001").mkdir(parents=True, exist_ok=True)
        (repo / "reviews" / "T-001" / "r1-REVIEW_REPORT.md").write_text("fixture\n")
        (repo / "docs").mkdir(exist_ok=True)
        with open(repo / "docs" / "progress-log.md", "a") as fh:
            fh.write("entry\n")
    """
    )
    env["FAKE_CLAUDE_SCRIPT"] = mutation(tmp_path, code)
    r = run_loop(env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "idle" in r.stdout
    log = subprocess.run(
        ["git", "-C", str(repo), "log", "--format=%s"], capture_output=True, text=True, check=True
    ).stdout
    assert "workflow: bookkeeping" in log


def test_loop_bookkeeping_commit_names_only_listed_paths(tmp_path):
    repo, env = make_fixture(tmp_path, {"T-001": task()})
    code = (
        set_status_code("T-001", "done")
        + r"""
        from pathlib import Path
        repo = Path(os.environ["WF_LOOP_REPO"])
        (repo / "docs").mkdir(exist_ok=True)
        (repo / "docs" / "decisions.md").write_text("decision\n")
        (repo / "PROGRESS.md").write_text("rendered churn\n")
    """
    )
    env["FAKE_CLAUDE_SCRIPT"] = mutation(tmp_path, code)
    r = run_loop(env)
    assert r.returncode == 0, r.stdout + r.stderr
    shown = subprocess.run(
        ["git", "-C", str(repo), "show", "--name-only", "--format=", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    assert shown == ["docs/decisions.md"]
    # PROGRESS.md stays tolerated-but-uncommitted, exactly as before
    assert (repo / "PROGRESS.md").exists()


def test_loop_still_stops_on_other_dirty_paths(tmp_path):
    repo, env = make_fixture(tmp_path, {"T-001": task()})
    code = (
        set_status_code("T-001", "done")
        + r"""
        from pathlib import Path
        repo = Path(os.environ["WF_LOOP_REPO"])
        (repo / "reviews").mkdir(exist_ok=True)
        (repo / "reviews" / "REVIEW_REPORT.md").write_text("fixture\n")
        (repo / "stray.txt").write_text("x")
    """
    )
    env["FAKE_CLAUDE_SCRIPT"] = mutation(tmp_path, code)
    r = run_loop(env)
    assert r.returncode == 1
    assert "dirty tree" in r.stdout
    assert (repo / "stray.txt").exists()


# --------------------------------------------- problem 2: the last review cycle


def test_last_cycle_in_review_gets_its_review(tmp_path):
    _, env = loop_fixture(
        tmp_path,
        {"T-001": task("in-review", review="post")},
        review_cycles={"T-001": 2},
        events=[opened_event(2)],
    )
    env["FAKE_CLAUDE_SCRIPT"] = mutation(tmp_path, accept_review_code("T-001", "accepted", 2))
    r = run_loop(env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert prompts(env) == ["/review T-001"]
    assert "idle" in r.stdout


def test_last_cycle_changes_requested_gets_its_address(tmp_path):
    _, env = loop_fixture(
        tmp_path,
        {"T-001": task("changes-requested", review="post")},
        review_cycles={"T-001": 2},
        events=[opened_event(2), verdict_event("changes-requested", 2)],
    )
    code = """
        import json
        import os

        path = os.environ["WF_LOOP_STATE_FILE"]
        with open(path, encoding="utf-8") as fh:
            state = json.load(fh)
        state.setdefault("review_dispositions", {}).setdefault("T-001", []).append(
            {"cycle": 2, "finding": "F-1", "severity": "MINOR", "action_taken": "reject",
             "reason": "fixture"}
        )
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(state, fh)
    """
    env["FAKE_CLAUDE_SCRIPT"] = mutation(tmp_path, code)
    r = run_loop(env)
    assert prompts(env) == ["/address-review T-001"]
    assert r.returncode == 1
    assert "review cycles exhausted" in r.stdout


def test_last_cycle_with_verdict_is_exhausted(tmp_path):
    _, env = loop_fixture(
        tmp_path,
        {"T-001": task("in-review", review="post")},
        review_cycles={"T-001": 2},
        events=[opened_event(2), verdict_event("accepted", 2)],
    )
    r = run_loop(env)
    assert r.returncode == 1
    assert "review cycles exhausted" in r.stdout
    assert calls(env) == []


def test_last_cycle_already_addressed_is_exhausted(tmp_path):
    _, env = loop_fixture(
        tmp_path,
        {"T-001": task("changes-requested", review="post")},
        review_cycles={"T-001": 2},
        events=[opened_event(2), verdict_event("changes-requested", 2)],
        dispositions={"T-001": [{"cycle": 2, "finding": "F-1", "action_taken": "reject"}]},
    )
    r = run_loop(env)
    assert r.returncode == 1
    assert "review cycles exhausted" in r.stdout
    assert calls(env) == []


# ------------------------------------------- problem 3: resume-in-progress


def test_resume_in_progress_redo_safe(tmp_path):
    _, env = loop_fixture(
        tmp_path,
        {"T-001": task("in-progress", steps_done=[])},
        plan=True,
        claims={"T-001": {"lane": 1, "pid": dead_pid(), "ts": "t", "resources": "light"}},
    )
    env["FAKE_CLAUDE_SCRIPT"] = mutation(tmp_path, set_status_code("T-001", "done"))
    r = run_loop(env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(calls(env)) == 1
    assert "bash scripts/wf.sh resume T-001" in prompts(env)[0]
    assert "idle" in r.stdout


def test_resume_in_progress_not_redo_safe_stops(tmp_path):
    _, env = loop_fixture(
        tmp_path,
        {"T-004": task("in-progress", review="post", steps_done=["S1"])},
        plan=True,
        claims={"T-004": {"lane": 1, "pid": dead_pid(), "ts": "t", "resources": "light"}},
    )
    r = run_loop(env)
    assert r.returncode == 1
    assert "resume manually" in r.stdout
    assert calls(env) == []


def test_resume_in_progress_live_session_no_second_session(tmp_path):
    _, env = loop_fixture(
        tmp_path,
        {"T-001": task("in-progress", steps_done=[])},
        plan=True,
        claims={"T-001": {"lane": 1, "pid": os.getpid(), "ts": "t", "resources": "light"}},
    )
    r = run_loop(env)
    assert r.returncode == 1
    assert "resume manually" in r.stdout
    assert calls(env) == []


def test_help_mentions_resume_in_progress():
    r = subprocess.run(["bash", str(LOOP), "--help"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0
    assert "resume-in-progress" in r.stdout


# ------------------------------------------------- problem 4: amend keeps done


def test_amend_keeps_done_status_and_steps_done(tmp_path):
    repo = make_plan_repo(tmp_path)
    finish_t001(repo)
    change_t001_card(repo)
    proc = run_wf(repo, "plan-import", "PLAN.md", "--amend")
    assert proc.returncode == 0, proc.stderr
    t = read_state(repo)["tasks"]["T-001"]
    assert t["status"] == "done"
    assert t["steps_done"] == ["S1"]
    assert t.get("plan_changed") is True
    events = read_state(repo)["events"]
    assert any(e["event"] == "plan-changed-kept" and e["task"] == "T-001" for e in events)


def test_amend_keeps_accepted_status(tmp_path):
    repo = make_plan_repo(tmp_path)
    finish_t001(repo)
    report = tmp_path / "report.md"
    report.write_text(ACCEPTED_REPORT, encoding="utf-8")
    assert run_wf(repo, "review-open", "T-001").returncode == 0
    proc = run_wf(repo, "review-verdict", "T-001", "accepted", "--report-file", str(report))
    assert proc.returncode == 0, proc.stderr
    change_t001_card(repo)
    proc = run_wf(repo, "plan-import", "PLAN.md", "--amend")
    assert proc.returncode == 0, proc.stderr
    t = read_state(repo)["tasks"]["T-001"]
    assert t["status"] == "accepted"
    assert t["steps_done"] == ["S1"]


def test_amend_reset_flag_resets_named_task(tmp_path):
    repo = make_plan_repo(tmp_path)
    finish_t001(repo)
    change_t001_card(repo)
    proc = run_wf(repo, "plan-import", "PLAN.md", "--amend", "--reset", "T-001")
    assert proc.returncode == 0, proc.stderr
    t = read_state(repo)["tasks"]["T-001"]
    assert t["status"] in ("todo", "ready")  # reset, then readiness re-derived
    assert t.get("steps_done", []) == []
    assert t.get("plan_changed") is True
    events = read_state(repo)["events"]
    assert any(e["event"] == "plan-changed" and e["task"] == "T-001" for e in events)
    assert not any(e["event"] == "plan-changed-kept" for e in events)


def test_amend_changed_ready_card_behaves_as_before(tmp_path):
    repo = make_plan_repo(tmp_path)
    text = (repo / "PLAN.md").read_text(encoding="utf-8")
    old = 'write style.json with prefix "Hello, " and suffix "!" (redo-safe)'
    assert old in text
    (repo / "PLAN.md").write_text(
        text.replace(old, 'write style.json with prefix "Hi, " and suffix "!" (redo-safe)'),
        encoding="utf-8",
    )
    proc = run_wf(repo, "plan-import", "PLAN.md", "--amend")
    assert proc.returncode == 0, proc.stderr
    t = read_state(repo)["tasks"]["T-003"]
    assert t["status"] in ("todo", "ready")
    assert t.get("plan_changed") is True


def test_amend_updates_title_and_plan_file(tmp_path):
    repo = make_plan_repo(tmp_path)
    text = (repo / "PLAN.md").read_text(encoding="utf-8")
    text = text.replace("# Example plan: greeting service", "# Example plan: greeting service v2")
    (repo / "PLAN-V2.md").write_text(text, encoding="utf-8")
    proc = run_wf(repo, "plan-import", "PLAN-V2.md", "--amend")
    assert proc.returncode == 0, proc.stderr
    state = read_state(repo)
    assert state["title"] == "Example plan: greeting service v2"
    assert state["plan_file"] == "PLAN-V2.md"


def test_amend_reset_unchanged_card_refused(tmp_path):
    repo = make_plan_repo(tmp_path)
    change_t001_card(repo)
    proc = run_wf(repo, "plan-import", "PLAN.md", "--amend", "--reset", "T-002")
    assert proc.returncode != 0
    assert "nothing to reset" in proc.stderr


def test_reset_requires_amend(tmp_path):
    repo = make_plan_repo(tmp_path)
    proc = run_wf(repo, "plan-import", "PLAN.md", "--reset", "T-001")
    assert proc.returncode != 0
    assert "requires --amend" in proc.stderr


# --------------------------------------------- problem 5: open-escalations


def make_esc_repo(tmp_path, escalations, mirrors=None):
    repo = tmp_path / "repo"
    (repo / ".workflow").mkdir(parents=True)
    git(repo, "init", "-q")
    state = {
        "tasks": {},
        "escalations": escalations,
        "review_cycles": {},
        "review_dispositions": {},
    }
    (repo / ".workflow" / "state.json").write_text(json.dumps(state), encoding="utf-8")
    for lane, mirror in (mirrors or {}).items():
        path = repo / ".git" / "workflow" / "lanes" / f"{lane}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(mirror), encoding="utf-8")
    return repo


def esc(task_id, status, kind="decision"):
    return {"task": task_id, "type": kind, "status": status, "created_utc": "t"}


def test_open_escalations_main_state_only(tmp_path):
    repo = make_esc_repo(
        tmp_path, {"E-001": esc("T-900", "open"), "E-002": esc("T-901", "decided")}
    )
    proc = run_wf(repo, "open-escalations")
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == "E-001 T-900 decision\n"


def test_open_escalations_lane_mirror_only(tmp_path):
    repo = make_esc_repo(
        tmp_path, {}, mirrors={2: {"escalations": {"E-005": esc("T-901", "open", "problem")}}}
    )
    proc = run_wf(repo, "open-escalations")
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == "E-005 T-901 problem\n"


def test_open_escalations_mirror_wins(tmp_path):
    repo = make_esc_repo(
        tmp_path,
        {"E-001": esc("T-900", "open")},
        mirrors={
            2: {
                "escalations": {
                    "E-001": esc("T-900", "decided"),
                    "E-005": esc("T-901", "open", "problem"),
                }
            }
        },
    )
    proc = run_wf(repo, "open-escalations")
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == "E-005 T-901 problem\n"


def test_open_escalations_none(tmp_path):
    repo = make_esc_repo(tmp_path, {})
    proc = run_wf(repo, "open-escalations")
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == ""


# ---------------------------------------------- problem 6: the machine lock


def gpu_plan_text() -> str:
    text = EXAMPLE_PLAN.read_text()
    old = "phase: P2\ndepends_on: T-002, T-003\nlane: 1\nresources: light"
    assert old in text
    return text.replace(old, "phase: P2\ndepends_on: none\nlane: 1\nresources: gpu")


def write_lock(path: Path, pid: int, task_id: str = "T-999") -> None:
    path.write_text(
        json.dumps({"pid": pid, "repo": "elsewhere", "task": task_id, "ts": "t"}), encoding="utf-8"
    )


def test_dead_machine_lock_counts_as_free(tmp_path):
    repo = make_plan_repo(tmp_path, gpu_plan_text())
    lock = tmp_path / "machine.lock"
    write_lock(lock, dead_pid())
    proc = run_wf(repo, "claim", "T-004", machine_lock=lock)
    assert proc.returncode == 0, proc.stderr
    proc = run_wf(repo, "start", "T-004", machine_lock=lock)
    assert proc.returncode == 0, proc.stderr
    info = json.loads(lock.read_text(encoding="utf-8"))
    assert info["task"] == "T-004"
    events = read_state(repo)["events"]
    assert any(e["event"] == "machine-lock-stale" for e in events)


def test_live_machine_lock_still_blocks(tmp_path):
    repo = make_plan_repo(tmp_path, gpu_plan_text())
    lock = tmp_path / "machine.lock"
    write_lock(lock, os.getpid())
    proc = run_wf(repo, "claim", "T-004", machine_lock=lock)
    assert proc.returncode != 0
    assert "machine lock" in proc.stderr


def test_gate_wait_releases_machine_lock(tmp_path):
    repo = make_plan_repo(tmp_path, gpu_plan_text())
    lock = tmp_path / "machine.lock"
    assert run_wf(repo, "claim", "T-004", machine_lock=lock).returncode == 0
    assert run_wf(repo, "start", "T-004", machine_lock=lock).returncode == 0
    assert lock.exists()
    proc = run_wf(repo, "gate-wait", "T-004", "--message", "Zack says go", machine_lock=lock)
    assert proc.returncode == 0, proc.stderr
    assert not lock.exists()


# ------------------------------------------- problem 7: gates are lane-local


def test_gate_does_not_stop_ready_task_in_other_lane(tmp_path):
    tasks = {"T-001": task("awaiting-gate", gate_message="go"), "T-002": task(lane=2)}
    _, env = make_fixture(tmp_path, tasks)
    env["FAKE_CLAUDE_SCRIPT"] = mutation(tmp_path, set_status_code("T-002", "done"))
    r = run_loop(env)
    assert prompts(env) == ["/continue"]
    assert r.returncode == 1
    assert "open gate T-001" in r.stdout


def test_gate_blocks_ready_task_in_same_lane(tmp_path):
    tasks = {"T-001": task("awaiting-gate", gate_message="go"), "T-002": task(lane=1)}
    _, env = make_fixture(tmp_path, tasks)
    r = run_loop(env)
    assert r.returncode == 1
    assert "open gate T-001" in r.stdout
    assert calls(env) == []


# ------------------------- problem 8: escalate -> decision -> resume round trip


def test_escalate_decision_resume_round_trip(tmp_path):
    text = EXAMPLE_PLAN.read_text()
    old = '  - S1: create data/ if missing and write the single line "world" to data/name.txt (redo-safe)\n'
    assert old in text
    text = text.replace(
        old, old + "  - S2: re-read data/name.txt and confirm the line (redo-safe)\n"
    )
    repo = make_plan_repo(tmp_path, text)
    (repo / "data").mkdir(exist_ok=True)
    (repo / "data" / "name.txt").write_text("world\n", encoding="utf-8")
    for args in (("claim", "T-001"), ("start", "T-001"), ("step-done", "T-001", "S1")):
        assert run_wf(repo, *args).returncode == 0
    brief = tmp_path / "brief.md"
    brief.write_text(BRIEF, encoding="utf-8")
    proc = run_wf(
        repo, "escalate", "--task", "T-001", "--type", "decision", "--brief-file", str(brief)
    )
    assert proc.returncode == 0, proc.stderr
    t = read_state(repo)["tasks"]["T-001"]
    assert t["status"] == "blocked-decision"
    assert t["blocked_from"] == "in-progress"
    reply = tmp_path / "reply.md"
    reply.write_text(REPLY, encoding="utf-8")
    proc = run_wf(repo, "decision", "E-001", "--reply-file", str(reply))
    assert proc.returncode == 0, proc.stderr
    state = read_state(repo)
    assert state["escalations"]["E-001"]["status"] == "decided"
    assert state["tasks"]["T-001"]["status"] == "in-progress"
    assert "## DECISION E-001" in (repo / "docs" / "decisions.md").read_text(encoding="utf-8")
    proc = run_wf(repo, "resume", "T-001")
    assert proc.returncode == 0, proc.stderr
    assert "resumed T-001 at S2" in proc.stdout
    t = read_state(repo)["tasks"]["T-001"]
    assert t["status"] == "in-progress"
    assert t["steps_done"] == ["S1"]

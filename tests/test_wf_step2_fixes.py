"""T-203 kit fixes queued after Step 1: one test per problem, temp state only.

Problems 1-4, 6-11 each have a test that failed before its fix (fix 5 was
already fixed by T-102 and gets a regression test). Loop tests drive
scripts/wf-loop.sh through the WF_LOOP_* knobs; command tests drive
scripts/_wf.py with WF_REPO. Every temporary repository carries E-039's dummy
git identity. Nothing here touches the live .workflow/ state or the real
machine lock.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import REPO

try:
    from test_wf_loop import accept_review_code, mutation, prompts, run_loop, set_status_code, task
except ModuleNotFoundError:  # works under `pytest tests/...` too (E-040 pattern)
    from tests.test_wf_loop import (
        accept_review_code,
        mutation,
        prompts,
        run_loop,
        set_status_code,
        task,
    )

try:
    from test_wf_step1_fixes import (
        BRIEF,
        REPLY,
        dead_pid,
        loop_fixture,
        opened_event,
        verdict_event,
    )
except ModuleNotFoundError:  # works under `pytest tests/...` too (E-040 pattern)
    from tests.test_wf_step1_fixes import (
        BRIEF,
        REPLY,
        dead_pid,
        loop_fixture,
        opened_event,
        verdict_event,
    )

WF = REPO / "scripts" / "_wf.py"
EXAMPLE_PLAN = REPO / "workflow-kit" / "templates" / "plan-example.md"
GIT_ENV = dict(
    GIT_AUTHOR_NAME="wf-test",
    GIT_AUTHOR_EMAIL="wf-test@example.invalid",
    GIT_COMMITTER_NAME="wf-test",
    GIT_COMMITTER_EMAIL="wf-test@example.invalid",
)


def _load_engine():
    spec = importlib.util.spec_from_file_location("wf_step2_engine", WF)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


WF_ENGINE = _load_engine()


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=repo,
        env=dict(os.environ, **GIT_ENV),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def run_wf(repo: Path, *args: str) -> subprocess.CompletedProcess:
    env = dict(
        os.environ,
        WF_REPO=str(repo),
        WF_SESSION_PID="0",
        WF_MACHINE_LOCK=str(repo / "machine.lock"),
        **GIT_ENV,
    )
    env.pop("WF_CONFIG", None)
    return subprocess.run(
        [sys.executable, str(WF), *args], cwd=repo, env=env, capture_output=True, text=True
    )


def read_state(repo: Path) -> dict:
    return json.loads((repo / ".workflow" / "state.json").read_text(encoding="utf-8"))


def make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    (repo / "PLAN.md").write_text(EXAMPLE_PLAN.read_text(encoding="utf-8"), encoding="utf-8")
    proc = run_wf(repo, "init-from-plan", "PLAN.md")
    assert proc.returncode == 0, proc.stderr
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "fixture")
    return repo


def finish_t001(repo: Path) -> None:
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


def added_card(step_text: str = "write data/added.txt (redo-safe)") -> str:
    return f"""### T-090 — Added fixture card
id: T-090
title: Added fixture card
phase: P1
depends_on: none
lane: 1
resources: light
files_read: none
files_write: data/added.txt
gates: none
review: none
preconditions:
  - cmd: pwd
    expect: exit_code 0
steps:
  - S1: {step_text}
acceptance:
  - cmd: test -f data/added.txt
    expect: exit_code 0
evidence: data/added.txt
estimate: 5m
decision_rights:
  - may: wording
  - must_escalate: anything else
"""


def add_t090(repo: Path) -> None:
    (repo / "PLAN-ADDED.md").write_text(added_card(), encoding="utf-8")
    proc = run_wf(repo, "add-task", "T-090", "--file", "PLAN-ADDED.md", "--reason", "fixture")
    assert proc.returncode == 0, proc.stderr


def bump_plan(repo: Path) -> str:
    text = (repo / "PLAN.md").read_text(encoding="utf-8")
    return text.replace("*Version 1.0", "*Version 1.1", 1)


def set_task(repo: Path, tid: str, **fields) -> None:
    state = WF_ENGINE.load_state(repo)
    state["tasks"][tid].update(fields)
    WF_ENGINE.save_json(WF_ENGINE.state_path(repo), state)


# ------------------------------------------------- problem 1: keep added cards


def test_amend_keeps_added_card_missing_from_plan(tmp_path):
    repo = make_repo(tmp_path)
    add_t090(repo)
    (repo / "PLAN.md").write_text(bump_plan(repo), encoding="utf-8")
    proc = run_wf(repo, "plan-import", "PLAN.md", "--amend")
    assert proc.returncode == 0, proc.stderr
    state = read_state(repo)
    assert "T-090" in state["tasks"]
    assert any(e["event"] == "plan-added-kept" and e["task"] == "T-090" for e in state["events"])


def test_amend_drop_flag_removes_added_card(tmp_path):
    repo = make_repo(tmp_path)
    add_t090(repo)
    (repo / "PLAN.md").write_text(bump_plan(repo), encoding="utf-8")
    proc = run_wf(repo, "plan-import", "PLAN.md", "--amend", "--drop", "T-090")
    assert proc.returncode == 0, proc.stderr
    state = read_state(repo)
    assert "T-090" not in state["tasks"]
    assert any(e["event"] == "plan-removed" and e["task"] == "T-090" for e in state["events"])


def test_amend_refuses_drop_of_plan_card(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "PLAN.md").write_text(bump_plan(repo), encoding="utf-8")
    proc = run_wf(repo, "plan-import", "PLAN.md", "--amend", "--drop", "T-001")
    assert proc.returncode != 0
    assert "--drop T-001" in proc.stderr


# --------------------------------------------- problem 2: PLAN.md is authoritative


def test_amend_takes_hash_and_source_from_plan(tmp_path):
    repo = make_repo(tmp_path)
    add_t090(repo)
    (repo / "PLAN.md").write_text(bump_plan(repo) + "\n" + added_card(), encoding="utf-8")
    proc = run_wf(repo, "plan-import", "PLAN.md", "--amend")
    assert proc.returncode == 0, proc.stderr
    plan_card = WF_ENGINE.parse_plan(repo / "PLAN.md")["cards"]["T-090"]
    record = read_state(repo)["tasks"]["T-090"]
    assert record["source"] == "plan"
    assert record["card_sha256"] == WF_ENGINE._card_hash(plan_card)
    # A later PLAN-ADDED.md re-issue must not shadow the approved PLAN.md card.
    (repo / "PLAN-ADDED.md").write_text(
        added_card(step_text="write data/other.txt (redo-safe)"), encoding="utf-8"
    )
    steps = WF_ENGINE.card_steps(repo, "T-090")
    assert "data/added.txt" in steps[0]["text"]


# ------------------------------------------------- problem 3: unblock-to-todo


def test_unblock_to_todo_moves_and_names_decision(tmp_path):
    repo = make_repo(tmp_path)
    assert run_wf(repo, "block", "T-005", "--reason", "fixture").returncode == 0
    proc = run_wf(repo, "unblock-to-todo", "T-005", "--decision", "E-001")
    assert proc.returncode == 0, proc.stderr
    state = read_state(repo)
    assert state["tasks"]["T-005"]["status"] == "todo"
    assert any(
        e["event"] == "unblocked-to-todo" and e["task"] == "T-005" and "E-001" in e["detail"]
        for e in state["events"]
    )


# ------------------------------------------------------- problem 4: step-reset


def test_step_reset_removes_named_step_and_later(tmp_path):
    repo = make_repo(tmp_path)
    set_task(repo, "T-004", status="in-progress", steps_done=["S1", "S2"])
    proc = run_wf(repo, "step-reset", "T-004", "S2", "--decision", "E-001")
    assert proc.returncode == 0, proc.stderr
    assert read_state(repo)["tasks"]["T-004"]["steps_done"] == ["S1"]
    proc = run_wf(repo, "step-reset", "T-004", "S1", "--decision", "E-002")
    assert proc.returncode == 0, proc.stderr
    state = read_state(repo)
    assert state["tasks"]["T-004"]["steps_done"] == []
    events = [e for e in state["events"] if e["event"] == "step-reset"]
    assert [e["detail"] for e in events] == [
        "from S2 (decision E-001)",
        "from S1 (decision E-002)",
    ]


def test_step_reset_works_from_blocked_decision(tmp_path):
    repo = make_repo(tmp_path)
    set_task(repo, "T-004", status="blocked-decision", steps_done=["S1", "S2"])
    proc = run_wf(repo, "step-reset", "T-004", "S1", "--decision", "E-003")
    assert proc.returncode == 0, proc.stderr
    assert read_state(repo)["tasks"]["T-004"]["steps_done"] == []


# --------------------------------------- problem 5: the last review cycle (T-102)


def test_loop_in_review_last_cycle_gets_review(tmp_path):
    tasks = dict()
    tasks["T-001"] = task("in-review", review="post")
    cycles = dict()
    cycles["T-001"] = 2
    _, env = loop_fixture(
        tmp_path,
        tasks,
        review_cycles=cycles,
        events=[opened_event(2)],
    )
    env["FAKE_CLAUDE_SCRIPT"] = mutation(tmp_path, accept_review_code("T-001", "accepted", 2))
    r = run_loop(env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert prompts(env) == ["/review T-001"]


def test_loop_changes_requested_last_cycle_gets_address(tmp_path):
    tasks = dict()
    tasks["T-001"] = task("changes-requested", review="post")
    cycles = dict()
    cycles["T-001"] = 2
    _, env = loop_fixture(
        tmp_path,
        tasks,
        review_cycles=cycles,
        events=[opened_event(2), verdict_event("changes-requested", 2)],
    )
    code = """
        import json
        import os

        path = os.environ["WF_LOOP_STATE_FILE"]
        with open(path, encoding="utf-8") as fh:
            state = json.load(fh)
        state.setdefault("review_dispositions", {}).setdefault("T-001", []).append(
            dict(cycle=2, finding="F-1", severity="MINOR", action_taken="reject",
                 reason="fixture")
        )
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(state, fh)
    """
    env["FAKE_CLAUDE_SCRIPT"] = mutation(tmp_path, code)
    r = run_loop(env)
    assert prompts(env) == ["/address-review T-001"]
    assert r.returncode == 1


# ------------------------------------- problem 6: the stranded scan prefers a resumable task


def test_stranded_scan_prefers_redo_safe(tmp_path):
    tasks = dict()
    tasks["T-001"] = task("claimed", steps_done=[])
    tasks["T-005"] = task("in-progress", steps_done=[])
    claims = dict()
    claims["T-005"] = dict(lane=1, pid=dead_pid(), ts="t", resources="light")
    _, env = loop_fixture(tmp_path, tasks, plan=True, claims=claims)
    env["FAKE_CLAUDE_SCRIPT"] = mutation(tmp_path, set_status_code("T-005", "done"))
    r = run_loop(env)
    assert prompts(env), r.stdout + r.stderr
    assert "wf.sh resume T-005" in prompts(env)[0]


# --------------------------------------------- problem 7: executor-model shape


def test_guard_rejects_bad_executor_model(tmp_path):
    repo = make_repo(tmp_path)
    model = repo / "docs" / "recon" / "executor-model.txt"
    model.parent.mkdir(parents=True)
    for bad in ("model-a\nmodel-b\n", "model=a\n", " model-a\n", "model-a \n", ""):
        model.write_text(bad, encoding="utf-8")
        proc = run_wf(repo, "guard")
        assert proc.returncode == 1, (bad, proc.stdout, proc.stderr)
        assert "executor-model.txt" in proc.stderr


def test_guard_accepts_valid_executor_model(tmp_path):
    repo = make_repo(tmp_path)
    model = repo / "docs" / "recon" / "executor-model.txt"
    model.parent.mkdir(parents=True)
    model.write_text("deepseek-v4.1-flash-1017\n", encoding="utf-8")
    proc = run_wf(repo, "guard")
    assert proc.returncode == 0, proc.stderr


# ------------------------------------------------- problem 8: supersede re-points deps


def test_supersede_repoints_dependents(tmp_path):
    repo = make_repo(tmp_path)
    add_t090(repo)
    proc = run_wf(repo, "supersede", "T-002", "--by", "T-090", "--reason", "E-001")
    assert proc.returncode == 0, proc.stderr
    state = read_state(repo)
    assert state["tasks"]["T-002"]["superseded_by"] == "T-090"
    assert set(state["tasks"]["T-004"]["depends_on"]) == set(("T-090", "T-003"))
    assert any(
        e["event"] == "dependency-repointed" and e["task"] == "T-004" for e in state["events"]
    )


# ------------------------------------------- problem 9: task-less decision note


def test_taskless_decision_records_note(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "brief.md").write_text(BRIEF, encoding="utf-8")
    proc = run_wf(repo, "escalate", "--type", "decision", "--brief-file", "brief.md")
    assert proc.returncode == 0, proc.stderr
    (repo / "reply.md").write_text(REPLY, encoding="utf-8")
    proc = run_wf(repo, "decision", "E-001", "--reply-file", "reply.md")
    assert proc.returncode == 0, proc.stderr
    assert "DECISION E-001" in (repo / "docs" / "decisions.md").read_text(encoding="utf-8")
    assert any(
        e["event"] == "note" and "decision E-001 recorded" in e["detail"]
        for e in read_state(repo)["events"]
    )


# ------------------------------------- problem 10: review-verdict commits its archive


def test_review_verdict_commits_its_archive(tmp_path):
    repo = make_repo(tmp_path)
    finish_t001(repo)
    (repo / "REVIEW_REPORT.md").write_text(
        "# Review T-001 (cycle 1)\n\n## Task verdict\n\naccepted\n", encoding="utf-8"
    )
    assert run_wf(repo, "review-open", "T-001").returncode == 0
    proc = run_wf(repo, "review-verdict", "T-001", "accepted", "--report-file", "REVIEW_REPORT.md")
    assert proc.returncode == 0, proc.stderr
    shown = git(repo, "show", "--name-only", "--format=", "HEAD").split()
    assert "reviews/T-001/r1-REVIEW_REPORT.md" in shown


# --------------------------------- problem 11: ensure_lane_worktree (E-041)


def make_worktree_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "wtrepo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    (repo / "README.md").write_text("fixture\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "fixture")
    return repo


def worktree_list(repo: Path) -> str:
    return git(repo, "worktree", "list", "--porcelain")


def test_ensure_lane_worktree_registered_is_untouched(tmp_path, monkeypatch):
    repo = make_worktree_repo(tmp_path)
    worktree = WF_ENGINE.ensure_lane_worktree(repo, 2)
    assert worktree.is_dir()
    calls = []
    real_run = WF_ENGINE.subprocess.run

    def spy(cmd, *args, **kwargs):
        calls.append(cmd)
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr(WF_ENGINE.subprocess, "run", spy)
    again = WF_ENGINE.ensure_lane_worktree(repo, 2)
    assert again == worktree
    assert not any("worktree" in call and "add" in call for call in calls)


def test_ensure_lane_worktree_adds_empty_dir(tmp_path):
    repo = make_worktree_repo(tmp_path)
    worktree = WF_ENGINE.worktree_for_lane(repo, 2)
    worktree.mkdir(parents=True)
    assert not any(worktree.iterdir())
    WF_ENGINE.ensure_lane_worktree(repo, 2)
    assert str(worktree.resolve()) in worktree_list(repo)


def test_ensure_lane_worktree_refuses_stale_dir(tmp_path):
    repo = make_worktree_repo(tmp_path)
    worktree = WF_ENGINE.worktree_for_lane(repo, 2)
    worktree.mkdir(parents=True)
    (worktree / "keep.txt").write_text("keep\n", encoding="utf-8")
    state = repo / ".workflow" / "state.json"
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text("state\n", encoding="utf-8")
    with pytest.raises(WF_ENGINE.WfError) as excinfo:
        WF_ENGINE.ensure_lane_worktree(repo, 2)
    message = str(excinfo.value)
    assert str(worktree) in message
    assert "not a registered" in message
    assert "Zack" in message
    assert (worktree / "keep.txt").read_text(encoding="utf-8") == "keep\n"
    assert state.read_text(encoding="utf-8") == "state\n"


def test_ensure_lane_worktree_refuses_file_path(tmp_path):
    repo = make_worktree_repo(tmp_path)
    worktree = WF_ENGINE.worktree_for_lane(repo, 3)
    worktree.parent.mkdir(parents=True)
    worktree.write_text("not a directory\n", encoding="utf-8")
    with pytest.raises(WF_ENGINE.WfError) as excinfo:
        WF_ENGINE.ensure_lane_worktree(repo, 3)
    assert str(worktree) in str(excinfo.value)
    assert "not a registered" in str(excinfo.value)

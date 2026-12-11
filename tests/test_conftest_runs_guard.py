"""T-239: the session check in tests/conftest.py catches a test writing data/bench/runs/."""

from __future__ import annotations

import subprocess

from conftest import runs_snapshot, runs_violations


def git(repo, *args):
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True,
        capture_output=True,
    )


def guard_repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "data/bench/runs/stub").mkdir(parents=True)
    git(repo, "init", "-q")
    return repo


def test_a_new_record_is_a_violation(tmp_path):
    repo = guard_repo(tmp_path)
    before = runs_snapshot(repo)
    written = repo / "data/bench/runs/stub/pandas__S__0__a1.json"
    written.write_text("{}")
    changed = runs_violations(before, runs_snapshot(repo))
    assert changed == ["data/bench/runs/stub/pandas__S__0__a1.json"]


def test_a_changed_record_is_a_violation(tmp_path):
    repo = guard_repo(tmp_path)
    record = repo / "data/bench/runs/stub/pandas__S__0__a1.json"
    record.write_text("{}")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "record")
    before = runs_snapshot(repo)
    record.write_text('{"changed": true}')
    changed = runs_violations(before, runs_snapshot(repo))
    assert changed == ["data/bench/runs/stub/pandas__S__0__a1.json"]


def test_a_git_ignored_file_is_not_checked(tmp_path):
    repo = guard_repo(tmp_path)
    (repo / ".gitignore").write_text("data/bench/runs/scratch/\n")
    scratch = repo / "data/bench/runs/scratch"
    scratch.mkdir()
    before = runs_snapshot(repo)
    (scratch / "tmp.json").write_text("{}")
    assert runs_violations(before, runs_snapshot(repo)) == []

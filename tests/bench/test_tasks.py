"""T-107 S4: candidate loader — agent text, canonical order, de-duplication, candidates.json."""

from __future__ import annotations

import json
import random

import pytest

from smallbench.tasks import loader
from smallbench.tasks.loader import Task, make_task, order_candidates, write_candidates


def row(instance_id="owner__repo-1", repo="owner/repo", **kw):
    base = {
        "instance_id": instance_id,
        "repo": repo,
        "created_at": "2026-01-01 00:00:00",
        "docker_image": f"swerebench/{instance_id}:latest",
        "problem_statement": "Describe the bug.",
        "patch": "diff --git a/f b/f\n+solution line that is long enough\n",
        "test_patch": "diff --git a/t b/t\n+test line\n",
        "hints_text": "a hint",
        "FAIL_TO_PASS": ["t1"],
        "PASS_TO_PASS": ["t2"],
        "base_commit": "abc123",
    }
    base.update(kw)
    return base


def task(instance_id="owner__repo-1", repo="owner/repo", source="SWE-rebench", **kw):
    return make_task(row(instance_id, repo, **kw), source, "MIT")


def test_agent_text_is_problem_statement_only():
    r = row(problem_statement="Just the problem.", patch="+secret solution\n", hints_text="hint")
    t = make_task(r, "SWE-rebench", "MIT")
    assert t.agent_text == "Just the problem."
    assert "secret solution" not in t.agent_text
    assert "hint" not in t.agent_text
    assert t.reference_patch == "+secret solution\n"  # kept for validation only


def test_canonical_identity_lowercases_repo_and_parses_pr_number():
    t = task("Owner__Repo-42_interface", repo="Owner/Repo")
    assert t.repository == "owner/repo"
    assert t.pr_number == 42


def test_dedup_across_sources_keeps_swe_rebench_row():
    live = task("owner__repo-7", source="SWE-bench-Live", problem_statement="live text")
    reb = task("owner__repo-7", source="SWE-rebench", problem_statement="rebench text")
    ordered = order_candidates([live, reb])
    assert len(ordered) == 1
    assert ordered[0].agent_text == "rebench text"


def test_order_is_sort_then_seed_shuffle():
    tasks = [task(f"owner__repo-{i}") for i in range(20)]
    ordered = order_candidates(tasks)
    expected = sorted(tasks, key=lambda t: (t.source, t.id))
    random.Random(20261116).shuffle(expected)
    assert [t.id for t in ordered] == [t.id for t in expected]
    # deterministic across calls
    assert [t.id for t in order_candidates(tasks)] == [t.id for t in ordered]


def test_write_candidates_has_no_dataset_text(tmp_path):
    tasks = order_candidates([task(f"owner__repo-{i}") for i in range(5)])
    p = tmp_path / "candidates.json"
    write_candidates(tasks, p)
    data = json.loads(p.read_text())
    assert [d["id"] for d in data] == [t.id for t in tasks]
    for d in data:
        assert sorted(d) == ["created_at", "id", "licence", "repository"]


@pytest.fixture
def fake_source(tmp_path, monkeypatch):
    """A two-id pool with cached rows and a fake gh, so load_tasks runs offline."""
    ids = ["owner__repo-3", "owner__repo-1", "owner__repo-2"]
    shuffled = sorted(ids)
    random.Random(20261116).shuffle(shuffled)  # the pool file is in D12 order, like pool-2026.txt
    pool = tmp_path / "pool.txt"
    pool.write_text("\n".join(shuffled) + "\n")
    evidence = tmp_path / "pool.json"
    evidence.write_text(
        json.dumps({"fetch": {"requests": [{"url": "https://x/rows?split=test&offset=0"}]}})
    )
    cache = tmp_path / "cache"
    cache.mkdir()
    rows = {"rows": [{"row": row(i)} for i in ids]}
    (cache / "test-0.json").write_text(json.dumps(rows))
    monkeypatch.setattr(loader, "POOL_FILE", pool)
    monkeypatch.setattr(loader, "POOL_EVIDENCE", evidence)

    class FakeGh:
        returncode = 0
        stdout = "MIT\n"

    monkeypatch.setattr(loader.subprocess, "run", lambda *a, **k: FakeGh())
    return cache, ids


def test_load_tasks_reproduces_pool_order(fake_source):
    cache, _ids = fake_source
    tasks = loader.load_tasks(cache)
    assert [t.id for t in tasks] == loader.POOL_FILE.read_text().splitlines()
    assert all(t.licence == "MIT" for t in tasks)


def test_load_tasks_rejects_order_mismatch(fake_source):
    cache, _ids = fake_source
    correct = [t.id for t in loader.load_tasks(cache)]
    pool = loader.POOL_FILE
    pool.write_text("\n".join(reversed(correct)) + "\n")  # 3 ids: reverse != original
    with pytest.raises(ValueError, match="D12 order"):
        loader.load_tasks(cache)


def test_fetch_rows_uses_cache(tmp_path, monkeypatch):
    evidence = tmp_path / "pool.json"
    evidence.write_text(
        json.dumps({"fetch": {"requests": [{"url": "https://x/rows?split=s&offset=0"}]}})
    )
    monkeypatch.setattr(loader, "POOL_EVIDENCE", evidence)
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / "s-0.json").write_text(json.dumps({"rows": [{"row": row()}]}))

    def no_network(*a, **k):
        raise AssertionError("network used despite cached rows")

    monkeypatch.setattr(loader.urllib.request, "urlopen", no_network)
    rows = loader.fetch_rows(cache)
    assert len(rows) == 1


def test_task_dataclass_fields():
    t = task()
    assert isinstance(t, Task)
    assert t.fail_to_pass == ["t1"] and t.pass_to_pass == ["t2"]
    assert t.base_commit == "abc123"

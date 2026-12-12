"""E-069: the DEVCHECK's mismatch scope and its budget-binding rule."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from smallbench.step2 import devcheck

REPO = Path(__file__).resolve().parents[2]

POLICY = """\
effort_field = "reasoning_effort"
budget_field = "reasoning_budget"
switching = "cache-safe"
compaction_purpose = "compaction"
levels = ["low", "high", "xhigh"]
error_patterns = []

[classes.first]
level = "high"
budget = "none"

[classes.compaction]
level = "high"
budget = 2048

[classes.error]
level = "high"
budget = "none"

[classes.repeat]
level = "high"
budget = "none"

[classes.success]
level = "high"
budget = 2048

[classes.other]
level = "high"
budget = "none"
"""


def _root(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    shutil.copytree(REPO / "configs/bench/step2", root / "configs/bench/step2")
    (root / "effortctl/policies").mkdir(parents=True)
    (root / "effortctl/policies/dev.toml").write_text(POLICY, encoding="utf-8")
    arms_path = root / "configs/bench/step2/arms.toml"
    arms = arms_path.read_text(encoding="utf-8")
    assert 'policy = "effortctl/policies/v2.toml"' in arms
    arms_path.write_text(
        arms.replace(
            'policy = "effortctl/policies/v2.toml"', 'policy = "effortctl/policies/dev.toml"'
        ),
        encoding="utf-8",
    )
    for series in ("s2-devsmoke", "s2-devpolicy"):
        (root / "data/bench/runs" / series).mkdir(parents=True)
    return root


def _record(arm: str, requests: list[dict]) -> dict:
    return {
        "task": "dev-task",
        "arm": arm,
        "index": 0,
        "attempt": 1,
        "outcome": "resolved",
        "agent_seconds": 600.0,
        "turn_end_reason": {"kind": "completed"},
        "infra_kind": None,
        "requests": requests,
    }


def _reply(name: str, effort, budget, tokens, *, kind="main", turn="success", **extra) -> dict:
    return {
        "request_id": name,
        "kind": kind,
        "turn_class": turn,
        "status_class": "ok",
        "effort": effort,
        "budget": budget,
        "reasoning_tokens": tokens,
        **extra,
    }


def _write(root: Path, series: str, record: dict) -> None:
    path = (
        root
        / "data/bench/runs"
        / series
        / (f"{record['task']}__{record['arm']}__{record['index']}__a{record['attempt']}.json")
    )
    path.write_text(json.dumps(record), encoding="utf-8")


def _pair(root: Path, b_requests: list[dict], e_requests: list[dict]) -> None:
    _write(root, "s2-devsmoke", _record("B", b_requests))
    _write(root, "s2-devpolicy", _record("E", e_requests))


def _run(root: Path) -> dict:
    return devcheck.compute("s2-devsmoke", "s2-devpolicy", root=root, data_root=root)


def test_health_and_a_dsh_set_title_level_are_not_mismatches(tmp_path):
    root = _root(tmp_path)
    b = [_reply(f"b{i}", "high", None, 3000) for i in range(12)]
    e = [_reply(f"e{i}", "high", 2048, 50) for i in range(12)]
    e += [
        {
            "request_id": "health",
            "kind": None,
            "turn_class": None,
            "path": "/health",
            "status_class": "ok",
            "effort": None,
            "budget": None,
        },
        _reply("title", "low", 1024, None, kind="other", turn="first", request_class="title"),
    ]
    _pair(root, b, e)
    result = _run(root)
    assert result["policy_mismatches"] == 0
    assert result["left_out"] == {"health": 1, "title": 1}
    assert result["classes_judged"] == 1
    assert result["classes_reduced"] == 1
    assert result["verdict"] == "PASS"
    assert devcheck.print_table(result)[0] == "LEFT-OUT health=1 title=1"


def test_a_main_or_compaction_request_at_the_wrong_level_or_budget_is_a_mismatch(tmp_path):
    root = _root(tmp_path)
    b = [_reply(f"b{i}", "high", None, 3000) for i in range(12)]
    e = [_reply(f"e{i}", "high", 2048, 50) for i in range(12)]
    e += [
        _reply("wrong-level", "low", 2048, 100),
        _reply("wrong-budget", "high", 1024, 100, kind="compaction", turn="compaction"),
    ]
    _pair(root, b, e)
    result = _run(root)
    assert result["policy_mismatches"] == 2
    assert result["verdict"] == "FAIL"


def test_a_class_whose_budget_binds_fewer_than_10_baseline_replies_is_descriptive(tmp_path):
    root = _root(tmp_path)
    b = [_reply(f"high{i}", "high", None, 3000) for i in range(9)]
    b += [_reply(f"low{i}", "high", None, 100) for i in range(3)]
    e = [_reply(f"e{i}", "high", 2048, 50) for i in range(12)]
    _pair(root, b, e)
    result = _run(root)
    row = next(row for row in result["classes"] if row["class"] == "success")
    assert row["above_budget_B"] == 9
    assert row["state"] == "descriptive"
    assert result["classes_judged"] == 0
    assert result["classes_insufficient"] == 2  # success and compaction
    assert result["verdict"] == "FAIL"


def test_a_binding_class_that_is_not_reduced_still_fails(tmp_path):
    root = _root(tmp_path)
    b = [_reply(f"b{i}", "high", None, 3000) for i in range(12)]
    e = [_reply(f"e{i}", "high", 2048, 4000) for i in range(12)]
    _pair(root, b, e)
    result = _run(root)
    row = next(row for row in result["classes"] if row["class"] == "success")
    assert row["above_budget_B"] == 12
    assert row["state"] == "judged"
    assert result["classes_judged"] == 1
    assert result["classes_reduced"] == 0
    assert result["verdict"] == "FAIL"

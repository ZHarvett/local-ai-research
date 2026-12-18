"""T-211 S3-S4: D32 shares, the DEVCHECK, the report and criteria B8-B14."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from smallbench.step2 import criteria, devcheck, report, shares

REPO = Path(__file__).resolve().parents[2]
MILESTONE = [f"t{i}" for i in range(6)]
TIERB = ["b0", "b1"]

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
budget = "none"

[classes.error]
level = "high"
budget = "none"

[classes.repeat]
level = "high"
budget = "none"

[classes.success]
level = "high"
budget = "none"

[classes.other]
level = "high"
budget = "none"
"""


def _with_arm_e_policy(arms: str, policy: str) -> str:
    """Point arm E at the fixture's policy, whatever arms.toml currently says."""
    lines = arms.splitlines(keepends=True)
    section = ""
    rewritten = False
    for index, line in enumerate(lines):
        header = re.fullmatch(r"\[[^\]]+\]", line.strip())
        if header:
            section = header.group()
        elif section == "[arms.E]" and re.match(r"\s*policy\s*=", line):
            lines[index] = f'policy = "{policy}"\n'
            rewritten = True
    if not rewritten:
        raise AssertionError("no policy line rewritten in [arms.E]")
    return "".join(lines)


def test_arm_e_policy_rewrite_fails_loudly():
    with pytest.raises(AssertionError, match=r"\[arms\.E\]"):
        _with_arm_e_policy('[arms.B]\npolicy = "x"\n', "y")


def _root(tmp_path: Path, *, status: str = "COMPLETE", cap: int = 20) -> Path:
    root = tmp_path / "repo"
    shutil.copytree(REPO / "configs/bench/step2", root / "configs/bench/step2")
    (root / "configs/bench/step2/budget.toml").write_text(FIXED_BUDGET, encoding="utf-8")
    (root / "effortctl/policies").mkdir(parents=True)
    (root / "effortctl/policies/test.toml").write_text(POLICY, encoding="utf-8")
    arms = (root / "configs/bench/step2/arms.toml").read_text(encoding="utf-8")
    arms = arms.replace('effort_field = ""', 'effort_field = "reasoning_effort"')
    arms = arms.replace('budget_field = ""', 'budget_field = "reasoning_budget"')
    arms = _with_arm_e_policy(arms, "effortctl/policies/test.toml")
    (root / "configs/bench/step2/arms.toml").write_text(arms, encoding="utf-8")
    data = root / "data/bench"
    for path in (
        "runs/s2-milestone",
        "runs/s2-tierb",
        "runs/s2-measured",
        "sets",
        "admission",
        "analysis",
        "cache/step2-series/s2-measured",
    ):
        (data / path).mkdir(parents=True, exist_ok=True)
    (data / "sets/milestone.json").write_text(
        json.dumps({"tasks": [{"id": t} for t in MILESTONE]}), encoding="utf-8"
    )
    (data / "sets/tierb.json").write_text(
        json.dumps({"tasks": [{"id": t} for t in TIERB]}), encoding="utf-8"
    )
    for campaign, tasks in (("s2-milestone", MILESTONE), ("s2-tierb", TIERB)):
        plan = {
            "campaign": campaign,
            "blocks": [
                {
                    "task": task,
                    "position": i,
                    "campaign": campaign,
                    "pilot": False,
                    "arm_order": [["B", 0], ["E", 0], ["E", 1], ["B", 1]],
                }
                for i, task in enumerate(tasks)
            ],
        }
        (data / f"runs/{campaign}/plan.json").write_text(json.dumps(plan), encoding="utf-8")
    (data / "runs/s2-measured/scope.json").write_text(
        json.dumps(
            {
                "campaign": "s2-measured",
                "cap_minutes": cap,
                "tierb_runs_per_arm": 2,
                "rule": "R26",
                "decision": None,
                "set_utc": "2026-12-09T00:00:00+00:00",
            }
        ),
        encoding="utf-8",
    )
    (data / "cache/step2-series/s2-measured/status.json").write_text(
        json.dumps({"status": status}), encoding="utf-8"
    )
    checks = {c: {"pass": True} for c in "abcdefg"}
    with (data / "admission/records.jsonl").open("w", encoding="utf-8") as handle:
        for task in MILESTONE:
            handle.write(json.dumps({"task": task, "verdict": "admitted", "checks": checks}) + "\n")
    checks_b = {c: {"pass": True} for c in "abcdefghi"}
    with (data / "admission/tierb-records.jsonl").open("w", encoding="utf-8") as handle:
        for task in TIERB:
            handle.write(
                json.dumps({"task": task, "verdict": "admitted", "checks": checks_b}) + "\n"
            )
    (data / "gpu-ledger-step2.jsonl").write_text(
        json.dumps(
            {
                "kind": "pilot",
                "op": "start",
                "id": "counted",
                "time": "2026-12-09T00:00:00+00:00",
                "reserve_minutes": 51,
            }
        )
        + "\n"
        + json.dumps(
            {
                "kind": "pilot",
                "op": "end",
                "id": "counted",
                "time": "2026-12-09T01:00:00+00:00",
                "seconds": 3600,
            }
        )
        + "\n"
        + json.dumps(
            {
                "kind": "recon",
                "op": "start",
                "id": "uncounted",
                "time": "2026-12-09T00:00:00+00:00",
                "reserve_minutes": 10,
            }
        )
        + "\n"
        + json.dumps(
            {
                "kind": "recon",
                "op": "end",
                "id": "uncounted",
                "time": "2026-12-09T00:10:00+00:00",
                "seconds": 600,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    return root


def _request(
    task,
    arm,
    index,
    tag,
    *,
    kind="main",
    turn="first",
    effort="high",
    budget=None,
    cache=0,
    status="ok",
    streamed=True,
    tokens=100,
):
    prompt_n = 100
    if streamed:
        deltas = {
            "t_first_reasoning_delta": 0.5,
            "t_first_non_reasoning_delta": 1.5,
            "t_last_delta": 2.0,
        }
    else:
        deltas = {
            "t_first_reasoning_delta": None,
            "t_first_non_reasoning_delta": None,
            "t_last_delta": None,
        }
    return {
        "request_id": f"{task}-{arm}-{index}-{tag}",
        "kind": kind,
        "turn_class": turn,
        "prompt_n": prompt_n,
        "cache_n": cache,
        "predicted_n": 50,
        "prompt_ms": 1000.0,
        "predicted_ms": 2000.0,
        **deltas,
        "effort": effort,
        "budget": budget,
        "status_class": status,
        "reasoning_tokens": tokens,
    }


def _record(
    task,
    arm,
    index,
    *,
    attempt=1,
    outcome="resolved",
    seconds=600.0,
    limit=None,
    outcome_infra=None,
    props=65536,
    requests=None,
):
    return {
        "task": task,
        "arm": arm,
        "index": index,
        "attempt": attempt,
        "outcome": outcome,
        "cap_minutes": 45,
        "limit_hit": limit,
        "agent_seconds": seconds,
        "server_seconds": seconds + 60.0,
        "props": {"n_ctx_slot": props},
        "turn_end_reason": {"kind": "completed"},
        "compaction_events": 0,
        "patch_bytes": 20,
        "eval": {"resolved": outcome == "resolved"},
        "cpu_outside_run": {"mean": 1.0, "p95": 2.0},
        "infra_kind": outcome_infra,
        "requests": requests if requests is not None else [_request(task, arm, index, "main")],
    }


def _write_records(root: Path, campaign: str, records) -> None:
    for record in records:
        name = f"{record['task']}__{record['arm']}__{record['index']}__a{record['attempt']}.json"
        (root / "data/bench/runs" / campaign / name).write_text(
            json.dumps(record), encoding="utf-8"
        )


def _campaign_records(tasks, *, resolved_rate=0.5, cap_fraction=0.25):
    records = []
    n = 0
    for task in tasks:
        for arm in ("B", "E"):
            for index in (0, 1):
                n += 1
                total = len(tasks) * 4
                capped = n <= int(cap_fraction * total)
                outcome = "unresolved" if capped else ("resolved" if n % 2 else "unresolved")
                records.append(
                    _record(
                        task,
                        arm,
                        index,
                        outcome=outcome,
                        seconds=2700.0 if capped else 600.0 + 50.0 * (n % 3),
                        limit="time-cap" if capped else None,
                        requests=[
                            _request(task, arm, index, "main", cache=0),
                            _request(task, arm, index, "main2", cache=50),
                            _request(task, arm, index, "compact", kind="compaction"),
                            _request(
                                task,
                                arm,
                                index,
                                "title",
                                kind="other",
                                streamed=False,
                            ),
                        ],
                    )
                )
    return records


def _both_campaigns(root: Path, **kwargs):
    args = {"aft_resamples": 40, "share_resamples": 200, "bootstrap_resamples": 200}
    args.update(kwargs)
    report.analyze_campaign("s2-milestone", root=root, data_root=root, **args)
    report.analyze_campaign("s2-tierb", root=root, data_root=root, **args)


def _good_root(tmp_path: Path) -> Path:
    root = _root(tmp_path)
    _write_records(root, "s2-milestone", _campaign_records(MILESTONE))
    _write_records(root, "s2-tierb", _campaign_records(TIERB, cap_fraction=0.25))
    return root


def test_report_renders_headline_guard_labels_and_exploratory_tables(tmp_path):
    root = _good_root(tmp_path)
    (root / "data/bench/cache/step2-series/s2-measured/status.json").write_text(
        json.dumps(
            {
                "status": "COMPLETE",
                "identity_entries": [
                    {
                        "index": 1,
                        "decision": "E-079",
                        "fields": ["effortctl_sha256"],
                        "values": {"effortctl_sha256": "abc123"},
                        "at_utc": "2026-12-13T22:19:09+00:00",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    _both_campaigns(root)
    text = (root / "reports/step2/s2-milestone.md").read_text(encoding="utf-8")
    assert "| 1 | E-079 | effortctl_sha256 | abc123 |" in text
    assert "effortctl changed agent time by" in text
    assert "Guard:" in text
    assert "Verdict:" in text
    assert "## Primary: agent-time ratio E / B" in text
    assert "## Guard: Δ = R_E − R_B" in text
    assert "### Secondary: agent-time ratio" not in text
    assert "pre-release tasks, contamination not excluded" in text
    assert "agent time capped at 20 min" in text
    assert "Pooled share of runs at the cap" in text
    assert "right-censored at the cap" in text
    assert "## Exploratory: shares of pooled agent time per arm" in text
    assert "cache-miss prefill" in text
    assert "compaction" in text
    assert "## Exploratory: pass rate by task creation month" in text
    assert "synthetic tasks created after both models' release" in (
        root / "reports/step2/s2-tierb.md"
    ).read_text(encoding="utf-8")
    analysis = json.loads(
        (root / "data/bench/analysis/s2-milestone.json").read_text(encoding="utf-8")
    )
    assert analysis["verdict"] in ("FASTER", "SLOWER", "NOT DETECTABLE")
    assert analysis["censoring"]["aft"]["resamples"] == 40
    assert analysis["comparison"]["variance"]["outcome"]["estimable"] is True


def test_report_is_refused_before_complete(tmp_path):
    root = _good_root(tmp_path)
    status = root / "data/bench/cache/step2-series/s2-measured/status.json"
    status.write_text(json.dumps({"status": "RUNNING"}), encoding="utf-8")
    with pytest.raises(ValueError, match="R34"):
        report.analyze_campaign(
            "s2-milestone",
            root=root,
            data_root=root,
            aft_resamples=10,
            share_resamples=10,
            bootstrap_resamples=20,
        )


def test_excluded_unit_and_context_overflow_are_reported(tmp_path):
    root = _root(tmp_path)
    records = _campaign_records(MILESTONE)
    records = [
        r for r in records if not (r["task"] == "t5" and r["arm"] == "B" and r["index"] == 0)
    ]
    records.append(
        _record("t5", "B", 0, attempt=1, outcome="infrastructure-error", outcome_infra="container")
    )
    records.append(
        _record("t5", "B", 0, attempt=2, outcome="infrastructure-error", outcome_infra="container")
    )
    records[0]["requests"][0]["status_class"] = "context_overflow"
    _write_records(root, "s2-milestone", records)
    _write_records(root, "s2-tierb", _campaign_records(TIERB))
    _both_campaigns(root)
    text = (root / "reports/step2/s2-milestone.md").read_text(encoding="utf-8")
    assert "| t5 | B | 0 | container | 2 |" in text
    assert "context_overflow" not in text  # a request class, not a report row


def test_criteria_b8_to_b14_pass_on_the_good_fixture(tmp_path):
    root = _good_root(tmp_path)
    _both_campaigns(root)
    for name in ("B8", "B9", "B10", "B11", "B12", "B13", "B14"):
        passed, reason = criteria.check(name, "s2-measured", root, data_root=root)
        assert passed, f"{name}: {reason}"


def test_b8_fails_with_an_incomplete_unit(tmp_path):
    root = _good_root(tmp_path)
    _both_campaigns(root)
    (root / "data/bench/runs/s2-milestone/t0__B__0__a1.json").unlink()
    passed, reason = criteria.check("B8", "s2-measured", root, data_root=root)
    assert not passed and "lack an effective result" in reason


def test_b9_fails_without_an_admission_record(tmp_path):
    root = _good_root(tmp_path)
    _both_campaigns(root)
    path = root / "data/bench/admission/tierb-records.jsonl"
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if "b0" not in line]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    passed, reason = criteria.check("B9", "s2-measured", root, data_root=root)
    assert not passed and "B:b0" in reason


def test_b9_fails_when_a_check_is_missing(tmp_path):
    root = _good_root(tmp_path)
    path = root / "data/bench/admission/tierb-records.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    for row in rows:
        if row["task"] == "b0":
            row["checks"] = {}
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    passed, reason = criteria.check("B9", "s2-measured", root, data_root=root)
    assert not passed and "B:b0" in reason


def test_b10_fails_on_the_wrong_context(tmp_path):
    root = _good_root(tmp_path)
    _both_campaigns(root)
    record = _record("t0", "B", 0, props=32768)
    _write_records(root, "s2-milestone", [record])
    passed, reason = criteria.check("B10", "s2-measured", root, data_root=root)
    assert not passed and "65536" in reason


def test_b11_fails_on_a_wrong_effort(tmp_path):
    root = _good_root(tmp_path)
    _both_campaigns(root)
    record = _record("t0", "B", 0, requests=[_request("t0", "B", 0, "x", effort="low")])
    _write_records(root, "s2-milestone", [record])
    passed, reason = criteria.check("B11", "s2-measured", root, data_root=root)
    assert not passed and "effort" in reason


def test_b12_fails_outside_the_window(tmp_path):
    root = _root(tmp_path)
    records = [
        _record(r["task"], r["arm"], r["index"], outcome="unresolved", seconds=600.0)
        for r in _campaign_records(MILESTONE)
    ]
    _write_records(root, "s2-milestone", records)
    _write_records(root, "s2-tierb", _campaign_records(TIERB))
    _both_campaigns(root)
    passed, reason = criteria.check("B12", "s2-measured", root, data_root=root)
    assert not passed and "outside the 20-80% window" in reason


def test_b13_fails_without_the_tier_b_analysis(tmp_path):
    root = _good_root(tmp_path)
    report.analyze_campaign(
        "s2-milestone",
        root=root,
        data_root=root,
        aft_resamples=10,
        share_resamples=10,
        bootstrap_resamples=50,
    )
    passed, reason = criteria.check("B13", "s2-measured", root, data_root=root)
    assert not passed and "s2-tierb analysis missing" in reason


def test_b14_fails_above_the_hard_cap(tmp_path):
    root = _good_root(tmp_path)
    _both_campaigns(root)
    ledger_path = root / "data/bench/gpu-ledger-step2.jsonl"
    with ledger_path.open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "kind": "milestone",
                    "op": "start",
                    "id": "big",
                    "time": "2026-12-09T02:00:00+00:00",
                    "reserve_minutes": 4800,
                }
            )
            + "\n"
        )
    passed, reason = criteria.check("B14", "s2-measured", root, data_root=root)
    assert not passed and "hard cap" in reason


def test_shares_line_and_non_server_time():
    record = _record(
        "t0",
        "B",
        0,
        requests=[
            {
                "request_id": "1",
                "kind": "main",
                "prompt_n": 100,
                "cache_n": 0,
                "predicted_n": 50,
                "prompt_ms": 1000.0,
                "predicted_ms": 3000.0,
                "t_first_reasoning_delta": 1.0,
                "t_first_non_reasoning_delta": 2.0,
                "t_last_delta": 3.0,
            },
            {
                "request_id": "2",
                "kind": "main",
                "prompt_n": 200,
                "cache_n": 50,
                "predicted_n": 50,
                "prompt_ms": 2000.0,
                "predicted_ms": 1000.0,
                "t_first_reasoning_delta": None,
                "t_first_non_reasoning_delta": None,
                "t_last_delta": None,
            },
            {
                "request_id": "3",
                "kind": "compaction",
                "prompt_n": 100,
                "cache_n": 0,
                "predicted_n": 10,
                "prompt_ms": 500.0,
                "predicted_ms": 500.0,
                "t_first_reasoning_delta": None,
                "t_first_non_reasoning_delta": None,
                "t_last_delta": None,
            },
            {
                "request_id": "4",
                "kind": "other",
                "prompt_n": 10,
                "cache_n": 0,
                "predicted_n": 10,
                "prompt_ms": 100.0,
                "predicted_ms": 100.0,
                "t_first_reasoning_delta": None,
                "t_first_non_reasoning_delta": None,
                "t_last_delta": None,
            },
        ],
    )
    record["agent_seconds"] = 100.0
    result = shares.compute([record])
    seconds = result["seconds"]
    assert seconds["reasoning"] == pytest.approx(1.0)
    assert seconds["output"] == pytest.approx(3.0)
    assert seconds["cache_miss_prefill"] == pytest.approx(2.0)
    assert seconds["other_prefill"] == pytest.approx(1.0)
    assert seconds["compaction"] == pytest.approx(1.2)
    assert seconds["non_server"] == pytest.approx(91.8)
    assert sum(result["shares_percent"].values()) == pytest.approx(100.0)
    assert shares.print_line(result) == (
        "SHARES reasoning=1.0 output=3.0 cache_miss_prefill=2.0 other_prefill=1.0 "
        "compaction=1.2 non_server=91.8 verdict=ESCALATE"
    )


def test_shares_keep_when_reasoning_dominates():
    record = _record(
        "t0",
        "B",
        0,
        requests=[
            {
                "request_id": "1",
                "kind": "main",
                "prompt_n": 100,
                "cache_n": 0,
                "predicted_n": 50,
                "prompt_ms": 2000.0,
                "predicted_ms": 30000.0,
                "t_first_reasoning_delta": 1.0,
                "t_first_non_reasoning_delta": 20.0,
                "t_last_delta": 20.0,
            }
        ],
    )
    record["agent_seconds"] = 40.0
    result = shares.compute([record])
    assert result["shares_percent"]["reasoning"] >= 15.0
    assert result["verdict"] == "KEEP"


DEV_POLICY = """\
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
level = "low"
budget = 2048

[classes.error]
level = "high"
budget = "none"

[classes.repeat]
level = "low"
budget = 1024

[classes.success]
level = "high"
budget = 2048

[classes.other]
level = "high"
budget = "none"
"""


def _dev_request(name, turn, effort, budget, tokens):
    return {
        "request_id": name,
        "kind": "main",
        "turn_class": turn,
        "status_class": "ok",
        "effort": effort,
        "budget": budget,
        "reasoning_tokens": tokens,
    }


def _dev_record(series, arm, requests, *, outcome="resolved", seconds=600.0):
    return {
        "task": f"{series}-task",
        "arm": arm,
        "index": 0,
        "attempt": 1,
        "outcome": outcome,
        "agent_seconds": seconds,
        "turn_end_reason": {"kind": "completed"},
        "infra_kind": None,
        "requests": requests,
    }


def _dev_root(tmp_path: Path, policy_text: str = DEV_POLICY) -> Path:
    root = tmp_path / "repo"
    shutil.copytree(REPO / "configs/bench/step2", root / "configs/bench/step2")
    (root / "effortctl/policies").mkdir(parents=True)
    (root / "effortctl/policies/dev.toml").write_text(policy_text, encoding="utf-8")
    arms = (root / "configs/bench/step2/arms.toml").read_text(encoding="utf-8")
    arms = arms.replace('effort_field = ""', 'effort_field = "reasoning_effort"')
    arms = arms.replace('budget_field = ""', 'budget_field = "reasoning_budget"')
    arms = _with_arm_e_policy(arms, "effortctl/policies/dev.toml")
    (root / "configs/bench/step2/arms.toml").write_text(arms, encoding="utf-8")
    for series in ("s2-devsmoke", "s2-devpolicy"):
        (root / "data/bench/runs" / series).mkdir(parents=True)
    return root


def _dev_pair(root: Path, *, b_requests, e_requests):
    _write_records(root, "s2-devsmoke", [_dev_record("s2-devsmoke", "B", b_requests)])
    _write_records(root, "s2-devpolicy", [_dev_record("s2-devpolicy", "E", e_requests)])


def _class_requests(count, turn, effort, budget, tokens):
    return [_dev_request(f"{turn}-{i}", turn, effort, budget, tokens) for i in range(count)]


def test_devcheck_pass_line_and_limited_class_with_a_budget_at_the_b_level(tmp_path):
    root = _dev_root(tmp_path)
    b = (
        _class_requests(12, "compaction", "high", None, 5000)
        + _class_requests(10, "repeat", "high", None, 5000)
        + _class_requests(12, "success", "high", None, 5000)
    )
    e = (
        _class_requests(12, "compaction", "low", 2048, 50)
        + _class_requests(10, "repeat", "low", 1024, 50)
        + _class_requests(12, "success", "high", 2048, 50)
    )
    _dev_pair(root, b_requests=b, e_requests=e)
    result = devcheck.compute("s2-devsmoke", "s2-devpolicy", root=root, data_root=root)
    assert result["classes_judged"] == 3
    assert result["classes_reduced"] == 3
    assert result["classes_insufficient"] == 0
    line = devcheck.print_line(result)
    assert re.match(
        r"^DEVCHECK config_errors=0 policy_mismatches=0 classes_reduced=3/3 "
        r"classes_insufficient=0 limit_replies_B=0 limit_replies_E=0 solved_B=1 "
        r"solved_E=1 time_ratio=1\.000 verdict=PASS$",
        line,
    )


def test_devcheck_insufficient_class_is_left_out_of_m(tmp_path):
    root = _dev_root(tmp_path)
    b = (
        _class_requests(12, "compaction", "high", None, 5000)
        + _class_requests(4, "repeat", "high", None, 5000)
        + _class_requests(12, "success", "high", None, 5000)
    )
    e = (
        _class_requests(12, "compaction", "low", 2048, 50)
        + _class_requests(4, "repeat", "low", 1024, 50)
        + _class_requests(12, "success", "high", 2048, 50)
    )
    _dev_pair(root, b_requests=b, e_requests=e)
    result = devcheck.compute("s2-devsmoke", "s2-devpolicy", root=root, data_root=root)
    assert result["classes_judged"] == 2
    assert result["classes_reduced"] == 2
    assert result["classes_insufficient"] == 1
    assert "classes_reduced=2/2 classes_insufficient=1" in devcheck.print_line(result)


def test_devcheck_m_zero_fails(tmp_path):
    root = _dev_root(
        tmp_path,
        policy_text=DEV_POLICY.replace('level = "low"', 'level = "high"')
        .replace("budget = 2048", 'budget = "none"')
        .replace("budget = 1024", 'budget = "none"'),
    )
    _dev_pair(
        root,
        b_requests=_class_requests(12, "compaction", "high", None, 100),
        e_requests=_class_requests(12, "compaction", "high", None, 100),
    )
    result = devcheck.compute("s2-devsmoke", "s2-devpolicy", root=root, data_root=root)
    assert result["classes_judged"] == 0
    assert result["verdict"] == "FAIL"
    assert "classes_reduced=0/0" in devcheck.print_line(result)


def test_devcheck_policy_mismatch_fails(tmp_path):
    root = _dev_root(tmp_path)
    b = _class_requests(12, "compaction", "high", None, 100)
    e = _class_requests(12, "compaction", "high", None, 50)
    _dev_pair(root, b_requests=b, e_requests=e)
    result = devcheck.compute("s2-devsmoke", "s2-devpolicy", root=root, data_root=root)
    assert result["policy_mismatches"] == 12
    assert result["verdict"] == "FAIL"


def test_devcheck_reclassifies_an_old_record_from_its_proxy_log(tmp_path):
    # A limited "other" class: the old record calls compactions "other" main replies, which
    # would wrongly judge the class; the classifier moves them out of the main-reply count.
    policy = DEV_POLICY.replace(
        '[classes.other]\nlevel = "high"\nbudget = "none"',
        '[classes.other]\nlevel = "high"\nbudget = 4096',
    )
    root = _dev_root(tmp_path, policy_text=policy)
    b = _class_requests(12, "other", "high", None, 100)  # the old purpose-field class
    e = _class_requests(12, "other", "high", 4096, 50)
    b_rec = _dev_record("s2-devsmoke", "B", b)
    b_rec["campaign"] = "s2-devsmoke"
    _write_records(root, "s2-devsmoke", [b_rec])
    _write_records(root, "s2-devpolicy", [_dev_record("s2-devpolicy", "E", e)])
    transcript = (
        root / "data/bench/transcripts/s2-devsmoke" / "s2-devsmoke-task__B__0__a1.proxy.jsonl"
    )
    transcript.parent.mkdir(parents=True)
    prompt = "You are now acting as a compaction engine for this AI coding assistant. Condense"
    transcript.write_text(
        "\n".join(
            json.dumps(
                {
                    "request_id": r["request_id"],
                    "request_body": {
                        "messages": [
                            {"role": "developer", "content": "system"},
                            {"role": "assistant", "content": "reply"},
                            {"role": "user", "content": prompt},
                        ]
                    },
                }
            )
            for r in b
        )
        + "\n",
        encoding="utf-8",
    )
    result = devcheck.compute("s2-devsmoke", "s2-devpolicy", root=root, data_root=root)
    assert result["classes_judged"] == 0
    assert result["classes_insufficient"] == 4
    assert result["verdict"] == "FAIL"


def test_devcheck_per_task_table_is_descriptive_and_in_the_json(tmp_path):
    root = _dev_root(tmp_path)
    b = [
        {
            **_dev_request("b-main", "success", "high", None, 100),
            "request_class": "main",
            "prompt_n": 1000,
            "cache_n": 200,
            "predicted_n": 50,
        },
        {
            **_dev_request("b-compaction", "compaction", "high", None, 8192),
            "kind": "compaction",
            "request_class": "compaction",
            "prompt_n": 30000,
            "cache_n": 15000,
            "predicted_n": 8192,
        },
        {
            **_dev_request("b-title", "first", "high", None, 10),
            "kind": "other",
            "request_class": "title",
            "prompt_n": 500,
            "cache_n": 0,
            "predicted_n": 6,
        },
    ]
    e = [
        {
            **_dev_request("e-main", "success", "high", 2048, 50),
            "request_class": "main",
            "prompt_n": 500,
            "cache_n": 100,
            "predicted_n": 25,
        },
        {
            **_dev_request("e-compaction", "compaction", "low", 2048, 4096),
            "kind": "compaction",
            "request_class": "compaction",
            "prompt_n": 15000,
            "cache_n": 7500,
            "predicted_n": 4096,
        },
        {
            **_dev_request("e-title", "first", "high", None, 5),
            "kind": "other",
            "request_class": "title",
            "prompt_n": 250,
            "cache_n": 0,
            "predicted_n": 3,
        },
    ]
    b_rec = _dev_record("s2-devsmoke", "B", b)
    b_rec["task"] = "dev-task"
    e_rec = _dev_record("s2-devpolicy", "E", e)
    e_rec["task"] = "dev-task"
    _write_records(root, "s2-devsmoke", [b_rec])
    _write_records(root, "s2-devpolicy", [e_rec])

    result = devcheck.compute("s2-devsmoke", "s2-devpolicy", root=root, data_root=root)
    table = result["per_task"]
    assert table["total_B"] == {
        "main": 1,
        "compaction": 1,
        "title": 1,
        "reasoning_tokens": 8302,
        "output_tokens": 8248,
        "prompt_n": 31500,
        "cache_n": 15200,
        "total_tokens": 39748,
    }
    assert table["ratio_E_over_B"] == {
        "main": 1.0,
        "compaction": 1.0,
        "title": 1.0,
        "reasoning_tokens": 0.5,
        "output_tokens": 0.5,
        "prompt_n": 0.5,
        "cache_n": 0.5,
        "total_tokens": 0.5,
    }
    assert table["ratios_by_task"][0]["task"] == "dev-task"
    lines = devcheck.print_table(result)
    assert lines[0] == "LEFT-OUT title=1"
    assert lines[1] == (
        "PER-TASK B task=dev-task main=1 compaction=1 title=1 reasoning_tokens=8302 "
        "output_tokens=8248 prompt_n=31500 cache_n=15200 total_tokens=39748"
    )
    assert lines[2].startswith("PER-TASK E task=dev-task ")
    assert any(
        line.startswith("PER-TASK TOTAL B main=1 compaction=1 title=1 reasoning_tokens=8302 ")
        for line in lines
    )
    assert any(line.startswith("PER-TASK RATIO E/B total ") for line in lines)
    assert any(line.startswith("PER-TASK RATIO E/B task=dev-task ") for line in lines)


def test_devcheck_per_task_falls_back_to_kind_without_a_log(tmp_path):
    root = _dev_root(tmp_path)
    _dev_pair(
        root,
        b_requests=[_dev_request("m", "success", "high", None, 100)],
        e_requests=[_dev_request("m", "success", "high", 2048, 50)],
    )
    result = devcheck.compute("s2-devsmoke", "s2-devpolicy", root=root, data_root=root)
    total_b = result["per_task"]["total_B"]
    assert total_b["main"] == 1
    assert total_b["compaction"] == 0
    assert total_b["title"] == 0
    assert total_b["reasoning_tokens"] == 100


def test_tier_b_one_run_per_arm_borrows_tier_a_variances(tmp_path):
    root = _good_root(tmp_path)
    scope_path = root / "data/bench/runs/s2-measured/scope.json"
    scope = json.loads(scope_path.read_text(encoding="utf-8"))
    scope["tierb_runs_per_arm"] = 1
    scope_path.write_text(json.dumps(scope), encoding="utf-8")
    report.analyze_campaign(
        "s2-milestone",
        root=root,
        data_root=root,
        aft_resamples=20,
        share_resamples=50,
        bootstrap_resamples=100,
    )
    tierb = report.analyze_campaign(
        "s2-tierb",
        root=root,
        data_root=root,
        aft_resamples=20,
        share_resamples=50,
        bootstrap_resamples=100,
    )
    variance = tierb["comparison"]["variance"]
    assert variance["borrowed"] == "within-task variances borrowed from Tier A"
    assert variance["outcome"]["estimable"] is True
    assert tierb["secondary"] is True
    assert "Secondary result (Tier B)." in (root / "reports/step2/s2-tierb.md").read_text(
        encoding="utf-8"
    )
    passed, reason = criteria.check("B13", "s2-measured", root, data_root=root)
    assert passed, reason


def test_report_filters_to_the_reduced_scope_and_names_the_decision(tmp_path):
    root = _good_root(tmp_path)
    reduced = {
        "campaign": "s2-measured",
        "decision": "E-099",
        "blocks": {"s2-milestone": ["t0", "t1", "t2"], "s2-tierb": ["b0", "b1"]},
        "set_utc": "2026-12-09T00:00:00+00:00",
    }
    (root / "data/bench/runs/s2-measured/scope-reduced.json").write_text(
        json.dumps(reduced), encoding="utf-8"
    )
    _both_campaigns(root)
    analysis = json.loads(
        (root / "data/bench/analysis/s2-milestone.json").read_text(encoding="utf-8")
    )
    assert analysis["comparison"]["n_included"] == 3
    assert analysis["scope_reduced_decision"] == "E-099"
    text = (root / "reports/step2/s2-milestone.md").read_text(encoding="utf-8")
    assert "reduced by decision E-099" in text


def test_b12_flags_arm_e_outside_the_window(tmp_path):
    root = _root(tmp_path)
    records = []
    for record in _campaign_records(MILESTONE):
        record = dict(record)
        if record["arm"] == "E":
            record["outcome"] = "unresolved"
            record["eval"] = {"resolved": False}
        records.append(record)
    _write_records(root, "s2-milestone", records)
    _write_records(root, "s2-tierb", _campaign_records(TIERB))
    _both_campaigns(root)
    text = (root / "reports/step2/s2-milestone.md").read_text(encoding="utf-8")
    assert "B12 flag: arm E's resolved rate" in text
    passed, reason = criteria.check("B12", "s2-measured", root, data_root=root)
    assert passed and "arm E's resolved rate" in reason and "outside 20-80%" in reason


def test_report_includes_infra_attempts_and_r9_extras(tmp_path):
    root = _root(tmp_path)
    records = _campaign_records(MILESTONE)
    records[0]["dsh_usages"] = [
        {"inputTokens": 100, "outputTokens": 50},
        {"inputTokens": 120, "outputTokens": 60},
    ]
    records[0]["max_context_tokens"] = 60000
    records[0]["telemetry"] = {
        "peak_vram_mib": 15000,
        "majflt_growth": 2,
        "vmswap_growth_kib": 0,
        "pswpin_growth": 0,
    }
    records.append(
        _record("t5", "B", 1, attempt=2, outcome="infrastructure-error", outcome_infra="container")
    )
    _write_records(root, "s2-milestone", records)
    _write_records(root, "s2-tierb", _campaign_records(TIERB))
    _both_campaigns(root)
    text = (root / "reports/step2/s2-milestone.md").read_text(encoding="utf-8")
    assert "## Infrastructure-error attempts" in text
    assert "Count: 1;" in text
    assert "server time:" in text
    assert "## Exploratory: R9 extras" in text
    assert "new tok/turn" in text
    assert "near-65536 share" in text
    assert "| 60000 |" in text
    assert "| 15000 |" in text


def test_generated_reports_pass_check_doc_numbers(tmp_path):
    root = _good_root(tmp_path)
    _both_campaigns(root)
    for rel in (
        "src/smallbench/step2/report.py",
        "src/smallbench/step2/stats.py",
        "src/smallbench/step2/censoring.py",
        "src/smallbench/step2/shares.py",
    ):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    for campaign in ("s2-milestone", "s2-tierb"):
        doc = root / "reports/step2" / f"{campaign}.md"
        proc = subprocess.run(
            [sys.executable, str(REPO / "tools/check_doc_numbers.py"), str(doc)],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr

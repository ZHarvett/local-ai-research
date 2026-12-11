"""T-211 S2: R26's cap rule, margin, Tier B rule, pause checks and blinding."""

from __future__ import annotations

import copy

import pytest

from smallbench.step2 import pilot

PILOT_TASKS = [f"t{i}" for i in range(8)]
MILESTONE = 54
TIERB = 15


def _record(
    task,
    arm,
    index,
    *,
    seconds=600.0,
    outcome="resolved",
    limit=None,
    turn=None,
    status_class="ok",
    attempt=1,
):
    return {
        "task": task,
        "arm": arm,
        "index": index,
        "attempt": attempt,
        "outcome": outcome,
        "agent_seconds": seconds,
        "cap_minutes": 45,
        "server_seconds": seconds + 60.0,
        "limit_hit": limit,
        "turn_end_reason": turn if turn is not None else {"kind": "completed"},
        "compaction_events": 0,
        "patch_bytes": 20,
        "eval": {"resolved": outcome == "resolved"},
        "infra_kind": "container" if outcome == "infrastructure-error" else None,
        "requests": [
            {
                "request_id": f"{task}-{arm}-{index}-{attempt}",
                "kind": "main",
                "turn_class": "first",
                "status_class": status_class,
            }
        ],
    }


def _base(times=None):
    """32 valid runs, 8 complete blocks, half resolved, all under 20 minutes."""
    records = []
    n = 0
    for task in PILOT_TASKS:
        for arm in ("B", "E"):
            for index in (0, 1):
                seconds = times[n] if times else 600.0 + 100.0 * (n % 2)
                n += 1
                records.append(
                    _record(
                        task,
                        arm,
                        index,
                        seconds=seconds,
                        outcome="resolved" if n % 2 else "unresolved",
                    )
                )
    return records


def _analyze(records, **kwargs):
    params = {
        "pilot_tasks": PILOT_TASKS,
        "all_milestone": MILESTONE,
        "n_tierb": TIERB,
        "ledger_hours": 10.0,
        "overhead_minutes": 6.0,
    }
    params.update(kwargs)
    return pilot.analyze(records, **params)


def test_base_case_sets_with_no_reasons_and_the_printed_line():
    result = _analyze(_base())
    assert result["verdict"] == "SET"
    assert result["reasons"] == []
    assert result["valid_runs"] == 32
    assert result["completed_blocks"] == 8
    assert result["cap_minutes"] == 20
    assert pilot.print_line(result) == ("PILOT-RULE SET cap=20 tierb_runs_per_arm=2 reasons=-")


def test_cap_rule_uses_the_valid_run_denominator():
    times = [1500.0] * 7 + [2000.0] * 3 + [600.0] * 22
    result = _analyze(_base(times))
    assert result["per_cap"]["20"]["exceed_share"] == pytest.approx(10 / 32)
    assert result["per_cap"]["30"]["exceed_share"] == pytest.approx(3 / 32)
    assert result["cap_minutes"] == 30


def test_a_run_stopped_at_45_exceeds_every_candidate():
    records = [
        _record("t0", "B", 0, seconds=2700.0, limit="time-cap", outcome="unresolved"),
    ]
    result = _analyze(records)
    for cap in ("20", "30", "45"):
        assert result["per_cap"][cap]["exceed_share"] == 1.0
    assert result["cap_minutes"] == 45


def test_margin_and_pause_threshold_follow_r25():
    result = _analyze(_base())
    block_hours = result["per_cap"]["20"]["block_hours"]
    assert result["margin_hours"] == pytest.approx(4.0 * (20 + 6) / 60.0 - block_hours)
    assert result["pause_threshold_hours"] == pytest.approx(80.0 - result["margin_hours"])


def test_tier_b_rule_uses_65_0_as_an_inclusive_boundary():
    # 61 block-hours: (54 - 8) + 15 at 2 runs per arm; block hours = 4 x (t + 60) / 3600
    exact = 65.0 * 3600.0 / (4.0 * 61.0) - 60.0
    result = _analyze(_base([exact] * 32), ledger_hours=0.0)
    block_hours = result["per_cap"]["20"]["block_hours"]
    assert block_hours == pytest.approx(65.0 / 61.0)
    assert result["per_cap"]["20"]["projected_total_tierb2"] == pytest.approx(65.0)
    assert result["tierb_runs_per_arm"] == 2
    just_over = _analyze(_base([960.0] * 32), ledger_hours=0.0)
    assert just_over["per_cap"]["20"]["projected_total_tierb2"] > 65.0
    assert just_over["tierb_runs_per_arm"] == 1


def test_pause_fewer_than_24_valid_runs():
    records = [r for r in _base() if r["task"] in PILOT_TASKS[:5]]
    result = _analyze(records)
    assert result["valid_runs"] == 20
    assert "few-valid-runs" in result["reasons"]
    assert result["verdict"] == "PAUSE"


def test_pause_quality_gate_below_25_percent():
    records = [dict(r, outcome="unresolved") for r in _base()]
    result = _analyze(records)
    assert result["pass_rate_pilot_cap"] == 0.0
    assert "quality-gate" in result["reasons"]


def test_pause_quality_gate_above_80_percent():
    records = [dict(r, outcome="resolved") for r in _base()]
    result = _analyze(records)
    assert result["pass_rate_pilot_cap"] == 1.0
    assert "quality-gate" in result["reasons"]
    assert result["verdict"] == "PAUSE"


def test_pause_projection_above_threshold_even_at_one_run_per_arm():
    result = _analyze(_base(), ledger_hours=90.0)
    assert result["reasons"] == ["projected-above-threshold"]
    assert result["tierb_runs_per_arm"] == 1


def test_pause_configuration_error():
    records = copy.deepcopy(_base())
    records[0]["requests"][0]["status_class"] = "configuration_error"
    result = _analyze(records)
    assert "configuration-error" in result["reasons"]


def test_pause_more_than_ten_percent_limit_replies():
    records = copy.deepcopy(_base())
    for record in records[:4]:
        record["turn_end_reason"] = {"kind": "max-tokens"}
    result = _analyze(records)
    assert "limit-replies" in result["reasons"]


def test_pause_more_than_five_percent_excluded_units():
    records = [
        r
        for r in _base()
        if not (r["task"] in ("t0", "t1") and r["arm"] == "B" and r["index"] == 0)
    ]
    for task in ("t0", "t1"):
        for attempt in (1, 2):
            records.append(
                _record(
                    task,
                    "B",
                    0,
                    outcome="infrastructure-error",
                    attempt=attempt,
                )
            )
    result = _analyze(records)
    assert result["excluded_units"] == 2
    assert "excluded-units" in result["reasons"]


def test_blinding_arm_labels_do_not_change_either_output():
    records = _base()
    flipped = [dict(r, arm=("E" if r["arm"] == "B" else "B")) for r in records]
    first = _analyze(records)
    second = _analyze(flipped)
    first.pop("generated_utc")
    second.pop("generated_utc")
    assert first == second
    assert pilot.render_doc(first) == pilot.render_doc(second)
    assert "arms" not in first
    document = pilot.render_doc(first).lower()
    assert "arm b" not in document and "arm e" not in document


def test_diagnostic_categories_and_per_run_summary():
    records = copy.deepcopy(_base())
    records[0]["outcome"] = "resolved"
    records[1]["outcome"] = "unresolved"
    records[1]["eval"] = {"skipped": "empty patch (R8: unresolved)"}
    records[2]["limit_hit"] = "time-cap"
    records[3]["limit_hit"] = "request-cap"
    records[4]["turn_end_reason"] = {"kind": "max-tokens"}
    result = _analyze(records)
    diagnostic = result["diagnostic"]
    assert diagnostic["time cap"] >= 1
    assert diagnostic["request cap"] >= 1
    assert diagnostic["reply at the response limit ended the run"] >= 1
    assert diagnostic["empty patch"] >= 1
    assert result["per_run"]["compaction_events"]["median"] == 0.0
    assert result["per_run"]["limit_replies"]["max"] == 1

"""T-110 S3: the D13 pilot analysis — recommendation, projection, blinding."""

from __future__ import annotations

import json
import math

import pytest

from smallbench import pilot


def mk(task, arm, index, outcome, agent_s, *, server_s=None, attempt=1, limit_hit=None):
    return {
        "task": task,
        "arm": arm,
        "index": index,
        "attempt": attempt,
        "outcome": outcome,
        "agent_seconds": agent_s,
        "server_seconds": (agent_s + 120.0)
        if server_s is None and agent_s is not None
        else server_s,
        "cap_minutes": 45,
        "limit_hit": limit_hit,
        "infra_kind": "container" if outcome == "infrastructure-error" else None,
    }


def block(task, outcomes_times):
    """One complete 4-unit block: outcomes_times is a list of 4 (outcome, agent_s)."""
    units = [("S", 0), ("S", 1), ("T", 0), ("T", 1)]
    return [mk(task, a, i, o, t) for (a, i), (o, t) in zip(units, outcomes_times, strict=True)]


ORDER = [f"t{i}" for i in range(60)]


def analyze(records, **kw):
    defaults = dict(milestone_order=ORDER, ledger_hours=10.0, n_milestone=60)
    defaults.update(kw)
    return pilot.analyze_pilot(records, **defaults)


def test_recommendation_rule_and_its_denominator():
    # 10 resolved (K=10): 8 at 15 min, 2 at 25 min; 2 unresolved. Denominator is K, not V=12.
    times = [("resolved", 900.0)] * 8 + [("resolved", 1500.0)] * 2 + [("unresolved", 2700.0)] * 2
    recs = []
    for j in range(3):
        recs += block(f"t{j}", times[j * 4 : j * 4 + 4])
    a = analyze(recs)
    assert a["resolved_within_pilot_cap"] == 10
    assert a["valid_runs"] == 12
    # c=20: 8/10=80% <90%; c=30: 10/10=100% >=90% -> recommend 30
    assert a["recommendation"] == {"status": "recommend", "cap_minutes": 30}


def test_inconclusive_when_k_below_10():
    times = [("resolved", 900.0)] * 9 + [("unresolved", 2700.0)] * 3
    recs = []
    for j in range(3):
        recs += block(f"t{j}", times[j * 4 : j * 4 + 4])
    a = analyze(recs)
    assert a["resolved_within_pilot_cap"] == 9
    assert a["recommendation"] == {"status": "inconclusive", "cap_minutes": None}


def test_projected_block_hours_and_unchanged_ledger():
    # one complete block, all 4 runs agent 600 s, non-agent 120 s each
    recs = block("t0", [("resolved", 600.0)] * 4)
    a = analyze(recs, ledger_hours=10.0)
    assert a["ledger_hours"] == 10.0  # re-scoring never lowers the ledger's actual hours
    assert a["mean_non_agent_seconds"] == pytest.approx(120.0)
    o20 = next(o for o in a["options"] if o["cap_minutes"] == 20)
    # mean min(600, 1200) = 600; block hours = 4 * (120 + 600) / 3600 = 0.8
    assert o20["projected_block_hours"] == pytest.approx(0.8)
    assert o20["resolved_rate"] == pytest.approx(1.0)


def test_n_c_formula():
    recs = block("t0", [("resolved", 600.0)] * 4)
    a = analyze(recs, ledger_hours=10.0, n_milestone=60)
    assert a["completed_blocks"] == 1
    o20 = next(o for o in a["options"] if o["cap_minutes"] == 20)
    # N_c = min(60, 1 + floor((45 - 10) / 0.8)) = min(60, 1 + 43) = 44
    assert o20["projected_n_tasks"] == 44
    # E-021 (reading b): the projected total covers the full admitted set, not just N_c
    assert o20["projected_total_hours"] == pytest.approx(10.0 + (60 - 1) * 0.8)


def test_soft_target_question_for_full_set_over_45():
    recs = block("t0", [("resolved", 600.0)] * 4)
    a = analyze(recs, ledger_hours=10.0, n_milestone=60)
    o20 = next(o for o in a["options"] if o["cap_minutes"] == 20)
    # full admitted set: 10 + (60 - 1) * 0.8 = 57.2 > 45 -> the question must be asked
    assert o20["projected_total_hours"] == pytest.approx(57.2)
    assert o20["exceeds_soft_target"] is True
    doc = pilot.render_doc(a)
    assert "may the soft target be exceeded" in doc
    # a scope that fits under 45 asks nothing
    small = analyze(recs, ledger_hours=10.0, n_milestone=2)
    assert all(not o["exceeds_soft_target"] for o in small["options"])
    assert "may the soft target be exceeded" not in pilot.render_doc(small)


def test_assumed_variance_illustration_and_label():
    recs = block("t0", [("resolved", 600.0)] * 4)
    a = analyze(recs, ledger_hours=10.0, n_milestone=60)
    o20 = next(o for o in a["options"] if o["cap_minutes"] == 20)
    n_c = o20["projected_n_tasks"]
    assert o20["assumed_sdd"] == pytest.approx(2.80 * 0.30 / math.sqrt(n_c))
    assert o20["assumed_ratio"] == pytest.approx(math.exp(2.80 * 0.50 / math.sqrt(n_c)))
    doc = pilot.render_doc(a)
    assert "assumption, not measured" in doc


def test_flag_outside_measurable_range():
    all_unres = analyze(block("t0", [("unresolved", 600.0)] * 4))
    assert all_unres["outside_measurable_range"] is True  # K=0 <= 1
    all_res = analyze(block("t0", [("resolved", 600.0)] * 4))
    assert all_res["outside_measurable_range"] is True  # K=V, all but 0 resolved
    mixed = analyze(block("t0", [("resolved", 600.0)] * 2 + [("unresolved", 600.0)] * 2))
    assert mixed["outside_measurable_range"] is False  # K=2, V=4


def test_no_per_arm_figure_in_either_output():
    recs = block(
        "t0",
        [("resolved", 600.0), ("unresolved", 900.0), ("resolved", 1200.0), ("unresolved", 1500.0)],
    )
    a = analyze(recs)
    blob = json.dumps(a)
    assert '"arms"' not in blob and "delta" not in blob and "R_S" not in blob and "R_T" not in blob
    doc = pilot.render_doc(a)
    assert "arm S" not in doc and "arm T" not in doc and "Δ" not in doc


def test_outputs_identical_when_arm_labels_shuffled_within_each_task():
    recs = []
    for j in range(3):
        recs += block(
            f"t{j}",
            [
                ("resolved", 600.0 + j * 100),
                ("unresolved", 900.0),
                ("resolved", 1200.0),
                ("unresolved", 1500.0 + j * 50),
            ],
        )
    a = analyze(recs)
    flipped = [dict(r, arm=("T" if r["arm"] == "S" else "S")) for r in recs]
    b = analyze(flipped)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert pilot.render_doc(a) == pilot.render_doc(b)


def test_infrastructure_attempts_excluded_from_pool_but_counted_in_non_agent():
    # unit (S,0): infra attempt 1 (server 300 s, no agent) then valid attempt 2 (agent 600 s)
    recs = [
        mk("t0", "S", 0, "infrastructure-error", None, server_s=300.0, attempt=1),
        mk("t0", "S", 0, "resolved", 600.0, attempt=2),
        mk("t0", "S", 1, "resolved", 600.0),
        mk("t0", "T", 0, "resolved", 600.0),
        mk("t0", "T", 1, "resolved", 600.0),
    ]
    a = analyze(recs)
    assert a["valid_runs"] == 4  # the infra attempt is not a run
    # non-agent over all 5 attempts: infra 300, the re-run 120, three others 120 each
    assert a["mean_non_agent_seconds"] == pytest.approx((300.0 + 120.0 * 4) / 5)


def test_rescored_rate_and_share_at_cap():
    # 4 resolved: agent 600, 1500, 2000, 2700 s -> at c=20 (1200 s) only 600 stays resolved
    recs = block(
        "t0",
        [("resolved", 600.0), ("resolved", 1500.0), ("resolved", 2000.0), ("resolved", 2700.0)],
    )
    a = analyze(recs)
    o20 = next(o for o in a["options"] if o["cap_minutes"] == 20)
    assert o20["resolved_rate"] == pytest.approx(0.25)
    # share at cap: runs with t >= 1200 -> 3 of 4
    assert o20["share_at_cap"] == pytest.approx(0.75)
    assert o20["resolved_time_distribution_minutes"]["n"] == 1

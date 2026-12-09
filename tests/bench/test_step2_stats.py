"""T-211 S1: R20's statistics on arms B and E, the headline, verdict and guard."""

from __future__ import annotations

import pytest

from smallbench.step2 import stats


def _tasks(times_b, times_e, resolved=0.5):
    """One task per index with the given times; resolved alternates at ``resolved``."""
    tasks = {}
    for i, (tb, te) in enumerate(zip(times_b, times_e, strict=True)):
        tasks[f"t{i}"] = {
            "B": [{"resolved": (i + k) % 2 == 0, "t": tb} for k in range(2)],
            "E": [{"resolved": (i + k) % 2 == 0, "t": te} for k in range(2)],
        }
    return tasks


def test_identical_arms_ratio_is_exactly_one_and_delta_zero():
    tasks = _tasks([600.0] * 6, [600.0] * 6)
    comparison = stats.analyze(tasks, resamples=200)
    assert comparison["time_ratio"]["value"] == 1.0
    assert comparison["delta"]["pp"] == 0.0
    assert set(comparison["arms"]) == {"B", "E"}
    assert comparison["arms"]["B"]["rate"] == comparison["arms"]["E"]["rate"]


def test_planted_twenty_percent_reduction_is_recovered():
    tasks = _tasks([1000.0] * 10, [800.0] * 10)
    comparison = stats.analyze(tasks, resamples=200)
    assert comparison["time_ratio"]["value"] == pytest.approx(0.8, rel=1e-12)
    result = stats.outcome(comparison)
    assert result["x"] == pytest.approx(20.0, abs=1e-9)
    assert "changed agent time by 20.0%" in result["headline"]
    assert "95% CI" in result["headline"]


def _comparison(time_ci, delta_ci, se_ach=None):
    variance = {"outcome": {"estimable": se_ach is not None, "reason": None}}
    if se_ach is not None:
        variance["outcome"].update(
            se_ach=se_ach,
            sdd_ach=2.80 * se_ach * 100.0,
            sdd_proj=2.80 * se_ach * 100.0,
        )
    return {
        "time_ratio": {"value": 0.9, "ci": time_ci},
        "delta": {"pp": 0.0, "ci_pp": delta_ci},
        "variance": variance,
    }


def test_verdict_wordings():
    assert stats.outcome(_comparison([0.80, 0.95], [-2.0, 1.0]))["verdict"] == "FASTER"
    assert stats.outcome(_comparison([1.05, 1.20], [-2.0, 1.0]))["verdict"] == "SLOWER"
    assert stats.outcome(_comparison([0.90, 1.10], [-2.0, 1.0]))["verdict"] == "NOT DETECTABLE"


def test_guard_wordings():
    assert stats.guard_statement(_comparison([0.9, 0.95], [-5.0, -1.0])) == "solved rate fell"
    assert stats.guard_statement(_comparison([0.9, 0.95], [1.0, 5.0])) == "solved rate rose"
    guard = stats.guard_statement(_comparison([0.9, 0.95], [-1.0, 1.0], se_ach=0.04))
    assert guard.startswith("no detectable change in solved rate;")
    assert "drop of 11.2 pp" in guard
    unclear = stats.guard_statement(_comparison([0.9, 0.95], [-1.0, 1.0]))
    assert "not estimate a smallest detectable difference" in unclear


def test_undefined_ratio_gives_not_detectable():
    comparison = {
        "time_ratio": {"value": None, "ci": None},
        "delta": {"pp": 0.0, "ci_pp": [-1.0, 1.0]},
        "variance": {"outcome": {"estimable": False, "reason": "no 2-run task"}},
    }
    result = stats.outcome(comparison)
    assert result["verdict"] == "NOT DETECTABLE"
    assert "not defined" in result["headline"]


def test_tier_b_one_run_per_arm_borrows_and_labels():
    tasks = {
        f"b{i}": {
            "B": [{"resolved": i % 2 == 0, "t": 100.0 + i}],
            "E": [{"resolved": i % 2 == 0, "t": 110.0 + i}],
        }
        for i in range(8)
    }
    plain = stats.analyze(tasks, resamples=100)
    assert plain["variance"]["outcome"]["estimable"] is False
    borrowed = stats.analyze(
        tasks,
        resamples=100,
        borrowed={"outcome": {"B": 0.10, "E": 0.12}, "ln_t": {"B": 0.05, "E": 0.06}},
    )
    variance = borrowed["variance"]
    assert variance["borrowed"] == "within-task variances borrowed from Tier A"
    assert variance["outcome"]["estimable"] is True
    assert variance["outcome"]["borrowed"] == variance["borrowed"]
    assert variance["ln_t"]["sdd_ach"] is not None
    assert variance["ln_t"]["sdd_proj"] is not None


def test_forecast_reports_both_versions_and_reasons():
    forecast = stats.forecast_sdd(_comparison([0.9, 0.95], [-1.0, 1.0], se_ach=0.04))
    assert forecast["outcome"]["sdd_ach"] is not None
    assert forecast["outcome"]["sdd_proj"] is not None
    missing = stats.forecast_sdd(
        {"variance": {"outcome": {"estimable": False, "reason": "no 2-run task"}}}
    )
    assert missing["outcome"]["reason"] == "no 2-run task"
    assert missing["ln_t"]["reason"] == "not computed"

"""T-211 S1: R21's at-cap shares and the censored log-normal AFT fit."""

from __future__ import annotations

import math

import numpy as np
import pytest

from smallbench.step2 import censoring


def _simulate(seed: int, ratio: float = 0.8, tasks: int = 30, censored_share: float = 0.30):
    rng = np.random.default_rng(seed)
    task_effects = rng.normal(7.0, 0.5, size=tasks)
    latent = []
    for i in range(tasks):
        for arm, shift in (("B", 0.0), ("E", math.log(ratio))):
            for _ in range(2):
                latent.append((i, arm, task_effects[i] + shift + rng.normal(0.0, 0.4)))
    cap = float(np.quantile([value for _, _, value in latent], 1.0 - censored_share))
    tasks_map: dict = {}
    for i, arm, value in latent:
        tasks_map.setdefault(f"t{i:02d}", {}).setdefault(arm, []).append(
            {"t": math.exp(min(value, cap)), "censored": value >= cap}
        )
    return tasks_map, math.exp(cap)


def test_censored_fit_recovers_planted_ratio_where_truncated_is_biased_towards_one():
    aft = []
    truncated = []
    for replication in range(200):
        tasks, cap_seconds = _simulate(1000 + replication)
        fit = censoring.fit(tasks, cap_seconds / 60.0)
        assert fit["converged"]
        aft.append(math.log(fit["ratio"]))
        b = [math.log(r["t"]) for task in tasks.values() for r in task["B"]]
        e = [math.log(r["t"]) for task in tasks.values() for r in task["E"]]
        truncated.append(np.mean(e) - np.mean(b))
    true = math.log(0.8)
    assert abs(float(np.mean(aft)) - true) <= 0.02
    assert float(np.mean(truncated)) > true + 0.02
    assert abs(float(np.mean(aft)) - true) < abs(float(np.mean(truncated)) - true)


def _rec(seconds: float, censored: bool):
    return {"t": seconds, "censored": censored}


def test_all_censored_tasks_are_dropped_and_counted():
    tasks = {}
    for i in range(6):
        tasks[f"kept{i}"] = {
            "B": [_rec(100.0 + 3 * i, False), _rec(200.0, True)],
            "E": [_rec(90.0 + 2 * i, False), _rec(200.0, True)],
        }
    tasks["dropped"] = {
        "B": [_rec(200.0, True), _rec(200.0, True)],
        "E": [_rec(200.0, True), _rec(200.0, True)],
    }
    fit = censoring.fit(tasks, 200.0 / 60.0)
    assert fit["dropped_all_censored"] == 1
    assert fit["n_tasks"] == 6
    assert fit["converged"]


def _fake_fit(fail_every: int):
    calls = {"n": 0}

    def fit(_tasks, _cap):
        calls["n"] += 1
        if fail_every and calls["n"] % fail_every == 0:
            return {
                "converged": False,
                "ratio": None,
                "dropped_all_censored": 0,
            }
        return {"converged": True, "ratio": 0.9, "dropped_all_censored": 0}

    return fit


def _two_tasks():
    return {
        f"t{i}": {
            "B": [_rec(100.0 + i, False), _rec(200.0 + i, True)],
            "E": [_rec(90.0 + i, False), _rec(180.0 + i, True)],
        }
        for i in range(4)
    }


def test_more_than_five_percent_non_convergence_is_not_estimable():
    result = censoring.analysis(
        _two_tasks(), 60.0, resamples=100, share_resamples=10, fit_fn=_fake_fit(fail_every=10)
    )
    aft = result["aft"]
    assert aft["nonconverged"] == 10
    assert aft["not_estimable"] is True
    assert "not estimable" in aft["reason"]


def test_four_percent_non_convergence_is_still_estimable():
    result = censoring.analysis(
        _two_tasks(), 60.0, resamples=100, share_resamples=10, fit_fn=_fake_fit(fail_every=25)
    )
    aft = result["aft"]
    assert aft["nonconverged"] == 4
    assert aft["not_estimable"] is False
    assert aft["ci"] is not None


def test_at_cap_share_and_paired_difference():
    tasks = {
        "t0": {
            "B": [_rec(3600.0, True), _rec(3600.0, True)],  # 60 min cap
            "E": [_rec(3600.0, True), _rec(600.0, False)],
        },
        "t1": {
            "B": [_rec(600.0, False), _rec(600.0, False)],
            "E": [_rec(600.0, False), _rec(600.0, False)],
        },
    }
    result = censoring.share_at_cap(tasks, 60.0, resamples=200)
    assert result["share"]["B"]["share"] == pytest.approx(0.5)
    assert result["share"]["E"]["share"] == pytest.approx(0.25)
    assert result["difference"] == pytest.approx(-0.25)
    assert result["ci"] is not None and len(result["ci"]) == 2


def test_flag_when_the_fit_lies_outside_the_primary_interval():
    assert censoring.flag([0.90, 0.95], {"ci": [-0.1, 0.1]}, {"ratio": 0.85}) == (
        "censoring may matter"
    )
    assert censoring.flag([0.90, 0.95], {"ci": [0.01, 0.2]}, {"ratio": 0.93}) == (
        "censoring may matter"
    )
    assert censoring.flag([0.90, 0.95], {"ci": [-0.1, 0.1]}, {"ratio": 0.93}) is None

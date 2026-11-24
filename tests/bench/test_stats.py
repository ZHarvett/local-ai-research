"""T-110 S1: R9 statistics and R18 re-scoring, with synthetic known answers."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest

from smallbench import stats


def run(resolved: bool, t: float) -> dict:
    return {"resolved": resolved, "t": t}


def rec(outcome: str, agent_seconds: float, *, limit_hit=None, cap_minutes=45.0) -> dict:
    return {
        "outcome": outcome,
        "agent_seconds": agent_seconds,
        "limit_hit": limit_hit,
        "cap_minutes": cap_minutes,
    }


# --------------------------------------------------------------------- R9 t and R18 re-scoring


def test_only_time_cap_runs_take_the_cap_as_their_time():
    assert stats.agent_time(rec("unresolved", 2705.0, limit_hit="time-cap")) == 2700.0
    assert stats.agent_time(rec("resolved", 1500.0)) == 1500.0  # finished early
    assert stats.agent_time(rec("unresolved", 1900.0, limit_hit="request-cap")) == 1900.0


def test_rescore_smaller_cap_turns_late_resolved_runs_unresolved_and_caps_time():
    late = stats.rescore(rec("resolved", 2000.0), 30)
    assert late == {"resolved": False, "t": 1800.0}
    early = stats.rescore(rec("resolved", 1500.0), 30)
    assert early == {"resolved": True, "t": 1500.0}
    exact = stats.rescore(rec("resolved", 1800.0), 30)
    assert exact == {"resolved": True, "t": 1800.0}  # at most c stays resolved
    unres = stats.rescore(rec("unresolved", 900.0), 30)
    assert unres == {"resolved": False, "t": 900.0}
    capped = stats.rescore(rec("unresolved", 2705.0, limit_hit="time-cap"), 20)
    assert capped == {"resolved": False, "t": 1200.0}


def test_effective_attempt_never_returns_an_infrastructure_error():
    infra = rec("infrastructure-error", 0.0)
    infra["agent_seconds"] = None
    good = rec("unresolved", 100.0)
    assert stats.effective_attempt([infra, good]) is good
    assert stats.effective_attempt([good]) is good
    assert stats.effective_attempt([infra, infra]) is None
    assert stats.effective_attempt([]) is None


# --------------------------------------------------------------------------- point estimates


def test_identical_arms_give_delta_exactly_zero():
    tasks = {
        f"t{i}": {
            "S": [run(True, 100.0), run(False, 200.0)],
            "T": [run(True, 100.0), run(False, 200.0)],
        }
        for i in range(6)
    }
    a = stats.analyze(tasks)
    assert a["delta"]["pp"] == 0.0
    # runs are resampled independently per arm, so the interval is not degenerate, but 0 is inside
    lo, hi = a["delta"]["ci_pp"]
    assert lo <= 0.0 <= hi
    assert a["time_ratio"]["value"] == 1.0
    tlo, thi = a["time_ratio"]["ci"]
    assert tlo <= 1.0 <= thi
    assert a["arms"]["S"]["rate"] == a["arms"]["T"]["rate"] == 0.5


def test_constructed_10_point_difference_is_recovered():
    # 20 tasks, one valid run per arm: S resolves 8 (0.4), T resolves 10 (0.5) -> 10.0 pp
    tasks = {f"t{i:02d}": {"S": [run(i < 8, 100.0)], "T": [run(i < 10, 120.0)]} for i in range(20)}
    a = stats.analyze(tasks)
    assert a["n_included"] == 20
    assert a["arms"]["S"]["rate"] == pytest.approx(0.4)
    assert a["arms"]["T"]["rate"] == pytest.approx(0.5)
    assert a["delta"]["pp"] == pytest.approx(10.0)
    assert a["ratio"]["value"] == pytest.approx(1.25)
    assert a["time_ratio"]["value"] == pytest.approx(1.2)


def test_ratio_not_defined_when_rs_is_zero():
    tasks = {f"t{i}": {"S": [run(False, 100.0)], "T": [run(True, 100.0)]} for i in range(5)}
    a = stats.analyze(tasks)
    assert a["delta"]["pp"] == pytest.approx(100.0)
    assert a["ratio"]["value"] is None
    assert a["ratio"]["ci"] is None
    assert "R_S is 0" in a["ratio"]["reason"]


def test_ratio_not_defined_when_rs_zero_in_more_than_1pct_of_resamples():
    # one task, S has 2 runs (1 resolved): R_S = 0.5 > 0 but both draws pick the unresolved
    # run in 25% of resamples -> the ratio is not defined
    tasks = {
        "t0": {
            "S": [run(True, 100.0), run(False, 100.0)],
            "T": [run(True, 100.0), run(True, 100.0)],
        }
    }
    a = stats.analyze(tasks)
    assert a["arms"]["S"]["rate"] == 0.5
    assert a["bootstrap"]["rs_positive_fraction"] == pytest.approx(0.75, abs=0.02)
    assert a["ratio"]["value"] is None
    assert "> 1%" in a["ratio"]["reason"]


def test_arm_with_no_valid_run_removes_the_task_and_lowers_n():
    tasks = {
        "a": {"S": [run(True, 100.0)], "T": [run(False, 100.0)]},
        "b": {"S": [run(True, 100.0)]},  # T missing entirely
        "c": {"T": [run(True, 100.0)], "S": []},  # S excluded unit
    }
    a = stats.analyze(tasks)
    assert a["n_included"] == 1
    assert a["excluded_tasks"] == ["b", "c"]
    assert a["arms"]["S"]["rate"] == 1.0
    assert a["arms"]["T"]["rate"] == 0.0
    assert a["arms"]["S"]["n_runs"] == 2  # the missing run is never counted as unresolved


def test_single_valid_run_enters_is_left_out_of_w_and_pass2_and_resampled_as_itself():
    tasks = {
        "a": {"S": [run(True, 100.0)], "T": [run(True, 100.0), run(False, 200.0)]},
        "b": {
            "S": [run(True, 100.0), run(False, 200.0)],
            "T": [run(True, 100.0), run(True, 100.0)],
        },
    }
    a = stats.analyze(tasks)
    assert a["arms"]["S"]["rate"] == pytest.approx(0.75)  # (1 + 0.5) / 2, valid runs only
    assert a["arms"]["S"]["pass_at_2"] == {"value": 1.0, "n_tasks": 1}  # task a left out; b passes
    v = a["variance"]["outcome"]
    assert v["w_S"] == pytest.approx(0.5)  # only task b has 2 S runs
    # a alone: S's single run is resampled as itself -> R_S never varies
    solo = stats.analyze({"a": tasks["a"]})
    assert solo["bootstrap"]["rs_positive_fraction"] == 1.0
    assert solo["ratio"]["value"] == pytest.approx(0.5)


def test_no_task_with_2_valid_runs_in_an_arm_is_not_estimable():
    tasks = {
        f"t{i}": {"S": [run(True, 100.0)], "T": [run(True, 100.0), run(False, 200.0)]}
        for i in range(4)
    }
    a = stats.analyze(tasks)
    for scale in ("outcome", "ln_t"):
        assert a["variance"][scale]["estimable"] is False
        assert "arm S" in a["variance"][scale]["reason"]
    one = stats.analyze(
        {
            "t0": {
                "S": [run(True, 100.0), run(False, 100.0)],
                "T": [run(True, 100.0), run(False, 100.0)],
            }
        }
    )
    assert one["variance"]["outcome"]["estimable"] is False
    assert "fewer than 2" in one["variance"]["outcome"]["reason"]


def test_empty_input_is_handled():
    a = stats.analyze({})
    assert a["n_included"] == 0
    assert a["arms"]["S"]["rate"] is None
    assert a["delta"] is None
    assert a["variance"]["outcome"]["estimable"] is False


# ------------------------------------------------------------------- variance components, SE


def test_hand_computed_components_complete_design():
    # A: S [1,0] (s2 .5), T [1,1] (s2 0); B: S [0,0] (s2 0), T [1,0] (s2 .5)
    tasks = {
        "a": {
            "S": [run(True, math.e), run(False, math.e)],
            "T": [run(True, math.e), run(True, math.e)],
        },
        "b": {
            "S": [run(False, math.e), run(False, math.e)],
            "T": [run(True, math.e), run(False, math.e)],
        },
    }
    a = stats.analyze(tasks)
    assert a["delta"]["pp"] == pytest.approx(50.0)
    v = a["variance"]["outcome"]
    assert v["v_obs"] == pytest.approx(0.0)
    assert v["w_S"] == pytest.approx(0.25)
    assert v["w_T"] == pytest.approx(0.25)
    assert v["v_task"] == 0.0
    assert v["se_ach"] == pytest.approx(math.sqrt(0.5) / 2)
    assert v["se_proj"] == pytest.approx(math.sqrt(0.125))
    assert v["se_ach"] == pytest.approx(v["se_proj"])  # complete design: equal
    assert v["sdd_ach"] == pytest.approx(2.80 * v["se_ach"] * 100)
    assert v["sdd_proj"] == pytest.approx(2.80 * v["se_proj"] * 100)
    lt = a["variance"]["ln_t"]
    assert lt["se_ach"] == pytest.approx(lt["se_proj"])  # all ln t identical within arm-task
    assert a["time_ratio"]["value"] == pytest.approx(1.0)


def test_hand_computed_components_one_missing_run():
    # A: S [1,0], T [1,1]; B: S [1] (one unit excluded), T [0,0]
    tasks = {
        "a": {
            "S": [run(True, 100.0), run(False, 100.0)],
            "T": [run(True, 100.0), run(True, 100.0)],
        },
        "b": {"S": [run(True, 100.0)], "T": [run(False, 100.0), run(False, 100.0)]},
    }
    a = stats.analyze(tasks)
    assert a["arms"]["S"]["rate"] == pytest.approx(0.75)  # B's missing run is not unresolved
    v = a["variance"]["outcome"]
    assert v["v_obs"] == pytest.approx(1.125)  # d = [0.5, -1], sample variance
    assert v["w_S"] == pytest.approx(0.5)  # only task A has 2 S runs
    assert v["w_T"] == pytest.approx(0.0)
    assert v["v_task"] == pytest.approx(0.75)  # 1.125 - mean(0.25, 0.5)
    assert v["se_ach"] == pytest.approx(0.75)  # sqrt((0.75+0.25)+(0.75+0.5))/2
    assert v["se_proj"] == pytest.approx(math.sqrt(0.5))  # sqrt((0.75+0.25)/2), unchanged
    assert v["se_ach"] > v["se_proj"]
    assert a["arms"]["T"]["pass_at_2"]["n_tasks"] == 2
    assert a["arms"]["S"]["pass_at_2"]["n_tasks"] == 1


def test_ln_t_decomposition_known_answer():
    e = math.e
    tasks = {
        "a": {"S": [run(True, e), run(True, e)], "T": [run(True, e * e), run(True, e * e)]},
        "b": {"S": [run(True, e), run(True, e)], "T": [run(True, e), run(True, e)]},
    }
    a = stats.analyze(tasks)
    assert a["time_ratio"]["value"] == pytest.approx(math.exp(0.5))
    lt = a["variance"]["ln_t"]
    assert lt["v_obs"] == pytest.approx(0.5)  # m diffs [1, 0]
    assert lt["w_S"] == 0.0 and lt["w_T"] == 0.0
    assert lt["v_task"] == pytest.approx(0.5)
    assert lt["se_ach"] == pytest.approx(0.5)
    assert lt["se_proj"] == pytest.approx(0.5)
    assert lt["sdd_ach"] == pytest.approx(math.exp(1.4))
    assert lt["sdd_units"] == "ratio"


def test_complete_design_se_equal_for_both_scales_random_data():
    rng = np.random.default_rng(7)
    tasks = {}
    for i in range(12):
        tasks[f"t{i}"] = {
            a: [run(bool(rng.random() < 0.5), float(rng.uniform(60, 2700))) for _ in range(2)]
            for a in ("S", "T")
        }
    v = stats.analyze(tasks)["variance"]
    for scale in ("outcome", "ln_t"):
        assert v[scale]["se_ach"] == pytest.approx(v[scale]["se_proj"], rel=1e-12)


def test_planted_variance_components_recovered_over_200_replications():
    """ln t: task base mu_i, task difference delta_i ~ N(0, v_task), run noise N(0, w_a).
    The estimator is unbiased for these planted values; 200 replications of 100 tasks recover
    w_S and w_T within 10% and v_task within 20% (Monte-Carlo error of the mean is ~1% and ~5%).
    """
    v_task, w_s, w_t = 0.02, 0.04, 0.09
    rng = np.random.default_rng(20261116)
    est = {"v_task": [], "w_S": [], "w_T": []}
    for _ in range(200):
        mu = rng.normal(6.5, 0.3, 100)
        delta = rng.normal(0.0, math.sqrt(v_task), 100)
        tasks = {}
        for i in range(100):
            tasks[f"t{i}"] = {
                "S": [run(True, math.exp(mu[i] + rng.normal(0, math.sqrt(w_s)))) for _ in range(2)],
                "T": [
                    run(True, math.exp(mu[i] + delta[i] + rng.normal(0, math.sqrt(w_t))))
                    for _ in range(2)
                ],
            }
        comp = stats.variance_components(tasks)["ln_t"]
        for k in est:
            est[k].append(comp[k])
    assert float(np.mean(est["w_S"])) == pytest.approx(w_s, rel=0.10)
    assert float(np.mean(est["w_T"])) == pytest.approx(w_t, rel=0.10)
    assert float(np.mean(est["v_task"])) == pytest.approx(v_task, rel=0.20)


def test_planted_outcome_components_recovered_over_200_replications():
    """Binary outcomes: p_iS ~ U(0.15, 0.45), delta_i ~ N(0, 0.2), p_iT = clip(p_iS + delta).
    For 2 Bernoulli runs E[within-task sample variance] = p(1-p), so the planted components are
    the exact expectations under this model, computed by grid integration below (clipping at 0
    is part of the model). v_task ~ 0.035 is large enough against the estimation noise that
    R9's max(0, .) truncation biases the mean by only a few percent. 200 replications of 200
    tasks recover w_S and w_T within 10% and v_task within 30%."""
    ps_g = np.linspace(0.15, 0.45, 121)
    d_g = np.linspace(-1.0, 1.0, 801)
    pdf = np.exp(-(d_g**2) / (2 * 0.04))
    weight = (pdf / pdf.sum())[None, :] / len(ps_g)
    PS, D = np.meshgrid(ps_g, d_g, indexing="ij")
    PT = np.clip(PS + D, 0.0, 1.0)
    diff = PT - PS
    mean_d = float((weight * diff).sum())
    planted = {
        "v_task": float((weight * (diff - mean_d) ** 2).sum()),
        "w_S": float((weight * PS * (1 - PS)).sum()),
        "w_T": float((weight * PT * (1 - PT)).sum()),
    }
    rng = np.random.default_rng(11)
    est = {"v_task": [], "w_S": [], "w_T": []}
    for _ in range(200):
        ps = rng.uniform(0.15, 0.45, 200)
        pt = np.clip(ps + rng.normal(0.0, 0.2, 200), 0.0, 1.0)
        tasks = {}
        for i in range(200):
            tasks[f"t{i}"] = {
                "S": [run(bool(rng.random() < ps[i]), 100.0) for _ in range(2)],
                "T": [run(bool(rng.random() < pt[i]), 100.0) for _ in range(2)],
            }
        comp = stats.variance_components(tasks)["outcome"]
        for k in est:
            est[k].append(comp[k])
    assert float(np.mean(est["w_S"])) == pytest.approx(planted["w_S"], rel=0.10)
    assert float(np.mean(est["w_T"])) == pytest.approx(planted["w_T"], rel=0.10)
    assert float(np.mean(est["v_task"])) == pytest.approx(planted["v_task"], rel=0.30)


# --------------------------------------------------------------------------------- bootstrap


def test_bootstrap_is_reproducible():
    tasks = {
        f"t{i}": {
            "S": [run(i % 2 == 0, 100.0 + i), run(i % 3 == 0, 200.0 + i)],
            "T": [run(i % 2 == 1, 110.0 + i), run(i % 3 == 1, 210.0 + i)],
        }
        for i in range(8)
    }
    a = stats.analyze(tasks)
    b = stats.analyze(tasks)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert a["bootstrap"]["resamples"] == 10000
    assert a["bootstrap"]["seed"] == 20261116


def test_bootstrap_ci_brackets_the_point_estimate():
    tasks = {f"t{i}": {"S": [run(i < 8, 100.0)], "T": [run(i < 10, 120.0)]} for i in range(20)}
    a = stats.analyze(tasks)
    lo, hi = a["delta"]["ci_pp"]
    assert lo <= a["delta"]["pp"] <= hi
    assert a["delta"]["pp"] == pytest.approx(10.0)
    rlo, rhi = a["ratio"]["ci"]
    assert rlo <= a["ratio"]["value"] <= rhi
    # every run identical within its arm: the time CI is degenerate at the point estimate
    # (up to float rounding between the two aggregation paths)
    tlo, thi = a["time_ratio"]["ci"]
    assert tlo == pytest.approx(thi)
    assert thi == pytest.approx(a["time_ratio"]["value"], rel=1e-12)


def test_pass2_over_tasks_with_2_valid_runs():
    tasks = {
        "a": {
            "S": [run(False, 100.0), run(True, 100.0)],
            "T": [run(False, 100.0), run(False, 100.0)],
        },
        "b": {
            "S": [run(False, 100.0), run(False, 100.0)],
            "T": [run(True, 100.0), run(False, 100.0)],
        },
        "c": {"S": [run(True, 100.0)], "T": [run(True, 100.0), run(True, 100.0)]},
    }
    a = stats.analyze(tasks)
    assert a["arms"]["S"]["pass_at_2"] == {"value": 0.5, "n_tasks": 2}
    assert a["arms"]["T"]["pass_at_2"] == {"value": pytest.approx(2 / 3), "n_tasks": 3}

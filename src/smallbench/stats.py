"""R9 statistics and R18 re-scoring (T-110).

``analyze(tasks)`` is the whole R9 comparison on valid runs: per-task means, resolved rates,
Δ (percentage points) with the ratio R_T / R_S, the log-time ratio, the two-level percentile
bootstrap (10,000 resamples, seed 20261116: included tasks with replacement, then each arm's
runs within each sampled task independently with replacement), pass@2, the variance components
and both standard errors, and the smallest detectable difference / ratio (2.80 × SE).

Input shape: ``tasks[task_id][arm]`` is the list of that task-arm's valid runs, each a dict
``{"resolved": bool, "t": seconds}`` where t is already R9-adjusted and R18-re-scored (use
``rescore`` on an attempt record). A missing arm key or an empty list means no valid run; a
missing run is never counted as unresolved. Only tasks with >= 1 valid run in both arms enter
the paired calculations.

``variance_components`` is the B5 decomposition alone (no bootstrap), so it can be exercised
cheaply over many replications. It is computed only after the campaign is COMPLETE (R9); the
caller (report.py) gates that.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

BOOTSTRAP_RESAMPLES = 10_000
BOOTSTRAP_SEED = 20261116
POWER_Z = 2.80  # one two-sided 5% test at 80% power (R9)
ARMS = ("S", "T")
RATIO_MIN_POSITIVE_FRACTION = 0.99


def agent_time(rec: Mapping[str, Any]) -> float:
    """R9's t: observed agent seconds; a run stopped by the time cap takes the cap."""
    t = float(rec["agent_seconds"])
    if rec.get("limit_hit") == "time-cap":
        t = float(rec["cap_minutes"]) * 60.0
    return t


def rescore(rec: Mapping[str, Any], cap_minutes: float) -> dict:
    """R18: one valid attempt record re-scored for cap c <= its own cap -> {"resolved", "t"}.

    Resolved iff it was resolved and its (R9) agent time was at most c; agent time min(t, c).
    """
    t = agent_time(rec)
    c = float(cap_minutes) * 60.0
    return {"resolved": rec["outcome"] == "resolved" and t <= c, "t": min(t, c)}


def effective_attempt(attempts: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """D14: the unit's one attempt that is not an infrastructure error; None if excluded.

    R17 re-runs only after an infrastructure error, so at most one attempt is valid; if the
    data ever holds more than one, the last is used.
    """
    valid = [a for a in attempts if a["outcome"] != "infrastructure-error"]
    return valid[-1] if valid else None


def _task_arrays(
    tasks: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]],
    included: list[str],
    arms: tuple[str, str],
) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray], dict[str, np.ndarray]]:
    """Per-arm outcome and ln-t matrices (N x max runs, padded) and valid-run counts."""
    outcomes: dict[str, np.ndarray] = {}
    logs: dict[str, np.ndarray] = {}
    counts: dict[str, np.ndarray] = {}
    for arm in arms:
        rows = [[float(r["resolved"]) for r in tasks[i].get(arm, [])] for i in included]
        lt = [[math.log(r["t"]) for r in tasks[i].get(arm, [])] for i in included]
        n = np.array([len(r) for r in rows], dtype=int)
        width = max(int(n.max(initial=0)), 1)
        o = np.zeros((len(included), width))
        lg = np.zeros((len(included), width))
        for k, (ro, rl) in enumerate(zip(rows, lt, strict=True)):
            o[k, : len(ro)] = ro
            lg[k, : len(rl)] = rl
        outcomes[arm], logs[arm], counts[arm] = o, lg, n
    return outcomes, logs, counts


def _bootstrap(
    outcomes: dict[str, np.ndarray],
    logs: dict[str, np.ndarray],
    counts: dict[str, np.ndarray],
    resamples: int,
    seed: int,
    arms: tuple[str, str],
) -> dict:
    """The two-level percentile bootstrap of R9.

    Draw N included tasks with replacement; within each sampled task draw that arm's n_ia
    valid runs with replacement, independently per arm (a single run is resampled as itself).
    One run draw carries both its outcome and its ln t.
    """
    n_tasks = outcomes[arms[0]].shape[0]
    rng = np.random.default_rng(seed)
    task_idx = rng.integers(0, n_tasks, size=(resamples, n_tasks))
    p_star: dict[str, np.ndarray] = {}
    m_star: dict[str, np.ndarray] = {}
    for arm in arms:
        n_drawn = counts[arm][task_idx]  # (resamples, n_tasks): each sampled task's n_ia
        width = outcomes[arm].shape[1]
        run_idx = rng.integers(0, n_drawn[..., None], size=(resamples, n_tasks, width))
        keep = np.arange(width)[None, None, :] < n_drawn[..., None]
        gathered_o = outcomes[arm][task_idx[..., None], run_idx]
        gathered_l = logs[arm][task_idx[..., None], run_idx]
        p_star[arm] = ((gathered_o * keep).sum(axis=2) / n_drawn).mean(axis=1)
        m_star[arm] = ((gathered_l * keep).sum(axis=2) / n_drawn).mean(axis=1)
    delta_pp = (p_star[arms[1]] - p_star[arms[0]]) * 100.0
    rs_positive = p_star[arms[0]] > 0.0
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio_star = np.where(rs_positive, p_star[arms[1]] / p_star[arms[0]], np.nan)
    time_ratio_star = np.exp(m_star[arms[1]] - m_star[arms[0]])
    return {
        "delta_pp": delta_pp,
        "ratio": ratio_star,
        "time_ratio": time_ratio_star,
        "rs_positive_fraction": float(rs_positive.mean()),
    }


def _ci(values: np.ndarray) -> list[float] | None:
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return None
    lo, hi = np.percentile(finite, [2.5, 97.5])
    return [float(lo), float(hi)]


def _components(
    values: dict[str, list[list[float]]], included: list[str], arms: tuple[str, str]
) -> dict:
    """R9's variance decomposition on one scale (outcomes or ln t)."""
    out: dict[str, Any] = {"estimable": False, "reason": None}
    n = {a: np.array([len(values[a][k]) for k in range(len(included))]) for a in arms}
    for a in arms:
        if not (n[a] == 2).any():
            out["reason"] = f"no included task has 2 valid runs in arm {a}"
            return out
    if len(included) < 2:
        out["reason"] = "fewer than 2 included tasks"
        return out
    means = {a: np.array([np.mean(v) for v in values[a]]) for a in arms}
    d = means[arms[1]] - means[arms[0]]
    v_obs = float(np.var(d, ddof=1))
    w = {
        a: float(
            np.mean([np.var(values[a][k], ddof=1) for k in range(len(included)) if n[a][k] == 2])
        )
        for a in arms
    }
    noise = w[arms[1]] / n[arms[1]] + w[arms[0]] / n[arms[0]]
    v_task = max(0.0, v_obs - float(noise.mean()))
    se_ach = math.sqrt(float((v_task + noise).sum())) / len(included)
    se_proj = math.sqrt((v_task + (w[arms[1]] + w[arms[0]]) / 2.0) / len(included))
    out.update(
        estimable=True,
        v_obs=v_obs,
        w_S=w[arms[0]],
        w_T=w[arms[1]],
        v_task=v_task,
        se_ach=se_ach,
        se_proj=se_proj,
    )
    return out


def variance_components(
    tasks: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]],
    *,
    arms: tuple[str, str] = ARMS,
) -> dict:
    """B5: the R9 decomposition on outcomes (SE and SDD in percentage points) and on ln t
    (SE on the log scale, SDD as a ratio exp(2.80 x SE)). Not estimable when no included task
    has 2 valid runs in an arm, or with fewer than 2 included tasks."""
    included = sorted(i for i in tasks if all(tasks[i].get(a) for a in arms))
    scales = {
        "outcome": {
            a: [[float(r["resolved"]) for r in tasks[i].get(a, [])] for i in included] for a in arms
        },
        "ln_t": {
            a: [[math.log(r["t"]) for r in tasks[i].get(a, [])] for i in included] for a in arms
        },
    }
    out: dict[str, Any] = {}
    for name, values in scales.items():
        comp = _components(values, included, arms)
        if comp["estimable"]:
            if name == "outcome":
                comp["sdd_ach"] = POWER_Z * comp["se_ach"] * 100.0
                comp["sdd_proj"] = POWER_Z * comp["se_proj"] * 100.0
                comp["sdd_units"] = "percentage points"
            else:
                comp["sdd_ach"] = math.exp(POWER_Z * comp["se_ach"])
                comp["sdd_proj"] = math.exp(POWER_Z * comp["se_proj"])
                comp["sdd_units"] = "ratio"
        out[name] = comp
    return out


def analyze(
    tasks: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]],
    *,
    resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
    arms: tuple[str, str] = ARMS,
) -> dict:
    """The full R9 comparison. ``tasks[task][arm]`` = valid runs {"resolved", "t"} (re-scored)."""
    all_tasks = sorted(tasks)
    included = [i for i in all_tasks if all(tasks[i].get(a) for a in arms)]
    n = len(included)
    out: dict[str, Any] = {
        "n_tasks_total": len(all_tasks),
        "n_included": n,
        "excluded_tasks": [i for i in all_tasks if i not in included],
        "arms": {},
        "delta": None,
        "ratio": None,
        "time_ratio": None,
        "variance": variance_components(tasks, arms=arms),
        "bootstrap": {"resamples": resamples, "seed": seed},
    }
    for arm in arms:
        runs = [r for i in all_tasks for r in tasks[i].get(arm, [])]
        two = [tasks[i][arm] for i in all_tasks if len(tasks[i].get(arm, [])) == 2]
        out["arms"][arm] = {
            "n_runs": len(runs),
            "rate": (
                float(
                    np.mean(
                        [np.mean([float(r["resolved"]) for r in tasks[i][arm]]) for i in included]
                    )
                )
                if n
                else None
            ),
            "pass_at_2": {
                "value": float(np.mean([any(r["resolved"] for r in v) for v in two]))
                if two
                else None,
                "n_tasks": len(two),
            },
        }
    if n == 0:
        out["bootstrap"]["rs_positive_fraction"] = None
        return out
    outcomes, logs, counts = _task_arrays(tasks, included, arms)
    # matrices are zero-padded to the widest task; divide by the actual valid-run counts
    p = {a: outcomes[a].sum(axis=1) / counts[a] for a in arms}
    m = {a: logs[a].sum(axis=1) / counts[a] for a in arms}
    boot = _bootstrap(outcomes, logs, counts, resamples, seed, arms)
    out["bootstrap"]["rs_positive_fraction"] = boot["rs_positive_fraction"]
    delta_pp = float((p[arms[1]].mean() - p[arms[0]].mean()) * 100.0)
    out["delta"] = {"pp": delta_pp, "ci_pp": _ci(boot["delta_pp"])}
    rs = float(p[arms[0]].mean())
    rt = float(p[arms[1]].mean())
    if rs > 0.0 and boot["rs_positive_fraction"] >= RATIO_MIN_POSITIVE_FRACTION:
        out["ratio"] = {"value": rt / rs, "ci": _ci(boot["ratio"])}
    else:
        out["ratio"] = {
            "value": None,
            "ci": None,
            "reason": (
                "R_S is 0"
                if rs <= 0.0
                else f"R_S is 0 in {1 - boot['rs_positive_fraction']:.1%} of resamples (> 1%)"
            ),
        }
    out["time_ratio"] = {
        "value": math.exp(float((m[arms[1]] - m[arms[0]]).mean())),
        "ci": _ci(boot["time_ratio"]),
    }
    return out

"""R20 statistics: R9 and R18 on arms B and E, the headline, verdict and guard.

R20 applies R9 as written with B and E in place of S and T, so this module imports Step 1's
``stats.analyze`` and passes the Step 2 arm names; Step 1's default (S, T) is unchanged. The
derived values R20 adds are the headline ("changed agent time by x%"), the FASTER / SLOWER /
NOT DETECTABLE verdict and the guard statement on Δ. Tier B at one run per arm borrows the
within-task variances from Tier A, labelled.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from .. import stats as step1

ARMS = ("B", "E")
POWER_Z = step1.POWER_Z
BORROW_LABEL = "within-task variances borrowed from Tier A"


def analyze(
    tasks: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]],
    *,
    resamples: int = step1.BOOTSTRAP_RESAMPLES,
    seed: int = step1.BOOTSTRAP_SEED,
    borrowed: Mapping[str, Mapping[str, float]] | None = None,
) -> dict:
    """R20 on ``tasks[task][arm]`` = valid re-scored runs {"resolved", "t"}.

    ``borrowed`` (Tier B at one run per arm) maps "outcome" and "ln_t" to {"B": w, "E": w}
    taken from Tier A's variance components; the variance section is then labelled.
    """
    comparison = step1.analyze(tasks, resamples=resamples, seed=seed, arms=ARMS)
    if borrowed is not None:
        comparison["variance"] = borrowed_components(tasks, borrowed)
    return comparison


def borrowed_components(
    tasks: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]],
    borrowed: Mapping[str, Mapping[str, float]],
) -> dict:
    """R20: Tier B's within-task variances replaced by Tier A's (labelled)."""
    included = sorted(i for i in tasks if all(tasks[i].get(a) for a in ARMS))
    scales = {
        "outcome": {
            a: [[float(r["resolved"]) for r in tasks[i].get(a, [])] for i in included] for a in ARMS
        },
        "ln_t": {
            a: [[math.log(r["t"]) for r in tasks[i].get(a, [])] for i in included] for a in ARMS
        },
    }
    out: dict[str, Any] = {}
    for name, values in scales.items():
        w = borrowed[name]
        out[name] = _components(values, included, w, name)
    out["borrowed"] = BORROW_LABEL
    return out


def _components(
    values: dict[str, list[list[float]]],
    included: list[str],
    w: Mapping[str, float],
    scale: str,
):
    out: dict[str, Any] = {"estimable": False, "reason": None}
    if len(included) < 2:
        out["reason"] = "fewer than 2 included tasks"
        return out
    means = {a: np.array([np.mean(v) for v in values[a]]) for a in ARMS}
    d = means[ARMS[1]] - means[ARMS[0]]
    v_obs = float(np.var(d, ddof=1))
    n = {a: np.array([len(values[a][k]) for k in range(len(included))]) for a in ARMS}
    noise = w[ARMS[1]] / n[ARMS[1]] + w[ARMS[0]] / n[ARMS[0]]
    v_task = max(0.0, v_obs - float(noise.mean()))
    se_ach = math.sqrt(float((v_task + noise).sum())) / len(included)
    se_proj = math.sqrt((v_task + (w[ARMS[1]] + w[ARMS[0]]) / 2.0) / len(included))
    out.update(
        estimable=True,
        v_obs=v_obs,
        w_S=w[ARMS[0]],
        w_T=w[ARMS[1]],
        v_task=v_task,
        se_ach=se_ach,
        se_proj=se_proj,
        borrowed=BORROW_LABEL,
    )
    if scale == "outcome":
        out["sdd_ach"] = POWER_Z * se_ach * 100.0
        out["sdd_proj"] = POWER_Z * se_proj * 100.0
        out["sdd_units"] = "percentage points"
    else:
        out["sdd_ach"] = math.exp(POWER_Z * se_ach)
        out["sdd_proj"] = math.exp(POWER_Z * se_proj)
        out["sdd_units"] = "ratio"
    return out


def outcome(comparison: Mapping[str, Any]) -> dict:
    """R20's headline, verdict and guard statement from a comparison result."""
    tr = comparison.get("time_ratio") or {}
    if tr.get("value") is not None and tr.get("ci") is not None:
        value, ci = tr["value"], tr["ci"]
        x = 100.0 * (1.0 - value)
        lo, hi = 100.0 * (1.0 - ci[1]), 100.0 * (1.0 - ci[0])
        headline = f"effortctl changed agent time by {x:.1f}% (95% CI {lo:.1f}% to {hi:.1f}%)"
        if ci[1] < 1.0:
            verdict = "FASTER"
        elif ci[0] > 1.0:
            verdict = "SLOWER"
        else:
            verdict = "NOT DETECTABLE"
    else:
        x = lo = hi = None
        headline = "effortctl's agent-time ratio is not defined (arm B's resolved rate is 0)"
        verdict = "NOT DETECTABLE"
    return {
        "headline": headline,
        "verdict": verdict,
        "guard": guard_statement(comparison),
        "x": x,
        "x_ci": [lo, hi] if lo is not None else None,
    }


def guard_statement(comparison: Mapping[str, Any]) -> str:
    """R20's guard on Δ: the three fixed wordings, with the achieved-design SDD."""
    delta = comparison.get("delta")
    ci = None if delta is None else delta.get("ci_pp")
    if ci is not None:
        if ci[1] < 0.0:
            return "solved rate fell"
        if ci[0] > 0.0:
            return "solved rate rose"
    variance = (comparison.get("variance") or {}).get("outcome") or {}
    if not variance.get("estimable"):
        return (
            "no detectable change in solved rate; the design could not estimate a smallest "
            "detectable difference"
        )
    sdd = f"{POWER_Z * variance['se_ach'] * 100.0:.1f}"
    return f"no detectable change in solved rate; the design could detect a drop of {sdd} pp"


def forecast_sdd(comparison: Mapping[str, Any]) -> dict:
    """B13: both SDD versions and the not-estimable reasons for Δ and the time ratio."""
    variance = comparison.get("variance") or {}
    out: dict[str, Any] = {}
    for scale in ("outcome", "ln_t"):
        c = variance.get(scale) or {"estimable": False, "reason": "not computed"}
        out[scale] = {
            "estimable": bool(c.get("estimable")),
            "sdd_ach": c.get("sdd_ach"),
            "sdd_proj": c.get("sdd_proj"),
            "reason": c.get("reason"),
            "borrowed": c.get("borrowed"),
        }
    return out

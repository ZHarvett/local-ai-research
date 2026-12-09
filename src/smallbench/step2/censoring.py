"""R21 censoring check: the at-cap shares (a) and the log-normal AFT fit (b).

A run maps to ``{"t": seconds, "censored": bool}``; ``t`` is already R18 re-scored at the
decided cap and ``censored`` marks a run stopped by the time cap. (a) gives each arm's share
of runs at the cap, their paired difference E - B and a two-level bootstrap interval. (b)
fits a log-normal accelerated-failure-time model by maximum likelihood to ln t, right-censored
at the cap, with one fixed effect per task and one arm effect, giving the time ratio
exp(arm effect). No optimiser is available in uv.lock (A53), so the fit is the EM algorithm
with the truncated normal's conditional moments. Tasks whose every run is censored carry no
information about the arm effect under fixed effects: they are left out and counted.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from .. import stats as step1

ARMS = ("B", "E")
MAX_ITER = 500
TOL = 1e-8
RESAMPLES = 2000
SHARE_RESAMPLES = step1.BOOTSTRAP_RESAMPLES
SEED = step1.BOOTSTRAP_SEED
NONCONVERGED_LIMIT = 0.05
_SQRT_2PI = math.sqrt(2.0 * math.pi)


def share_at_cap(
    tasks: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]],
    cap_minutes: float,
    *,
    resamples: int = SHARE_RESAMPLES,
    seed: int = SEED,
) -> dict:
    """R21 (a): per-arm share at the cap, E - B, and R9's two-level bootstrap interval."""
    cap_s = float(cap_minutes) * 60.0
    shares = {}
    for arm in ARMS:
        runs = [r for i in tasks for r in tasks[i].get(arm, [])]
        at = sum(1 for r in runs if float(r["t"]) >= cap_s)
        shares[arm] = {
            "at_cap": at,
            "n_runs": len(runs),
            "share": at / len(runs) if runs else None,
        }
    difference = None
    ci = None
    if shares[ARMS[0]]["share"] is not None and shares[ARMS[1]]["share"] is not None:
        difference = shares[ARMS[1]]["share"] - shares[ARMS[0]]["share"]
        boots = _share_bootstrap(tasks, cap_s, resamples, seed)
        ci = step1._ci(boots) if boots.size else None
    return {
        "share": shares,
        "difference": difference,
        "ci": ci,
        "resamples": resamples,
        "seed": seed,
    }


def _share_bootstrap(
    tasks: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]],
    cap_s: float,
    resamples: int,
    seed: int,
) -> np.ndarray:
    ids = sorted(tasks)
    n = len(ids)
    if n == 0:
        return np.array([])
    rng = np.random.default_rng(seed)
    width = max(
        (len(tasks[i].get(a, [])) for i in ids for a in ARMS),
        default=0,
    )
    width = max(width, 1)
    counts = {a: np.array([len(tasks[i].get(a, [])) for i in ids], dtype=int) for a in ARMS}
    flags = {}
    for arm in ARMS:
        arr = np.zeros((n, width))
        for k, i in enumerate(ids):
            for j, r in enumerate(tasks[i].get(arm, [])):
                arr[k, j] = float(float(r["t"]) >= cap_s)
        flags[arm] = arr
    task_idx = rng.integers(0, n, size=(resamples, n))
    out = np.empty(resamples)
    for arm in ARMS:
        n_drawn = counts[arm][task_idx]
        run_idx = rng.integers(0, np.maximum(n_drawn[..., None], 1), size=(resamples, n, width))
        keep = np.arange(width)[None, None, :] < n_drawn[..., None]
        gathered = flags[arm][task_idx[..., None], run_idx] * keep
        per_slot = gathered.sum(axis=2)
        if arm == ARMS[0]:
            out = per_slot.sum(axis=1) / np.maximum(n_drawn.sum(axis=1), 1)
        else:
            out = per_slot.sum(axis=1) / np.maximum(n_drawn.sum(axis=1), 1) - out
    return out


def fit(
    tasks: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]],
    cap_minutes: float,
    *,
    max_iter: int = MAX_ITER,
    tol: float = TOL,
) -> dict:
    """R21 (b): the censored log-normal AFT fit by EM; ratio = exp(arm effect)."""
    cap_s = float(cap_minutes) * 60.0
    included = sorted(i for i in tasks if all(tasks[i].get(a) for a in ARMS))
    kept: list[str] = []
    dropped = 0
    for i in included:
        rows = [r for a in ARMS for r in tasks[i].get(a, [])]
        if rows and all(bool(r.get("censored")) for r in rows):
            dropped += 1
            continue
        kept.append(i)
    if len(kept) < 2:
        return {
            "ratio": None,
            "arm_effect": None,
            "sigma": None,
            "iterations": 0,
            "converged": False,
            "reason": "fewer than 2 tasks after dropping all-censored tasks",
            "n_tasks": len(kept),
            "n_runs": 0,
            "dropped_all_censored": dropped,
        }
    y, x, tidx, censored = _arrays(tasks, kept, cap_s)
    beta = 0.0
    n_tasks = len(kept)
    mu = np.array([np.mean(y[tidx == k]) for k in range(n_tasks)], dtype=float)
    sigma = float(np.std(y[~censored])) if (~censored).any() else 0.5
    sigma = sigma if sigma > 0 else 0.5
    log_cap = math.log(cap_s)
    iterations = 0
    converged = False
    while iterations < max_iter:
        iterations += 1
        m = mu[tidx] + beta * x
        z = y.copy()
        var_term = np.zeros_like(y)
        if censored.any():
            alpha = (log_cap - m[censored]) / sigma
            lam = _inverse_mills(alpha)
            z[censored] = m[censored] + sigma * lam
            var_term[censored] = sigma**2 * _truncated_variance(alpha, lam)
        per_task = np.bincount(tidx, minlength=n_tasks).astype(float)
        zbar = np.bincount(tidx, weights=z, minlength=n_tasks) / per_task
        xbar = np.bincount(tidx, weights=x, minlength=n_tasks) / per_task
        num = float(np.sum((x - xbar[tidx]) * (z - zbar[tidx])))
        den = float(np.sum((x - xbar[tidx]) ** 2))
        if den <= 0:
            return _failed(dropped, kept, iterations, "no task has both arms")
        beta_new = num / den
        mu_new = zbar - beta_new * xbar
        resid = z - mu_new[tidx] - beta_new * x
        sigma2 = float(np.mean(resid**2 + var_term))
        sigma_new = math.sqrt(max(sigma2, 1e-12))
        change = max(
            abs(beta_new - beta),
            abs(sigma_new - sigma),
            float(np.max(np.abs(mu_new - mu))) if n_tasks else 0.0,
        )
        beta, sigma, mu = beta_new, sigma_new, mu_new
        if not (math.isfinite(beta) and math.isfinite(sigma)):
            return _failed(dropped, kept, iterations, "non-finite estimate")
        if change < tol:
            converged = True
            break
    result = {
        "ratio": math.exp(beta) if converged else None,
        "arm_effect": beta if converged else None,
        "sigma": sigma,
        "iterations": iterations,
        "converged": converged,
        "reason": None if converged else "did not converge",
        "n_tasks": len(kept),
        "n_runs": int(len(y)),
        "dropped_all_censored": dropped,
    }
    return result


def _failed(dropped: int, kept: list[str], iterations: int, reason: str) -> dict:
    return {
        "ratio": None,
        "arm_effect": None,
        "sigma": None,
        "iterations": iterations,
        "converged": False,
        "reason": reason,
        "n_tasks": len(kept),
        "n_runs": 0,
        "dropped_all_censored": dropped,
    }


def _arrays(tasks, kept, cap_s):
    ys, xs, idx, cens = [], [], [], []
    for k, i in enumerate(kept):
        for arm_index, arm in enumerate(ARMS):
            for r in tasks[i].get(arm, []):
                t = max(float(r["t"]), 1e-9)
                is_censored = bool(r.get("censored"))
                ys.append(math.log(cap_s if is_censored else t))
                xs.append(float(arm_index))
                idx.append(k)
                cens.append(is_censored)
    return (
        np.array(ys),
        np.array(xs),
        np.array(idx, dtype=int),
        np.array(cens, dtype=bool),
    )


def _truncated_variance(alpha: np.ndarray, lam: np.ndarray) -> np.ndarray:
    """Var(u | u > alpha) for a standard normal: 1 + alpha*lam - lam**2."""
    with np.errstate(invalid="ignore"):
        factor = 1.0 + alpha * lam - lam**2
    return np.where(alpha > 8.0, 1.0 / alpha**2, np.where(alpha < -8.0, 1.0, factor))


def _inverse_mills(alpha: np.ndarray) -> np.ndarray:
    """phi(a) / (1 - Phi(a)); the lower-tail survival term is evaluated by erfc."""
    with np.errstate(divide="ignore", invalid="ignore"):
        lam = np.exp(-0.5 * alpha**2) / (_SQRT_2PI * 0.5 * _erfc(alpha / math.sqrt(2.0)))
    # far tails: lam ~ a for large positive a, and ~0 for large negative a
    return np.where(alpha > 8.0, alpha + 1.0 / alpha, np.where(alpha < -8.0, 0.0, lam))


def _erfc(x: np.ndarray) -> np.ndarray:
    from math import erfc as scalar_erfc

    return np.vectorize(scalar_erfc, otypes=[float])(x)


def analysis(
    tasks: Mapping[str, Mapping[str, Sequence[Mapping[str, Any]]]],
    cap_minutes: float,
    *,
    resamples: int = RESAMPLES,
    share_resamples: int = SHARE_RESAMPLES,
    seed: int = SEED,
    fit_fn=fit,
) -> dict:
    """R21 (a) and (b) in one result, with the flag R21 defines."""
    shares = share_at_cap(tasks, cap_minutes, resamples=share_resamples, seed=seed)
    point = fit_fn(tasks, cap_minutes)
    boot = _aft_bootstrap(tasks, cap_minutes, point, resamples, seed, fit_fn)
    return {"share_at_cap": shares, "aft": boot, "point": point}


def _aft_bootstrap(tasks, cap_minutes, point, resamples, seed, fit_fn) -> dict:
    ids = sorted(tasks)
    n = len(ids)
    rng = np.random.default_rng(seed)
    ratios: list[float] = []
    nonconverged = 0
    for _ in range(resamples):
        draw = rng.integers(0, n, size=n)
        sample: dict[str, dict[str, list]] = {}
        for j, src in enumerate(draw):
            key = f"resample-{j}"
            for arm in ARMS:
                runs = tasks[ids[src]].get(arm, [])
                if not runs:
                    continue
                idx = rng.integers(0, len(runs), size=len(runs))
                sample.setdefault(key, {}).setdefault(arm, []).extend(runs[k] for k in idx)
        res = fit_fn(sample, cap_minutes)
        if res.get("converged") and res.get("ratio") is not None:
            ratios.append(float(res["ratio"]))
        else:
            nonconverged += 1
    fraction = nonconverged / resamples if resamples else 1.0
    not_estimable = fraction > NONCONVERGED_LIMIT or not ratios
    ci = None
    if ratios:
        arr = np.array(sorted(ratios))
        ci = [float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))]
    return {
        "ratio": point["ratio"],
        "ci": ci,
        "resamples": resamples,
        "nonconverged": nonconverged,
        "not_converged_share": fraction,
        "not_estimable": not_estimable,
        "reason": "not estimable: more than 5% of resamples did not converge"
        if not_estimable
        else None,
        "dropped_all_censored": point["dropped_all_censored"],
        "converged": point["converged"],
        "label": "right-censored at the cap" if point["converged"] else None,
    }


def flag(primary_ci, shares: Mapping[str, Any], aft: Mapping[str, Any]) -> str | None:
    """R21's flag: (b) outside the primary interval, or (a)'s interval excludes 0."""
    if (
        primary_ci is not None
        and aft.get("ratio") is not None
        and (aft["ratio"] < primary_ci[0] or aft["ratio"] > primary_ci[1])
    ):
        return "censoring may matter"
    if shares.get("ci") is not None:
        lo, hi = shares["ci"]
        if (lo > 0.0) or (hi < 0.0):
            return "censoring may matter"
    return None

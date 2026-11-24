"""D13 pilot analysis (T-110 S3): treatment-blinded, pooled over both arms.

``analyze_pilot`` pools the valid pilot runs (effective results that are not infrastructure
errors) of the first ``pilot_tasks`` milestone tasks and, for each cap candidate c, re-scores
them under R18. Nothing in the analysis or the rendered document is computed from differences
between the arms, and no per-arm rate, time or count appears: the arm labels are dropped
before any statistic. The cap recommendation is the smallest c with at least 90% of the K
runs resolved within the pilot cap having agent time <= c (K >= 10), else "inconclusive".

The projection estimates future GPU use only, over the full admitted milestone set (E-021);
the ledger's actual hours are an input and are never lowered. The smallest detectable
difference / ratio shown per option are the D13 assumed-variance illustration (sd 0.30 on
the 0-to-1 difference scale, sd 0.50 on the mean ln t difference), labelled "assumption,
not measured" — the empirical values come only after the campaign is COMPLETE (R9, B5).
"""

from __future__ import annotations

import json
import math
import tomllib
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from . import ledger, stats

REPO_ROOT = Path(__file__).resolve().parents[2]
ASSUMED_SD_OUTCOME = 0.30
ASSUMED_SD_LN_T = 0.50
POWER_Z = 2.80
RECOMMEND_MIN_K = 10
RECOMMEND_SHARE = 0.90
BLINDING_NOTE = (
    "Treatment-blinded adaptive cap selection: the cap is chosen from pooled data that also "
    "enter the results, so the ordinary intervals do not account for the uncertainty of "
    "choosing the cap from the same data, and the results are never an independent fixed-cap "
    "validation."
)


def _units(records: list[dict]) -> dict[tuple[str, str, int], list[dict]]:
    units: dict[tuple[str, str, int], list[dict]] = {}
    for r in records:
        units.setdefault((r["task"], r["arm"], r["index"]), []).append(r)
    return units


def _completed_blocks(units: dict, pilot_order: list[str]) -> int:
    """A block is complete when each of its 4 units has an effective result or is excluded
    (both attempts present, R17); a unit with one infrastructure attempt is still running."""
    n = 0
    for task in pilot_order:
        complete = True
        for arm in stats.ARMS:
            for index in (0, 1):
                attempts = units.get((task, arm, index), [])
                eff = stats.effective_attempt(attempts)
                if eff is None and len(attempts) < 2:
                    complete = False
        n += complete
    return n


def analyze_pilot(
    records: list[dict],
    *,
    milestone_order: list[str],
    ledger_hours: float,
    n_milestone: int,
    caps: tuple[int, ...] = (20, 30, 45),
    pilot_cap: float = 45,
    pilot_tasks: int = 8,
    soft_target: float = 45.0,
) -> dict:
    """The pooled, arm-blind D13 analysis. Pure: no clock, no file writes."""
    pilot_order = milestone_order[:pilot_tasks]
    pilot_set = set(pilot_order)
    units = _units([r for r in records if r["task"] in pilot_set])
    completed = _completed_blocks(units, pilot_order)

    # pooled valid runs, ordered by an arm-independent key so the floats never depend on labels
    pool: list[dict] = []
    for (task, _arm, index), attempts in units.items():
        eff = stats.effective_attempt(attempts)
        if eff is not None:
            pool.append(
                {
                    "task": task,
                    "index": index,
                    "resolved": eff["outcome"] == "resolved",
                    "t": stats.agent_time(eff),
                }
            )
    pool.sort(key=lambda r: (r["task"], r["index"], r["t"], r["resolved"]))
    v = len(pool)
    k = sum(1 for r in pool if r["resolved"] and r["t"] <= pilot_cap * 60.0)

    non_agent = [
        float(r["server_seconds"]) - float(r["agent_seconds"] or 0.0)
        for r in records
        if r["task"] in pilot_set and r.get("server_seconds") is not None
    ]
    mean_non_agent = math.fsum(non_agent) / len(non_agent) if non_agent else None

    options = []
    for c in caps:
        cs = c * 60.0
        resolved_c = [min(r["t"], cs) for r in pool if r["resolved"] and r["t"] <= cs]
        times_min = sorted(t / 60.0 for t in resolved_c)
        dist = None
        if times_min:
            arr = np.array(times_min)
            dist = {
                "n": len(times_min),
                "min": times_min[0],
                "p25": float(np.percentile(arr, 25)),
                "median": float(np.percentile(arr, 50)),
                "p75": float(np.percentile(arr, 75)),
                "max": times_min[-1],
                "mean": math.fsum(times_min) / len(times_min),
            }
        mean_min_agent = math.fsum(min(r["t"], cs) for r in pool) / v if v else None
        block_hours = (
            4.0 * (mean_non_agent + mean_min_agent) / 3600.0
            if mean_non_agent is not None and mean_min_agent is not None
            else None
        )
        if block_hours is not None and block_hours > 0:
            extra = max(0, math.floor((soft_target - ledger_hours) / block_hours))
            n_c = min(n_milestone, completed + extra)
        else:
            n_c = completed
        bh = block_hours or 0.0
        # E-021 (reading b): the projection covers the full admitted milestone set, so the
        # soft-target question can fire; N_c stays the count affordable within the target.
        projected_total = ledger_hours + (n_milestone - completed) * bh
        options.append(
            {
                "cap_minutes": c,
                "resolved_rate": math.fsum(1.0 for r in pool if r["resolved"] and r["t"] <= cs) / v
                if v
                else None,
                "resolved_time_distribution_minutes": dist,
                "share_at_cap": math.fsum(1.0 for r in pool if r["t"] >= cs) / v if v else None,
                "projected_block_hours": block_hours,
                "projected_n_tasks": n_c,
                "projected_total_hours": projected_total,
                "assumed_sdd": POWER_Z * ASSUMED_SD_OUTCOME / math.sqrt(n_c) if n_c else None,
                "assumed_sdd_pp": POWER_Z * ASSUMED_SD_OUTCOME / math.sqrt(n_c) * 100.0
                if n_c
                else None,
                "assumed_ratio": math.exp(POWER_Z * ASSUMED_SD_LN_T / math.sqrt(n_c))
                if n_c
                else None,
                "exceeds_soft_target": projected_total > soft_target,
            }
        )

    recommended = None
    if k >= RECOMMEND_MIN_K:
        resolved_times = [r["t"] for r in pool if r["resolved"] and r["t"] <= pilot_cap * 60.0]
        recommended = next(
            (
                c
                for c in sorted(caps)
                if math.fsum(1.0 for t in resolved_times if t <= c * 60.0) / k >= RECOMMEND_SHARE
            ),
            None,
        )
    recommendation = (
        {"status": "recommend", "cap_minutes": recommended}
        if recommended is not None
        else {"status": "inconclusive", "cap_minutes": None}
    )

    return {
        "schema": 1,
        "label": "pilot, not a result",
        "pilot_task_order": pilot_order,
        "valid_runs": v,
        "resolved_within_pilot_cap": k,
        "completed_blocks": completed,
        "ledger_hours": ledger_hours,
        "admitted_milestone_tasks": n_milestone,
        "mean_non_agent_seconds": mean_non_agent,
        "soft_target_hours": soft_target,
        "assumed_sd_outcome": ASSUMED_SD_OUTCOME,
        "assumed_sd_ln_t": ASSUMED_SD_LN_T,
        "power_z": POWER_Z,
        "options": options,
        "recommendation": recommendation,
        "outside_measurable_range": k <= 1 or k >= v - 1,
        "blinding_note": BLINDING_NOTE,
    }


def render_doc(a: dict) -> str:
    """docs/bench/pilot-decision.md: every number is derived from pilot.json (marked)."""
    d = "<!-- derived: data/bench/analysis/pilot.json -->"
    lines = [
        "# Pilot decision (D13)",
        "",
        "<!-- sources: data/bench/analysis/pilot.json, configs/bench/budget.toml, "
        "configs/bench/limits.toml, data/bench/gpu-ledger.jsonl -->",
        "",
        "**pilot, not a result.** Pooled over both arms; no per-arm rate, time or difference "
        "is shown. Zack decides the cap, N and any soft-target approval from this document "
        "only, through a planning-chat decision.",
        "",
        f"- Valid pilot runs: {a['valid_runs']}; resolved within the pilot cap (K): "
        f"{a['resolved_within_pilot_cap']}. {d}",
        f"- Completed pilot blocks: {a['completed_blocks']}; admitted milestone tasks: "
        f"{a['admitted_milestone_tasks']}. {d}",
        f"- Ledger actual GPU hours (never lowered by re-scoring): {a['ledger_hours']:.2f}. {d}",
        "",
        "## Options per cap (R18 re-scoring)",
        "",
        "| cap (min) | pooled resolved rate | share at cap | block hours | N_c "
        "| projected total hours | assumed SDD (pp) | assumed ratio |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for o in a["options"]:
        rate = "—" if o["resolved_rate"] is None else f"{o['resolved_rate']:.1%}"
        share = "—" if o["share_at_cap"] is None else f"{o['share_at_cap']:.1%}"
        bh = "—" if o["projected_block_hours"] is None else f"{o['projected_block_hours']:.2f}"
        sdd = "—" if o["assumed_sdd_pp"] is None else f"{o['assumed_sdd_pp']:.1f}"
        ratio = "—" if o["assumed_ratio"] is None else f"{o['assumed_ratio']:.2f}"
        lines.append(
            f"| {o['cap_minutes']} | {rate} | {share} | {bh} | {o['projected_n_tasks']} | "
            f"{o['projected_total_hours']:.2f} | "
            f"{sdd} | {ratio} | {d}"
        )
    lines += [
        "",
        "The projected total GPU hours cover the full admitted milestone set: the ledger's "
        "actual hours + (admitted milestone tasks - completed pilot blocks) x block hours "
        "(decision E-021). N_c is the number of tasks affordable within the soft target. " + d,
        "",
        "Resolved-run agent-time distribution (minutes, re-scored at each cap):",
        "",
        "| cap (min) | n | min | p25 | median | p75 | max | mean |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for o in a["options"]:
        t = o["resolved_time_distribution_minutes"]
        if t is None:
            lines.append(f"| {o['cap_minutes']} | 0 | — | — | — | — | — | — | {d}")
        else:
            lines.append(
                f"| {o['cap_minutes']} | {t['n']} | {t['min']:.1f} | {t['p25']:.1f} | "
                f"{t['median']:.1f} | {t['p75']:.1f} | {t['max']:.1f} | {t['mean']:.1f} | {d}"
            )
    lines += [
        "",
        "The assumed SDD and ratio use variances fixed before any pilot data (sd 0.30 for the "
        "per-task difference on the 0-to-1 scale, sd 0.50 for the per-task difference of mean "
        "ln t): **assumption, not measured**. The empirical smallest detectable difference is "
        f"computed only after the campaign is COMPLETE (R9, B5). {d}",
        "",
        "## Recommendation",
        "",
    ]
    rec = a["recommendation"]
    if rec["status"] == "recommend":
        lines.append(
            f"Recommend cap **{rec['cap_minutes']} minutes**: the smallest c for which at least "
            f"90% of the K = {a['resolved_within_pilot_cap']} runs resolved within the pilot cap "
            f"had agent time at most c. {d}"
        )
    else:
        lines.append(
            f"**Inconclusive**: K = {a['resolved_within_pilot_cap']} is below the fixed minimum "
            f"of 10 (below it one run moves the share by more than 10 percentage points, so the "
            f"90% rule cannot tell the caps apart). The cap is left to Zack. {d}"
        )
    if a["outside_measurable_range"]:
        lines += [
            "",
            "**Flag: the pilot is outside the measurable range** — at most 1 of the valid pilot "
            "runs, or all but at most 1, were resolved. " + d,
        ]
    over = [o for o in a["options"] if o["exceeds_soft_target"]]
    if over:
        lines += [
            "",
            "## Soft target",
            "",
        ]
        for o in over:
            lines.append(
                f"Option c = {o['cap_minutes']}: running all {a['admitted_milestone_tasks']} "
                f"admitted milestone tasks projects {o['projected_total_hours']:.2f} GPU "
                f"hours, above the {a['soft_target_hours']:.0f}-hour soft target (N_c = "
                f"{o['projected_n_tasks']} tasks fit within it): **may the soft target be "
                f"exceeded?** This needs Zack's explicit approval in the scope decision. {d}"
            )
    lines += [
        "",
        "## Method",
        "",
        a["blinding_note"],
        "",
        "Pilot runs count as milestone data, re-scored under R18; no outcome of the pilot is "
        "reported as a result. The reserved pool is held back by D12's rule, not kept secret: "
        "its ids are public in the source datasets and derivable from the public seed.",
        "",
    ]
    return "\n".join(lines)


def analyze_campaign(campaign: str, root: Path = REPO_ROOT) -> dict:
    """Read the campaign's records, the ledger and the milestone manifest; write both outputs."""
    runs_dir = root / "data" / "bench" / "runs" / campaign
    records = [
        json.loads(p.read_text(encoding="utf-8")) for p in sorted(runs_dir.glob("*__*__*__a*.json"))
    ]
    manifest_path = root / "data" / "bench" / "sets" / "milestone.json"
    if not manifest_path.exists():
        raise ValueError("data/bench/sets/milestone.json missing — run sets write first (T-113)")
    order = [t["id"] for t in json.loads(manifest_path.read_text(encoding="utf-8"))["tasks"]]
    limits = tomllib.loads((root / "configs" / "bench" / "limits.toml").read_text())
    budget = tomllib.loads((root / "configs" / "bench" / "budget.toml").read_text())
    a = analyze_pilot(
        records,
        milestone_order=order,
        ledger_hours=ledger.total_seconds(root / "data" / "bench" / "gpu-ledger.jsonl") / 3600.0,
        n_milestone=len(order),
        caps=tuple(limits["cap_candidates"]),
        pilot_cap=limits["pilot_cap_minutes"],
        pilot_tasks=budget["pilot_tasks"],
        soft_target=budget["soft_target_hours"],
    )
    a["campaign"] = campaign
    a["generated_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
    analysis_dir = root / "data" / "bench" / "analysis"
    analysis_dir.mkdir(parents=True, exist_ok=True)
    (analysis_dir / "pilot.json").write_text(json.dumps(a, indent=1) + "\n", encoding="utf-8")
    doc = root / "docs" / "bench" / "pilot-decision.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text(render_doc(a), encoding="utf-8")
    print(
        f"PILOT ANALYZED valid={a['valid_runs']} resolved={a['resolved_within_pilot_cap']} "
        f"recommendation={a['recommendation']['status']}"
    )
    return a

"""R26 pilot rule (T-211 S2): cap, Tier B runs per arm, the pause checks and the margin.

The analysis is treatment-blinded (R34): the two arms are pooled before any statistic, and
no per-arm rate, time, count or difference is computed or written. It reads the pilot blocks
of the series plan and the valid runs of those units; for each cap candidate in {20, 30, 45}
it gives the at-cap share, the pooled resolved rate re-scored at that cap, the projected
block hours and the projected counted total with Tier B at 2 and at 1 run per arm. R25's
margin is 4 x (cap + O) - the projected block hours; the pause threshold is 80.0 - margin.
"""

from __future__ import annotations

import json
import math
import statistics
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

from .. import ledger
from .. import stats as step1
from . import series as series_mod
from .record import TOKEN_LIMIT_KIND, reason_kind

CAPS = (20, 30, 45)
PILOT_CAP = 45
MIN_VALID_RUNS = 24
CAP_EXCEED_LIMIT = 0.25
QUALITY_LOW = 0.25
QUALITY_HIGH = 0.80
LIMIT_REPLY_SHARE = 0.10
EXCLUDED_LIMIT = 0.05
HARD_CAP = 80.0
SOFT_TARGET = 65.0
REASONS = (
    "few-valid-runs",
    "quality-gate",
    "projected-above-threshold",
    "configuration-error",
    "limit-replies",
    "excluded-units",
)


def units(records: list[dict]) -> dict[tuple, list[dict]]:
    return series_mod.units_map(records)


def valid_runs(records: list[dict], tasks: set[str]) -> list[dict]:
    """Pooled valid runs of the pilot units, ordered independently of the arm labels."""
    pool = []
    for (task, _arm, index), attempts in units([r for r in records if r["task"] in tasks]).items():
        eff = series_mod.effective_attempt(attempts)
        if eff is None:
            continue
        pool.append(
            {
                "task": task,
                "index": index,
                "resolved": eff["outcome"] == "resolved",
                "t": step1.agent_time(eff),
                "capped": eff.get("limit_hit") == "time-cap",
                "record": eff,
            }
        )
    pool.sort(key=lambda r: (r["task"], r["index"], r["t"], r["resolved"]))
    return pool


def end_category(rec: Mapping) -> str:
    """R26's pooled diagnostic category, in this precedence (documented in statistics.md)."""
    requests = rec.get("requests") or []
    if any(
        r.get("kind") in ("main", "compaction") and r.get("status_class") == "configuration_error"
        for r in requests
    ):
        return "configuration error"
    if series_mod.is_infra_attempt(rec):
        return "transport or other infrastructure error"
    if rec.get("limit_hit") == "time-cap":
        return "time cap"
    if rec.get("limit_hit") == "request-cap":
        return "request cap"
    if reason_kind(rec.get("turn_end_reason")) == TOKEN_LIMIT_KIND:
        return "reply at the response limit ended the run"
    if rec.get("outcome") == "resolved":
        return "resolved"
    evaluation = rec.get("eval") or {}
    if evaluation.get("skipped") or not rec.get("patch_bytes"):
        return "empty patch"
    if evaluation:
        return "failing patch"
    return "other"


def analyze(
    records: list[dict],
    *,
    pilot_tasks: Sequence[str],
    all_milestone: int,
    n_tierb: int,
    ledger_hours: float,
    overhead_minutes: float,
    excluded_units: Sequence[Sequence] = (),
    caps: Sequence[int] = CAPS,
    pilot_cap: float = PILOT_CAP,
    hard_cap: float = HARD_CAP,
    soft_target: float = SOFT_TARGET,
) -> dict:
    tasks = set(pilot_tasks)
    pool = valid_runs(records, tasks)
    v = len(pool)
    completed = _completed_blocks(records, pilot_tasks, excluded_units)

    pilot_attempts = [r for r in records if r["task"] in tasks]
    non_agent = [
        float(r["server_seconds"]) - float(r.get("agent_seconds") or 0.0)
        for r in pilot_attempts
        if r.get("server_seconds") is not None
    ]
    mean_non_agent = math.fsum(non_agent) / len(non_agent) if non_agent else None

    per_cap: dict[str, dict] = {}
    layouts: dict[int, dict] = {}
    for c in caps:
        cs = float(c) * 60.0
        exceed = sum(1 for r in pool if r["t"] >= cs) / v if v else None
        pooled_rate = sum(1 for r in pool if r["resolved"] and r["t"] <= cs) / v if v else None
        mean_min_agent = math.fsum(min(r["t"], cs) for r in pool) / v if v else None
        block_hours = (
            4.0 * (mean_non_agent + mean_min_agent) / 3600.0
            if mean_non_agent is not None and mean_min_agent is not None
            else None
        )
        layouts[c] = {"exceed": exceed, "rate": pooled_rate, "block_hours": block_hours}

    chosen = 45
    if v:
        for c in sorted(caps):
            if layouts[c]["exceed"] is not None and layouts[c]["exceed"] <= CAP_EXCEED_LIMIT:
                chosen = c
                break
    chosen_bh = layouts.get(chosen, {}).get("block_hours")

    def projected(tierb_runs: int) -> float | None:
        if chosen_bh is None:
            return None
        return (
            ledger_hours
            + (all_milestone - completed) * chosen_bh
            + n_tierb * chosen_bh * (tierb_runs / 2.0)
        )

    for c in caps:
        lay = layouts[c]
        bh = lay["block_hours"]
        per_cap[str(c)] = {
            "exceed_share": lay["exceed"],
            "pooled_rate": lay["rate"],
            "block_hours": bh,
            "projected_total_tierb2": ledger_hours + (all_milestone - completed) * bh + n_tierb * bh
            if bh is not None
            else None,
            "projected_total_tierb1": ledger_hours
            + (all_milestone - completed) * bh
            + n_tierb * bh * 0.5
            if bh is not None
            else None,
        }

    p2 = projected(2)
    tierb_runs = 2 if p2 is not None and p2 <= soft_target else 1
    p1 = projected(1)
    margin = 4.0 * (chosen + overhead_minutes) / 60.0 - chosen_bh if chosen_bh is not None else None
    pause_threshold = hard_cap - margin if margin is not None else None

    reasons: list[str] = []
    if v < MIN_VALID_RUNS:
        reasons.append("few-valid-runs")
    rate_at_caps = per_cap.get(str(int(pilot_cap)), {}).get("pooled_rate")
    if rate_at_caps is None or rate_at_caps < QUALITY_LOW or rate_at_caps > QUALITY_HIGH:
        reasons.append("quality-gate")
    if p1 is not None and pause_threshold is not None and p1 > pause_threshold:
        reasons.append("projected-above-threshold")
    config_errors = sum(
        1
        for r in pilot_attempts
        if any(
            q.get("kind") in ("main", "compaction")
            and q.get("status_class") == "configuration_error"
            for q in (r.get("requests") or [])
        )
    )
    if config_errors:
        reasons.append("configuration-error")
    limit_replies = sum(
        1 for r in pool if reason_kind(r["record"].get("turn_end_reason")) == TOKEN_LIMIT_KIND
    )
    if v and limit_replies / v > LIMIT_REPLY_SHARE:
        reasons.append("limit-replies")
    total_units = len(pilot_tasks) * 4
    excluded = _excluded_count(records, pilot_tasks, excluded_units)
    if total_units and excluded / total_units > EXCLUDED_LIMIT:
        reasons.append("excluded-units")

    verdict = "PAUSE" if reasons else "SET"
    pass_rate = rate_at_caps
    result = {
        "verdict": verdict,
        "cap_minutes": chosen,
        "tierb_runs_per_arm": tierb_runs,
        "reasons": reasons,
        "valid_runs": v,
        "pass_rate_pilot_cap": pass_rate,
        "margin_hours": margin,
        "per_cap": per_cap,
        # Context the document needs; job consumers read only the D35 keys above.
        "schema": 1,
        "completed_blocks": completed,
        "excluded_units": excluded,
        "ledger_hours": ledger_hours,
        "overhead_minutes": overhead_minutes,
        "pause_threshold_hours": pause_threshold,
        "diagnostic": _diagnostic(pilot_attempts),
        "per_run": _per_run(pool),
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    return result


def _completed_blocks(records, pilot_tasks, excluded_units) -> int:
    unit_map = units(records)
    excluded = {tuple(u) for u in excluded_units}
    n = 0
    for task in pilot_tasks:
        complete = True
        for arm in ("B", "E"):
            for index in (0, 1):
                attempts = unit_map.get((task, arm, index), [])
                if series_mod.effective_attempt(attempts) is not None:
                    continue
                if len(attempts) >= 2 or (task, arm, index) in excluded:
                    continue
                complete = False
        n += complete
    return n


def _excluded_count(records, pilot_tasks, excluded_units) -> int:
    unit_map = units(records)
    excluded = {tuple(u) for u in excluded_units}
    n = 0
    for task in pilot_tasks:
        for arm in ("B", "E"):
            for index in (0, 1):
                key = (task, arm, index)
                attempts = unit_map.get(key, [])
                if series_mod.effective_attempt(attempts) is None and (
                    len(attempts) >= 2 or key in excluded
                ):
                    n += 1
    return n


def _diagnostic(records: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for r in records:
        category = end_category(r)
        counts[category] = counts.get(category, 0) + 1
    return counts


def _per_run(pool) -> dict:
    events = [int(r["record"].get("compaction_events") or 0) for r in pool]
    limits = [
        1 if reason_kind(r["record"].get("turn_end_reason")) == TOKEN_LIMIT_KIND else 0
        for r in pool
    ]
    return {
        "compaction_events": _summary(events),
        "limit_replies": _summary(limits),
    }


def _summary(values: list[int]) -> dict:
    if not values:
        return {"min": None, "median": None, "max": None}
    return {
        "min": min(values),
        "median": float(statistics.median(values)),
        "max": max(values),
    }


def print_line(result: Mapping) -> str:
    reasons = ",".join(result["reasons"]) if result["reasons"] else "-"
    return (
        f"PILOT-RULE {result['verdict']} cap={result['cap_minutes']} "
        f"tierb_runs_per_arm={result['tierb_runs_per_arm']} reasons={reasons}"
    )


def render_doc(result: Mapping) -> str:
    d = "<!-- derived: data/bench/analysis/s2-pilot.json -->"
    lines = [
        "# Pilot decision (R26)",
        "",
        "<!-- sources: data/bench/analysis/s2-pilot.json, configs/bench/step2/limits.toml, "
        "configs/bench/step2/budget.toml, configs/bench/step2/series.toml, "
        "src/smallbench/step2/pilot.py -->",
        "",
        f"**Pilot, not a result.** Verdict: **{result['verdict']}**; chosen cap "
        f"**{result['cap_minutes']} minutes**; Tier B runs per arm "
        f"**{result['tierb_runs_per_arm']}**; reasons: "
        f"{', '.join(result['reasons']) or 'none'}. {d}",
        "",
        "The analysis is treatment-blinded: both arms are pooled before any statistic and no "
        "per-arm figure appears here (R34). This is treatment-blinded adaptive cap selection: "
        "the cap is chosen from pooled data that also enter the results, so the ordinary "
        "intervals do not account for the uncertainty of choosing the cap from the same data.",
        "",
        f"- Valid pilot runs: {result['valid_runs']}; completed pilot blocks: "
        f"{result['completed_blocks']}; excluded pilot units: {result['excluded_units']}. {d}",
        f"- Ledger counted hours so far: {result['ledger_hours']:.2f}; overhead O: "
        f"{result['overhead_minutes']} minutes. {d}",
        "",
        "## Options per cap (R18 re-scoring)",
        "",
        "| cap (min) | at-cap share | pooled resolved rate | block hours | "
        "projected total, Tier B x2 | projected total, Tier B x1 |",
        "|---|---|---|---|---|---|",
    ]
    for c in ("20", "30", "45"):
        o = result["per_cap"][c]
        lines.append(
            f"| {c} | {_pct(o['exceed_share'])} | {_pct(o['pooled_rate'])} | "
            f"{_num(o['block_hours'])} | {_num(o['projected_total_tierb2'])} | "
            f"{_num(o['projected_total_tierb1'])} | {d}"
        )
    lines += [
        "",
        "The at-cap share counts a run whose agent time is at or above the candidate, so a "
        "run stopped at the 45-minute pilot cap exceeds every candidate. " + d,
        "",
        "## Rules",
        "",
        f"The cap is the smallest candidate whose at-cap share is at most 25%; if none meets "
        f"it, the cap is 45 and the share is reported. Tier B runs per arm is 2 when the "
        f"projected total at the chosen cap is at most the 65.0-hour soft target, otherwise "
        f"1. {d}",
        "",
        f"R25's margin is 4 x (cap + O) - the projected block hours = "
        f"{_num(result['margin_hours'])} hours, so the pause threshold is "
        f"{_num(result['pause_threshold_hours'])} counted hours. {d}",
        "",
        "## Pause checks",
        "",
        f"- fewer than {MIN_VALID_RUNS} valid pilot runs;",
        "- pooled pass rate at the pilot cap below 25% or above 80%;",
        "- projected total above the pause threshold even with Tier B at 1 run per arm;",
        "- any configuration error (R27) in a pilot run;",
        "- more than 10% of pilot runs ended by a reply at the response limit;",
        "- more than 5% of pilot units excluded as infrastructure errors.",
        "",
        "## Pooled diagnostic of how pilot runs ended",
        "",
        "| category | runs |",
        "|---|---|",
    ]
    for category, count in sorted(result["diagnostic"].items()):
        lines.append(f"| {category} | {count} | {d}")
    pr = result["per_run"]
    lines += [
        "",
        "| per valid run | min | median | max |",
        "|---|---|---|---|",
        f"| compaction events | {_num(pr['compaction_events']['min'])} | "
        f"{_num(pr['compaction_events']['median'])} | {_num(pr['compaction_events']['max'])} | {d}",
        f"| replies at the response limit | {_num(pr['limit_replies']['min'])} | "
        f"{_num(pr['limit_replies']['median'])} | {_num(pr['limit_replies']['max'])} | {d}",
        "",
    ]
    return "\n".join(lines)


def _pct(x) -> str:
    return "—" if x is None else f"{x:.1%}"


def _num(x) -> str:
    return "—" if x is None else f"{x:.2f}"


def analyze_series(
    series: str,
    *,
    root: Path,
    data_root: Path | None = None,
) -> dict:
    """Read the series' plan, records, sets and ledger; write both outputs; print the line."""
    data_root = Path(data_root or root)
    cfg = series_mod.load_series(root)[series]
    plan = series_mod.read_plan(series, cfg, code_root=root, data_root=data_root)
    if "campaigns" not in cfg:
        raise ValueError(f"pilot analysis needs a measured series, not {series!r}")
    pilot_n = int(cfg.get("pilot_blocks", 8))
    first = series_mod.candidate_campaign(cfg, 0)
    blocks = [b for b in plan.get("blocks", []) if b["campaign"] == first][:pilot_n]
    pilot_tasks = [b["task"] for b in blocks]
    records = series_mod.load_records(data_root, series_mod.campaigns_of(cfg, series))
    limits = series_mod.load_limits(root)
    budget = series_mod.load_budget(root)
    milestone = _manifest_count(root, series_mod._campaign_set(first))
    tierb = _manifest_count(root, "tierb")
    counted = ledger.total_seconds(
        series_mod.ledger_path(data_root),
        counted=True,
        counted_kinds=list(budget["counted"]),
    )
    status = series_mod.read_json(series_mod.sessions.status_path(data_root, series))
    result = analyze(
        records,
        pilot_tasks=pilot_tasks,
        all_milestone=milestone,
        n_tierb=tierb,
        ledger_hours=counted / 3600.0,
        overhead_minutes=float(limits["overhead_minutes"]),
        excluded_units=status.get("excluded_units", []),
        caps=tuple(limits["cap_candidates"]),
        pilot_cap=float(limits["pilot_cap_minutes"]),
        hard_cap=float(budget["hard_cap_hours"]),
        soft_target=float(budget["soft_target_hours"]),
    )
    out = Path(data_root) / "data/bench/analysis/s2-pilot.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    doc = Path(root) / "docs/bench/step2/pilot-decision.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text(render_doc(result), encoding="utf-8")
    print(print_line(result))
    return result


def _manifest_count(root: Path, name: str) -> int:
    path = Path(root) / "data/bench/sets" / f"{name}.json"
    if not path.exists():
        return 0
    return len(json.loads(path.read_text(encoding="utf-8")).get("tasks", []))

"""R20 campaign report (T-211 S4): the headline, R9's tables, R21 and the exploratory tables.

Only the agent-time ratio and Δ (with its guard) are results. Everything else is labelled
exploratory. The R34 blind ends only when series s2-measured is COMPLETE: before that the
command refuses, because a report computes per-arm figures.
"""

from __future__ import annotations

import json
import statistics
import tomllib
from datetime import UTC, datetime
from pathlib import Path

from .. import stats as step1
from . import censoring, shares, stats
from . import series as series_mod
from .record import TOKEN_LIMIT_KIND, reason_kind

TICKET_LABEL = {
    "s2-milestone": "pre-release tasks, contamination not excluded",
    "s2-tierb": "synthetic tasks created after both models' release",
}
REPORT_FILE = "reports/step2"
PER_SLOT_CTX = 65536
NEAR_CONTEXT_FRACTION = 0.9


def load_scope(data_root: Path) -> dict:
    path = Path(data_root) / "data/bench/runs/s2-measured/scope.json"
    if not path.exists():
        raise ValueError(f"{path} missing: the R26 scope must be set first")
    return json.loads(path.read_text(encoding="utf-8"))


def series_status(data_root: Path) -> str:
    path = series_mod.sessions.status_path(Path(data_root), "s2-measured")
    return str(series_mod.read_json(path).get("status", "NOT-STARTED"))


def build_tasks(records: list[dict], cap_minutes: float):
    """Units -> re-scored valid runs; excluded units keep their reason (R27)."""
    units = series_mod.units_map(records)
    tasks: dict = {}
    excluded = []
    not_counted = []
    valid = []
    for (task, arm, index), attempts in sorted(units.items()):
        eff = series_mod.effective_attempt(attempts)
        if eff is None:
            excluded.append(
                {
                    "task": task,
                    "arm": arm,
                    "index": index,
                    "reason": attempts[-1].get("infra_kind") or "infrastructure-error",
                    "attempts": len(attempts),
                }
            )
            continue
        for attempt in attempts:
            if attempt is not eff:
                not_counted.append(
                    {
                        "task": task,
                        "arm": arm,
                        "index": index,
                        "attempt": attempt.get("attempt"),
                        "outcome": attempt.get("outcome"),
                        "limit_hit": attempt.get("limit_hit"),
                    }
                )
        if cap_minutes > float(eff["cap_minutes"]):
            raise ValueError(
                f"decided cap {cap_minutes} exceeds run cap {eff['cap_minutes']} for "
                f"{task}/{arm}/{index}: R18 re-scoring needs c <= c0"
            )
        run = step1.rescore(eff, cap_minutes)
        run["censored"] = eff.get("limit_hit") == "time-cap"
        tasks.setdefault(task, {}).setdefault(arm, []).append(run)
        valid.append(eff)
    return tasks, excluded, not_counted, valid


def _label(campaign: str) -> str:
    return TICKET_LABEL.get(campaign, "exploratory; label not defined for this campaign")


def _d24_label(campaign: str) -> str:
    if campaign == "s2-milestone":
        return "pre-release tasks, contamination not excluded"
    if campaign == "s2-tierb":
        return "synthetic tasks created after both models' release"
    return "no D24 label applies"


def _effort_context(root: Path, data_root: Path) -> dict:
    arms = tomllib.loads((Path(root) / "configs/bench/step2/arms.toml").read_text())
    model = tomllib.loads((Path(root) / "configs/bench/step2/model.toml").read_text())
    effort = model.get("effort") or {}
    template = Path(root) / "configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl"
    default = "not recorded"
    if template.exists():
        for line in template.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("reasoning:"):
                default = stripped.split(":", 1)[1].strip()
                break
    return {
        "B_level": str(arms.get("effort_level") or "high"),
        "model_recommendation": effort.get("recommended_for_agentic_coding") or "none given",
        "template_default": default,
    }


def _proxy_overhead(data_root: Path) -> dict | None:
    raw = Path(data_root) / "data/bench/probe/step2"
    files = sorted(raw.glob("overhead-*/overhead.json")) if raw.exists() else []
    if not files:
        return None
    values = json.loads(files[-1].read_text(encoding="utf-8")).get("overheads_ms") or []
    if not values:
        return None
    return {
        "path": str(files[-1].relative_to(Path(data_root))),
        "n": len(values),
        "median_ms": float(statistics.median(values)),
        "p95_ms": float(sorted(values)[min(len(values) - 1, int(0.95 * len(values)))]),
    }


def _months(root: Path) -> dict[str, str]:
    path = Path(root) / "data/bench/sources/pool-2026.json"
    if not path.exists():
        return {}
    pool = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for task in pool.get("tasks", []):
        created = str(task.get("created_at") or "")
        if len(created) >= 7:
            out[task["instance_id"]] = created[:7]
    return out


def _month_table(tasks: dict, months: dict[str, str]) -> list[dict]:
    grouped: dict[str, dict] = {}
    for task_id, arms in sorted(tasks.items()):
        month = months.get(task_id)
        if month is None:
            continue
        row = grouped.setdefault(month, {"month": month, "tasks": 0, "B": [0, 0], "E": [0, 0]})
        row["tasks"] += 1
        for arm in stats.ARMS:
            for run in arms.get(arm, []):
                row[arm][0] += 1
                row[arm][1] += int(bool(run["resolved"]))
    rows = []
    for month in sorted(grouped):
        row = grouped[month]
        pooled_runs = row["B"][0] + row["E"][0]
        pooled_resolved = row["B"][1] + row["E"][1]
        rows.append(
            {
                "month": month,
                "tasks": row["tasks"],
                "B": _rate(row["B"]),
                "E": _rate(row["E"]),
                "pooled": _rate([pooled_runs, pooled_resolved]),
            }
        )
    return rows


def _rate(pair) -> float | None:
    return pair[1] / pair[0] if pair[0] else None


def _segments_summary(data_root: Path, campaign: str, records: list[dict]) -> list[dict]:
    """T-247: every R24 segment with its decision, commits and runs/blocks per arm."""
    status = series_mod.read_json(series_mod.sessions.status_path(Path(data_root), "s2-measured"))
    first = status.get("first_commit")
    segments = [
        {
            "index": 0,
            "from_commit": first,
            "to_commit": first,
            "decision": None,
            "paths": [],
            "at_utc": None,
        },
        *series_mod.segments_of(status),
    ]
    out = []
    for segment in segments:
        mine = [r for r in records if int(r.get("segment") or 0) == int(segment["index"])]
        out.append(
            {
                **{
                    key: segment.get(key)
                    for key in ("index", "from_commit", "to_commit", "decision", "paths", "at_utc")
                },
                "runs": {arm: sum(1 for r in mine if r.get("arm") == arm) for arm in ("B", "E")},
                "blocks": {
                    arm: len({r.get("task") for r in mine if r.get("arm") == arm})
                    for arm in ("B", "E")
                },
            }
        )
    return out


def _identity_entries(data_root: Path) -> list[dict]:
    """E-079: the R23 identity entries recorded in the series state."""
    status = series_mod.read_json(series_mod.sessions.status_path(Path(data_root), "s2-measured"))
    return series_mod.identity_entries(status)


def _per_arm_extras(valid: list[dict]) -> dict:
    out = {}
    for arm in stats.ARMS:
        records = [r for r in valid if r["arm"] == arm]
        main = [q for r in records for q in (r.get("requests") or []) if q.get("kind") == "main"]
        reasoning = sum(float(q.get("reasoning_tokens") or 0.0) for q in main)
        requests = [q for r in records for q in (r.get("requests") or [])]
        prompt_n = sum(int(q.get("prompt_n") or 0) for q in requests)
        cache_n = sum(int(q.get("cache_n") or 0) for q in requests)
        predicted_n = sum(int(q.get("predicted_n") or 0) for q in requests)
        prompt_ms = sum(float(q.get("prompt_ms") or 0.0) for q in requests)
        predicted_ms = sum(float(q.get("predicted_ms") or 0.0) for q in requests)
        usages = [u for r in records for u in (r.get("dsh_usages") or [])]
        turns = len(usages)
        input_tokens = sum(int(u.get("inputTokens") or 0) for u in usages)
        output_tokens = sum(int(u.get("outputTokens") or 0) for u in usages)
        ctxs = [r.get("max_context_tokens") for r in records if r.get("max_context_tokens")]
        near = sum(1 for c in ctxs if c >= NEAR_CONTEXT_FRACTION * PER_SLOT_CTX)
        tele = [r.get("telemetry") or {} for r in records]
        vram = [t["peak_vram_mib"] for t in tele if t.get("peak_vram_mib") is not None]
        cpu = [r.get("cpu_outside_run") or {} for r in records]
        means = [float(c["mean"]) for c in cpu if c.get("mean") is not None]
        p95s = [float(c["p95"]) for c in cpu if c.get("p95") is not None]
        compactions = [int(r.get("compaction_events") or 0) for r in records]
        out[arm] = {
            "n_runs": len(records),
            "reasoning_tokens_per_run": reasoning / len(records) if records else None,
            "cache_reuse": cache_n / (prompt_n + cache_n) if prompt_n + cache_n else None,
            "generation_tok_s": predicted_n / predicted_ms * 1000.0 if predicted_ms else None,
            "limit_replies": sum(
                1 for r in records if reason_kind(r.get("turn_end_reason")) == TOKEN_LIMIT_KIND
            ),
            "compaction_median": float(statistics.median(compactions)) if compactions else None,
            "compaction_max": max(compactions) if compactions else None,
            "cpu_mean": sum(means) / len(means) if means else None,
            "cpu_p95": sum(p95s) / len(p95s) if p95s else None,
            "turns": turns,
            "new_tokens_per_turn": input_tokens / turns if turns else None,
            "generated_tokens_per_turn": output_tokens / turns if turns else None,
            "prefill_ms": prompt_ms,
            "generation_ms": predicted_ms,
            "max_context_tokens": max(ctxs) if ctxs else None,
            "near_context_share": near / len(ctxs) if ctxs else None,
            "peak_vram_mib": max(vram) if vram else None,
            "majflt_growth": sum(int(t.get("majflt_growth") or 0) for t in tele),
            "vmswap_growth_kib": sum(int(t.get("vmswap_growth_kib") or 0) for t in tele),
            "pswpin_growth": sum(int(t.get("pswpin_growth") or 0) for t in tele),
            "time_cap_hits": sum(1 for r in records if r.get("limit_hit") == "time-cap"),
            "request_cap_hits": sum(1 for r in records if r.get("limit_hit") == "request-cap"),
        }
    return out


def _infra_attempts(records: list[dict]) -> dict:
    infra = [r for r in records if series_mod.is_infra_attempt(r)]
    by_kind: dict[str, int] = {}
    for r in infra:
        kind = r.get("infra_kind") or "unknown"
        by_kind[kind] = by_kind.get(kind, 0) + 1
    return {
        "count": len(infra),
        "server_seconds": sum(float(r.get("server_seconds") or 0.0) for r in infra),
        "by_kind": by_kind,
    }


def _effort_distribution(valid: list[dict]) -> list[dict]:
    counts: dict[tuple, int] = {}
    for r in valid:
        if r["arm"] != "E":
            continue
        for q in r.get("requests") or []:
            if q.get("kind") not in ("main", "compaction"):
                continue
            key = (q.get("effort"), q.get("budget"))
            counts[key] = counts.get(key, 0) + 1
    return [{"effort": k[0], "budget": k[1], "count": counts[k]} for k in sorted(counts, key=str)]


def analyze_campaign(
    campaign: str,
    *,
    root: Path,
    data_root: Path | None = None,
    out_dir: Path | None = None,
    status: str | None = None,
    aft_resamples: int = censoring.RESAMPLES,
    share_resamples: int = censoring.SHARE_RESAMPLES,
    bootstrap_resamples: int = step1.BOOTSTRAP_RESAMPLES,
) -> dict:
    data_root = Path(data_root or root)
    current = status if status is not None else series_status(data_root)
    if current != "COMPLETE":
        raise ValueError(
            f"R34: series s2-measured is {current}, not COMPLETE; no report is computed"
        )
    scope = load_scope(data_root)
    cap = float(scope["cap_minutes"])
    tierb_runs = int(scope["tierb_runs_per_arm"])
    reduced = series_mod.read_json(series_mod.reduced_path(data_root))
    reduced_decision = reduced.get("decision") if reduced else None
    records = series_mod.load_records(data_root, [campaign])
    if reduced:
        in_scope = set((reduced.get("blocks") or {}).get(campaign) or [])
        records = [r for r in records if r.get("task") in in_scope]
    tasks, excluded, not_counted, valid = build_tasks(records, cap)

    borrowed = None
    if campaign == "s2-tierb" and tierb_runs == 1:
        borrowed = _borrow(root, data_root)
    comparison = stats.analyze(
        tasks,
        resamples=bootstrap_resamples,
        borrowed=borrowed,
    )
    outcome = stats.outcome(comparison)
    r21 = censoring.analysis(
        tasks,
        cap,
        resamples=aft_resamples,
        share_resamples=share_resamples,
    )
    r21["flag"] = censoring.flag(
        (comparison.get("time_ratio") or {}).get("ci"), r21["share_at_cap"], r21["aft"]
    )
    at_cap = _at_cap(tasks, cap)
    analysis = {
        "schema": 1,
        "campaign": campaign,
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "cap_minutes": cap,
        "tierb_runs_per_arm": tierb_runs,
        "status": current,
        "label": _label(campaign),
        "d24_label": _d24_label(campaign),
        "secondary": campaign == "s2-tierb",
        "comparison": comparison,
        "headline": outcome["headline"],
        "verdict": outcome["verdict"],
        "guard": outcome["guard"],
        "time_change": {"x": outcome["x"], "ci": outcome["x_ci"]},
        "censoring": r21,
        "at_cap": at_cap,
        "excluded_units": excluded,
        "not_counted_attempts": not_counted,
        "infra_attempts": _infra_attempts(records),
        "segments": _segments_summary(data_root, campaign, records),
        "identity_entries": _identity_entries(data_root),
        "exploratory": {
            "per_arm": _per_arm_extras(valid),
            "shares": {
                arm: shares.compute([r for r in valid if r["arm"] == arm]) for arm in stats.ARMS
            },
            "effort_distribution_E": _effort_distribution(valid),
            "proxy_overhead": _proxy_overhead(data_root),
            "months": _month_table(tasks, _months(root)) if campaign == "s2-milestone" else [],
        },
        "levels": _effort_context(root, data_root),
        "scope_reduced": bool(reduced),
        "scope_reduced_decision": reduced_decision,
        "method_note": (
            "Treatment-blinded adaptive cap selection from pooled data that also enter the "
            "results: the intervals do not account for choosing the cap from the same data, "
            "and the results are not an independent fixed-cap validation."
        ),
    }
    analysis_dir = Path(out_dir) if out_dir is not None else Path(data_root) / "data/bench/analysis"
    analysis_dir.mkdir(parents=True, exist_ok=True)
    (analysis_dir / f"{campaign}.json").write_text(
        json.dumps(analysis, indent=1) + "\n", encoding="utf-8"
    )
    report_dir = Path(out_dir) if out_dir is not None else Path(root) / REPORT_FILE
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / f"{campaign}.md").write_text(render_report(analysis), encoding="utf-8")
    print(
        f"REPORT {campaign} status={current} included={comparison['n_included']} "
        f"excluded_units={len(excluded)}"
    )
    return analysis


def _borrow(root: Path, data_root: Path) -> dict:
    path = Path(data_root) / "data/bench/analysis/s2-milestone.json"
    if not path.exists():
        raise ValueError(
            "Tier B at 1 run per arm borrows Tier A's within-task variances: render "
            "s2-milestone first"
        )
    variance = json.loads(path.read_text(encoding="utf-8"))["comparison"]["variance"]
    borrowed = {}
    for scale in ("outcome", "ln_t"):
        comp = variance.get(scale) or {}
        if not comp.get("estimable"):
            raise ValueError(f"Tier A variance on {scale} is not estimable; cannot borrow")
        borrowed[scale] = {"B": comp["w_S"], "E": comp["w_T"]}
    return borrowed


def _at_cap(tasks: dict, cap_minutes: float) -> dict:
    cap_s = cap_minutes * 60.0
    runs = [r for arms in tasks.values() for arm in stats.ARMS for r in arms.get(arm, [])]
    at = sum(1 for r in runs if float(r["t"]) >= cap_s)
    return {"at_cap": at, "n_runs": len(runs), "share": at / len(runs) if runs else None}


def _fmt(x, nd=2):
    return "—" if x is None else f"{x:.{nd}f}"


def _pct(x):
    return "—" if x is None else f"{x:.1%}"


def _ci(ci, nd=2):
    return "—" if ci is None else f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def render_report(a: dict) -> str:
    campaign = a["campaign"]
    d = f"<!-- derived: data/bench/analysis/{campaign}.json -->"
    label = a["d24_label"]
    comp = a["comparison"]
    lines = [
        f"# Step 2 report: {campaign}",
        "",
        f"<!-- sources: data/bench/analysis/{campaign}.json, "
        "data/bench/runs/s2-measured/scope.json, configs/bench/step2/arms.toml, "
        "configs/bench/step2/model.toml, configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl, "
        "src/smallbench/step2/report.py, src/smallbench/step2/stats.py, "
        "src/smallbench/step2/censoring.py, src/smallbench/step2/shares.py -->",
        "",
        f"- Campaign status: {a['status']}; decided cap: {a['cap_minutes']:.0f} min; "
        f"Tier B runs per arm: {a['tierb_runs_per_arm']}; included tasks: "
        f"{comp['n_included']}. {d}",
        f"- Table label: {label}. {d}",
        f"- Label: {a['label']}. {d}",
        "",
        "## Headline (R20)",
        "",
        f"{'Secondary result (Tier B). ' if a.get('secondary') else ''}"
        f"**{a['headline']}.** Verdict: **{a['verdict']}**. Guard: {a['guard']}. {d}",
        "",
        "Only this time result and Δ are results; every other table below is exploratory.",
        "",
        f"## Primary: agent-time ratio E / B (agent time capped at {a['cap_minutes']:.0f} min)",
        "",
    ]
    tr = comp.get("time_ratio") or {}
    lines.append(
        f"Time ratio = {_fmt(tr.get('value'), 3)}, 95% CI {_ci(tr.get('ci'), 3)}; "
        f"changed agent time by {_fmt(a['time_change']['x'], 1)}% "
        f"(95% CI {_fmt((a['time_change']['ci'] or [None, None])[0], 1)}% to "
        f"{_fmt((a['time_change']['ci'] or [None, None])[1], 1)}%). {d}"
    )
    lines += [
        "",
        f"Pooled share of runs at the cap: {a['at_cap']['at_cap']} of "
        f"{a['at_cap']['n_runs']} valid runs ({_pct(a['at_cap']['share'])}). {d}",
        "",
        "## Guard: Δ = R_E − R_B (percentage points); ratio R_E / R_B",
        "",
    ]
    delta = comp.get("delta")
    if delta is None:
        lines.append(f"No included task: Δ is not defined. {d}")
    else:
        lines.append(
            f"Δ = {delta['pp']:.2f} pp, 95% CI {_ci(delta['ci_pp'])}; ratio R_E / R_B = "
            f"{_fmt((comp.get('ratio') or {}).get('value'), 3)}, 95% CI "
            f"{_ci((comp.get('ratio') or {}).get('ci'), 3)}. **Guard: {a['guard']}.** {d}"
        )
    lines += [
        "",
        "| arm | valid runs | resolved rate | pass@2 | pass@2 N |",
        "|---|---|---|---|---|",
    ]
    for arm in stats.ARMS:
        s = comp["arms"][arm]
        p2 = s["pass_at_2"]
        lines.append(
            f"| {arm} | {s['n_runs']} | {_fmt(s['rate'], 3)} | {_fmt(p2['value'], 3)} | "
            f"{p2['n_tasks']} | {d}"
        )
    lines += ["", f"R9's per-arm summary; {label}. {d}", ""]

    e_rate = (comp["arms"].get("E") or {}).get("rate")
    if e_rate is None:
        lines.append(f"B12: arm E's resolved rate is not defined. {d}")
    elif 0.20 <= e_rate <= 0.80:
        lines.append(f"B12: arm E's resolved rate {_pct(e_rate)} is within the 20-80% window. {d}")
    else:
        lines.append(
            f"**B12 flag: arm E's resolved rate {_pct(e_rate)} is outside the 20-80% window.** {d}"
        )
    lines += [
        "",
        "### Sensitivity (R9, B13): variance components and both SDDs",
        "",
        "| scale | v_obs | w_B | w_E | v_task | SE_ach | SE_proj | SDD_ach | SDD_proj |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    variance = comp.get("variance") or {}
    for scale in ("outcome", "ln_t"):
        c = variance.get(scale) or {"estimable": False, "reason": "not computed"}
        if not c.get("estimable"):
            lines.append(f"| {scale} | not estimable: {c.get('reason')} | | | | | | | | {d}")
        else:
            nd = 4 if scale == "ln_t" else 2
            lines.append(
                f"| {scale} | {_fmt(c['v_obs'], nd)} | {_fmt(c['w_S'], nd)} | "
                f"{_fmt(c['w_T'], nd)} | {_fmt(c['v_task'], nd)} | {_fmt(c['se_ach'], nd)} | "
                f"{_fmt(c['se_proj'], nd)} | {_fmt(c['sdd_ach'], nd)} | "
                f"{_fmt(c['sdd_proj'], nd)} | {d}"
            )
    if variance.get("borrowed"):
        lines += ["", f"Tier B: {variance['borrowed']}; {label}. {d}"]
    else:
        lines += ["", f"SDD = 2.80 × SE; {label}. {d}"]
    lines += [""]

    r21 = a["censoring"]
    share = r21["share_at_cap"]
    lines += [
        "## R21 censoring check (declared check, not a result)",
        "",
        "| arm | runs at the cap | valid runs | share |",
        "|---|---|---|---|",
    ]
    for arm in stats.ARMS:
        s = share["share"][arm]
        lines.append(f"| {arm} | {s['at_cap']} | {s['n_runs']} | {_pct(s['share'])} | {d}")
    lines += [
        "",
        f"Paired difference E − B = {_fmt(share['difference'], 3)}, 95% CI "
        f"{_ci(share['ci'], 3)} (R9's two-level bootstrap). {label}. {d}",
        "",
        f"Log-normal AFT fit (task fixed effects, one arm effect, right-censored at the cap): "
        f"ratio = {_fmt(r21['aft'].get('ratio'), 3)}, 95% CI "
        f"{_ci(r21['aft'].get('ci'), 3)}; resamples {r21['aft']['resamples']}, "
        f"non-converged {r21['aft']['nonconverged']}; tasks with every run censored left out "
        f"and counted: {r21['aft']['dropped_all_censored']}. {d}",
    ]
    if r21["aft"].get("not_estimable"):
        lines.append(f"**The censoring check is not estimable**: {r21['aft']['reason']}. {d}")
    if r21.get("flag"):
        lines += ["", f"**Flag: {r21['flag']}.** The flag changes no result. {d}"]
    lines += [""]

    lines += [
        "## Exploratory: shares of pooled agent time per arm (D32; not results)",
        "",
        "| arm | reasoning | output | cache-miss prefill | other prefill | compaction "
        "| non-server |",
        "|---|---|---|---|---|---|---|",
    ]
    for arm in stats.ARMS:
        s = a["exploratory"]["shares"][arm]["shares_percent"]
        lines.append(
            f"| {arm} | {_fmt(s['reasoning'], 1)}% | {_fmt(s['output'], 1)}% | "
            f"{_fmt(s['cache_miss_prefill'], 1)}% | {_fmt(s['other_prefill'], 1)}% | "
            f"{_fmt(s['compaction'], 1)}% | {_fmt(s['non_server'], 1)}% | {d}"
        )
    lines += ["", f"Percent of pooled agent time; {label}. {d}", ""]

    extras = a["exploratory"]["per_arm"]
    lines += [
        "## Exploratory: run-level counters per arm (not results)",
        "",
        "| arm | runs | reasoning tokens/run | cache reuse | generation tok/s | "
        "replies at limit | compaction median | compaction max | CPU mean | CPU p95 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for arm in stats.ARMS:
        e = extras[arm]
        lines.append(
            f"| {arm} | {e['n_runs']} | {_fmt(e['reasoning_tokens_per_run'], 0)} | "
            f"{_fmt(e['cache_reuse'], 3)} | {_fmt(e['generation_tok_s'], 1)} | "
            f"{e['limit_replies']} | {_fmt(e['compaction_median'], 1)} | "
            f"{_fmt(e['compaction_max'], 0)} | {_fmt(e['cpu_mean'], 1)} | "
            f"{_fmt(e['cpu_p95'], 1)} | {d}"
        )
    lines += ["", f"CPU figures are the outside-run use sampled through each run; {label}. {d}", ""]

    lines += [
        "## Exploratory: effort and budget as sent upstream, arm E (not a result)",
        "",
        "| effort | budget | requests |",
        "|---|---|---|",
    ]
    dist = a["exploratory"]["effort_distribution_E"]
    if dist:
        for row in dist:
            lines.append(f"| {row['effort']} | {row['budget']} | {row['count']} | {d}")
    else:
        lines.append(f"| — | — | 0 | {d}")
    lines += ["", f"Main and compaction requests; {label}. {d}", ""]

    overhead = a["exploratory"]["proxy_overhead"]
    lines += ["## Exploratory: proxy overhead (T-212, not a result)", ""]
    if overhead is None:
        lines.append(f"Not recorded. {d}")
    else:
        lines.append(
            f"Median {overhead['median_ms']:.1f} ms, p95 {overhead['p95_ms']:.1f} ms over "
            f"{overhead['n']} requests (`{overhead['path']}`). {d}"
        )
    lines += [""]

    if campaign == "s2-milestone":
        lines += [
            "## Exploratory: pass rate by task creation month (R20; not a result)",
            "",
            "| month | tasks | B rate | E rate | pooled rate |",
            "|---|---|---|---|---|",
        ]
        if a["exploratory"]["months"]:
            for row in a["exploratory"]["months"]:
                lines.append(
                    f"| {row['month']} | {row['tasks']} | {_pct(row['B'])} | "
                    f"{_pct(row['E'])} | {_pct(row['pooled'])} | {d}"
                )
        else:
            lines.append(f"| — | — | — | — | — | {d}")
        lines += ["", f"Declared exploratory; {label}. {d}", ""]

    lines += [
        "## Excluded units (R17: no effective attempt)",
        "",
        "| task | arm | index | reason | attempts |",
        "|---|---|---|---|---|",
    ]
    if a["excluded_units"]:
        for u in a["excluded_units"]:
            lines.append(
                f"| {u['task']} | {u['arm']} | {u['index']} | {u['reason']} | {u['attempts']} | {d}"
            )
    else:
        lines.append(f"| none | | | | | {d}")
    lines += ["", f"{label}. {d}", ""]

    nc = a.get("not_counted_attempts") or []
    lines += [
        "## Not-counted attempts (a settled unit's later attempts; E-078)",
        "",
        "| task | arm | index | attempt | outcome | limit |",
        "|---|---|---|---|---|---|",
    ]
    if nc:
        for u in nc:
            limit = u.get("limit_hit") or "—"
            lines.append(
                f"| {u['task']} | {u['arm']} | {u['index']} | {u['attempt']} | "
                f"{u['outcome']} | {limit} | {d}"
            )
    else:
        lines.append(f"| none | | | | | | {d}")
    lines += ["", f"{label}. {d}", ""]

    ia = a["infra_attempts"]
    lines += [
        "## Infrastructure-error attempts (not outcomes; R9 reports them separately)",
        "",
        f"Count: {ia['count']}; server time: {ia['server_seconds'] / 3600.0:.3f} GPU hours. {d}",
        "",
        "| kind | count |",
        "|---|---|",
    ]
    if ia["by_kind"]:
        for kind, n in sorted(ia["by_kind"].items()):
            lines.append(f"| {kind} | {n} | {d}")
    else:
        lines.append(f"| none | 0 | {d}")
    lines += [
        "",
        f"{label}. {d}",
        "",
        "## Exploratory: R9 extras (not results)",
        "",
        "| arm | runs | turns | new tok/turn | gen tok/turn | prefill ms | gen ms | cache reuse |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for arm in stats.ARMS:
        e = extras[arm]
        lines.append(
            f"| {arm} | {e['n_runs']} | {e['turns']} | {_fmt(e['new_tokens_per_turn'], 1)} | "
            f"{_fmt(e['generated_tokens_per_turn'], 1)} | {_fmt(e['prefill_ms'], 0)} | "
            f"{_fmt(e['generation_ms'], 0)} | {_fmt(e['cache_reuse'], 3)} | {d}"
        )
    lines += [
        "",
        "New tokens per turn = the agent's uncached prompt tokens per step (dsh usage); "
        "auxiliary requests such as compaction summaries are counted in server totals, not here.",
        "",
        "| arm | max context | near-65536 share | peak VRAM MiB | majflt | vmswap KiB "
        "| pswpin | time-cap | req-cap |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for arm in stats.ARMS:
        e = extras[arm]
        lines.append(
            f"| {arm} | {_fmt(e['max_context_tokens'], 0)} | {_fmt(e['near_context_share'], 3)} | "
            f"{_fmt(e['peak_vram_mib'], 0)} | {e['majflt_growth']} | {e['vmswap_growth_kib']} | "
            f"{e['pswpin_growth']} | {e['time_cap_hits']} | {e['request_cap_hits']} | {d}"
        )
    lines += ["", f"{label}. {d}", ""]

    lines += [
        "## Segments (R24)",
        "",
        "| segment | decision | from | to | changed frozen paths | B runs | E runs "
        "| B blocks | E blocks |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for segment in a["segments"]:
        paths = ", ".join(segment["paths"]) or "—"
        lines.append(
            f"| {segment['index']} | {segment['decision'] or '—'} "
            f"| {(segment['from_commit'] or '—')[:8]} | {(segment['to_commit'] or '—')[:8]} "
            f"| {paths} | {segment['runs']['B']} | {segment['runs']['E']} "
            f"| {segment['blocks']['B']} | {segment['blocks']['E']} | {d}"
        )
    lines += [
        "",
        f"Segment 0 is the series' first session; an authorized change starts the next one. {d}",
        "",
        "## Identity entries (R23, E-079)",
        "",
    ]
    if a["identity_entries"]:
        lines += ["| entry | decision | field | value |", "|---|---|---|---|"]
        for entry in a["identity_entries"]:
            values = entry.get("values") or {}
            for field in entry.get("fields") or list(values):
                lines.append(
                    f"| {entry['index']} | {entry['decision']} | {field} "
                    f"| {values.get(field)} | {d}"
                )
    else:
        lines.append(f"No identity entries have been recorded. {d}")
    lines += [
        "",
        f"An entry moves only the code hashes of the paths its decision's segment changed; "
        f"system, build and model values stay at the baseline. {d}",
        "",
    ]

    levels = a["levels"]
    lines += [
        "## Effort context (D23)",
        "",
        f"- Baseline effort level in both arms: {levels['B_level']}. {d}",
        f"- Model card's recommendation for agentic coding: {levels['model_recommendation']}. {d}",
        f"- Harness template's default level: {levels['template_default']}. {d}",
        "",
        a["method_note"],
        "",
    ]
    if a["scope_reduced"]:
        lines += [
            "The scope was reduced by decision "
            f"{a['scope_reduced_decision']} "
            "(data/bench/runs/s2-measured/scope-reduced.json).",
            "",
        ]
    return "\n".join(lines)

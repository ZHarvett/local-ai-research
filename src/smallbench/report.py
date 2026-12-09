"""R9/R10 campaign report (T-110 S4).

``render_campaign`` reads the attempt records of a campaign, applies the decided cap to every
valid run (R18 re-scoring), and writes data/bench/analysis/<campaign>.json plus a markdown
report reports/bench/<campaign>.md. Only the resolved-rate difference (primary) and the
agent-time ratio (secondary) are labelled results (R10); every other table is exploratory.
The variance components and smallest detectable differences (B5) are reported only once the
campaign status is COMPLETE (R9); before that the section says they are not yet computed.

Inputs the campaign bookkeeping provides (T-111/T-114): data/bench/runs/<campaign>/scope.json
with the decided ``cap_minutes`` and ``n_tasks`` (D14), and an optional status.json carrying a
``status`` field (COMPLETE gates the variance section).
"""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime
from pathlib import Path

from . import stats

REPO_ROOT = Path(__file__).resolve().parents[2]
PER_SLOT_CTX = 65536
NEAR_CONTEXT_FRACTION = 0.90  # within 10% of 65536 (R9)
BLINDING_NOTE = (
    "Treatment-blinded adaptive cap selection (D13): the cap was chosen from pooled data that "
    "also enter the results, so the ordinary intervals do not account for the uncertainty of "
    "choosing the cap from the same data; the results are not an independent fixed-cap "
    "validation. Results are on the milestone set, not a held-out evaluation (D12)."
)
# E-035 rule 2: the fixed Step 1 wording for every agent-time table, figure and heading.
CAP_LABEL = "agent time, capped at 20 minutes"
PILOT_RESCORE_CLAUSE = "including pilot runs re-scored from the 45-minute pilot cap"


def load_records(runs_dir: Path) -> list[dict]:
    return [
        json.loads(p.read_text(encoding="utf-8")) for p in sorted(runs_dir.glob("*__*__*__a*.json"))
    ]


def read_scope(runs_dir: Path) -> dict:
    p = runs_dir / "scope.json"
    if not p.exists():
        raise ValueError(f"{p} missing: the scope decision (T-114) sets cap_minutes and n_tasks")
    s = json.loads(p.read_text(encoding="utf-8"))
    return {"cap_minutes": float(s["cap_minutes"]), "n_tasks": int(s["n_tasks"])}


def read_status(runs_dir: Path) -> str:
    p = runs_dir / "status.json"
    if not p.exists():
        return "UNKNOWN"
    return str(json.loads(p.read_text(encoding="utf-8")).get("status", "UNKNOWN"))


def build_tasks(records: list[dict], cap_minutes: float):
    """Group attempts into units; re-score each effective run at the decided cap (R18).

    Returns (tasks, excluded, infra, valid): tasks[task][arm] is the list of re-scored valid
    runs; excluded lists units with no effective attempt; infra lists infrastructure-error
    attempts; valid lists the effective attempt records (for the descriptive extras).
    """
    units: dict = {}
    for r in records:
        units.setdefault((r["task"], r["arm"], r["index"]), []).append(r)
    tasks: dict = {}
    excluded: list = []
    infra: list = []
    valid: list = []
    for (task, arm, index), attempts in sorted(units.items()):
        infra.extend(a for a in attempts if a["outcome"] == "infrastructure-error")
        eff = stats.effective_attempt(attempts)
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
        if cap_minutes > float(eff["cap_minutes"]):
            raise ValueError(
                f"decided cap {cap_minutes} exceeds run cap {eff['cap_minutes']} for "
                f"{task}/{arm}/{index}: R18 re-scoring needs c <= c0"
            )
        tasks.setdefault(task, {}).setdefault(arm, []).append(stats.rescore(eff, cap_minutes))
        valid.append(eff)
    return tasks, excluded, infra, valid


def context_by_arm(valid: list[dict]) -> dict:
    out: dict = {}
    for arm in stats.ARMS:
        props = [r["props"] for r in valid if r["arm"] == arm and r.get("props")]
        slots = sorted({p.get("total_slots") for p in props if p.get("total_slots") is not None})
        ctx = sorted({p.get("n_ctx_slot") for p in props if p.get("n_ctx_slot") is not None})
        out[arm] = {"total_slots": slots, "n_ctx_slot": ctx, "n_props": len(props)}
    return out


def extras_by_arm(valid: list[dict]) -> dict:
    out: dict = {}
    for arm in stats.ARMS:
        rs = [r for r in valid if r["arm"] == arm]
        usage = [r.get("usage_totals") or {} for r in rs]
        steps = sum(int(u.get("steps") or 0) for u in usage)
        inp = sum(int(u.get("input_tokens") or 0) for u in usage)
        outp = sum(int(u.get("output_tokens") or 0) for u in usage)
        prompt_n = predicted_n = cache_n = cache_reqs = 0
        prompt_ms = predicted_ms = 0.0
        for r in rs:
            for q in r.get("requests") or []:
                prompt_n += int(q.get("prompt_n") or 0)
                predicted_n += int(q.get("predicted_n") or 0)
                prompt_ms += float(q.get("prompt_ms") or 0.0)
                predicted_ms += float(q.get("predicted_ms") or 0.0)
                if q.get("cache_n") is not None:
                    cache_n += int(q["cache_n"])
                    cache_reqs += 1
        ctxs = [r.get("max_context_tokens") for r in rs if r.get("max_context_tokens") is not None]
        near = sum(1 for c in ctxs if c >= NEAR_CONTEXT_FRACTION * PER_SLOT_CTX)
        vram = [
            (r.get("telemetry") or {}).get("peak_vram_mib")
            for r in rs
            if (r.get("telemetry") or {}).get("peak_vram_mib") is not None
        ]
        tele = [r.get("telemetry") or {} for r in rs]
        out[arm] = {
            "n_runs": len(rs),
            "turns": steps,
            "new_tokens_per_turn": inp / steps if steps else None,
            "generated_tokens_per_turn": outp / steps if steps else None,
            "prompt_n": prompt_n,
            "predicted_n": predicted_n,
            "prefill_ms": prompt_ms,
            "generation_ms": predicted_ms,
            "cache_reuse": cache_n / (prompt_n + cache_n)
            if prompt_n + cache_n and cache_reqs
            else None,
            "max_context_tokens": max(ctxs) if ctxs else None,
            "near_context_share": near / len(ctxs) if ctxs else None,
            "peak_vram_mib": max(vram) if vram else None,
            "majflt_growth": sum(int(t.get("majflt_growth") or 0) for t in tele),
            "vmswap_growth_kib": sum(int(t.get("vmswap_growth_kib") or 0) for t in tele),
            "pswpin_growth": sum(int(t.get("pswpin_growth") or 0) for t in tele),
            "time_cap_hits": sum(1 for r in rs if r.get("limit_hit") == "time-cap"),
            "request_cap_hits": sum(1 for r in rs if r.get("limit_hit") == "request-cap"),
        }
    return out


def cap_share(valid: list[dict], cap_minutes: float) -> dict:
    """E-035 rule 2(b): pooled share of effective runs recorded at the cap after R18.

    R9's agent time t is compared with the decided cap, so a time-cap run counts as recorded at
    the cap even when its raw agent_seconds stopped fractionally below it.
    """
    cap_s = float(cap_minutes) * 60.0
    at_cap = sum(1 for r in valid if stats.agent_time(r) >= cap_s)
    return {
        "at_cap": at_cap,
        "n_runs": len(valid),
        "share": at_cap / len(valid) if valid else None,
    }


def analyze_campaign(campaign: str, root: Path = REPO_ROOT, out_dir: Path | None = None) -> dict:
    runs_dir = root / "data" / "bench" / "runs" / campaign
    records = load_records(runs_dir)
    scope = read_scope(runs_dir)
    status = read_status(runs_dir)
    tasks, excluded, infra, valid = build_tasks(records, scope["cap_minutes"])
    comparison = stats.analyze(tasks)
    if status != "COMPLETE":
        comparison["variance"] = {
            "gated": True,
            "reason": f"campaign status is {status}; R9 computes variance only after COMPLETE",
        }
    infra_seconds = math.fsum(float(x.get("server_seconds") or 0.0) for x in infra)
    a = {
        "schema": 1,
        "campaign": campaign,
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "cap_minutes": scope["cap_minutes"],
        "scope_n_tasks": scope["n_tasks"],
        "status": status,
        "result_label": "Results (R10): only the primary difference and the secondary time ratio.",
        "comparison": comparison,
        "context": context_by_arm(valid),
        "extras": extras_by_arm(valid),
        "cap_share": cap_share(valid, scope["cap_minutes"]),
        "excluded_units": excluded,
        "infra_attempts": {
            "count": len(infra),
            "server_seconds": infra_seconds,
            "by_kind": {
                k: sum(1 for x in infra if x.get("infra_kind") == k)
                for k in sorted({x.get("infra_kind") for x in infra})
            },
        },
        "blinding_note": BLINDING_NOTE,
    }
    analysis_dir = out_dir if out_dir is not None else root / "data" / "bench" / "analysis"
    analysis_dir.mkdir(parents=True, exist_ok=True)
    (analysis_dir / f"{campaign}.json").write_text(json.dumps(a, indent=1) + "\n", encoding="utf-8")
    report_dir = out_dir if out_dir is not None else root / "reports" / "bench"
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / f"{campaign}.md").write_text(render_report(a), encoding="utf-8")
    print(
        f"REPORT {campaign} status={status} included={comparison['n_included']} "
        f"excluded_units={len(excluded)} infra={len(infra)}"
    )
    return a


def _fmt(x, nd=2):
    return "—" if x is None else f"{x:.{nd}f}"


def _ci(ci, nd=2):
    return "—" if ci is None else f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def _context_line(a: dict) -> str:
    parts = []
    for arm in stats.ARMS:
        c = a["context"][arm]
        slots = ",".join(str(s) for s in c["total_slots"]) or "—"
        ctx = ",".join(str(s) for s in c["n_ctx_slot"]) or "—"
        parts.append(f"{arm}: slots={slots}, per-slot ctx={ctx}")
    return "Context beside this table — " + "; ".join(parts) + "."


def render_report(a: dict) -> str:
    campaign = a["campaign"]
    d = f"<!-- derived: data/bench/analysis/{campaign}.json -->"
    comp = a["comparison"]
    lines = [
        f"# Benchmark report: {campaign}",
        "",
        f"<!-- sources: data/bench/runs/{campaign}/scope.json, "
        f"data/bench/analysis/{campaign}.json, data/bench/gpu-ledger.jsonl, "
        f"src/smallbench/stats.py -->",
        "",
        f"- Campaign status: {a['status']}; decided cap: {a['cap_minutes']:.0f} min; "
        f"scope N: {a['scope_n_tasks']}; included tasks: {comp['n_included']}. {d}",
        f"- {a['result_label']} {d}",
        "",
        a["blinding_note"],
        "",
        "## Results (R10)",
        "",
        "### Primary: resolved-rate difference Δ = R_T − R_S (percentage points)",
        "",
    ]
    delta = comp["delta"]
    if delta is None:
        lines.append(f"No included task: Δ is not defined. {d}")
    else:
        lines.append(
            f"**Δ = {delta['pp']:.2f} pp**, 95% CI {_ci(delta['ci_pp'])} "
            f"(N = {comp['n_included']} included tasks). {d}"
        )
        ratio = comp["ratio"]
        if ratio["value"] is None:
            lines.append(
                f"Ratio R_T / R_S is not defined: {ratio['reason']}. Δ alone is reported. {d}"
            )
        else:
            lines.append(
                f"Ratio R_T / R_S = {ratio['value']:.3f}, 95% CI {_ci(ratio['ci'], 3)}. {d}"
            )
    lines += [
        "",
        f"### Secondary: agent-time ratio (exp of mean ln t difference; {CAP_LABEL})",
        "",
    ]
    tr = comp["time_ratio"]
    if tr is None:
        lines.append(f"No included task: the time ratio is not defined. {d}")
    else:
        lines.append(
            f"**Time ratio = {tr['value']:.3f}**, 95% CI {_ci(tr['ci'], 3)} "
            f"(N = {comp['n_included']}). {d}"
        )
    cs = a["cap_share"]
    pct = "—" if cs["share"] is None else f"{cs['share']:.1%}"
    lines += [
        "",
        f"Pooled share of runs recorded at the cap ({CAP_LABEL}): {cs['at_cap']} of "
        f"{cs['n_runs']} effective runs ({pct}), {PILOT_RESCORE_CLAUSE}. {d}",
        "",
        "## Per-arm summary (exploratory; R_a feeds the primary result)",
        "",
        "| arm | valid runs | resolved rate R_a | pass@2 | pass@2 N |",
        "|---|---|---|---|---|",
    ]
    for arm in stats.ARMS:
        s = comp["arms"][arm]
        p2 = s["pass_at_2"]
        lines.append(
            f"| {arm} | {s['n_runs']} | {_fmt(s['rate'], 3)} | {_fmt(p2['value'], 3)} | "
            f"{p2['n_tasks']} | {d}"
        )
    lines += ["", _context_line(a), ""]
    rs = comp["arms"]["S"]["rate"]
    if rs is not None and not (0.20 <= rs <= 0.80):
        lines += [
            f"**Flag (B4): arm S resolved rate {rs:.1%} is outside the 20–80% window.** {d}",
            "",
        ]
    lines += ["## Sensitivity (B5): variance components and smallest detectable difference", ""]
    var = comp["variance"]
    if var.get("gated"):
        lines += [f"Not yet computed: {var['reason']}. {d}", ""]
    else:
        lines += [
            "| scale | v_obs | w_S | w_T | v_task | SE_ach | SE_proj | SDD_ach | SDD_proj |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for scale in ("outcome", "ln_t"):
            c = var[scale]
            if not c["estimable"]:
                lines.append(f"| {scale} | not estimable: {c['reason']} | | | | | | | | {d}")
            else:
                nd = 4 if scale == "ln_t" else 2
                lines.append(
                    f"| {scale} | {_fmt(c['v_obs'], nd)} | {_fmt(c['w_S'], nd)} | "
                    f"{_fmt(c['w_T'], nd)} | {_fmt(c['v_task'], nd)} | {_fmt(c['se_ach'], nd)} | "
                    f"{_fmt(c['se_proj'], nd)} | {_fmt(c['sdd_ach'], nd)} | "
                    f"{_fmt(c['sdd_proj'], nd)} | {d}"
                )
        lines += [
            "",
            f"The ln_t row is {CAP_LABEL}; N = {comp['n_included']} included tasks. {d}",
            "",
            "SDD = 2.80 × SE (one two-sided 5% test at 80% power). Outcome SDD in percentage "
            "points; ln t SDD as a ratio. There is no detection target (B5).",
            "",
            _context_line(a),
            "",
        ]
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
    lines += ["", _context_line(a), ""]
    ia = a["infra_attempts"]
    lines += [
        "## Infrastructure-error attempts (not outcomes; R9 reports them separately)",
        "",
        f"Count: {ia['count']}; server time: {ia['server_seconds'] / 3600.0:.3f} GPU hours. {d}",
        "",
        "| kind | count |",
        "|---|---|",
    ]
    for k, n in ia["by_kind"].items():
        lines.append(f"| {k} | {n} | {d}")
    lines += ["", _context_line(a), "", "## Exploratory extras (R9; not results)", ""]
    lines += [
        "| arm | runs | turns | new tok/turn | gen tok/turn | prefill ms | gen ms | cache reuse |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for arm in stats.ARMS:
        e = a["extras"][arm]
        lines.append(
            f"| {arm} | {e['n_runs']} | {e['turns']} | {_fmt(e['new_tokens_per_turn'], 1)} | "
            f"{_fmt(e['generated_tokens_per_turn'], 1)} | {_fmt(e['prefill_ms'], 0)} | "
            f"{_fmt(e['generation_ms'], 0)} | {_fmt(e['cache_reuse'], 3)} | {d}"
        )
    lines += [
        "",
        "New tokens per turn = the agent's uncached prompt tokens per step (dsh usage); "
        "auxiliary requests such as compaction summaries are counted in server totals, not here.",
        _context_line(a),
        "",
    ]
    lines += [
        "| arm | max context | near-65536 share | peak VRAM MiB | majflt | vmswap KiB | "
        "pswpin | time-cap | req-cap |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for arm in stats.ARMS:
        e = a["extras"][arm]
        lines.append(
            f"| {arm} | {_fmt(e['max_context_tokens'], 0)} | {_fmt(e['near_context_share'], 3)} | "
            f"{_fmt(e['peak_vram_mib'], 0)} | {e['majflt_growth']} | {e['vmswap_growth_kib']} | "
            f"{e['pswpin_growth']} | {e['time_cap_hits']} | {e['request_cap_hits']} | {d}"
        )
    lines += ["", _context_line(a), ""]
    return "\n".join(lines)

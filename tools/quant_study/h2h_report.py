"""T-237 S4: stage-1 C2/C6 head-to-head facts and report (not evidence).

    env PYTHONPATH=tools uv run python -m quant_study.h2h_report

Reads the S2 replies, the S3 evaluation and the GPU ledger, writes
data/bench/probe/step2/quant/h2h/stage1.json and docs/recon/step2/h2h-stage1.md.
Facts only: no recommendation and no threshold.
"""

from __future__ import annotations

import ast
import json
import pathlib
import random
import statistics
import sys
from datetime import UTC, datetime

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from quant_study import bcb, h2h  # noqa: E402

PROBE = REPO / "data/bench/probe/step2/quant/h2h"
SCHEDULE = PROBE / "schedule.json"
DATASET = REPO / "data/bench/cache/quant/bcb/v0.1.4.jsonl"
DOC = REPO / "docs/recon/step2/h2h-stage1.md"
LEDGER = REPO / "data/bench/gpu-ledger-step2.jsonl"
BOOTSTRAP_RESAMPLES = 10_000
BOOTSTRAP_SEED = 20261210


def load_json(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_dataset() -> dict[str, list[str]]:
    out = {}
    for line in DATASET.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            out[row["task_id"]] = list(ast.literal_eval(row.get("libs") or "[]"))
    return out


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def summary(values: list[float | int]) -> dict:
    clean = [float(value) for value in values if value is not None]
    if not clean:
        return {"median": None, "mean": None, "p90": None, "n": 0}
    return {
        "median": round(statistics.median(clean), 3),
        "mean": round(statistics.fmean(clean), 3),
        "p90": round(percentile(clean, 0.9), 3),
        "n": len(clean),
    }


def paired_counts(pairs: list[tuple[bool, bool]]) -> dict:
    both = sum(1 for c2, c6 in pairs if c2 and c6)
    only_c2 = sum(1 for c2, c6 in pairs if c2 and not c6)
    only_c6 = sum(1 for c2, c6 in pairs if not c2 and c6)
    neither = sum(1 for c2, c6 in pairs if not c2 and not c6)
    return {
        "both": both,
        "only_c2": only_c2,
        "only_c6": only_c6,
        "neither": neither,
        "differing": only_c2 + only_c6,
        "n": len(pairs),
    }


def bootstrap_difference(pairs: list[tuple[bool, bool]]) -> dict:
    """95% percentile interval for share(C2) - share(C6), paired over tasks."""
    count = len(pairs)
    if count == 0:
        return {
            "point": None,
            "low": None,
            "high": None,
            "resamples": BOOTSTRAP_RESAMPLES,
            "seed": BOOTSTRAP_SEED,
        }
    rng = random.Random(BOOTSTRAP_SEED)
    differences = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        sample = [pairs[rng.randrange(count)] for _ in range(count)]
        c2 = sum(1 for a, _b in sample if a) / count
        c6 = sum(1 for _a, b in sample if b) / count
        differences.append(c2 - c6)
    differences.sort()
    return {
        "point": round(
            sum(1 for a, _b in pairs if a) / count - sum(1 for _a, b in pairs if b) / count, 5
        ),
        "low": round(percentile(differences, 0.025), 5),
        "high": round(percentile(differences, 0.975), 5),
        "resamples": BOOTSTRAP_RESAMPLES,
        "seed": BOOTSTRAP_SEED,
    }


def detectability(pairs: list[tuple[bool, bool]]) -> dict:
    """The paired-difference standard error from the measured discordant shares."""
    counts = paired_counts(pairs)
    n = counts["n"]
    if n == 0:
        return {"differing_share": None, "se": None, "half_width_95": None, "n": 0}
    p_only_c2 = counts["only_c2"] / n
    p_only_c6 = counts["only_c6"] / n
    variance = p_only_c2 + p_only_c6 - (p_only_c2 - p_only_c6) ** 2
    se = (variance / n) ** 0.5
    return {
        "differing_share": round(counts["differing"] / n, 5),
        "se": round(se, 5),
        "half_width_95": round(1.96 * se, 5),
        "n": n,
    }


def reply_rows(model: str, task_ids: list[str]) -> list[dict]:
    rows = []
    for task_id in task_ids:
        path = bcb.result_path(model, task_id)
        if not path.exists():
            continue
        rows.append(load_json(path))
    return rows


def model_facts(model: str, task_ids: list[str], solved: dict) -> dict:
    rows = reply_rows(model, task_ids)
    ok = [row for row in rows if row.get("http_status") == 200]
    reasoning = [row.get("reasoning_tokens") for row in ok]
    content = [row.get("content_tokens") for row in ok]
    totals = [
        row["reasoning_tokens"] + row["content_tokens"]
        for row in ok
        if row.get("reasoning_tokens") is not None and row.get("content_tokens") is not None
    ]
    elapsed = [row.get("elapsed_s") for row in ok]
    timings = [row.get("timings") or {} for row in ok]
    predicted_n = sum(item.get("predicted_n") or 0 for item in timings)
    predicted_ms = sum(item.get("predicted_ms") or 0 for item in timings)
    prompt_n = sum(item.get("prompt_n") or 0 for item in timings)
    prompt_ms = sum(item.get("prompt_ms") or 0 for item in timings)
    hours = h2h.model_hours(model)
    solved_count = sum(1 for task_id in task_ids if solved.get(task_id))
    return {
        "replies": len(rows),
        "replies_200": len(ok),
        "non_200": len(rows) - len(ok),
        "empty_replies": sum(1 for row in ok if not (row.get("content") or "").strip()),
        "at_max_tokens": sum(1 for row in ok if row.get("finish_reason") == "length"),
        "reasoning_tokens": summary(reasoning),
        "content_tokens": summary(content),
        "total_tokens": summary(totals),
        "time_s": summary(elapsed),
        "total_time_s": round(sum(value for value in elapsed if value), 3),
        "decode_tokens_per_s": round(predicted_n / (predicted_ms / 1000), 3)
        if predicted_ms
        else None,
        "prefill_tokens_per_s": round(prompt_n / (prompt_ms / 1000), 3) if prompt_ms else None,
        "gpu_hours": round(hours, 5),
        "solved": solved_count,
        "solved_share": round(solved_count / len(task_ids), 5) if task_ids else None,
        "solved_per_gpu_hour": round(solved_count / hours, 5) if hours else None,
    }


def hours_by_kind(records: list[dict]) -> dict[str, float]:
    starts = {
        record["id"]: record
        for record in records
        if record.get("op") == "start" and record.get("kind") is not None
    }
    seconds: dict[str, float] = {}
    for record in records:
        if record.get("op") != "end":
            continue
        kind = record.get("kind")
        if kind is None:
            continue
        seconds[kind] = seconds.get(kind, 0.0) + (record.get("seconds") or 0.0)
        starts.pop(record.get("id"), None)
    for record in starts.values():
        seconds[record["kind"]] = (
            seconds.get(record["kind"], 0.0) + (record.get("reserve_minutes") or 0.0) * 60.0
        )
    return {kind: round(value / 3600.0, 2) for kind, value in sorted(seconds.items())}


def run_facts() -> dict:
    runs = [load_json(path) for path in sorted((h2h.H2H / "runs").glob("*.json"))]
    runs = [run for run in runs if not run.get("skipped")]
    acceptances = [value for run in runs for value in (run.get("draft_acceptance") or [])]
    vram = [run.get("vram") or {} for run in runs]
    return {
        "servers": len(runs),
        "mtp": sorted({run.get("mtp") for run in runs}),
        "draft_acceptance_median": (
            round(statistics.median(acceptances), 4) if acceptances else None
        ),
        "peak_rss_kb": max((run.get("peak_rss_kb") or 0 for run in runs), default=None) or None,
        "majflt_delta_total": sum(run.get("majflt_delta") or 0 for run in runs),
        "max_swap_kb": max((run.get("max_swap_kb") or 0 for run in runs), default=None),
        "min_free_mib": min(
            (item.get("min_free_mib") for item in vram if item.get("min_free_mib") is not None),
            default=None,
        ),
        "retried": [task for run in runs for task in (run.get("retried") or [])],
    }


def collect() -> dict:
    schedule = load_json(SCHEDULE)
    task_ids = [task["task_id"] for task in schedule["tasks"]]
    libraries = load_dataset()
    results = {model: load_json(PROBE / ("results-" + model + ".json")) for model in bcb.MODELS}
    solved = {
        model: {task_id: bool(value["pass"]) for task_id, value in results[model]["tasks"].items()}
        for model in bcb.MODELS
    }
    finished_both = [
        task_id
        for task_id in task_ids
        if bcb.finished("C2", task_id) and bcb.finished("C6", task_id)
    ]
    pairs = [
        (solved["C2"].get(task_id, False), solved["C6"].get(task_id, False))
        for task_id in finished_both
    ]
    counts = paired_counts(pairs)
    by_library = {}
    for task_id in finished_both:
        library = (libraries.get(task_id) or ["unknown"])[0]
        entry = by_library.setdefault(library, {"tasks": 0, "C2": 0, "C6": 0})
        entry["tasks"] += 1
        entry["C2"] += int(solved["C2"].get(task_id, False))
        entry["C6"] += int(solved["C6"].get(task_id, False))
    tasks = []
    for task_id in task_ids:
        row = {
            "task_id": task_id,
            "library": (libraries.get(task_id) or ["unknown"])[0],
            "finished": task_id in finished_both,
        }
        for model in bcb.MODELS:
            raw = bcb.result_path(model, task_id)
            saved = load_json(raw) if raw.exists() else {}
            row[model] = {
                "http_status": saved.get("http_status"),
                "pass": solved[model].get(task_id),
                "failure": (results[model]["tasks"].get(task_id) or {}).get("failure"),
                "elapsed_s": saved.get("elapsed_s"),
                "reasoning_tokens": saved.get("reasoning_tokens"),
                "content_tokens": saved.get("content_tokens"),
                "finish_reason": saved.get("finish_reason"),
            }
        tasks.append(row)
    facts = {
        "generated_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "schedule_tasks": len(task_ids),
        "finished_both": len(finished_both),
        "not_finished": [task_id for task_id in task_ids if task_id not in finished_both],
        "excluded": schedule["excluded"],
        "paired": counts,
        "difference": bootstrap_difference(pairs),
        "detectability": detectability(pairs),
        "libraries": [
            {"library": library, **entry} for library, entry in sorted(by_library.items())
        ],
        "models": {model: model_facts(model, finished_both, solved[model]) for model in bcb.MODELS},
        "failures": {model: results[model]["summary"].get("failures", {}) for model in bcb.MODELS},
        "runs": run_facts(),
        "gpu_hours_by_kind": hours_by_kind(h2h.ledger_records()),
        "tasks": tasks,
    }
    return facts


def render(facts: dict) -> str:
    c2, c6 = facts["models"]["C2"], facts["models"]["C6"]
    paired = facts["paired"]
    diff = facts["difference"]
    runs = facts["runs"]
    lines = [
        "# Quant head-to-head, stage 1; not evidence",
        "",
        "T-237, 10 December 2026. C2 against C6 on BigCodeBench-Hard, run from "
        "data/bench/probe/step2/quant/h2h/schedule.json on the b13085 scout build with "
        "T-230's settings and MTP on at depth 1. Not evidence (D22): the build is not the "
        "pin, and no figure here enters a Step 2 result.",
        "",
        "<!-- sources: data/bench/probe/step2/quant/h2h/stage1.json, "
        "data/bench/probe/step2/quant/h2h/results-C2.json, "
        "data/bench/probe/step2/quant/h2h/results-C6.json, "
        "data/bench/probe/step2/quant/h2h/schedule.json, "
        "data/bench/probe/step2/quant/h2h/prep.json, "
        "data/bench/gpu-ledger-step2.jsonl -->",
        "",
        "Evaluation used the pinned image's `--selective_evaluate` over the 143 kept tasks "
        "under decision E-048.",
        "",
        "The evaluate call carries no `--pass_k`, so the image's own default applies, under "
        "decision E-049.",
        "",
        "## Tasks",
        "",
        f"The schedule kept {facts['schedule_tasks']} tasks; both models finished "
        f"{facts['finished_both']}. The five ground-truth exclusions fixed before any "
        "model output were " + ", ".join(facts["excluded"]) + ".",
        "",
        "```text",
        "not finished by both: " + (", ".join(facts["not_finished"]) or "none"),
        "```",
        "",
        "## Solved",
        "",
        "```text",
        "model  solved  tasks  share",
        f"C2     {c2['solved']:6d}  {facts['finished_both']:5d}  {c2['solved_share']:.4f}",
        f"C6     {c6['solved']:6d}  {facts['finished_both']:5d}  {c6['solved_share']:.4f}",
        "```",
        "",
        "## Paired table",
        "",
        "```text",
        "both  only C2  only C6  neither  differing  tasks  differing share",
        f"{paired['both']:4d}  {paired['only_c2']:7d}  {paired['only_c6']:7d}  "
        f"{paired['neither']:7d}  {paired['differing']:9d}  {paired['n']:5d}  "
        f"{facts['detectability']['differing_share']:.4f}",
        "```",
        "",
        f"The difference in solved share, C2 minus C6, is {diff['point']:.4f} with a 95% "
        f"interval from {diff['low']:.4f} to {diff['high']:.4f} (paired bootstrap over "
        f"tasks, {diff['resamples']} resamples, seed {diff['seed']}). "
        "<!-- derived: stage1.json -->",
        "",
        "## Solved counts by library",
        "",
        "The dataset's `libs` field is a list; the table groups by its first entry. "
        "The dataset has no separate domain field.",
        "",
        "```text",
        "library  tasks  C2 solved  C6 solved",
    ]
    for entry in facts["libraries"]:
        lines.append(
            f"{entry['library']:<24} {entry['tasks']:5d}  {entry['C2']:9d}  {entry['C6']:9d}"
        )
    lines += [
        "```",
        "",
        "## Tokens per task",
        "",
        "Counted by the server's /tokenize on each reply's reasoning text and content, "
        "over replies with HTTP 200.",
        "",
        "```text",
        "model  kind     median       mean        p90         n",
    ]
    for model, stats in (("C2", c2), ("C6", c6)):
        for kind in ("reasoning_tokens", "content_tokens", "total_tokens"):
            item = stats[kind]
            lines.append(
                f"{model:<5}  {kind:<14} {item['median']:>9}  {item['mean']:>9}  "
                f"{item['p90']:>9}  {item['n']:>5}"
            )
    lines += [
        "```",
        "",
        "```text",
        "model  replies  at max_tokens  no extractable code  non-200  empty replies",
        f"C2     {c2['replies']:7d}  {c2['at_max_tokens']:13d}  "
        f"{(facts['failures']['C2'].get('no code') or 0):19d}  {c2['non_200']:7d}  "
        f"{c2['empty_replies']:13d}",
        f"C6     {c6['replies']:7d}  {c6['at_max_tokens']:13d}  "
        f"{(facts['failures']['C6'].get('no code') or 0):19d}  {c6['non_200']:7d}  "
        f"{c6['empty_replies']:13d}",
        "```",
        "",
        "## Time and rates",
        "",
        "Time per task is the request's elapsed time as saved by the harness; the rates "
        "sum the server's `timings` over the HTTP 200 replies.",
        "",
        "```text",
        "model  time s median  time s mean  total generation s  decode tok/s  prefill tok/s  "
        "GPU h  solved/GPU h",
        f"C2     {c2['time_s']['median']:13}  {c2['time_s']['mean']:10}  "
        f"{c2['total_time_s']:17}  {c2['decode_tokens_per_s']:12}  "
        f"{c2['prefill_tokens_per_s']:12}  {c2['gpu_hours']:5}  {c2['solved_per_gpu_hour']}",
        f"C6     {c6['time_s']['median']:13}  {c6['time_s']['mean']:10}  "
        f"{c6['total_time_s']:17}  {c6['decode_tokens_per_s']:12}  "
        f"{c6['prefill_tokens_per_s']:12}  {c6['gpu_hours']:5}  {c6['solved_per_gpu_hour']}",
        "```",
        "",
        "## Failure types",
        "",
        "```text",
        "model  failure         count",
    ]
    for model in bcb.MODELS:
        for failure, count in sorted(facts["failures"][model].items()):
            lines.append(f"{model:<5}  {failure:<14}  {count:5d}")
    lines += [
        "```",
        "",
        "## MTP and server",
        "",
        "```text",
        "servers  MTP setting       draft acceptance median  peak RSS kB  major faults  "
        "max swap kB  min free VRAM MiB",
        f"{runs['servers']:7d}  {', '.join(runs['mtp']):<17}  "
        f"{runs['draft_acceptance_median']:23}  {runs['peak_rss_kb']:11}  "
        f"{runs['majflt_delta_total']:12}  {runs['max_swap_kb']:11}  {runs['min_free_mib']:17}",
        "```",
        "",
        "Infrastructure failures retried once with the same seed: "
        + (", ".join(runs["retried"]) or "none")
        + ".",
        "",
        "## GPU hours by kind",
        "",
        "```text",
        "KIND  hours",
    ]
    for kind, hours in facts["gpu_hours_by_kind"].items():
        lines.append(f"{kind:<6} {hours:6.2f}")
    lines += [
        "```",
        "",
        "## What this sample can show",
        "",
        f"The two models differed on {paired['differing']} of {paired['n']} tasks "
        f"({facts['detectability']['differing_share']:.4f}). With that measured share of "
        f"differing tasks the paired-difference standard error is "
        f"{facts['detectability']['se']:.4f}, so a 95% paired comparison of this size has a "
        f"half-width of about {facts['detectability']['half_width_95']:.4f}: differences "
        f"smaller than that cannot be told apart from noise, while larger differences can. "
        "The interval does not correct for the cap or for any stopping decision. "
        "<!-- derived: stage1.json -->",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    facts = collect()
    (PROBE / "stage1.json").write_text(json.dumps(facts, indent=2) + "\n", encoding="utf-8")
    DOC.write_text(render(facts), encoding="utf-8")
    print("wrote " + str(PROBE / "stage1.json") + " and " + str(DOC))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

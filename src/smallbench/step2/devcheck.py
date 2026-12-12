"""T-219's dev policy check (T-211 S3): the DEVCHECK line and its per-task table.

A turn class is limited when the policy gives it a level below ``arms.toml``'s
``effort_level`` or any budget other than ``none``. Under E-069 a limited class is judged when
each arm has at least 10 main replies in it and at least 10 of arm B's main replies exceed the
class's budget; any other limited class is descriptive and left out of m. A judged class is
reduced when arm E's mean reasoning tokens per main reply is below arm B's. The check PASSes
on T-219 S2's five conditions, with the mismatch count scoped to main and compaction requests
(D23 and B11; E-069).

E-063 rule 3 adds a descriptive per-task table, outside the PASS rule: per task and arm, the
main, compaction and title request counts and the reasoning, output, new-prompt, cached and
total tokens, with per-arm totals and E-over-B ratios. ``compute`` returns it under
``per_task`` (the tool's JSON output); ``print_table`` renders it after the DEVCHECK line.
"""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace

from . import classify as classify_mod
from . import series as series_mod
from .record import TOKEN_LIMIT_KIND, reason_kind

MIN_REPLIES = 10
LEVEL_RANK = {"low": 0, "medium": 1, "high": 2, "xhigh": 3}
SOLVED_SLACK = 2
TURN_CLASSES = ("first", "compaction", "error", "repeat", "success", "other")
BUDGETS = ("none", 1024, 2048, 4096, 8192, 12288)


def load_policy_file(path: Path):
    """The D31 policy file's fields, read directly (effortctl is a separate project)."""
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))

    def field(name):
        value = data.get(name)
        return None if value in (None, "none") else value

    levels = data.get("levels") or []
    if not levels:
        raise ValueError(f"{path}: levels must be a non-empty list")
    table = data.get("classes") or {}
    if set(table) != set(TURN_CLASSES):
        raise ValueError(f"{path}: classes must be exactly {list(TURN_CLASSES)}")
    classes = {}
    for name in TURN_CLASSES:
        entry = table[name]
        if entry.get("level") not in levels:
            raise ValueError(f"{path}: classes.{name}.level {entry.get('level')!r} not valid")
        if entry.get("budget") not in BUDGETS:
            raise ValueError(f"{path}: classes.{name}.budget {entry.get('budget')!r} not valid")
        classes[name] = (entry["level"], entry["budget"])
    return SimpleNamespace(
        effort_field=field("effort_field"),
        budget_field=field("budget_field"),
        switching=data.get("switching"),
        levels=tuple(levels),
        classes=classes,
    )


def _load_policy(path: Path):
    return load_policy_file(path)


def _records(root: Path, data_root: Path, series: str) -> list[dict]:
    cfg = series_mod.load_series(root).get(series)
    campaigns = series_mod.campaigns_of(cfg, series) if cfg else [series]
    return series_mod.load_records(data_root, campaigns)


def _main_replies(records: list[dict], turn_class: str) -> list[float]:
    out = []
    for r in records:
        for request in r.get("requests") or []:
            if request.get("kind") == "main" and request.get("turn_class") == turn_class:
                tokens = request.get("reasoning_tokens")
                if tokens is not None:
                    out.append(float(tokens))
    return out


def _main_count(records: list[dict], turn_class: str) -> int:
    return sum(
        1
        for r in records
        for request in r.get("requests") or []
        if request.get("kind") == "main" and request.get("turn_class") == turn_class
    )


def _effective(records: list[dict]) -> list[dict]:
    units = series_mod.units_map(records)
    out = []
    for key in sorted(units):
        eff = series_mod.effective_attempt(units[key])
        if eff is not None:
            out.append(eff)
    return out


def _left_out_label(request: Mapping) -> str:
    """The kind of a request the mismatch check leaves out (E-069)."""
    if request.get("path") == "/health":
        return "health"
    request_class = _request_class(request)
    return request_class if request_class in ("title", "other") else str(request.get("kind"))


def _above_budget(records: list[dict], turn_class: str, budget) -> int:
    """Main replies whose reasoning tokens exceed the class's budget (E-069)."""
    if budget in (None, "none"):
        return 0
    return sum(1 for tokens in _main_replies(records, turn_class) if tokens > float(budget))


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _expected(policy, effort_level: str, turn: str):
    level, budget = policy.classes[turn]
    if policy.effort_field is None:
        expected_level = None
    elif policy.switching == "cache-safe":
        expected_level = level
    else:
        expected_level = effort_level
    expected_budget = None if policy.budget_field is None or budget == "none" else budget
    return expected_level, expected_budget


def _normalize(value):
    return None if value in (None, "", "none") else value


TABLE_METRICS = (
    "main",
    "compaction",
    "title",
    "reasoning_tokens",
    "output_tokens",
    "prompt_n",
    "cache_n",
    "total_tokens",
)


def _request_class(request: Mapping) -> str:
    value = request.get("request_class")
    if value:
        return str(value)
    kind = request.get("kind")
    return kind if kind in ("main", "compaction") else "other"


def _task_row(rec: Mapping) -> dict:
    row = {"task": rec.get("task"), **dict.fromkeys(TABLE_METRICS, 0)}
    for request in rec.get("requests") or []:
        if request.get("kind") not in ("main", "compaction", "other"):
            continue
        request_class = _request_class(request)
        if request_class in row:
            row[request_class] += 1
        prompt_n = int(request.get("prompt_n") or 0)
        predicted_n = int(request.get("predicted_n") or 0)
        row["reasoning_tokens"] += int(request.get("reasoning_tokens") or 0)
        row["output_tokens"] += predicted_n
        row["prompt_n"] += prompt_n
        row["cache_n"] += int(request.get("cache_n") or 0)
        row["total_tokens"] += prompt_n + predicted_n
    return row


def _totals(rows: list[dict]) -> dict:
    return {name: sum(row[name] for row in rows) for name in TABLE_METRICS}


def _ratios(numerator: Mapping, denominator: Mapping) -> dict:
    return {
        name: (numerator[name] / denominator[name] if denominator[name] else None)
        for name in TABLE_METRICS
    }


def _per_task(records_b: list[dict], records_e: list[dict]) -> dict:
    rows_b = [_task_row(r) for r in records_b]
    rows_e = [_task_row(r) for r in records_e]
    total_b = _totals(rows_b)
    total_e = _totals(rows_e)
    by_task_b = {row["task"]: row for row in rows_b}
    return {
        "rows_B": rows_b,
        "rows_E": rows_e,
        "total_B": total_b,
        "total_E": total_e,
        "ratio_E_over_B": _ratios(total_e, total_b),
        "ratios_by_task": [
            {"task": row["task"], **_ratios(row, by_task_b[row["task"]])}
            for row in rows_e
            if row["task"] in by_task_b
        ],
    }


def compute(series_b: str, series_e: str, *, root: Path, data_root: Path | None = None) -> dict:
    data_root = Path(data_root or root)
    arms = tomllib.loads((Path(root) / "configs/bench/step2/arms.toml").read_text())
    effort_level = str(arms.get("effort_level") or "high")
    policy_path = (Path(root) / arms["arms"]["E"]["policy"]).resolve()
    policy = _load_policy(policy_path)
    raw_b = _records(root, data_root, series_b)
    raw_e = _records(root, data_root, series_e)
    # Dev data only (R28): records written before T-244 carry the old purpose-field classes.
    classify_mod.reclassify(raw_b, data_root)
    classify_mod.reclassify(raw_e, data_root)
    effective_b = _effective(raw_b)
    effective_e = _effective(raw_e)
    records_b, records_e = effective_b, effective_e

    config_errors = 0
    for records in (records_b, records_e):
        for r in records:
            config_errors += sum(
                1
                for q in r.get("requests") or []
                if q.get("kind") in ("main", "compaction")
                and q.get("status_class") == "configuration_error"
            )

    mismatches = 0
    left_out: dict[str, int] = {}
    for r in records_e:
        for q in r.get("requests") or []:
            if q.get("kind") not in ("main", "compaction"):
                label = _left_out_label(q)
                left_out[label] = left_out.get(label, 0) + 1
                continue
            turn = q.get("turn_class")
            if turn not in policy.classes:
                mismatches += 1
                continue
            level, budget = _expected(policy, effort_level, turn)
            matches = _normalize(q.get("effort")) == _normalize(level) and _normalize(
                q.get("budget")
            ) == _normalize(budget)
            if not matches:
                mismatches += 1

    judged = 0
    reduced = 0
    insufficient = 0
    classes = []
    for name in TURN_CLASSES:
        level, budget = policy.classes[name]
        limited = LEVEL_RANK.get(level, -1) < LEVEL_RANK.get(effort_level, -1) or budget != "none"
        replies_b = _main_replies(records_b, name)
        replies_e = _main_replies(records_e, name)
        above = _above_budget(records_b, name, budget)
        row = {
            "class": name,
            "level": level,
            "budget": budget,
            "limited": limited,
            "main_B": _main_count(records_b, name),
            "mean_B": _mean(replies_b),
            "main_E": _main_count(records_e, name),
            "mean_E": _mean(replies_e),
            "above_budget_B": above,
            "judged": False,
            "reduced": None,
            "state": "-",
        }
        if limited:
            if (
                row["main_B"] >= MIN_REPLIES
                and row["main_E"] >= MIN_REPLIES
                and above >= MIN_REPLIES
            ):
                row["judged"] = True
                row["state"] = "judged"
                judged += 1
                if row["mean_E"] is not None and row["mean_B"] is not None:
                    row["reduced"] = row["mean_E"] < row["mean_B"]
                    if row["reduced"]:
                        reduced += 1
            else:
                row["state"] = "descriptive"
                insufficient += 1
        classes.append(row)

    limit_b = sum(
        1
        for r in _effective(records_b)
        if reason_kind(r.get("turn_end_reason")) == TOKEN_LIMIT_KIND
    )
    limit_e = sum(
        1
        for r in _effective(records_e)
        if reason_kind(r.get("turn_end_reason")) == TOKEN_LIMIT_KIND
    )
    solved_b = sum(1 for r in _effective(records_b) if r.get("outcome") == "resolved")
    solved_e = sum(1 for r in _effective(records_e) if r.get("outcome") == "resolved")
    agent_b = sum(float(r.get("agent_seconds") or 0.0) for r in _effective(records_b))
    agent_e = sum(float(r.get("agent_seconds") or 0.0) for r in _effective(records_e))
    time_ratio = agent_e / agent_b if agent_b else 0.0

    passed = (
        config_errors == 0
        and mismatches == 0
        and judged >= 1
        and reduced == judged
        and limit_e <= limit_b
        and solved_e >= solved_b - SOLVED_SLACK
    )
    return {
        "config_errors": config_errors,
        "policy_mismatches": mismatches,
        "left_out": left_out,
        "classes": classes,
        "classes_reduced": reduced,
        "classes_judged": judged,
        "classes_insufficient": insufficient,
        "limit_replies_B": limit_b,
        "limit_replies_E": limit_e,
        "solved_B": solved_b,
        "solved_E": solved_e,
        "time_ratio": time_ratio,
        "verdict": "PASS" if passed else "FAIL",
        "per_task": _per_task(effective_b, effective_e),
    }


def _format_count(row: Mapping) -> str:
    return " ".join(f"{name}={row[name]}" for name in TABLE_METRICS)


def _format_ratio(row: Mapping) -> str:
    parts = []
    for name in TABLE_METRICS:
        value = row[name]
        parts.append(f"{name}=" + ("-" if value is None else f"{value:.3f}"))
    return " ".join(parts)


def print_table(result: Mapping) -> list[str]:
    """E-063 rule 3: the per-task rows, after the DEVCHECK line and the left-out count."""
    left_out = result.get("left_out") or {}
    counts = " ".join(f"{name}={left_out[name]}" for name in sorted(left_out))
    lines = [f"LEFT-OUT {counts}" if counts else "LEFT-OUT"]
    table = result["per_task"]
    for arm in ("B", "E"):
        for row in table[f"rows_{arm}"]:
            lines.append(f"PER-TASK {arm} task={row['task']} {_format_count(row)}")
    for arm in ("B", "E"):
        lines.append(f"PER-TASK TOTAL {arm} {_format_count(table[f'total_{arm}'])}")
    lines.append(f"PER-TASK RATIO E/B total {_format_ratio(table['ratio_E_over_B'])}")
    for row in table["ratios_by_task"]:
        lines.append(f"PER-TASK RATIO E/B task={row['task']} {_format_ratio(row)}")
    return lines


def print_line(result: Mapping) -> str:
    return (
        f"DEVCHECK config_errors={result['config_errors']} "
        f"policy_mismatches={result['policy_mismatches']} "
        f"classes_reduced={result['classes_reduced']}/{result['classes_judged']} "
        f"classes_insufficient={result['classes_insufficient']} "
        f"limit_replies_B={result['limit_replies_B']} "
        f"limit_replies_E={result['limit_replies_E']} "
        f"solved_B={result['solved_B']} solved_E={result['solved_E']} "
        f"time_ratio={result['time_ratio']:.3f} verdict={result['verdict']}"
    )

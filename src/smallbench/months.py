"""Step 1 pass rate by task creation month — the E-018 rule 4 addendum (T-204 S3).

Every measured milestone task joins its ``instance_id`` to ``created_at`` in
``data/bench/sources/pool-2026.json``. Two tables are produced from the same effective
records (newest non-infrastructure-error attempt per unit): one re-scored at the decided cap
by R18 (``smallbench.stats.rescore``), and one as recorded. The re-scored totals must equal
the arms' rates in ``data/bench/analysis/milestone.json`` (R_S and R_T of
``reports/bench-report.md``), and the as-recorded counts must equal the month table of
``docs/recon/step1-agent-time-analysis.md``; a mismatch raises instead of writing.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

from . import stats

REPO_ROOT = Path(__file__).resolve().parents[2]
RUNS_DIR = REPO_ROOT / "data" / "bench" / "runs" / "milestone"
POOL_FILE = REPO_ROOT / "data" / "bench" / "sources" / "pool-2026.json"
MILESTONE_JSON = REPO_ROOT / "data" / "bench" / "analysis" / "milestone.json"
ANALYSIS_MD = REPO_ROOT / "docs" / "recon" / "step1-agent-time-analysis.md"
OUT_JSON = REPO_ROOT / "data" / "bench" / "analysis" / "step1-months.json"
OUT_MD = REPO_ROOT / "reports" / "bench-addendum-months.md"

LABEL = "exploratory; pre-release tasks, contamination not excluded"
ARMS = ("S", "T")
_ANALYSIS_ROW = re.compile(r"^\| (2026-\d{2}|Total) \|(.*)\|(?:\s*<!--.*-->)?\s*$")


def _rate(runs: int, resolved: int) -> float:
    return resolved / runs if runs else 0.0


def effective_records(records: list[dict]) -> list[dict]:
    """The unit's one non-infrastructure attempt (``stats.effective_attempt``)."""
    units: dict[tuple, list[dict]] = defaultdict(list)
    for r in records:
        units[(r["task"], r["arm"], r["index"])].append(r)
    out = []
    for key in sorted(units):
        eff = stats.effective_attempt(units[key])
        if eff is not None:
            out.append(eff)
    return out


def month_tables(records: list[dict], months: dict[str, str], cap_minutes: float) -> dict:
    """Per month (and totals) the runs and resolved runs per arm and pooled, two ways.

    ``months`` maps a task id to its creation month (``YYYY-MM``). The re-scored table
    applies R18 at ``cap_minutes``; the as-recorded table uses the recorded outcome.
    """
    eff = effective_records(records)
    for r in eff:
        if r["task"] not in months:
            raise ValueError(f"task {r['task']} has no creation month in the pool")
    out = {}
    for name, resolve in (
        ("rescored", lambda r: stats.rescore(r, cap_minutes)["resolved"]),
        ("observed", lambda r: r["outcome"] == "resolved"),
    ):
        counts: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
        tasks: dict[str, set[str]] = defaultdict(set)
        for r in eff:
            month = months[r["task"]]
            tasks[month].add(r["task"])
            slot = counts[month][r["arm"]]
            slot[0] += 1
            slot[1] += bool(resolve(r))
        rows = []
        for month in sorted(tasks):
            row = {"month": month, "tasks": len(tasks[month])}
            for arm in ARMS:
                runs, resolved = counts[month][arm]
                row[arm] = {"runs": runs, "resolved": resolved, "rate": _rate(runs, resolved)}
            runs = sum(row[arm]["runs"] for arm in ARMS)
            resolved = sum(row[arm]["resolved"] for arm in ARMS)
            row["pooled"] = {"runs": runs, "resolved": resolved, "rate": _rate(runs, resolved)}
            rows.append(row)
        totals = {"tasks": sum(row["tasks"] for row in rows)}
        for arm in ARMS:
            runs = sum(row[arm]["runs"] for row in rows)
            resolved = sum(row[arm]["resolved"] for row in rows)
            totals[arm] = {"runs": runs, "resolved": resolved, "rate": _rate(runs, resolved)}
        runs = sum(totals[arm]["runs"] for arm in ARMS)
        resolved = sum(totals[arm]["resolved"] for arm in ARMS)
        totals["pooled"] = {"runs": runs, "resolved": resolved, "rate": _rate(runs, resolved)}
        out[name] = {"months": rows, "totals": totals}
    return out


def check_totals(rescored: dict, arms_ref: dict) -> None:
    """The re-scored totals must equal R_S and R_T in the milestone analysis."""
    problems = []
    for arm in ARMS:
        got, want = rescored["totals"][arm], arms_ref[arm]
        if got["runs"] != want["n_runs"]:
            problems.append(f"{arm}: {got['runs']} runs, milestone.json says {want['n_runs']}")
        if abs(got["rate"] - want["rate"]) > 1e-12:
            problems.append(f"{arm}: rate {got['rate']}, milestone.json says {want['rate']}")
    if problems:
        raise ValueError("re-scored totals do not reproduce R_S/R_T: " + "; ".join(problems))


def analysis_month_counts(text: str) -> dict[str, list[int]]:
    """The month table's counts from the Step 1 agent-time analysis: tasks, S/T/pooled runs
    and resolved runs (the rates are not compared)."""
    rows = {}
    for line in text.splitlines():
        m = _ANALYSIS_ROW.match(line.strip())
        if not m:
            continue
        cells = [c.strip() for c in m.group(2).split("|")]
        if len(cells) < 10:
            continue
        try:
            rows[m.group(1)] = [
                int(cells[0]),  # tasks
                int(cells[1]),  # S runs
                int(cells[2]),  # S resolved
                int(cells[4]),  # T runs
                int(cells[5]),  # T resolved
                int(cells[7]),  # pooled runs
                int(cells[8]),  # pooled resolved
            ]
        except ValueError:
            continue
    if "Total" not in rows:
        raise ValueError("no month table found in the Step 1 agent-time analysis")
    return rows


def check_observed(observed: dict, text: str) -> None:
    """The as-recorded table must equal the analysis's month table."""
    ref = analysis_month_counts(text)
    problems = []
    rows = {row["month"]: row for row in observed["months"]}
    rows["Total"] = observed["totals"]
    for month, want in ref.items():
        row = rows.get(month)
        if row is None:
            problems.append(f"{month}: missing")
            continue
        got = [
            row["tasks"],
            row["S"]["runs"],
            row["S"]["resolved"],
            row["T"]["runs"],
            row["T"]["resolved"],
            row["pooled"]["runs"],
            row["pooled"]["resolved"],
        ]
        if got != want:
            problems.append(f"{month}: {got}, analysis says {want}")
    if problems:
        raise ValueError(
            "as-recorded table does not reproduce the analysis: " + "; ".join(problems)
        )


def _percent(runs: int, resolved: int) -> str:
    return f"{100 * _rate(runs, resolved):.1f}%"


def _table(rows: list[dict], totals: dict) -> list[str]:
    lines = [
        "| Month | Tasks | S runs | S resolved | S rate | T runs | T resolved | T rate "
        "| Pooled runs | Pooled resolved | Pooled rate |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in [*rows, totals | {"month": "Total"}]:
        lines.append(
            f"| {row['month']} | {row['tasks']} | {row['S']['runs']} | {row['S']['resolved']} "
            f"| {_percent(row['S']['runs'], row['S']['resolved'])} | {row['T']['runs']} "
            f"| {row['T']['resolved']} | {_percent(row['T']['runs'], row['T']['resolved'])} "
            f"| {row['pooled']['runs']} | {row['pooled']['resolved']} "
            f"| {_percent(row['pooled']['runs'], row['pooled']['resolved'])} "
            "| <!-- derived: month join and outcome counts -->"
        )
    return lines


def render_markdown(tables: dict, cap_minutes: float) -> str:
    lines = [
        "# Step 1 addendum — pass rate by task creation month",
        "",
        "Date: 2026-12-08. Label: exploratory; pre-release tasks, contamination not excluded.",
        "",
        "<!-- sources: data/bench/analysis/step1-months.json, "
        "data/bench/sources/pool-2026.json, reports/bench-report.md, "
        "docs/recon/step1-agent-time-analysis.md -->",
        "",
        "The 43 measured milestone tasks are grouped by the month their issue was created "
        "(`created_at` in `data/bench/sources/pool-2026.json`). Rates are run-level "
        "(resolved runs / runs); every task has 2 runs per arm, so an arm's total rate is "
        "also R9's task mean. The table is descriptive: no test and no interval.",
        "",
        f"## Re-scored at the decided {cap_minutes:g}-minute cap (R18)",
        "",
        "Each effective run is re-scored under R18: resolved only if it was recorded "
        f"resolved and its agent time was at most {cap_minutes:g} minutes. The totals "
        "reproduce R_S = 0.349 and R_T = 0.407 of `reports/bench-report.md`.",
        "",
        *_table(tables["rescored"]["months"], tables["rescored"]["totals"]),
        "",
        "## Before re-scoring (as recorded)",
        "",
        "The same effective runs with their recorded outcomes and caps. This table "
        "reproduces the month table of `docs/recon/step1-agent-time-analysis.md`.",
        "",
        *_table(tables["observed"]["months"], tables["observed"]["totals"]),
        "",
    ]
    return "\n".join(lines)


def run(
    runs_dir: Path = RUNS_DIR,
    pool_file: Path = POOL_FILE,
    milestone_file: Path = MILESTONE_JSON,
    analysis_file: Path = ANALYSIS_MD,
    out_json: Path = OUT_JSON,
    out_md: Path = OUT_MD,
) -> dict:
    """Build both tables, verify them against the Step 1 references, and write the files."""
    records = [json.loads(p.read_text()) for p in sorted(runs_dir.glob("*__*__*__a*.json"))]
    pool = {
        t["instance_id"]: t["created_at"][:7] for t in json.loads(pool_file.read_text())["tasks"]
    }
    cap_minutes = json.loads((runs_dir / "scope.json").read_text())["cap_minutes"]
    tables = month_tables(records, pool, cap_minutes)
    check_totals(tables["rescored"], json.loads(milestone_file.read_text())["comparison"]["arms"])
    check_observed(tables["observed"], analysis_file.read_text())

    payload = {
        "schema": 1,
        "cap_minutes": cap_minutes,
        "label": LABEL,
        **tables,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n")
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(render_markdown(tables, cap_minutes))
    totals = tables["rescored"]["totals"]
    return {
        "tasks": totals["tasks"],
        "S": f"{totals['S']['resolved']}/{totals['S']['runs']}",
        "T": f"{totals['T']['resolved']}/{totals['T']['runs']}",
        "pooled": f"{totals['pooled']['resolved']}/{totals['pooled']['runs']}",
    }

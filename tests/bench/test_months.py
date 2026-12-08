"""T-204 S3: the creation-month tables and their two Step 1 reproductions."""

from __future__ import annotations

import json

import pytest

from smallbench import months


def rec(
    task: str,
    arm: str,
    index: int,
    outcome: str,
    agent: float = 600.0,
    cap: float = 20.0,
    attempt: int = 1,
) -> dict:
    return {
        "task": task,
        "arm": arm,
        "index": index,
        "attempt": attempt,
        "outcome": outcome,
        "agent_seconds": agent,
        "cap_minutes": cap,
        "limit_hit": None,
        # A realistic request with a non-zero cache read.
        "requests": [{"prompt_n": 500, "cache_n": 1200, "prompt_total": 1700, "predicted_n": 40}],
    }


RECORDS = [
    rec("a__one-1", "S", 0, "resolved", 600),
    # A 45-minute pilot run resolved after 20 minutes: R18 makes it unresolved.
    rec("a__one-1", "S", 1, "resolved", 1500, cap=45),
    rec("a__one-1", "T", 0, "unresolved", 300),
    rec("a__one-1", "T", 1, "resolved", 900),
    rec("b__two-1", "S", 0, "resolved", 400),
    # An infrastructure attempt, superseded by the effective attempt.
    rec("b__two-1", "S", 1, "infrastructure-error", 0, attempt=1),
    rec("b__two-1", "S", 1, "resolved", 800, attempt=2),
    rec("b__two-1", "T", 0, "resolved", 700),
    rec("b__two-1", "T", 1, "unresolved", 200),
    rec("c__three-1", "S", 0, "unresolved", 200),
    rec("c__three-1", "S", 1, "unresolved", 200),
    rec("c__three-1", "T", 0, "unresolved", 200),
    rec("c__three-1", "T", 1, "unresolved", 200),
]
MONTHS = {"a__one-1": "2026-01", "b__two-1": "2026-02", "c__three-1": "2026-02"}


def analysis_text(rows: list[tuple[str, list[int]]]) -> str:
    lines = [
        "## 7. Pass rate by task creation month",
        "| Month | Tasks | S runs | S resolved | S rate | T runs | T resolved | T rate "
        "| Pooled runs | Pooled resolved | Pooled rate |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for month, values in rows:
        tasks, s_runs, s_res, t_runs, t_res, p_runs, p_res = values
        lines.append(
            f"| {month} | {tasks} | {s_runs} | {s_res} | 50.0% | {t_runs} | {t_res} "
            f"| 50.0% | {p_runs} | {p_res} | 50.0% |"
        )
    return "\n".join(lines) + "\n"


OBSERVED_ROWS = [
    ("2026-01", [1, 2, 2, 2, 1, 4, 3]),
    ("2026-02", [2, 4, 2, 4, 1, 8, 3]),
    ("Total", [3, 6, 4, 6, 2, 12, 6]),
]


def test_month_tables_count_runs_and_re_score() -> None:
    tables = months.month_tables(RECORDS, MONTHS, 20.0)

    rescored = tables["rescored"]
    assert [(r["month"], r["tasks"]) for r in rescored["months"]] == [
        ("2026-01", 1),
        ("2026-02", 2),
    ]
    jan, feb = rescored["months"]
    assert jan["S"] == {"runs": 2, "resolved": 1, "rate": 0.5}
    assert jan["T"] == {"runs": 2, "resolved": 1, "rate": 0.5}
    assert jan["pooled"] == {"runs": 4, "resolved": 2, "rate": 0.5}
    assert feb["S"] == {"runs": 4, "resolved": 2, "rate": 0.5}
    assert feb["T"] == {"runs": 4, "resolved": 1, "rate": 0.25}
    assert rescored["totals"]["S"] == {"runs": 6, "resolved": 3, "rate": 0.5}
    assert rescored["totals"]["T"] == {"runs": 6, "resolved": 2, "rate": pytest.approx(2 / 6)}

    # Before re-scoring the pilot run counts as resolved and the infra attempt is ignored.
    observed = tables["observed"]
    assert observed["totals"]["S"] == {"runs": 6, "resolved": 4, "rate": pytest.approx(4 / 6)}
    assert observed["totals"]["pooled"]["resolved"] == 6
    assert observed["months"][0]["S"]["resolved"] == 2


def test_check_totals_matches_the_milestone_arms() -> None:
    tables = months.month_tables(RECORDS, MONTHS, 20.0)
    arms = {"S": {"n_runs": 6, "rate": 0.5}, "T": {"n_runs": 6, "rate": 2 / 6}}

    months.check_totals(tables["rescored"], arms)

    with pytest.raises(ValueError, match="R_S/R_T"):
        months.check_totals(tables["rescored"], {"S": {"n_runs": 6, "rate": 0.6}, "T": arms["T"]})


def test_check_observed_reproduces_the_analysis_table() -> None:
    tables = months.month_tables(RECORDS, MONTHS, 20.0)
    text = analysis_text(OBSERVED_ROWS)

    months.check_observed(tables["observed"], text)
    assert months.analysis_month_counts(text)["Total"] == [3, 6, 4, 6, 2, 12, 6]

    wrong = text.replace("| 2026-02 | 2 | 4 | 2 |", "| 2026-02 | 2 | 4 | 1 |")
    with pytest.raises(ValueError, match="analysis"):
        months.check_observed(tables["observed"], wrong)


def test_render_markdown_has_both_tables_and_the_label() -> None:
    text = months.render_markdown(months.month_tables(RECORDS, MONTHS, 20.0), 20.0)

    assert "exploratory; pre-release tasks, contamination not excluded" in text
    assert "Re-scored at the decided 20-minute cap (R18)" in text
    assert "Before re-scoring (as recorded)" in text
    assert text.count("| Month | Tasks |") == 2
    assert "<!-- sources: data/bench/analysis/step1-months.json" in text
    assert text.count("<!-- derived:") == 2 * 3  # 2 months + a total, per table


def test_run_writes_both_files(tmp_path) -> None:
    runs = tmp_path / "runs"
    runs.mkdir()
    for record in RECORDS:
        name = f"{record['task']}__{record['arm']}__{record['index']}__a{record['attempt']}.json"
        (runs / name).write_text(json.dumps(record))
    (runs / "scope.json").write_text(json.dumps({"cap_minutes": 20.0}))
    pool = tmp_path / "pool.json"
    pool.write_text(
        json.dumps(
            {
                "tasks": [
                    {"instance_id": key, "created_at": f"{month}-15 00:00:00"}
                    for key, month in MONTHS.items()
                ]
            }
        )
    )
    milestone = tmp_path / "milestone.json"
    milestone.write_text(
        json.dumps(
            {
                "comparison": {
                    "arms": {"S": {"n_runs": 6, "rate": 0.5}, "T": {"n_runs": 6, "rate": 2 / 6}}
                }
            }
        )
    )
    analysis = tmp_path / "analysis.md"
    analysis.write_text(analysis_text(OBSERVED_ROWS))
    out_json = tmp_path / "step1-months.json"
    out_md = tmp_path / "bench-addendum-months.md"

    counts = months.run(runs, pool, milestone, analysis, out_json, out_md)

    assert counts == {"tasks": 3, "S": "3/6", "T": "2/6", "pooled": "5/12"}
    payload = json.loads(out_json.read_text())
    assert payload["cap_minutes"] == 20.0
    assert payload["rescored"]["totals"]["S"]["resolved"] == 3
    assert payload["observed"]["totals"]["S"]["resolved"] == 4
    assert "pass rate by task creation month" in out_md.read_text()

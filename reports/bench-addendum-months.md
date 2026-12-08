# Step 1 addendum — pass rate by task creation month

Date: 2026-12-08. Label: exploratory; pre-release tasks, contamination not excluded.

<!-- sources: data/bench/analysis/step1-months.json, data/bench/sources/pool-2026.json, reports/bench-report.md, docs/recon/step1-agent-time-analysis.md -->

The 43 measured milestone tasks are grouped by the month their issue was created (`created_at` in `data/bench/sources/pool-2026.json`). Rates are run-level (resolved runs / runs); every task has 2 runs per arm, so an arm's total rate is also R9's task mean. The table is descriptive: no test and no interval.

## Re-scored at the decided 20-minute cap (R18)

Each effective run is re-scored under R18: resolved only if it was recorded resolved and its agent time was at most 20 minutes. The totals reproduce R_S = 0.349 and R_T = 0.407 of `reports/bench-report.md`.

| Month | Tasks | S runs | S resolved | S rate | T runs | T resolved | T rate | Pooled runs | Pooled resolved | Pooled rate |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-01 | 6 | 12 | 7 | 58.3% | 12 | 6 | 50.0% | 24 | 13 | 54.2% | <!-- derived: month join and outcome counts -->
| 2026-02 | 10 | 20 | 15 | 75.0% | 20 | 15 | 75.0% | 40 | 30 | 75.0% | <!-- derived: month join and outcome counts -->
| 2026-03 | 8 | 16 | 2 | 12.5% | 16 | 1 | 6.2% | 32 | 3 | 9.4% | <!-- derived: month join and outcome counts -->
| 2026-04 | 13 | 26 | 5 | 19.2% | 26 | 11 | 42.3% | 52 | 16 | 30.8% | <!-- derived: month join and outcome counts -->
| 2026-05 | 6 | 12 | 1 | 8.3% | 12 | 2 | 16.7% | 24 | 3 | 12.5% | <!-- derived: month join and outcome counts -->
| Total | 43 | 86 | 30 | 34.9% | 86 | 35 | 40.7% | 172 | 65 | 37.8% | <!-- derived: month join and outcome counts -->

## Before re-scoring (as recorded)

The same effective runs with their recorded outcomes and caps. This table reproduces the month table of `docs/recon/step1-agent-time-analysis.md`.

| Month | Tasks | S runs | S resolved | S rate | T runs | T resolved | T rate | Pooled runs | Pooled resolved | Pooled rate |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-01 | 6 | 12 | 7 | 58.3% | 12 | 6 | 50.0% | 24 | 13 | 54.2% | <!-- derived: month join and outcome counts -->
| 2026-02 | 10 | 20 | 15 | 75.0% | 20 | 15 | 75.0% | 40 | 30 | 75.0% | <!-- derived: month join and outcome counts -->
| 2026-03 | 8 | 16 | 2 | 12.5% | 16 | 1 | 6.2% | 32 | 3 | 9.4% | <!-- derived: month join and outcome counts -->
| 2026-04 | 13 | 26 | 5 | 19.2% | 26 | 11 | 42.3% | 52 | 16 | 30.8% | <!-- derived: month join and outcome counts -->
| 2026-05 | 6 | 12 | 3 | 25.0% | 12 | 2 | 16.7% | 24 | 5 | 20.8% | <!-- derived: month join and outcome counts -->
| Total | 43 | 86 | 32 | 37.2% | 86 | 35 | 40.7% | 172 | 67 | 39.0% | <!-- derived: month join and outcome counts -->

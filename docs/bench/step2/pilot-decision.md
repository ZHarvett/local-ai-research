# Pilot decision (R26)

<!-- sources: data/bench/analysis/s2-pilot.json, configs/bench/step2/limits.toml, configs/bench/step2/budget.toml, configs/bench/step2/series.toml, src/smallbench/step2/pilot.py -->

**Pilot, not a result.** Verdict: **PAUSE**; chosen cap **45 minutes**; Tier B runs per arm **1**; reasons: projected-above-threshold. <!-- derived: data/bench/analysis/s2-pilot.json -->

The analysis is treatment-blinded: both arms are pooled before any statistic and no per-arm figure appears here (R34). This is treatment-blinded adaptive cap selection: the cap is chosen from pooled data that also enter the results, so the ordinary intervals do not account for the uncertainty of choosing the cap from the same data.

- Valid pilot runs: 32; completed pilot blocks: 8; excluded pilot units: 0. <!-- derived: data/bench/analysis/s2-pilot.json -->
- Ledger counted hours so far: 14.30; overhead O: 5.0 minutes. <!-- derived: data/bench/analysis/s2-pilot.json -->

## Options per cap (R18 re-scoring)

| cap (min) | at-cap share | pooled resolved rate | block hours | projected total, Tier B x2 | projected total, Tier B x1 |
|---|---|---|---|---|---|
| 20 | 50.0% | 40.6% | 1.05 | 78.26 | 70.39 | <!-- derived: data/bench/analysis/s2-pilot.json -->
| 30 | 37.5% | 50.0% | 1.34 | 95.84 | 85.81 | <!-- derived: data/bench/analysis/s2-pilot.json -->
| 45 | 18.8% | 56.2% | 1.60 | 111.87 | 99.87 | <!-- derived: data/bench/analysis/s2-pilot.json -->

The at-cap share counts a run whose agent time is at or above the candidate, so a run stopped at the 45-minute pilot cap exceeds every candidate. <!-- derived: data/bench/analysis/s2-pilot.json -->

## Rules

The cap is the smallest candidate whose at-cap share is at most 25%; if none meets it, the cap is 45 and the share is reported. Tier B runs per arm is 2 when the projected total at the chosen cap is at most the 65.0-hour soft target, otherwise 1. <!-- derived: data/bench/analysis/s2-pilot.json -->

R25's margin is 4 x (cap + O) - the projected block hours = 1.73 hours, so the pause threshold is 78.27 counted hours. <!-- derived: data/bench/analysis/s2-pilot.json -->

## Pause checks

- fewer than 24 valid pilot runs;
- pooled pass rate at the pilot cap below 25% or above 80%;
- projected total above the pause threshold even with Tier B at 1 run per arm;
- any configuration error (R27) in a pilot run;
- more than 10% of pilot runs ended by a reply at the response limit;
- more than 5% of pilot units excluded as infrastructure errors.

## Pooled diagnostic of how pilot runs ended

| category | runs |
|---|---|
| empty patch | 4 | <!-- derived: data/bench/analysis/s2-pilot.json -->
| failing patch | 3 | <!-- derived: data/bench/analysis/s2-pilot.json -->
| reply at the response limit ended the run | 1 | <!-- derived: data/bench/analysis/s2-pilot.json -->
| resolved | 18 | <!-- derived: data/bench/analysis/s2-pilot.json -->
| time cap | 8 | <!-- derived: data/bench/analysis/s2-pilot.json -->

| per valid run | min | median | max |
|---|---|---|---|
| compaction events | 0.00 | 5.50 | 19.00 | <!-- derived: data/bench/analysis/s2-pilot.json -->
| replies at the response limit | 0.00 | 0.00 | 1.00 | <!-- derived: data/bench/analysis/s2-pilot.json -->

## Decision E-080

E-080 chose the rule's cap of 45 minutes with Tier B at 1 run per arm: all 54 Tier A blocks and all 15 Tier B tasks, with the counted hard cap raised to 105 GPU hours. <!-- derived: docs/decisions.md -->

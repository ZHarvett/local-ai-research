Superseded by decision E-023 (pilot v1)
# Pilot decision (D13)

<!-- sources: data/bench/analysis/pilot.json, configs/bench/budget.toml, configs/bench/limits.toml, data/bench/gpu-ledger.jsonl -->

**pilot, not a result.** Pooled over both arms; no per-arm rate, time or difference is shown. Zack decides the cap, N and any soft-target approval from this document only, through a planning-chat decision.

- Valid pilot runs: 32; resolved within the pilot cap (K): 9. <!-- derived: data/bench/analysis/pilot.json -->
- Completed pilot blocks: 8; admitted milestone tasks: 54. <!-- derived: data/bench/analysis/pilot.json -->
- Ledger actual GPU hours (never lowered by re-scoring): 4.21. <!-- derived: data/bench/analysis/pilot.json -->

## Options per cap (R18 re-scoring)

| cap (min) | pooled resolved rate | share at cap | block hours | N_c | projected total hours | assumed SDD (pp) | assumed ratio |
|---|---|---|---|---|---|---|---|
| 20 | 28.1% | 0.0% | 0.40 | 54 | 22.66 | 11.4 | 1.21 | <!-- derived: data/bench/analysis/pilot.json -->
| 30 | 28.1% | 0.0% | 0.40 | 54 | 22.66 | 11.4 | 1.21 | <!-- derived: data/bench/analysis/pilot.json -->
| 45 | 28.1% | 0.0% | 0.40 | 54 | 22.66 | 11.4 | 1.21 | <!-- derived: data/bench/analysis/pilot.json -->

The projected total GPU hours cover the full admitted milestone set: the ledger's actual hours + (admitted milestone tasks - completed pilot blocks) x block hours (decision E-021). N_c is the number of tasks affordable within the soft target. <!-- derived: data/bench/analysis/pilot.json -->

Resolved-run agent-time distribution (minutes, re-scored at each cap):

| cap (min) | n | min | p25 | median | p75 | max | mean |
|---|---|---|---|---|---|---|---|
| 20 | 9 | 3.9 | 4.3 | 4.7 | 5.7 | 8.0 | 5.1 | <!-- derived: data/bench/analysis/pilot.json -->
| 30 | 9 | 3.9 | 4.3 | 4.7 | 5.7 | 8.0 | 5.1 | <!-- derived: data/bench/analysis/pilot.json -->
| 45 | 9 | 3.9 | 4.3 | 4.7 | 5.7 | 8.0 | 5.1 | <!-- derived: data/bench/analysis/pilot.json -->

The assumed SDD and ratio use variances fixed before any pilot data (sd 0.30 for the per-task difference on the 0-to-1 scale, sd 0.50 for the per-task difference of mean ln t): **assumption, not measured**. The empirical smallest detectable difference is computed only after the campaign is COMPLETE (R9, B5). <!-- derived: data/bench/analysis/pilot.json -->

## Recommendation

**Inconclusive**: K = 9 is below the fixed minimum of 10 (below it one run moves the share by more than 10 percentage points, so the 90% rule cannot tell the caps apart). The cap is left to Zack. <!-- derived: data/bench/analysis/pilot.json -->

## Method

Treatment-blinded adaptive cap selection: the cap is chosen from pooled data that also enter the results, so the ordinary intervals do not account for the uncertainty of choosing the cap from the same data, and the results are never an independent fixed-cap validation.

Pilot runs count as milestone data, re-scored under R18; no outcome of the pilot is reported as a result. The reserved pool is held back by D12's rule, not kept secret: its ids are public in the source datasets and derivable from the public seed.

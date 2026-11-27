# Pilot decision (D13)

<!-- sources: data/bench/analysis/pilot.json, configs/bench/budget.toml, configs/bench/limits.toml, data/bench/gpu-ledger.jsonl -->

**pilot, not a result.** Pooled over both arms; no per-arm rate, time or difference is shown. Zack decides the cap, N and any soft-target approval from this document only, through a planning-chat decision.

- Valid pilot runs: 28; resolved within the pilot cap (K): 10. <!-- derived: data/bench/analysis/pilot.json -->
- Completed pilot blocks: 7; admitted milestone tasks: 54. <!-- derived: data/bench/analysis/pilot.json -->
- Ledger actual GPU hours (never lowered by re-scoring): 12.91. <!-- derived: data/bench/analysis/pilot.json -->

## Options per cap (R18 re-scoring)

| cap (min) | pooled resolved rate | share at cap | block hours | N_c | projected total hours | assumed SDD (pp) | assumed ratio |
|---|---|---|---|---|---|---|---|
| 20 | 35.7% | 35.7% | 0.88 | 43 | 54.25 | 12.8 | 1.24 | <!-- derived: data/bench/analysis/pilot.json -->
| 30 | 35.7% | 21.4% | 1.07 | 36 | 63.24 | 14.0 | 1.26 | <!-- derived: data/bench/analysis/pilot.json -->
| 45 | 35.7% | 7.1% | 1.22 | 33 | 70.40 | 14.6 | 1.28 | <!-- derived: data/bench/analysis/pilot.json -->

The projected total GPU hours cover the full admitted milestone set: the ledger's actual hours + (admitted milestone tasks - completed pilot blocks) x block hours (decision E-021). N_c is the number of tasks affordable within the soft target. <!-- derived: data/bench/analysis/pilot.json -->

Resolved-run agent-time distribution (minutes, re-scored at each cap):

| cap (min) | n | min | p25 | median | p75 | max | mean |
|---|---|---|---|---|---|---|---|
| 20 | 10 | 3.5 | 4.4 | 4.8 | 5.2 | 17.8 | 6.7 | <!-- derived: data/bench/analysis/pilot.json -->
| 30 | 10 | 3.5 | 4.4 | 4.8 | 5.2 | 17.8 | 6.7 | <!-- derived: data/bench/analysis/pilot.json -->
| 45 | 10 | 3.5 | 4.4 | 4.8 | 5.2 | 17.8 | 6.7 | <!-- derived: data/bench/analysis/pilot.json -->

The assumed SDD and ratio use variances fixed before any pilot data (sd 0.30 for the per-task difference on the 0-to-1 scale, sd 0.50 for the per-task difference of mean ln t): **assumption, not measured**. The empirical smallest detectable difference is computed only after the campaign is COMPLETE (R9, B5). <!-- derived: data/bench/analysis/pilot.json -->

## Recommendation

Recommend cap **20 minutes**: the smallest c for which at least 90% of the K = 10 runs resolved within the pilot cap had agent time at most c. <!-- derived: data/bench/analysis/pilot.json -->

## Soft target

Option c = 20: running all 54 admitted milestone tasks projects 54.25 GPU hours, above the 45-hour soft target (N_c = 43 tasks fit within it): **may the soft target be exceeded?** This needs Zack's explicit approval in the scope decision. <!-- derived: data/bench/analysis/pilot.json -->
Option c = 30: running all 54 admitted milestone tasks projects 63.24 GPU hours, above the 45-hour soft target (N_c = 36 tasks fit within it): **may the soft target be exceeded?** This needs Zack's explicit approval in the scope decision. <!-- derived: data/bench/analysis/pilot.json -->
Option c = 45: running all 54 admitted milestone tasks projects 70.40 GPU hours, above the 45-hour soft target (N_c = 33 tasks fit within it): **may the soft target be exceeded?** This needs Zack's explicit approval in the scope decision. <!-- derived: data/bench/analysis/pilot.json -->

## Method

Treatment-blinded adaptive cap selection: the cap is chosen from pooled data that also enter the results, so the ordinary intervals do not account for the uncertainty of choosing the cap from the same data, and the results are never an independent fixed-cap validation.

Pilot runs count as milestone data, re-scored under R18; no outcome of the pilot is reported as a result. The reserved pool is held back by D12's rule, not kept secret: its ids are public in the source datasets and derivable from the public seed.

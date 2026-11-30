# Benchmark report: milestone

<!-- sources: data/bench/runs/milestone/scope.json, data/bench/analysis/milestone.json, data/bench/gpu-ledger.jsonl, src/smallbench/stats.py -->

- Campaign status: COMPLETE; decided cap: 20 min; scope N: 43; included tasks: 43. <!-- derived: data/bench/analysis/milestone.json -->
- Results (R10): only the primary difference and the secondary time ratio. <!-- derived: data/bench/analysis/milestone.json -->

Treatment-blinded adaptive cap selection (D13): the cap was chosen from pooled data that also enter the results, so the ordinary intervals do not account for the uncertainty of choosing the cap from the same data; the results are not an independent fixed-cap validation. Results are on the milestone set, not a held-out evaluation (D12).

## Results (R10)

### Primary: resolved-rate difference Δ = R_T − R_S (percentage points)

**Δ = 5.81 pp**, 95% CI [-5.81, 18.60] (N = 43 included tasks). <!-- derived: data/bench/analysis/milestone.json -->
Ratio R_T / R_S = 1.167, 95% CI [0.852, 1.684]. <!-- derived: data/bench/analysis/milestone.json -->

### Secondary: agent-time ratio (exp of mean ln t difference; agent time, capped at 20 minutes)

**Time ratio = 0.974**, 95% CI [0.863, 1.097] (N = 43). <!-- derived: data/bench/analysis/milestone.json -->

Pooled share of runs recorded at the cap (agent time, capped at 20 minutes): 55 of 172 effective runs (32.0%), including pilot runs re-scored from the 45-minute pilot cap. <!-- derived: data/bench/analysis/milestone.json -->

## Per-arm summary (exploratory; R_a feeds the primary result)

| arm | valid runs | resolved rate R_a | pass@2 | pass@2 N |
|---|---|---|---|---|
| S | 86 | 0.349 | 0.442 | 43 | <!-- derived: data/bench/analysis/milestone.json -->
| T | 86 | 0.407 | 0.512 | 43 | <!-- derived: data/bench/analysis/milestone.json -->

Context beside this table — S: slots=4, per-slot ctx=65536; T: slots=1, per-slot ctx=65536.

## Sensitivity (B5): variance components and smallest detectable difference

| scale | v_obs | w_S | w_T | v_task | SE_ach | SE_proj | SDD_ach | SDD_proj |
|---|---|---|---|---|---|---|---|---|
| outcome | 0.11 | 0.09 | 0.10 | 0.01 | 0.05 | 0.05 | 14.14 | 14.14 | <!-- derived: data/bench/analysis/milestone.json -->
| ln_t | 0.0988 | 0.1360 | 0.1391 | 0.0000 | 0.0566 | 0.0566 | 1.1716 | 1.1716 | <!-- derived: data/bench/analysis/milestone.json -->

The ln_t row is agent time, capped at 20 minutes; N = 43 included tasks. <!-- derived: data/bench/analysis/milestone.json -->

SDD = 2.80 × SE (one two-sided 5% test at 80% power). Outcome SDD in percentage points; ln t SDD as a ratio. There is no detection target (B5).

Context beside this table — S: slots=4, per-slot ctx=65536; T: slots=1, per-slot ctx=65536.

## Excluded units (R17: no effective attempt)

| task | arm | index | reason | attempts |
|---|---|---|---|---|
| none | | | | | <!-- derived: data/bench/analysis/milestone.json -->

Context beside this table — S: slots=4, per-slot ctx=65536; T: slots=1, per-slot ctx=65536.

## Infrastructure-error attempts (not outcomes; R9 reports them separately)

Count: 32; server time: 0.213 GPU hours. <!-- derived: data/bench/analysis/milestone.json -->

| kind | count |
|---|---|
| container | 4 | <!-- derived: data/bench/analysis/milestone.json -->
| server-health | 28 | <!-- derived: data/bench/analysis/milestone.json -->

Context beside this table — S: slots=4, per-slot ctx=65536; T: slots=1, per-slot ctx=65536.

## Exploratory extras (R9; not results)

| arm | runs | turns | new tok/turn | gen tok/turn | prefill ms | gen ms | cache reuse |
|---|---|---|---|---|---|---|---|
| S | 86 | 6860 | 1365.3 | 557.2 | 14932921 | 56064804 | — | <!-- derived: data/bench/analysis/milestone.json -->
| T | 86 | 6926 | 1546.1 | 593.2 | 10573372 | 60404690 | — | <!-- derived: data/bench/analysis/milestone.json -->

New tokens per turn = the agent's uncached prompt tokens per step (dsh usage); auxiliary requests such as compaction summaries are counted in server totals, not here.
Context beside this table — S: slots=4, per-slot ctx=65536; T: slots=1, per-slot ctx=65536.

| arm | max context | near-65536 share | peak VRAM MiB | majflt | vmswap KiB | pswpin | time-cap | req-cap |
|---|---|---|---|---|---|---|---|---|
| S | 54371 | 0.000 | 14973 | 884655 | 81354020 | 2232547 | 22 | 3 | <!-- derived: data/bench/analysis/milestone.json -->
| T | 56550 | 0.000 | 15303 | 1067143 | 11285316 | 1247750 | 22 | 3 | <!-- derived: data/bench/analysis/milestone.json -->

Context beside this table — S: slots=4, per-slot ctx=65536; T: slots=1, per-slot ctx=65536.

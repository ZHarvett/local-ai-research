# Step 2 report: s2-tierb

<!-- sources: data/bench/analysis/s2-tierb.json, data/bench/runs/s2-measured/scope.json, configs/bench/step2/arms.toml, configs/bench/step2/model.toml, configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl, src/smallbench/step2/report.py, src/smallbench/step2/stats.py, src/smallbench/step2/censoring.py, src/smallbench/step2/shares.py -->

- Campaign status: COMPLETE; decided cap: 45 min; Tier B runs per arm: 1; included tasks: 15. <!-- derived: data/bench/analysis/s2-tierb.json -->
- Table label: synthetic tasks created after both models' release. <!-- derived: data/bench/analysis/s2-tierb.json -->
- Label: synthetic tasks created after both models' release. <!-- derived: data/bench/analysis/s2-tierb.json -->

## Headline (R20)

Secondary result (Tier B). **effortctl changed agent time by 2.0% (95% CI -36.3% to 32.6%).** Verdict: **NOT DETECTABLE**. Guard: no detectable change in solved rate; the design could detect a drop of 38.1 pp. <!-- derived: data/bench/analysis/s2-tierb.json -->

Only this time result and Δ are results; every other table below is exploratory.

## Primary: agent-time ratio E / B (agent time capped at 45 min)

Time ratio = 0.980, 95% CI [0.674, 1.363]; changed agent time by 2.0% (95% CI -36.3% to 32.6%). <!-- derived: data/bench/analysis/s2-tierb.json -->

Pooled share of runs at the cap: 0 of 30 valid runs (0.0%). <!-- derived: data/bench/analysis/s2-tierb.json -->

## Guard: Δ = R_E − R_B (percentage points); ratio R_E / R_B

Δ = 0.00 pp, 95% CI [0.00, 0.00]; ratio R_E / R_B = 1.000, 95% CI [1.000, 1.000]. **Guard: no detectable change in solved rate; the design could detect a drop of 38.1 pp.** <!-- derived: data/bench/analysis/s2-tierb.json -->

| arm | valid runs | resolved rate | pass@2 | pass@2 N |
|---|---|---|---|---|
| B | 15 | 1.000 | — | 0 | <!-- derived: data/bench/analysis/s2-tierb.json -->
| E | 15 | 1.000 | — | 0 | <!-- derived: data/bench/analysis/s2-tierb.json -->

R9's per-arm summary; synthetic tasks created after both models' release. <!-- derived: data/bench/analysis/s2-tierb.json -->

**B12 flag: arm E's resolved rate 100.0% is outside the 20-80% window.** <!-- derived: data/bench/analysis/s2-tierb.json -->

### Sensitivity (R9, B13): variance components and both SDDs

| scale | v_obs | w_B | w_E | v_task | SE_ach | SE_proj | SDD_ach | SDD_proj |
|---|---|---|---|---|---|---|---|---|
| outcome | 0.00 | 0.14 | 0.14 | 0.00 | 0.14 | 0.10 | 38.10 | 26.94 | <!-- derived: data/bench/analysis/s2-tierb.json -->
| ln_t | 0.5226 | 0.1016 | 0.1054 | 0.3156 | 0.1867 | 0.1671 | 1.6865 | 1.5968 | <!-- derived: data/bench/analysis/s2-tierb.json -->

Tier B: within-task variances borrowed from Tier A; synthetic tasks created after both models' release. <!-- derived: data/bench/analysis/s2-tierb.json -->

## R21 censoring check (declared check, not a result)

| arm | runs at the cap | valid runs | share |
|---|---|---|---|
| B | 0 | 15 | 0.0% | <!-- derived: data/bench/analysis/s2-tierb.json -->
| E | 0 | 15 | 0.0% | <!-- derived: data/bench/analysis/s2-tierb.json -->

Paired difference E − B = 0.000, 95% CI [0.000, 0.000] (R9's two-level bootstrap). synthetic tasks created after both models' release. <!-- derived: data/bench/analysis/s2-tierb.json -->

Log-normal AFT fit (task fixed effects, one arm effect, right-censored at the cap): ratio = 0.980, 95% CI [0.685, 1.357]; resamples 2000, non-converged 0; tasks with every run censored left out and counted: 0. <!-- derived: data/bench/analysis/s2-tierb.json -->

## Exploratory: shares of pooled agent time per arm (D32; not results)

| arm | reasoning | output | cache-miss prefill | other prefill | compaction | non-server |
|---|---|---|---|---|---|---|
| B | 38.0% | 18.8% | 1.0% | 7.6% | 4.6% | 30.0% | <!-- derived: data/bench/analysis/s2-tierb.json -->
| E | 33.8% | 19.8% | 1.5% | 7.9% | 5.0% | 32.0% | <!-- derived: data/bench/analysis/s2-tierb.json -->

Percent of pooled agent time; synthetic tasks created after both models' release. <!-- derived: data/bench/analysis/s2-tierb.json -->

## Exploratory: run-level counters per arm (not results)

| arm | runs | reasoning tokens/run | cache reuse | generation tok/s | replies at limit | compaction median | compaction max | CPU mean | CPU p95 |
|---|---|---|---|---|---|---|---|---|---|
| B | 15 | 5825 | 0.932 | 87.3 | 0 | 0.0 | 1 | 0.0 | 0.0 | <!-- derived: data/bench/analysis/s2-tierb.json -->
| E | 15 | 5160 | 0.924 | 87.1 | 0 | 0.0 | 1 | 0.0 | 0.0 | <!-- derived: data/bench/analysis/s2-tierb.json -->

CPU figures are the outside-run use sampled through each run; synthetic tasks created after both models' release. <!-- derived: data/bench/analysis/s2-tierb.json -->

## Exploratory: effort and budget as sent upstream, arm E (not a result)

| effort | budget | requests |
|---|---|---|
| high | 1024 | 15 | <!-- derived: data/bench/analysis/s2-tierb.json -->
| high | 2048 | 271 | <!-- derived: data/bench/analysis/s2-tierb.json -->

Main and compaction requests; synthetic tasks created after both models' release. <!-- derived: data/bench/analysis/s2-tierb.json -->

## Exploratory: proxy overhead (T-212, not a result)

Median 0.6 ms, p95 18.2 ms over 20 requests (`data/bench/probe/step2/overhead-20261211T025846Z/overhead.json`). <!-- derived: data/bench/analysis/s2-tierb.json -->

## Excluded units (R17: no effective attempt)

| task | arm | index | reason | attempts |
|---|---|---|---|---|
| none | | | | | <!-- derived: data/bench/analysis/s2-tierb.json -->

synthetic tasks created after both models' release. <!-- derived: data/bench/analysis/s2-tierb.json -->

## Not-counted attempts (a settled unit's later attempts; E-078)

| task | arm | index | attempt | outcome | limit |
|---|---|---|---|---|---|
| none | | | | | | <!-- derived: data/bench/analysis/s2-tierb.json -->

synthetic tasks created after both models' release. <!-- derived: data/bench/analysis/s2-tierb.json -->

## Infrastructure-error attempts (not outcomes; R9 reports them separately)

Count: 0; server time: 0.000 GPU hours. <!-- derived: data/bench/analysis/s2-tierb.json -->

| kind | count |
|---|---|
| none | 0 | <!-- derived: data/bench/analysis/s2-tierb.json -->

synthetic tasks created after both models' release. <!-- derived: data/bench/analysis/s2-tierb.json -->

## Exploratory: R9 extras (not results)

| arm | runs | turns | new tok/turn | gen tok/turn | prefill ms | gen ms | cache reuse |
|---|---|---|---|---|---|---|---|
| B | 15 | 282 | 1372.2 | 467.4 | 252473 | 1605679 | 0.932 | <!-- derived: data/bench/analysis/s2-tierb.json -->
| E | 15 | 284 | 1489.7 | 437.6 | 284551 | 1522054 | 0.924 | <!-- derived: data/bench/analysis/s2-tierb.json -->

New tokens per turn = the agent's uncached prompt tokens per step (dsh usage); auxiliary requests such as compaction summaries are counted in server totals, not here.

| arm | max context | near-65536 share | peak VRAM MiB | majflt | vmswap KiB | pswpin | time-cap | req-cap |
|---|---|---|---|---|---|---|---|---|
| B | 41733 | 0.000 | 15724 | 875 | 24572 | 30307 | 0 | 0 | <!-- derived: data/bench/analysis/s2-tierb.json -->
| E | 41428 | 0.000 | 15722 | 3315 | 65532 | 8694 | 0 | 0 | <!-- derived: data/bench/analysis/s2-tierb.json -->

synthetic tasks created after both models' release. <!-- derived: data/bench/analysis/s2-tierb.json -->

## Segments (R24)

| segment | decision | from | to | changed frozen paths | B runs | E runs | B blocks | E blocks |
|---|---|---|---|---|---|---|---|---|
| 0 | — | f74cd4b6 | f74cd4b6 | — | 0 | 0 | 0 | 0 | <!-- derived: data/bench/analysis/s2-tierb.json -->
| 1 | E-078 | f74cd4b6 | 39f9d24f | effortctl/src/effortctl/proxy.py, effortctl/tests/test_proxy_disconnect.py, src/smallbench/step2/cli_series.py, src/smallbench/step2/record.py, src/smallbench/step2/report.py, src/smallbench/step2/series.py | 0 | 0 | 0 | 0 | <!-- derived: data/bench/analysis/s2-tierb.json -->
| 2 | E-079 | 39f9d24f | bc8d1fc5 | src/smallbench/step2/cli_series.py, src/smallbench/step2/report.py, src/smallbench/step2/series.py | 0 | 0 | 0 | 0 | <!-- derived: data/bench/analysis/s2-tierb.json -->
| 3 | E-080 | bc8d1fc5 | 4b9685ea | configs/bench/step2/budget.toml | 0 | 0 | 0 | 0 | <!-- derived: data/bench/analysis/s2-tierb.json -->
| 4 | E-083 | 4b9685ea | be418b8e | src/smallbench/admit/checks.py, src/smallbench/run/harbor.py, src/smallbench/run/unit.py, src/smallbench/step2/preflight.py, src/smallbench/step2/run.py, src/smallbench/step2/series.py, src/smallbench/step2/server.py, src/smallbench/step2/sessions.py, src/smallbench/step2/watchdog.py | 15 | 15 | 15 | 15 | <!-- derived: data/bench/analysis/s2-tierb.json -->

Segment 0 is the series' first session; an authorized change starts the next one. <!-- derived: data/bench/analysis/s2-tierb.json -->

## Identity entries (R23, E-079)

| entry | decision | field | value |
|---|---|---|---|
| 1 | E-079 | effortctl_sha256 | d1b306a058b2d2ad13a459313ff76dd565f3e95dc60f2c0cdaeacad50c4cce22e28cd5c3bdb36bfd01b9e8e2fe9045f3227364cc5b17aa420d02f447a9b3596c | <!-- derived: data/bench/analysis/s2-tierb.json -->
| 2 | E-080 | effortctl_sha256 | d1b306a058b2d2ad13a459313ff76dd565f3e95dc60f2c0cdaeacad50c4cce22e28cd5c3bdb36bfd01b9e8e2fe9045f3227364cc5b17aa420d02f447a9b3596c | <!-- derived: data/bench/analysis/s2-tierb.json -->
| 2 | E-080 | configs_step2_sha256 | 341f47652b12da45be7e8b90ae216389b22813c62e189005f88870e0bb7bb272 | <!-- derived: data/bench/analysis/s2-tierb.json -->

An entry moves only the code hashes of the paths its decision's segment changed; system, build and model values stay at the baseline. <!-- derived: data/bench/analysis/s2-tierb.json -->

## Effort context (D23)

- Baseline effort level in both arms: high. <!-- derived: data/bench/analysis/s2-tierb.json -->
- Model card's recommendation for agentic coding: none given. <!-- derived: data/bench/analysis/s2-tierb.json -->
- Harness template's default level: high. <!-- derived: data/bench/analysis/s2-tierb.json -->

Treatment-blinded adaptive cap selection from pooled data that also enter the results: the intervals do not account for choosing the cap from the same data, and the results are not an independent fixed-cap validation.

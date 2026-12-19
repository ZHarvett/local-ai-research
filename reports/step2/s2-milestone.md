# Step 2 report: s2-milestone

<!-- sources: data/bench/analysis/s2-milestone.json, data/bench/runs/s2-measured/scope.json, configs/bench/step2/arms.toml, configs/bench/step2/model.toml, configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl, src/smallbench/step2/report.py, src/smallbench/step2/stats.py, src/smallbench/step2/censoring.py, src/smallbench/step2/shares.py -->

- Campaign status: COMPLETE; decided cap: 45 min; Tier B runs per arm: 1; included tasks: 54. <!-- derived: data/bench/analysis/s2-milestone.json -->
- Table label: pre-release tasks, contamination not excluded. <!-- derived: data/bench/analysis/s2-milestone.json -->
- Label: pre-release tasks, contamination not excluded. <!-- derived: data/bench/analysis/s2-milestone.json -->

## Headline (R20)

**effortctl changed agent time by 9.3% (95% CI -6.3% to 23.0%).** Verdict: **NOT DETECTABLE**. Guard: no detectable change in solved rate; the design could detect a drop of 15.1 pp. <!-- derived: data/bench/analysis/s2-milestone.json -->

Only this time result and Δ are results; every other table below is exploratory.

## Primary: agent-time ratio E / B (agent time capped at 45 min)

Time ratio = 0.907, 95% CI [0.770, 1.063]; changed agent time by 9.3% (95% CI -6.3% to 23.0%). <!-- derived: data/bench/analysis/s2-milestone.json -->

Pooled share of runs at the cap: 22 of 216 valid runs (10.2%). <!-- derived: data/bench/analysis/s2-milestone.json -->

## Guard: Δ = R_E − R_B (percentage points); ratio R_E / R_B

Δ = 11.11 pp, 95% CI [-1.85, 23.15]; ratio R_E / R_B = 1.245, 95% CI [0.967, 1.625]. **Guard: no detectable change in solved rate; the design could detect a drop of 15.1 pp.** <!-- derived: data/bench/analysis/s2-milestone.json -->

| arm | valid runs | resolved rate | pass@2 | pass@2 N |
|---|---|---|---|---|
| B | 108 | 0.454 | 0.593 | 54 | <!-- derived: data/bench/analysis/s2-milestone.json -->
| E | 108 | 0.565 | 0.704 | 54 | <!-- derived: data/bench/analysis/s2-milestone.json -->

R9's per-arm summary; pre-release tasks, contamination not excluded. <!-- derived: data/bench/analysis/s2-milestone.json -->

B12: arm E's resolved rate 56.5% is within the 20-80% window. <!-- derived: data/bench/analysis/s2-milestone.json -->

### Sensitivity (R9, B13): variance components and both SDDs

| scale | v_obs | w_B | w_E | v_task | SE_ach | SE_proj | SDD_ach | SDD_proj |
|---|---|---|---|---|---|---|---|---|
| outcome | 0.16 | 0.14 | 0.14 | 0.02 | 0.05 | 0.05 | 15.11 | 15.11 | <!-- derived: data/bench/analysis/s2-milestone.json -->
| ln_t | 0.3302 | 0.1016 | 0.1054 | 0.2267 | 0.0782 | 0.0782 | 1.2448 | 1.2448 | <!-- derived: data/bench/analysis/s2-milestone.json -->

SDD = 2.80 × SE; pre-release tasks, contamination not excluded. <!-- derived: data/bench/analysis/s2-milestone.json -->

## R21 censoring check (declared check, not a result)

| arm | runs at the cap | valid runs | share |
|---|---|---|---|
| B | 12 | 108 | 11.1% | <!-- derived: data/bench/analysis/s2-milestone.json -->
| E | 10 | 108 | 9.3% | <!-- derived: data/bench/analysis/s2-milestone.json -->

Paired difference E − B = -0.019, 95% CI [-0.102, 0.074] (R9's two-level bootstrap). pre-release tasks, contamination not excluded. <!-- derived: data/bench/analysis/s2-milestone.json -->

Log-normal AFT fit (task fixed effects, one arm effect, right-censored at the cap): ratio = 0.896, 95% CI [0.747, 1.071]; resamples 2000, non-converged 0; tasks with every run censored left out and counted: 0. <!-- derived: data/bench/analysis/s2-milestone.json -->

## Exploratory: shares of pooled agent time per arm (D32; not results)

| arm | reasoning | output | cache-miss prefill | other prefill | compaction | non-server |
|---|---|---|---|---|---|---|
| B | 46.5% | 10.7% | 3.5% | 3.2% | 25.3% | 10.7% | <!-- derived: data/bench/analysis/s2-milestone.json -->
| E | 44.6% | 13.4% | 3.7% | 3.7% | 22.4% | 12.2% | <!-- derived: data/bench/analysis/s2-milestone.json -->

Percent of pooled agent time; pre-release tasks, contamination not excluded. <!-- derived: data/bench/analysis/s2-milestone.json -->

## Exploratory: run-level counters per arm (not results)

| arm | runs | reasoning tokens/run | cache reuse | generation tok/s | replies at limit | compaction median | compaction max | CPU mean | CPU p95 |
|---|---|---|---|---|---|---|---|---|---|
| B | 108 | 53681 | 0.912 | 86.6 | 13 | 4.5 | 19 | 0.0 | 0.0 | <!-- derived: data/bench/analysis/s2-milestone.json -->
| E | 108 | 49379 | 0.923 | 86.7 | 0 | 4.0 | 15 | 0.0 | 0.0 | <!-- derived: data/bench/analysis/s2-milestone.json -->

CPU figures are the outside-run use sampled through each run; pre-release tasks, contamination not excluded. <!-- derived: data/bench/analysis/s2-milestone.json -->

## Exploratory: effort and budget as sent upstream, arm E (not a result)

| effort | budget | requests |
|---|---|---|
| high | 1024 | 108 | <!-- derived: data/bench/analysis/s2-milestone.json -->
| high | 2048 | 10365 | <!-- derived: data/bench/analysis/s2-milestone.json -->

Main and compaction requests; pre-release tasks, contamination not excluded. <!-- derived: data/bench/analysis/s2-milestone.json -->

## Exploratory: proxy overhead (T-212, not a result)

Median 0.6 ms, p95 18.2 ms over 20 requests (`data/bench/probe/step2/overhead-20261211T025846Z/overhead.json`). <!-- derived: data/bench/analysis/s2-milestone.json -->

## Exploratory: pass rate by task creation month (R20; not a result)

| month | tasks | B rate | E rate | pooled rate |
|---|---|---|---|---|
| 2026-01 | 9 | 66.7% | 77.8% | 72.2% | <!-- derived: data/bench/analysis/s2-milestone.json -->
| 2026-02 | 12 | 58.3% | 75.0% | 66.7% | <!-- derived: data/bench/analysis/s2-milestone.json -->
| 2026-03 | 11 | 40.9% | 50.0% | 45.5% | <!-- derived: data/bench/analysis/s2-milestone.json -->
| 2026-04 | 15 | 40.0% | 46.7% | 43.3% | <!-- derived: data/bench/analysis/s2-milestone.json -->
| 2026-05 | 7 | 14.3% | 28.6% | 21.4% | <!-- derived: data/bench/analysis/s2-milestone.json -->

Declared exploratory; pre-release tasks, contamination not excluded. <!-- derived: data/bench/analysis/s2-milestone.json -->

## Excluded units (R17: no effective attempt)

| task | arm | index | reason | attempts |
|---|---|---|---|---|
| none | | | | | <!-- derived: data/bench/analysis/s2-milestone.json -->

pre-release tasks, contamination not excluded. <!-- derived: data/bench/analysis/s2-milestone.json -->

## Not-counted attempts (a settled unit's later attempts; E-078)

| task | arm | index | attempt | outcome | limit |
|---|---|---|---|---|---|
| nesquena__hermes-webui-1818 | B | 0 | 2 | unresolved | time-cap | <!-- derived: data/bench/analysis/s2-milestone.json -->
| nesquena__hermes-webui-1818 | E | 1 | 2 | unresolved | time-cap | <!-- derived: data/bench/analysis/s2-milestone.json -->

pre-release tasks, contamination not excluded. <!-- derived: data/bench/analysis/s2-milestone.json -->

## Infrastructure-error attempts (not outcomes; R9 reports them separately)

Count: 0; server time: 0.000 GPU hours. <!-- derived: data/bench/analysis/s2-milestone.json -->

| kind | count |
|---|---|
| none | 0 | <!-- derived: data/bench/analysis/s2-milestone.json -->

pre-release tasks, contamination not excluded. <!-- derived: data/bench/analysis/s2-milestone.json -->

## Exploratory: R9 extras (not results)

| arm | runs | turns | new tok/turn | gen tok/turn | prefill ms | gen ms | cache reuse |
|---|---|---|---|---|---|---|---|
| B | 108 | 8343 | 2510.5 | 860.7 | 10753619 | 118397464 | 0.912 | <!-- derived: data/bench/analysis/s2-milestone.json -->
| E | 108 | 9906 | 2188.5 | 705.6 | 11286566 | 110605826 | 0.923 | <!-- derived: data/bench/analysis/s2-milestone.json -->

New tokens per turn = the agent's uncached prompt tokens per step (dsh usage); auxiliary requests such as compaction summaries are counted in server totals, not here.

| arm | max context | near-65536 share | peak VRAM MiB | majflt | vmswap KiB | pswpin | time-cap | req-cap |
|---|---|---|---|---|---|---|---|---|
| B | 65533 | 0.065 | 15740 | 2035584 | 21980836 | 3934120 | 12 | 2 | <!-- derived: data/bench/analysis/s2-milestone.json -->
| E | 56859 | 0.000 | 15738 | 3007848 | 23843832 | 3918313 | 10 | 3 | <!-- derived: data/bench/analysis/s2-milestone.json -->

pre-release tasks, contamination not excluded. <!-- derived: data/bench/analysis/s2-milestone.json -->

## Segments (R24)

| segment | decision | from | to | changed frozen paths | B runs | E runs | B blocks | E blocks |
|---|---|---|---|---|---|---|---|---|
| 0 | — | f74cd4b6 | f74cd4b6 | — | 2 | 3 | 1 | 1 | <!-- derived: data/bench/analysis/s2-milestone.json -->
| 1 | E-078 | f74cd4b6 | 39f9d24f | effortctl/src/effortctl/proxy.py, effortctl/tests/test_proxy_disconnect.py, src/smallbench/step2/cli_series.py, src/smallbench/step2/record.py, src/smallbench/step2/report.py, src/smallbench/step2/series.py | 0 | 0 | 0 | 0 | <!-- derived: data/bench/analysis/s2-milestone.json -->
| 2 | E-079 | 39f9d24f | bc8d1fc5 | src/smallbench/step2/cli_series.py, src/smallbench/step2/report.py, src/smallbench/step2/series.py | 15 | 14 | 8 | 7 | <!-- derived: data/bench/analysis/s2-milestone.json -->
| 3 | E-080 | bc8d1fc5 | 4b9685ea | configs/bench/step2/budget.toml | 64 | 63 | 32 | 32 | <!-- derived: data/bench/analysis/s2-milestone.json -->
| 4 | E-083 | 4b9685ea | be418b8e | src/smallbench/admit/checks.py, src/smallbench/run/harbor.py, src/smallbench/run/unit.py, src/smallbench/step2/preflight.py, src/smallbench/step2/run.py, src/smallbench/step2/series.py, src/smallbench/step2/server.py, src/smallbench/step2/sessions.py, src/smallbench/step2/watchdog.py | 28 | 29 | 14 | 15 | <!-- derived: data/bench/analysis/s2-milestone.json -->

Segment 0 is the series' first session; an authorized change starts the next one. <!-- derived: data/bench/analysis/s2-milestone.json -->

## Identity entries (R23, E-079)

| entry | decision | field | value |
|---|---|---|---|
| 1 | E-079 | effortctl_sha256 | d1b306a058b2d2ad13a459313ff76dd565f3e95dc60f2c0cdaeacad50c4cce22e28cd5c3bdb36bfd01b9e8e2fe9045f3227364cc5b17aa420d02f447a9b3596c | <!-- derived: data/bench/analysis/s2-milestone.json -->
| 2 | E-080 | effortctl_sha256 | d1b306a058b2d2ad13a459313ff76dd565f3e95dc60f2c0cdaeacad50c4cce22e28cd5c3bdb36bfd01b9e8e2fe9045f3227364cc5b17aa420d02f447a9b3596c | <!-- derived: data/bench/analysis/s2-milestone.json -->
| 2 | E-080 | configs_step2_sha256 | 341f47652b12da45be7e8b90ae216389b22813c62e189005f88870e0bb7bb272 | <!-- derived: data/bench/analysis/s2-milestone.json -->

An entry moves only the code hashes of the paths its decision's segment changed; system, build and model values stay at the baseline. <!-- derived: data/bench/analysis/s2-milestone.json -->

## Effort context (D23)

- Baseline effort level in both arms: high. <!-- derived: data/bench/analysis/s2-milestone.json -->
- Model card's recommendation for agentic coding: none given. <!-- derived: data/bench/analysis/s2-milestone.json -->
- Harness template's default level: high. <!-- derived: data/bench/analysis/s2-milestone.json -->

Treatment-blinded adaptive cap selection from pooled data that also enter the results: the intervals do not account for choosing the cap from the same data, and the results are not an independent fixed-cap validation.

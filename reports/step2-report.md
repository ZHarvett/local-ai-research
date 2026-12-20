# Step 2 report: reasoning control with effortctl on Qwen4-35B-A3B

<!-- sources: data/bench/analysis/s2-milestone.json, data/bench/analysis/s2-tierb.json, data/bench/analysis/s2-pilot.json, data/bench/analysis/s2-devsmoke-shares.json, data/bench/analysis/s2-b11-proxy.json, data/bench/runs/s2-measured/scope.json, reports/step2/s2-milestone.md, reports/step2/s2-tierb.md, docs/bench/step2/measured-conditions.md, docs/bench/step2/pilot-decision.md, docs/bench/step2/decision-point.md, docs/bench/step2/b11-proxy-check.md, docs/bench/step2/tierb.md, docs/bench/step2/pre-measurement.md, docs/bench/step2/tierb-method.md, docs/bench/step2/policy-check.md, docs/bench/step2/run-protocol.md, docs/bench/step2/statistics.md, docs/bench/step2/runbook.md, docs/decisions.md, configs/bench/step2/budget.toml, configs/bench/step2/arms.toml, configs/bench/step2/model.toml, configs/bench/step2/server/qwen4-64k.toml, configs/bench/step2/limits.toml, configs/bench/step2/series.toml, configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl, effortctl/policies/v2.toml, effortctl/policies/passthrough.toml, effortctl/docs/design.md, effortctl/docs/policy.md, docs/recon/step2/model.md, docs/recon/step2/head-check.md, docs/recon/step2/pin.md, docs/recon/step2/first-light.md, docs/recon/step2/speed-gate.md, docs/recon/step2/probe.md, docs/recon/step2/recon.md, docs/recon/step2/scouting.md, docs/recon/step2/mtp-diagnosis.md, docs/recon/step2/build.md, docs/recon/step2/swe-smith.md, docs/recon/step2/ornith-archive.txt, data/bench/gpu-ledger-step2.jsonl, docs/bench/ATTRIBUTION.md, docs/plans/project-plan.md, docs/recon/executor-model.txt, data/bench/probe/step2/quant/h2h/stage1.json -->

Recorded 2026-12-20. Executor: see `docs/recon/executor-model.txt` and H3 in `docs/decisions.md` (D27).
Rendered tables: `reports/step2/s2-milestone.md` (Tier A) and `reports/step2/s2-tierb.md` (Tier B).
Method: `docs/bench/step2/methodology.md`. Conditions and sessions: `docs/bench/step2/measured-conditions.md`.

**Task labels (D24).** Every Tier A table carries "pre-release tasks, contamination not
excluded". Every Tier B table carries "synthetic tasks created after both models' release".
Tier B is reported separately and is never pooled with Tier A.

## Summary

Two arms — B (baseline: the effortctl proxy in pass-through mode) and E (effortctl: the proxy
in policy mode with the frozen policy v2) — ran 54 Tier A tasks and 15 Tier B tasks, both with
Qwen4-35B-A3B (C2, IQ3_XXS + IQ4_NL table) on the pinned llama.cpp b13085 and plain dsh
`0.2.1-rc.5`. The only difference between the arms is the proxy's mode. Only the agent-time
ratio and Δ are results (R20); every other table is exploratory.

- **Primary result (Tier A, R20).** **effortctl changed agent time by 9.3% (95% CI -6.3% to
  23.0%).** At the point estimate arm E used 9.3% less agent time than arm B; the interval runs from 6.3% more to 23.0% less. Verdict: **NOT DETECTABLE**. Guard: no detectable change in solved rate; the design
  could detect a drop of 15.1 pp. Time ratio E/B = 0.907, 95% CI [0.770, 1.063]. Δ = 11.11 pp,
  95% CI [-1.85, 23.15]; ratio R_E / R_B = 1.245, 95% CI [0.967, 1.625]. Arm B resolved 0.454
  of its runs and arm E 0.565 (108 valid runs each).
- **Secondary result (Tier B, R20).** **effortctl changed agent time by 2.0% (95% CI -36.3% to
  32.6%).** At the point estimate arm E used 2.0% less agent time than arm B; the interval runs from 36.3% more to 32.6% less. Verdict: **NOT DETECTABLE**. Guard: no detectable change in solved rate; the design
  could detect a drop of 38.1 pp. Time ratio E/B = 0.980, 95% CI [0.674, 1.363]. Δ = 0.00 pp,
  95% CI [0.00, 0.00]; ratio R_E / R_B = 1.000, 95% CI [1.000, 1.000]. Both arms resolved
  100.0% (15 valid runs each); B12 flags arm E's rate as outside the 20-80% window.
- **Completeness.** The campaign s2-measured ended COMPLETE with 69/69 blocks, 248 attempt
  records, 0 excluded units, 5 segments, 82.92 counted GPU hours and 24.91 uncounted GPU hours
  (B8, B14). No infrastructure-error attempts were recorded in either campaign; the 2
  not-counted attempts are the later attempts of two units settled under E-078.

**Adaptive-cap caveat (R26).** The cap was chosen by treatment-blinded adaptive cap selection
from pooled pilot data that also enter these results. The ordinary intervals do not account for
the uncertainty of choosing the cap from the same data, and these results are not an
independent fixed-cap validation.

**Truncation (R21).** A run stopped by the time cap takes the cap as its time, so the primary
estimand is agent time truncated at the cap. Pooled over Tier A, 22 of 216 valid runs (10.2%)
are at the cap; the censoring check is reported beside the primary ratio below.

## Setup and provenance

<!-- sources: configs/bench/step2/model.toml, configs/bench/step2/server/qwen4-64k.toml, configs/bench/step2/arms.toml, configs/bench/step2/limits.toml, configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl, docs/recon/step2/model.md, docs/recon/step2/head-check.md, docs/recon/step2/pin.md, docs/recon/step2/first-light.md, docs/recon/step2/speed-gate.md, docs/recon/step2/probe.md, docs/recon/step2/recon.md, docs/recon/step2/build.md, docs/recon/step2/mtp-diagnosis.md, docs/bench/step2/decision-point.md, effortctl/policies/v2.toml, effortctl/docs/policy.md, effortctl/docs/design.md, docs/decisions.md, data/bench/probe/step2/quant/h2h/stage1.json -->

- **Model under test (D21, E-050).** Qwen4-35B-A3B, C2: `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF`
  revision `5ad37d0645bfce69cab202c1077fad1243e25bed`, file
  `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf` (SHA-256
  `6c9edd5ee7913f23bb57160408b0f9c7acf9d92354b84dcaba7bdbc0a0e5b033`), paired with
  Unsloth's IQ4_NL per-layer embedding table from `unsloth/Qwen4-35B-A3B-GGUF` revision
  `252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c`, file
  `UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf` (SHA-256
  `419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4`). Both are pinned in
  `configs/bench/step2/model.toml`. The D21 model was UD-Q4_K_XL; Zack chose C2 on
  11 December 2026 (E-050) after the quant study, which is never evidence (D22). T-237's head-to-head on BigCodeBench-Hard (143 tasks) solved 39 tasks with C2 and 43 with C6, a difference of -0.02797 (95% CI [-0.0979, +0.04196], C2 minus C6); C2 decoded at 110.045 tokens/s against C6's 98.055 tokens/s. It is not evidence for the effortctl comparison.
- **Head rule outcome (D21).** Both MTP heads were checked against the official BF16
  safetensors by range reads with a positive control: `HEAD builtin OFFICIAL` and
  `HEAD q8 OFFICIAL` (`docs/recon/step2/head-check.md`). The C2 as pinned carries the
  official built-in head (`blk.40.*`, Q4_K); the separate Q8_0 head is out: T-236 deleted it
  under E-047, which E-050 confirmed.
  R33's output check on the pinned build failed at depths 1, 2 and 3, and T-240 classified
  the depth-1 divergence as a bug, so the measured configuration has MTP off
  (`spec_type = "none"`).
- **llama.cpp pin (D22, E-053).** Mainline llama.cpp tag `b13085`, commit
  `aa16847d7c49c1094d076dc8e1cdd2413b485a98`, built into
  `third_party/llama.cpp-b13085/` with Step 0's CMake flags and nvcc 13.5 V13.5.79
  (`data/env/step2/build-info-b13085.json`). E-053 pinned this tag early, on the record it
  had already run C2 for about 15 GPU hours. b12208 was never touched.
- **Server configuration (D23, T-216).** `configs/bench/step2/server/qwen4-64k.toml`:
  65,536-token context, one slot, CPU experts with a 10,240 MiB VRAM expert cache, batch and
  ubatch 4,096, f16 K/V, flash attention on, cache-ram 4,096, PLE tensor
  `per_layer_token_embd.weight` placed on the CPU with lazy mode on, MTP off, `--jinja`,
  D21's thinking-mode sampling as server defaults (temperature 1.0, top_p 0.95, top_k 20,
  min_p 0.0, presence_penalty 0.0, repetition_penalty 1.0) and no reasoning budget. The
  probe chose each knob in `docs/recon/step2/probe.md`: `PROBE ple_placement chosen=lazy-on`,
  `PROBE kv_cache chosen=f16`, `PROBE batch_ubatch chosen=4096/4096`,
  `PROBE flash_attn chosen=on`, `PROBE cache_ram chosen=4096`, and the MTP-off expert-cache
  re-check `PROBE expert_cache chosen=10240` (607 MiB free at a full 64K context).
- **First light and speed gate (not evidence; D22, D33).** T-228's first-light reading on the
  scout b13085 build gave `FIRST-LIGHT median_tps=76.1 band=CONTINUE` (forecast only; the
  build was the scout tree and the expert cache was a reduced 7,424 MiB). T-217's R32 speed
  gate on the final pinned configuration gave `SPEED median_tps=87.0 n=5`, above the 60
  tokens-per-second continue threshold: speed CONTINUE.
- **Arms (D23).** Both arms use the same server config, plain dsh `0.2.1-rc.5` rendered by
  the Step 2 template, and a fresh effortctl proxy started for every run. Arm B runs the
  proxy in pass-through mode (`effortctl/policies/passthrough.toml`); arm E runs it in policy
  mode with the frozen policy v2 (`effortctl/policies/v2.toml`), which keeps the level `high`
  on every class and sets the per-request budget `reasoning_budget_tokens`: first 1024,
  success 2048, error 2048, other 2048, compaction 2048, repeat none. R29 found effort
  switching inside a conversation cache-unsafe (turn-2 cache ratio 0.00), while the budget
  field changes neither the rendered prompt nor the cache; policy v2 therefore controls only
  the budget.
- **Effort context (D23).** Baseline effort level in both arms: **high** (Zack's choice of
  8 December 2026). The model card's recommendation for agentic coding: **none given** (its
  default is high). The harness template's default level: **high**.
- **dsh (D23, T-215).** Plain dsh `0.2.1-rc.5` with the Step 2 template
  `configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl`, which differs from Step 0's
  template only by adding `reasoning: high` and the `reasoningEfforts` map. T-215 found dsh
  sends `reasoning_effort: high` on every main and compaction request (title requests at
  low), sends no sampling fields and resends earlier reasoning as `reasoning_content`, so
  `enforce_effort`, `strip_sampling` and `reattach_reasoning` are all false/off. The
  container's unix-socket bridge targets the proxy, never llama-server directly.
- **Proxy and overhead (D31, T-215).** effortctl is a localhost HTTP proxy that forwards
  every method and path (streaming and non-streaming) and logs every request and response in
  full as JSONL with the three D31 delta times and per-request `timings` and `usage`. Measured
  added latency in T-215: `OVERHEAD median_ms=0.6 p95_ms=15.8 n=20`. The renderer's
  overhead table reads the same probe's raw file as median 0.6 ms and p95 18.2 ms over 20
  requests. The stub-suite added latency is recorded in `effortctl/docs/design.md`.
- **Runner (D30, T-209, T-210).** Harbor `0.26.0` creates the task container with
  `--network none` and a loopback unix-socket bridge to the proxy; dsh runs headless under
  the agent-time cap (45 minutes) and a 200-completion-request cap. A fresh llama-server and
  proxy start for every attempt and stop after it (proxy first); `/props` must report one
  slot of 65,536 tokens. Records pair requests to the proxy log by `request_id` and keep the
  R22 fields; the append-only Step 2 ledger carries one start/end pair per server start.
  System identity is checked at every session start and before every block (R23); frozen
  code is checked under R24 with decision-gated segments.
- **Environment.** Kernel `7.3.8-1-cachyos`, NVIDIA driver `620.85.02`, Docker `29.10.1`,
  nvcc 13.5; all seven session snapshots report them, and every session passed R23.

## Decision point (D32)

<!-- sources: docs/bench/step2/decision-point.md, data/bench/analysis/s2-devsmoke-shares.json, docs/decisions.md -->

The 10 dev tasks ran once each in arm B as `s2-devsmoke` (dev smoke, not results). The shares
line: `SHARES reasoning=53.9 output=22.8 cache_miss_prefill=4.5 other_prefill=3.0
compaction=0.0 non_server=15.7 verdict=KEEP`. Reasoning was 53.9% of pooled agent time, at
least every other share and above 15.0%, so D32's condition holds and reasoning control stayed
the step's tool. The series status stays ESCALATE under E-058, whose decision accepted the
10 records as link-verified from their 350 counted per-run samples (all Gen4 x8). With the
content-marker compaction classification instead, reasoning would be 40.0% and compaction
24.2%, and the verdict would not change.

## The tasks

<!-- sources: data/bench/sets/milestone.json, data/bench/sets/tierb.json, docs/bench/step2/tierb.md, docs/bench/step2/tierb-method.md, docs/bench/step2/pre-measurement.md, docs/recon/step2/swe-smith.md, docs/bench/ATTRIBUTION.md, docs/decisions.md, configs/bench/sources.toml, data/bench/admission/records.jsonl, data/bench/admission/tierb-records.jsonl, data/bench/images/index.json -->

- **Tier A (D24).** The 54 admitted milestone tasks of `data/bench/sets/milestone.json`, in
  that file's order (43 were run in Step 1, 11 were not). Every Tier A table carries D24's
  label "pre-release tasks, contamination not excluded". The 10 dev tasks were used only for
  scouting, recon, the probe, the dev smoke runs and policy work; the reserved pool was
  untouched.
- **Tier B (D25, R31).** 15 synthetic Python tasks built SWE-smith-style, each injecting one
  bug into a repository from the dev or milestone set at its admitted base commit inside its
  admitted image. SWE-smith itself was unusable as an isolated tool (needs registered
  profiles and a network clone), so the job used a small standard-library AST mutator with
  D25's six kinds (operator swap, off-by-one, removed condition, swapped arguments, wrong
  default, removed statement). Candidates were taken in the public seed-20261208 shuffle
  order, at most 2 tasks per repository, only permissive-licence repositories. A candidate
  was kept only if at least 1 and at most 50 baseline-passing tests fail with the bug and
  pass with the reference fix, stable over 3 reruns each way; the full R31 checks were run
  in fresh containers. Problem statements were written by a fresh subagent and reviewed by a
  second fresh subagent; a task was admitted only after its own hub check passed the real
  evaluation path. The generation job stopped
  `TIERB COMPLETE processed=81 validated=20 rejected=61 reason=target`; of the 20 validated
  candidates, 17 were processed in seed order, 15 were admitted and 2
  (`deepset-ai__haystack-10547` candidates) were rejected at the hub check. The 15 admitted
  tasks cover 8 repositories (11 MIT, 2 Apache-2.0, 2 BSD-3-Clause); the full list and
  licences are in `docs/bench/ATTRIBUTION.md`.
- **Tier B repositories have no history.** Each Tier B image's repository is a single orphan
  root commit holding the bugged tree; every other ref is deleted, the original base commit
  object is gone, the reflog is expired, unreachable objects are pruned, `__pycache__`
  directories are removed, and R31 (h) confirms no copy of the unmutated code or restored
  block remains. Unlike Tier A, the working tree is not backed by the repository's own
  history. Every Tier B table carries "synthetic tasks created after both models' release".

## Method

<!-- sources: docs/bench/step2/methodology.md, docs/bench/step2/statistics.md, docs/bench/step2/run-protocol.md, docs/bench/step2/pilot-decision.md, docs/bench/step2/measured-conditions.md, docs/decisions.md -->

The full method is `docs/bench/step2/methodology.md` (with the formulas in
`docs/bench/step2/statistics.md` and the per-attempt protocol in
`docs/bench/step2/run-protocol.md`). In outline:

- Each Tier A task got one block of 4 runs (2 per arm) in R27's seed-determined order; each
  Tier B task got 2 runs at the decided 1 run per arm. A run stops at the 45-minute
  agent-time cap or 200 completion requests; either makes it unresolved.
- The primary estimand is the agent-time ratio E/B = exp(mean over included tasks of
  (m_iE - m_iB)) with m_ia the mean of ln t over valid runs, t the observed agent time or
  the cap for a run stopped by the time cap. The guard is Δ = R_E - R_B in percentage points
  with ratio R_E / R_B. Intervals are R9's two-level percentile bootstrap (10,000 resamples,
  seed 20261116). Infrastructure-error attempts never enter the comparison; their count and
  server time are reported separately.
- **Adaptive-cap caveat (R26).** The pilot (the first 8 Tier A blocks, 45-minute cap, 32
  valid runs) was treatment-blinded; the cap rule chose 45 minutes and Tier B at 1 run per
  arm (E-080). Because the cap was chosen from pooled data that also enter the results, the
  intervals do not account for the uncertainty of choosing the cap from the same data, and
  the results are never an independent fixed-cap validation.
- **Truncation at the cap (R21).** A run stopped by the time cap has t = the cap, so the
  primary estimand is agent time truncated at the cap; every time result is stated beside
  the pooled share of runs at the cap, and the declared censoring check is reported below.
- **Censoring check (R21, declared check, not a result).** (a) the share of runs at the cap
  per arm and its paired difference with a two-level bootstrap interval; (b) a log-normal
  accelerated-failure-time model fitted by maximum likelihood with task fixed effects and one
  arm effect, right-censored at the cap, with a 2,000-resample bootstrap interval; tasks
  whose runs are all censored are left out and counted; the check flags "censoring may
  matter" if the fitted point estimate lies outside the primary time ratio's 95% interval or
  (a)'s interval excludes 0.
- **Sensitivity (B13).** After COMPLETE, the measured variance components give the achieved
  and projected complete-design standard errors and SDDs (2.80 × SE, one two-sided 5% test
  at 80% power) for both Δ and the time ratio. Tier B at 1 run per arm borrows its
  within-task variances from Tier A (R20); the report labels them.
- **Tier B is secondary and never pooled with Tier A.** Every other table (shares of agent
  time, run-level counters, effort and budget as sent upstream, proxy overhead, pass rate by
  creation month) is exploratory and labelled not a result.

## Results

<!-- sources: reports/step2/s2-milestone.md, reports/step2/s2-tierb.md, data/bench/analysis/s2-milestone.json, data/bench/analysis/s2-tierb.json, data/bench/runs/s2-measured/scope.json, docs/bench/step2/measured-conditions.md -->

### Tier A (primary)

Label: pre-release tasks, contamination not excluded.

**effortctl changed agent time by 9.3% (95% CI -6.3% to 23.0%).** Verdict: **NOT DETECTABLE**.
Guard: no detectable change in solved rate; the design could detect a drop of 15.1 pp. Time
ratio = 0.907, 95% CI [0.770, 1.063]. Δ = 11.11 pp, 95% CI [-1.85, 23.15]; ratio
R_E / R_B = 1.245, 95% CI [0.967, 1.625]. Arm B: 108 valid runs, resolved rate 0.454,
pass@2 0.593; arm E: 108 valid runs, resolved rate 0.565, pass@2 0.704. Pooled share of runs
at the cap: 22 of 216 valid runs (10.2%). B12: arm E's resolved rate 56.5% is within the
20-80% window.

**Smallest detectable differences (B13).** Variance components: on the outcome scale
v_obs 0.16, w_B 0.14, w_E 0.14, v_task 0.02, SE_ach 0.05, SE_proj 0.05, SDD_ach 15.11 pp,
SDD_proj 15.11 pp; on ln t: v_obs 0.3302, w_B 0.1016, w_E 0.1054, v_task 0.2267, SE_ach
0.0782, SE_proj 0.0782, SDD_ach 1.2448, SDD_proj 1.2448 (ratio). There is no detection
target.

**Censoring check (R21, declared check, not a result).** Runs at the cap: arm B 12 of 108
(11.1%), arm E 10 of 108 (9.3%); paired difference E − B = -0.019, 95% CI [-0.102, 0.074],
which includes 0. Log-normal AFT fit with task fixed effects, right-censored at the cap:
ratio = 0.896, 95% CI [0.747, 1.071]; 2,000 resamples, 0 non-converged, 0 tasks with every
run censored left out. The fitted point estimate 0.896 lies inside the primary ratio's 95%
interval and the paired difference's interval includes 0, so "censoring may matter" is not
flagged. The flag changes no result.

### Tier B (secondary, never pooled with Tier A)

Label: synthetic tasks created after both models' release.

**effortctl changed agent time by 2.0% (95% CI -36.3% to 32.6%).** Verdict: **NOT
DETECTABLE**. Guard: no detectable change in solved rate; the design could detect a drop of
38.1 pp. Time ratio = 0.980, 95% CI [0.674, 1.363]. Δ = 0.00 pp, 95% CI [0.00, 0.00]; ratio
R_E / R_B = 1.000, 95% CI [1.000, 1.000]. Arm B and arm E each have 15 valid runs and a
resolved rate of 1.000 (pass@2 is not defined at one run per arm). Pooled share of runs at
the cap: 0 of 30 valid runs (0.0%). **B12 flag: arm E's resolved rate 100.0% is outside the
20-80% window.**

**Smallest detectable differences (B13).** Within-task variances are borrowed from Tier A.
On the outcome scale: v_obs 0.00, w_B 0.14, w_E 0.14, v_task 0.00, SE_ach 0.14, SE_proj 0.10,
SDD_ach 38.10 pp, SDD_proj 26.94 pp; on ln t: v_obs 0.5226, w_B 0.1016, w_E 0.1054, v_task
0.3156, SE_ach 0.1867, SE_proj 0.1671, SDD_ach 1.6865, SDD_proj 1.5968 (ratio). There is no
detection target.

**Censoring check (R21, declared check, not a result).** Runs at the cap: 0 of 15 in each
arm (0.0%); paired difference 0.000, 95% CI [0.000, 0.000], which includes 0. Log-normal AFT
fit: ratio = 0.980, 95% CI [0.685, 1.357]; 2,000 resamples, 0 non-converged, 0 tasks with
every run censored left out. The fitted point estimate lies inside the primary ratio's 95%
interval and the paired difference's interval includes 0, so "censoring may matter" is not
flagged. The flag changes no result.

### Exploratory tables (not results)

<!-- sources: reports/step2/s2-milestone.md, reports/step2/s2-tierb.md -->

Tier A, per arm (pre-release tasks, contamination not excluded; not results):

- Shares of pooled agent time (D32): B reasoning 46.5%, output 10.7%, cache-miss prefill
  3.5%, other prefill 3.2%, compaction 25.3%, non-server 10.7%; E reasoning 44.6%, output
  13.4%, cache-miss prefill 3.7%, other prefill 3.7%, compaction 22.4%, non-server 12.2%.
- Run-level counters: B 108 runs, 53,681 reasoning tokens/run, cache reuse 0.912, generation
  86.6 tok/s, 13 replies at limit, compaction median 4.5 / max 19, CPU mean 0.7048% / p95 1.9446%; <!-- derived: CPU mean and p95 are exploratory.per_arm.B.cpu_mean / cpu_p95 in data/bench/analysis/s2-milestone.json (fraction of 1, shown as percentage) -->
  E 108 runs, 49,379 reasoning tokens/run, cache reuse 0.923, generation 86.7 tok/s, 0
  replies at limit, compaction median 4.0 / max 15, CPU mean 0.7001% / p95 2.1521%. <!-- derived: CPU mean and p95 are exploratory.per_arm.E.cpu_mean / cpu_p95 in data/bench/analysis/s2-milestone.json (fraction of 1, shown as percentage) -->
- Effort and budget as sent upstream, arm E: high with budget 1024 on 108 requests; high
  with budget 2048 on 10,365 requests. Max context B 65,533 (near-65,536 share 0.065), E
  56,859 (share 0.000); peak VRAM B 15,740 MiB, E 15,738 MiB; time-cap B 12, E 10;
  request-cap B 2, E 3.
- Proxy overhead: median 0.6 ms, p95 18.2 ms over 20 requests.
- Pass rate by task creation month (R20, declared exploratory): 2026-01 9 tasks B 66.7% /
  E 77.8% / pooled 72.2%; 2026-02 12 tasks 58.3% / 75.0% / 66.7%; 2026-03 11 tasks 40.9% /
  50.0% / 45.5%; 2026-04 15 tasks 40.0% / 46.7% / 43.3%; 2026-05 7 tasks 14.3% / 28.6% /
  21.4%.

Tier B, per arm (synthetic tasks created after both models' release; not results):

- Shares of pooled agent time: B reasoning 38.0%, output 18.8%, cache-miss prefill 1.0%,
  other prefill 7.6%, compaction 4.6%, non-server 30.0%; E reasoning 33.8%, output 19.8%,
  cache-miss prefill 1.5%, other prefill 7.9%, compaction 5.0%, non-server 32.0%.
- Run-level counters: B 15 runs, 5,825 reasoning tokens/run, cache reuse 0.932, generation
  87.3 tok/s, 0 replies at limit, compaction median 0.0 / max 1, CPU mean 1.4655% / p95 2.8000%; <!-- derived: CPU mean and p95 are exploratory.per_arm.B.cpu_mean / cpu_p95 in data/bench/analysis/s2-tierb.json (fraction of 1, shown as percentage) -->
  E 15 runs, 5,160 reasoning tokens/run, cache reuse 0.924, generation 87.1 tok/s, 0 replies
  at limit, compaction median 0.0 / max 1, CPU mean 1.7798% / p95 3.0082%. <!-- derived: CPU mean and p95 are exploratory.per_arm.E.cpu_mean / cpu_p95 in data/bench/analysis/s2-tierb.json (fraction of 1, shown as percentage) -->
- Effort and budget as sent upstream, arm E: high with budget 1024 on 15 requests; high
  with budget 2048 on 271 requests. Max context B 41,733, E 41,428; peak VRAM B 15,724 MiB,
  E 15,722 MiB; time-cap 0 and request-cap 0 in both arms.
- Proxy overhead: median 0.6 ms, p95 18.2 ms over 20 requests.

## GPU hours

<!-- sources: configs/bench/step2/budget.toml, docs/bench/step2/pilot-decision.md, docs/bench/step2/measured-conditions.md, data/bench/gpu-ledger-step2.jsonl, docs/decisions.md -->

The counted budget was raised from 80 to 105 GPU hours after the pilot under E-080, because
Qwen4's runs are longer than Step 1's and the pilot projected 99.87 counted hours at the
45-minute cap.

Ledger totals by kind (rounded individually, from `docs/bench/step2/measured-conditions.md`):

| kind | counted | hours | cap (h) |
|---|---|---|---|
| pilot | yes | 14.30 | none |
| milestone | yes | 67.11 | none |
| tierb | yes | 1.51 | none |
| recon | no | 0.65 | 4.00 |
| scouting | no | 0.66 | 4.00 |
| gate | no | 0.06 | 1.00 |
| probe | no | 1.54 | 6.00 |
| devsmoke | no | 3.43 | 9.00 |
| policy | no | 5.08 | 9.00 |
| quant | no | 13.50 | 30.00 |

Counted total: 82.92 GPU hours against the 105.0-hour hard cap. Uncounted total: 24.91 GPU
hours (kind hours are rounded individually, so they sum to 24.92 before rounding); `setup`
has no ledger lines. B14 is judged against the 105.0-hour counted cap. The seven sessions ran
248 attempts in 84.43 wall hours and 82.92 counted GPU hours; no infrastructure error
occurred after the two early pilot sessions, and no unit is excluded.

## Success criteria B8 to B14

<!-- sources: docs/decisions.md, docs/bench/step2/b11-proxy-check.md, data/bench/analysis/s2-b11-proxy.json, data/bench/analysis/s2-milestone.json, data/bench/analysis/s2-tierb.json -->

The lines below are recorded verbatim in `docs/decisions.md` under "Step 2 criteria, measured
series", followed by the two notes recorded there.

```text
B8 PASS
B9 PASS
B10 PASS
B11 FAIL 9340 request(s) not at the prescribed effort/budget: agronholm__anyio-1134/B: effort None != high; agronholm__anyio-1134/B: effort None != high; agronholm__anyio-1134/B: effort None != high; agronholm__anyio-1134/B: effort None != high; agronholm__anyio-1134/B: effort None != high
B12 PASS
B13 PASS
B14 PASS
```

- **B14 note:** B14 is judged against the counted hard cap in
  `configs/bench/step2/budget.toml` (105.0 GPU hours, raised from 80.0 after the pilot under
  decision E-080).
- **Note (E-086) on B11:** B11 for arm B is judged from the request bodies in the kept proxy
  logs, because passthrough run records do not record the effort field (a recording gap; no
  record was edited). Result: PASS: 9342 main and compaction requests in arm B, all with
  reasoning_effort high and no budget field; 0 configuration errors in either arm
  (docs/bench/step2/b11-proxy-check.md). The tool B11 line above is kept as printed.

The arm B proxy-log check read all 248 attempt records and their kept proxy logs: 124
attempts per arm, 9,342 arm B main and compaction requests checked, 0 arm B effort or budget
failures, 0 configuration errors in either arm, 3 count differences allowed because the
entries are marked `client_disconnected`, 0 unexplained differences and 0 proxy-log SHA-256
mismatches against the records. The B12 window is arm B's resolved rate on Tier A (0.454,
inside 20-80% inclusive); arm E is reported and flagged above (Tier A 56.5% inside; Tier B
100.0% outside). B8 and B9 are recorded in the conditions and admission records: 0 excluded
units, 54/54 Tier A admission records passing R15 and 15/15 Tier B admission records passing
R31. B10 is the per-slot 65,536-token context in every run record's `/props`. B13 is the
sensitivity section above; B14 is the ledger total and uncounted caps above.

## What the design can and cannot detect

- The achieved-design SDD on Tier A is 15.11 pp on the resolved rate and a time ratio of
  1.2448; the projected complete-design SDD is the same at the achieved N (54 tasks, 2 runs
  per arm). Observed effects are smaller: the Δ point estimate is 11.11 pp and the time
  ratio is 0.907. There is no detection target.
- On Tier B at 1 run per arm, within-task variances are borrowed from Tier A, so the outcome
  SDD is 38.10 pp achieved and 26.94 pp projected, and the ln t SDD is 1.6865 achieved and
  1.5968 projected. Both arms resolved every Tier B task (100.0%), so the outcome estimate
  has zero observed variance and carries no information about small differences; the time
  ratio interval (0.674 to 1.363) is wide.
- The 45-minute cap truncates agent time at the cap. The primary ratio is an estimate of
  time truncated at the cap, not of untruncated completion time; 22 of 216 Tier A runs
  (10.2%) are at the cap, and the declared censoring check is shown beside it.
- The cap was chosen by treatment-blinded adaptive selection from pooled pilot data that
  also enter the results; the intervals do not account for that selection.
- The design is one model (Qwen4-35B-A3B in its C2 quantization), one machine (RTX 5060 Ti,
  16 GB), one llama.cpp build (b13085) and one harness (plain dsh). It cannot detect effects
  smaller than the SDDs above, and it says nothing about other hardware, quantizations, policies
  or agents.

## Deviations and escalation decisions that touched data

<!-- sources: docs/decisions.md, docs/bench/step2/measured-conditions.md, docs/bench/step2/pilot-conditions.md, docs/bench/step2/policy-check.md, docs/bench/step2/tierb.md, docs/recon/step2/mtp-diagnosis.md, docs/recon/step2/first-light.md, docs/recon/step2/ornith-archive.txt -->

- **E-050 (model switch):** Zack switched the model under test from D21's UD-Q4_K_XL to C2
  after the quant study, before any measured run; C6 and the other unpinned model files were
  removed. No measured Step 2 data existed yet.
- **E-053 (pin):** b13085 was pinned early (11 December 2026), on its record from first light,
  scouting and the quant study; the pin-day date and 7-day-age rule were skipped.
- **E-055 / T-240 (MTP):** R33's output check failed at depths 1, 2 and 3; T-240 classified
  the depth-1 divergence as a bug and MTP stayed off in the measured server configuration.
- **E-058 / E-059 (dev smoke link):** the 10 s2-devsmoke records were kept at ESCALATE and
  accepted as link-verified from their 350 counted per-run samples; T-218 was superseded by
  T-243, and the dev smoke remains not a result.
- **E-063 (policy v2):** Zack chose the policy v2 budgets (first 1024, success/error/other/
  compaction 2048, repeat none; level high everywhere), designed only from dev smoke data.
- **E-068 / E-069 (policy check):** the stopped s2-devpolicy series was replaced by a fresh
  series `s2-devpolicy2`; the checker's scope was narrowed to main and compaction requests
  and re-run on the recorded dev series without GPU, and policy v2 was frozen on PASS. The
  checker's rule was changed after its first run returned FAIL: the first run reported
  `policy_mismatches=20` (the 10 `/health` probes and 10 title requests at level `low`) and
  `classes_reduced=2/4`; the revised check counts mismatches only on main and compaction
  requests and judges a limited class only where its budget binds at least 10 baseline
  replies, and the original FAIL verdict stays on record in
  `docs/bench/step2/policy-check.md` (E-069).
- **E-043 / E-074 (Tier B generation and admission):** the candidate limit was raised (160
  candidates; baseline-failing tests recorded), and admission used two-phase append-only
  records (provisional, then final after the end-to-end hub check).
- **E-078 (client disconnects at the cap):** four attempts in two pilot units had been
  classed as infrastructure errors after the proxy wrote an upstream 502 when dsh closed at
  the cap. E-078 fixed the proxy to classify them as `client-closed`, reclassified the two
  recorded first attempts as valid runs that hit the cap, and left the two second attempts
  in the records (marked not counted for unit outcomes) and in the ledger, where their 1.51
  hours count toward the budget. No record was edited;
  0 units are excluded. This was segment 1.
- **E-079 (identity entries):** T-253 added decision-gated R23 identity entries tied to
  segments, which may move only code-hash fields; segment 2 moved `effortctl_sha256`.
- **E-080 (scope and budget):** the pilot passed the quality checks but its projection
  exceeded the pause threshold, so Zack chose the rule's 45-minute cap, Tier B at 1 run per
  arm, all 54 Tier A blocks and all 15 Tier B tasks, and raised the counted hard cap from 80
  to 105 GPU hours. This was segment 3; B14 is judged against 105.
- **E-081 (identity entry 2):** identity entry 2 under E-080 (`effortctl_sha256` unchanged
  and `configs_step2_sha256` after the budget-only commit) was accepted; no measured identity
  changed.
- **E-083 / E-084 / E-085 (crash, orphaned attempt, re-run):** the runner crashed on strict
  UTF-8 decoding during the fifth session, leaving one orphaned attempt (ledger lines 854 and
  855, 2,717 counted seconds, no record; logs moved aside under
  `data/bench/cache/superseded/E-083/`). The next start refused on the leftover directory.
  The decoding was made tolerant and unexpected attempt exceptions made to escalate; the
  unit was re-run and settled with one record, and segment 4 covers the fix. No record or
  ledger line was edited or deleted.
- **E-086 (arm B request-integrity evidence):** passthrough run records do not record the
  effort field, so the criteria tool's line for arm B printed FAIL. Records, ledger and
  reports stayed untouched; a read-only check judged arm B's requests from the kept proxy-log
  request bodies, which passthrough forwards unchanged. Its result and the tool's printed
  line are recorded together in the criteria section above.
- **E-087 (budget-raise wording):** E-080 rule 4 was amended so the rendered reports
  `reports/step2/s2-milestone.md` and `reports/step2/s2-tierb.md` stay exactly as the frozen
  renderer produced them; the budget-raise sentence lives in
  `docs/bench/step2/measured-conditions.md`, this report and the write-up. No renderer change
  was made.
- **E-088 / E-092 (version and rename helper, after the measurement):** effortctl's version
  number was set from 0.1.0.dev0 to 0.1.0 (E-088), and its release helper `scripts/rename.sh`
  was fixed for new names that contain the old name (E-092); the proxy code that was measured
  is unchanged (`git diff be418b8e HEAD -- effortctl/src` is empty).
- **E-090 / E-091 (release checks and the transcript archive):** the release scans cover what
  is published (tracked files and the archive's members). In the published archive, one
  key-shaped string that the model wrote into a test during one arm B attempt (23 occurrences
  in 2 files) is replaced by `<redacted:SK_TOKEN:E-091>`; the kept local logs and every
  record are unchanged.
- **Other pre-measurement fixes, none changing measured behaviour:** T-228's first-light
  launcher deviation was formalised into the Step 2 renderer (the Step 0 renderer had no
  fields for `-ot`, `--lazy-mode`, `--jinja` or sampling); the run-log directory name gained
  the campaign (E-044/E-045, T-234); the identity collector reads the driver's CUDA version
  (E-075, T-250); effortctl is a root workspace dependency (E-076, T-251); the reading-side
  end-reason fix (E-054) and the Step 1 test identity fix (E-077) touched code, not data.
  The Ornith archive script ended with its `note:` line rather than `ARCHIVE OK`; its SHA-256
  matches `configs/model.toml` and the original file is no longer on the SSD.

## No comparison with Ornith

No comparison with Ornith was run, and none is public. Step 2 switches the model under test to
Qwen4-35B-A3B on Zack's judgement (D21); Ornith on b12208 was never measured against Qwen4,
and no Step 2 figure is compared with a Step 1 figure.
# Step 2 completion report — reasoning control (effortctl) on Qwen4-35B-A3B

<!-- sources: reports/step2-report.md, reports/step2/s2-milestone.md, reports/step2/s2-tierb.md, reports/step2-writeup.md, reports/bench-addendum-months.md, data/bench/analysis/s2-milestone.json, data/bench/analysis/s2-tierb.json, data/bench/analysis/s2-pilot.json, data/bench/analysis/s2-devsmoke-shares.json, data/bench/analysis/s2-b11-proxy.json, data/bench/runs/s2-measured/scope.json, data/bench/admission/records.jsonl, data/bench/admission/tierb-records.jsonl, data/bench/gpu-ledger-step2.jsonl, data/bench/env/step2-baseline.json, data/bench/sets/milestone.json, data/bench/sets/tierb.json, data/bench/release/transcripts-v0.3.0.sha256, docs/bench/step2/measured-conditions.md, docs/bench/step2/decision-point.md, docs/bench/step2/pilot-decision.md, docs/bench/step2/pilot-conditions.md, docs/bench/step2/b11-proxy-check.md, docs/bench/step2/methodology.md, docs/bench/step2/statistics.md, docs/bench/step2/run-protocol.md, docs/bench/step2/runbook.md, docs/bench/step2/tierb.md, docs/bench/step2/tierb-method.md, docs/bench/step2/policy-check.md, docs/bench/step2/pre-measurement.md, docs/bench/step2/probe-tools.md, docs/recon/step2/recon.md, docs/recon/step2/first-light.md, docs/recon/step2/speed-gate.md, docs/recon/step2/probe.md, docs/recon/step2/pin.md, docs/recon/step2/model.md, docs/recon/step2/head-check.md, docs/recon/step2/build.md, docs/recon/step2/mtp-diagnosis.md, docs/recon/step2/scouting.md, docs/recon/step2/swe-smith.md, docs/recon/step2/split-rehearsal.md, docs/recon/step2/ornith-archive.txt, docs/recon/step2/E-083-decode-audit.md, docs/recon/step2/E-083-orphan.md, docs/decisions.md, docs/progress-log.md, docs/plans/project-plan.md, docs/bench/ATTRIBUTION.md, PROGRESS.md, README.md, CHANGELOG.md, effortctl/README.md, effortctl/CHANGELOG.md, effortctl/LICENSE, LICENSE, LICENSE-DATA.md, configs/bench/step2/model.toml, configs/bench/step2/server/qwen4-64k.toml, configs/bench/step2/arms.toml, configs/bench/step2/budget.toml, configs/bench/step2/limits.toml, configs/bench/step2/series.toml, configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl, docs/recon/executor-model.txt -->

> **For the executive (planning) chat.** Step 2 is measured and complete: campaign
> `s2-measured` is COMPLETE with 69/69 blocks, 248 attempt records, 0 excluded units and
> 82.92 counted GPU hours; B8–B16 pass (B11 through E-086's proxy-log evidence; B16 through
> T-227, which tagged and released v0.3.0 on green umbrella CI after E-097's test-only fix). In `PROGRESS.md` at the time of writing, every Step 2 task before T-227 is
> done or accepted except T-218, T-219, T-223 and T-233 (superseded); T-226 is
> in-progress, T-227 is todo, and the escalation queue lists E-082 (leftover kit
> bookkeeping). Date: 2026-12-20. Executor: see `docs/recon/executor-model.txt` and H3 in `docs/decisions.md` (D27).
> Every decimal number here is copied from a named repo file (the `sources:` line) or
> marked `derived:`; `tools/check_doc_numbers.py` verifies this. Full tables:
> `reports/step2-report.md`, `reports/step2/s2-milestone.md` and
> `reports/step2/s2-tierb.md`; public narrative: `reports/step2-writeup.md`.

## 1. What was built

- **effortctl** (`effortctl/`, working name, own uv workspace project, MIT): a localhost
  HTTP proxy for llama-server forwarding every method and path (streaming and
  non-streaming), logging every request and response as JSONL (headers never logged) with
  the three D31 delta times, `usage`, `timings` and the effort/budget fields sent upstream;
  10-second connect timeout, no read or total timeout; `GET /effortctl/health`.
  Pass-through forwards bytes unchanged; policy mode sets only the per-request reasoning
  effort and budget. Policies `passthrough.toml` and `v2.toml`; version 0.1.0 (measured as
  0.1.0.dev0; E-088 set the number after measurement); split helper `rename.sh` with tests.
- **Runner and analysis** (`src/smallbench/step2/`, `commands/step2_*.py`): fresh server
  and proxy per attempt, per-request pairing by `request_id`, R22 record fields, Step 2
  ledger, R23 identity and R24 frozen-code checks, continuous sessions with graceful
  stops, health check, crash recovery and watchdog, R9 statistics, pilot rule, censoring
  check, shares, report renderer, criteria checker, probe tools, Tier B generation job
  and R31 admission tooling.
- **Measurement setup**: Qwen4-35B-A3B in the C2 quant (ISTA-DASLab IQ3_XXS main file
  15,537,914,144 bytes plus Unsloth's IQ4_NL table 11,520,258,240 bytes), llama.cpp b13085
  in `third_party/llama.cpp-b13085/`, plain dsh `0.2.1-rc.5`, Harbor `0.26.0`, server
  config `qwen4-64k.toml` (one 65,536-token slot, 10,240 MiB expert cache, f16 K/V, flash
  attention on, D21 sampling defaults, MTP off), effort level `high` in both arms. Arm B
  runs the proxy in pass-through mode; arm E runs policy v2 (level `high` everywhere;
  budget 1,024 on first turns, 2,048 on success, error, other and compaction turns; repeat
  none). Tier A is the 54 admitted milestone tasks (pre-release tasks, contamination not
  excluded); Tier B is 15 synthetic tasks, created after both models' release, in 8 repositories, never pooled with Tier A.
- **Deliverables**: `reports/step2-report.md`, rendered reports
  `reports/step2/s2-milestone.md` and `reports/step2/s2-tierb.md`, `docs/bench/step2/`,
  `reports/step2-writeup.md`, the Step 2 section of `README.md`, `effortctl/README.md` and
  `effortctl/docs/`, `reports/bench-addendum-months.md` (Step 1's re-derived usage and
  creation-month table), the local transcript archive
  `data/bench/release/transcripts-v0.3.0.tar.zst` (172,075,882 bytes; SHA-256 in
  `data/bench/release/transcripts-v0.3.0.sha256`), release checks passing 17 of 17, and the
  passed split rehearsal (`docs/recon/step2/split-rehearsal.md`).

## 2. Results (R20)

The proxy's mode is the only difference between the arms. Only the agent-time ratio and Δ
are results; every other table is exploratory. The cap was chosen by treatment-blinded
adaptive selection from pooled pilot data that also enter the results, so the intervals do
not account for that selection and this is not an independent fixed-cap validation. Agent
time is truncated at the 45-minute cap.

| quantity | Tier A (primary) | Tier B (secondary, never pooled) |
|---|---|---|
| headline (R20) | effortctl changed agent time by 9.3% (95% CI -6.3% to 23.0%) | effortctl changed agent time by 2.0% (95% CI -36.3% to 32.6%) |
| verdict | NOT DETECTABLE | NOT DETECTABLE |
| time ratio E/B | 0.907 [0.770, 1.063] | 0.980 [0.674, 1.363] |
| Δ = R_E − R_B | 11.11 pp [-1.85, 23.15] | 0.00 pp [0.00, 0.00] |
| ratio R_E / R_B | 1.245 [0.967, 1.625] | 1.000 [1.000, 1.000] |
| guard statement | no detectable change in solved rate; the design could detect a drop of 15.1 pp | no detectable change in solved rate; the design could detect a drop of 38.1 pp |
| valid runs per arm / resolved rate | 108 each; B 0.454, E 0.565 | 15 each; B 1.000, E 1.000 |
| pooled runs at the cap | 22 of 216 (10.2%) | 0 of 30 (0.0%) |
| censoring check (R21, not a result) | AFT ratio 0.896 [0.747, 1.071], not flagged | AFT ratio 0.980 [0.685, 1.357], not flagged |

<!-- derived: reports/step2-report.md results, censoring check and Tier B section -->

B12: arm B's Tier A resolved rate 45.4% is inside the 20–80% window; arm E's 56.5% is
inside on Tier A and flagged outside on Tier B (100.0%). Every Tier A table carries
"pre-release tasks, contamination not excluded"; every Tier B table carries "synthetic
tasks created after both models' release".

## 3. Success criteria B8–B16 with evidence

| criterion | verdict | evidence |
|---|---|---|
| B8 completeness | PASS | 69/69 blocks in scope, 248 attempt records, 0 excluded units (limit 5%); the 2 not-counted attempts are later attempts of settled units (E-078) |
| B9 validity | PASS | 54/54 Tier A admission records pass R15 and 15/15 Tier B records pass R31 (`data/bench/admission/records.jsonl`, `data/bench/admission/tierb-records.jsonl`) |
| B10 context | PASS | every run record's `/props` shows one slot of 65,536 tokens |
| B11 request integrity | PASS (E-086 note) | tool line printed `B11 FAIL 9340 request(s)…` because passthrough run records do not carry the effort field; judged from kept proxy logs: 9,342 arm B main and compaction requests all `reasoning_effort` high with no budget field, 0 configuration errors in either arm (`docs/bench/step2/b11-proxy-check.md`) |
| B12 window | PASS | arm B Tier A resolved rate 0.454 inside 20–80% inclusive; arm E 0.565 inside; arm E Tier B 100.0% flagged outside |
| B13 sensitivity | PASS | measured variance components and achieved/projected SDDs for Δ and the time ratio in both reports (Tier A: 15.11 pp and ratio 1.2448) |
| B14 budget | PASS | counted total 82.92 GPU hours ≤ 105.0-hour hard cap; every uncounted kind within its D26 cap (cap raised under E-080) |
| B15 proxy neutrality | PASS | `effortctl/tests/test_forwarding.py`, `test_flags.py` and `test_timeout.py` prove pass-through forwards bytes unchanged (echo, streaming, non-streaming); T-215 measured overhead median 0.6 ms, p95 15.8 ms over 20 requests (renderer p95 18.2 ms from the same raw file) |
| B16 release | PASS | annotated tag v0.3.0 on umbrella commit `6560f04` (E-097 test-only fix) and release https://github.com/ZHarvett/local-ai-research/releases/tag/v0.3.0 with `transcripts-v0.3.0.tar.zst`; umbrella CI green https://github.com/ZHarvett/local-ai-research/actions/runs/50662240796; effortctl public repository https://github.com/ZHarvett/effortctl with release https://github.com/ZHarvett/effortctl/releases/tag/v0.1.0 and CI green https://github.com/ZHarvett/effortctl/actions/runs/50658876353; release checklist (§10) complete |

The recorded criterion lines are in `docs/decisions.md` under "Step 2 criteria, measured
series", with the E-086 note beside them. B15's fallbacks and R30 re-attachment are off in
the measured configuration (`enforce_effort`, `strip_sampling`, `reattach_reasoning` all
false).

## 4. GPU hours against the budget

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

Counted total: **82.92 GPU hours** against the **105.0-hour hard cap** (soft target 65.0,
pilot limit 20.0); uncounted total: 24.91 GPU hours (kind hours are rounded individually,
so they sum to 24.92 before rounding); `setup` has no ledger lines. The counted budget was
raised from 80 to 105 GPU hours after the pilot under E-080 because Qwen4's runs are
longer than Step 1's: the pilot projected 99.87 counted hours at the 45-minute cap. The
seven sessions ran 248 attempts in 84.43 wall hours and 82.92 counted GPU hours; no
infrastructure error occurred after the two early pilot sessions.

## 5. Gates, first light and decision point

- **First light (T-228, 2026-12-09, not evidence).** On the scout b13085 build with a
  reduced 7,424 MiB cache: `FIRST-LIGHT median_tps=76.1 band=CONTINUE` (forecast only).
- **Speed gate (T-217, D33, R32).** On the final configuration: `SPEED median_tps=87.0
  n=5`, above the 60 tokens-per-second continue threshold (gate ledger 0.04 h of its 1.00 h
  cap). Speed gate: CONTINUE. MTP at depth 1 was faster (108.1 tokens/s in the probe) but
  failed the R33 output check, so it is off in the measured configuration.
- **Quality gate (R26).** The pilot had 32 valid runs; pooled resolved rate at the
  45-minute cap 56.2%, inside the 25–80% window; 1 of 32 pilot runs ended at the response
  limit (3.1%) <!-- derived: 1 / 32 -->; no configuration error; 0 excluded units. The
  pilot verdict was PAUSE only because the projection exceeded R25's pause threshold
  (the projected counted total was 99.87 h with Tier B at 1 run per arm against R25's pause
  threshold of 78.27 counted hours); E-080 chose the rule's 45-minute
  cap, Tier B at 1 run per arm, all 54 Tier A and 15 Tier B tasks, and raised the counted
  hard cap to 105 GPU hours.
- **Decision point (D32).** The 10 dev tasks ran once each in arm B as `s2-devsmoke` (not
  results): `SHARES reasoning=53.9 output=22.8 cache_miss_prefill=4.5 other_prefill=3.0
  compaction=0.0 non_server=15.7 verdict=KEEP`. Reasoning was 53.9% of pooled agent time,
  at least every other share and above 15.0%, so reasoning control stayed the step's tool;
  with the content-marker compaction classification it would be 40.0% and compaction
  24.2%, and the verdict would not change. The series stays ESCALATE under E-058/E-059,
  accepted from its 350 counted per-run link samples (all Gen4 x8).
- **Ornith fallback.** After both gates passed, T-222's script archived the Ornith GGUF;
  its SHA-256 matches `configs/model.toml` and the original is no longer on the SSD.

## 6. Deviations and decisions

- **E-050 / E-053 — model and pin.** C2 replaced D21's UD-Q4_K_XL on 11 December 2026
  before any measured data; the separate Q8_0 head was deleted under E-047; b13085 (commit
  `aa16847d7c49c1094d076dc8e1cdd2413b485a98`) was pinned early on 11 December under E-053
  (pin-day date and 7-day rule skipped; b12208 untouched).
- **E-055 / T-240 — MTP off.** R33's output check failed at depths 1–3; T-240 classified
  the depth-1 divergence as a bug.
- **E-058 / E-059 — dev smoke link.** Kept at ESCALATE and accepted from 350 counted
  per-run samples; dev smoke is not a result.
- **E-063 / E-068 / E-069 — policy.** Budgets from dev smoke only; `s2-devpolicy` replaced
  by `s2-devpolicy2`, checker narrowed to main and compaction requests and re-run without
  GPU; v2 frozen on PASS.
- **E-043 / E-074 — Tier B.** 160-candidate limit; two-phase admission records; SWE-smith
  unusable offline, so a standard-library AST mutator with D25's six kinds.
- **E-054 / E-044 / E-045 / E-075 / E-076 / E-077 — pre-measurement fixes** (`turn_end`
  reading, campaign run-log names, identity CUDA version, effortctl workspace dependency,
  Step 1 test identity); none changed measured behaviour or data.
- **E-078 / E-079 / E-080 / E-081 — series records.** Four client disconnects at the cap
  reclassified `client-closed` (0 units excluded; 1.51 h ledger lines kept; no record
  edited); identity entries and segment 1; E-080 set the 45-minute cap, Tier B 1 run per
  arm and the 105-hour cap (segment 3).
- **E-083 / E-084 / E-085 — crash and re-run.** A strict UTF-8 decode crash left one
  orphaned attempt (ledger lines 854–855, 2,717 counted seconds, logs moved aside under
  `data/bench/cache/superseded/E-083/`); decoding became tolerant, unexpected attempt
  exceptions escalate, and the unit was re-run and settled (segment 4).
- **E-086 / E-087 / E-088 / E-089 — evidence, wording, version.** B11 arm B judged from
  the kept proxy logs (9,342 requests; 0 failures; 3 allowed count differences); the tool's
  B11 FAIL line stays as printed; budget-raise sentence in conditions/report/write-up;
  effortctl version 0.1.0 after measurement (`smallpc` stays 0.1.0.dev0).
- **E-090 / E-091 / E-092 — release checks and rename.** Scans scoped to published files,
  archive rebuilt with one key-shaped text redacted, `rename.sh` fixed for new names
  containing the old name (regression test; fresh split rehearsal).
- **Executor switch (H3, human-directed).** On 16 December 2026 Zack switched the executor (Claude Code) on both machines from deepseek-v4.1-flash-1017 (E-025) to deepseek-v4.1-flash-1214, amending D27; it was recorded on 20 December 2026 under E-094 (H3 in docs/decisions.md). The progress log's session entries first name deepseek-v4.1-flash-1214 on 18 December 2026. The executor takes no part in benchmark runs: dsh with Qwen4-35B-A3B does every task.

## 7. Open issues

1. **B16 / release — closed by T-227.** v0.3.0 is tagged and released on the green umbrella
   commit `6560f04` (E-097 test-only fix) at
   https://github.com/ZHarvett/local-ai-research/releases/tag/v0.3.0, and effortctl's own
   public repository https://github.com/ZHarvett/effortctl is released at
   https://github.com/ZHarvett/effortctl/releases/tag/v0.1.0.
2. **B11 passthrough recording gap (E-086 rule 6).** Passthrough run records omit the
   effort field as sent; queued after release, needed before any later passthrough arm.
3. **MTP is off.** Output check failed at depths 1–3 (depth 1 classified as a bug); draft
   `docs/upstream/llamacpp-mtp-qwen4-output.md` is unfiled; MTP measured 108.1 tok/s
   against 87.0 without it. Revisit after an upstream fix. The cause is llama.cpp #34210; the fix PR #34213 is open and unmerged; MTP is retried at the next re-pin once it is merged.
4. **Effort switching is cache-unsafe.** Changing `reasoning_effort` inside a conversation
   dropped the turn-2 cache ratio to 0.00, so policy v2 uses only the budget
   (`docs/upstream/llamacpp-reasoning-effort-cache.md`, unfiled).
5. **Tier B saturated; adaptive cap; contamination.** Both arms resolved 100.0% of Tier B
   (1 run per arm; variances borrowed from Tier A; B12 flags arm E outside 20–80%); the
   cap came from pooled data that also enter the results and 22 of 216 Tier A runs (10.2%)
   are at the cap (censoring check not flagged); Tier A predates the model's release.
   The 2026-12-15 SWE-rebench window has 13 Python tasks created after Ornith's release
   (none after Qwen4's) for a later locked-set re-check.
6. **Queued tests, bookkeeping, drift.** Four test groups reading the live `budget.toml`
   are listed in `docs/recon/step2/E-083-decode-audit.md` (E-085 rule 4); E-082 stays open
   in the kit queue after T-223 was superseded; the llama.cpp, dsh and Harbor pins are
   behind current releases (§11). Nothing has been filed upstream.

## 8. What later steps should know

- **Real per-turn tokens and speed (Tier A, B / E).** New tokens/turn 2,510.5 / 2,188.5; generated 860.7 / 705.6; turns 8,343 / 9,906; generation 86.6 / 86.7 tok/s; prefill 10,753,619 / 11,286,566 ms; generation 118,397,464 / 110,605,826 ms. Tier B: new 1,372.2 / 1,489.7, generated 467.4 / 437.6, generation 87.3 / 87.1 tok/s. Speed-gate median 87.0 tok/s.
- **Shares of agent time on Qwen4 (D32; Tier A B / E).** Reasoning 46.5% / 44.6%; output 10.7% / 13.4%; cache-miss prefill 3.5% / 3.7%; other prefill 3.2% / 3.7%; compaction 25.3% / 22.4%; non-server 10.7% / 12.2%. Tier B: reasoning 38.0% / 33.8%, compaction 4.6% / 5.0%, non-server 30.0% / 32.0%. Dev smoke (B): reasoning 53.9%.
- **Cache behaviour with preserved reasoning.** Reasoning preservation is on by default at load; dsh resends reasoning as `reasoning_content`, so R30 re-attachment is off. Cache reuse 0.912 (B) / 0.923 (E) on Tier A, 0.932 / 0.924 on Tier B. `reasoning_budget_tokens` changes neither the prompt nor the cache (prompt identical, cache ratio 1.31); effort switching does (turn-2 0.00, turn-3 1.31). Tier A reasoning tokens/run 53,681 / 49,379; replies at the limit 13 / 0.
- **Compaction and context.** Tier A compaction/run median 4.5 / 4.0, max 19 / 15; Tier B median 0.0, max 1. Dev smoke: 46 events over 10 runs (0 to 14 per run), compaction share 0.0% (24.2% content-marker). Max context B 65,533 (near-65,536 share 0.065), E 56,859 (0.000): compaction, not the window, shaped the runs.
- **Variance components and SDD.** Tier A outcome v_obs 0.16, w_B 0.14, w_E 0.14, v_task 0.02, SE 0.05, SDD 15.11 pp; ln t v_obs 0.3302, w_B 0.1016, w_E 0.1054, v_task 0.2267, SE 0.0782, SDD 1.2448. Tier B (borrowed variances): outcome SDD 38.10 achieved / 26.94 projected; ln t 1.6865 / 1.5968. No detection target.
- **Minutes per run and cost (derived from run records).** Tier A valid: mean agent time 21.87 min, median 18.87 min, max 45.0, mean server lifetime 21.98 min; Tier B: mean agent 2.95 min, median 2.25 min; all 248 attempts: mean server lifetime 19.88 min <!-- derived: statistics over the 216 Tier A valid and 30 Tier B records under data/bench/runs/; agent_seconds and server_seconds -->. Cost: 82.92 counted hours for 69 blocks, about 1.20 counted GPU hours per block <!-- derived: 82.92 / 69 -->.
- **Server start time and overhead.** Start to healthy 1.203 s in T-215's recon; across all 248 attempt records mean 3.81 s, median 2.00 s, max 25.00 s (server_health_seconds) <!-- derived: mean, median and max of server_health_seconds over the run records under data/bench/runs/ -->. Proxy overhead median 0.6 ms, p95 15.8 ms (recon) / 18.2 ms (renderer) over 20 requests; O = 5 minutes.
- **Resources.** Peak VRAM 15,740 MiB (B) / 15,738 MiB (E); min free VRAM 571.0 MiB; major page faults 5,476,466 total; CPU outside the run mean 0.03% to 6.46% (median 0.42%), p95 at most 7.07%; no run exceeded the 25% mean line; Sunshine ran every session with no UDP sockets, none on the GPU.

## 9. Suggested project-plan changes

1. Replace §3's D21 model text with the measured C2 pin (E-050: ISTA-DASLab IQ3_XXS main
   file with Unsloth's IQ4_NL table, official built-in head, separate Q8_0 head excluded,
   MTP off) and record the early b13085 pin under E-053, the speed-gate 87.0 tok/s and
   first-light 76.1 tok/s readings.
2. Update the Step 2 design/results: adaptive 45-minute cap, Tier B 1 run per arm, 69/69
   blocks, 248 attempts, 0 excluded, 82.92 counted GPU hours against the 105.0-hour cap
   (raised from 80 under E-080; quant study 30.0-hour uncounted cap), NOT DETECTABLE on
   both tiers, and the SDDs.
3. Note R29's cache-unsafe effort switching (policy v2 budget-only); add the two new
   unfiled drafts to Step 3b's list (`docs/upstream/llamacpp-reasoning-effort-cache.md`,
   `docs/upstream/dsh-reasoning-settings-purpose.md`) beside the MTP draft.
4. Update Tier A/Tier B: Tier B saturated (100% both arms); Tier A pre-release and
   contaminated; the 2026-12-15 SWE-rebench window's 13 Python tasks created after
   Ornith's release (none after Qwen4's) for the E-018 rule 5 re-check.
5. For Step 2b and later context/debloater/orchestrator steps, carry Qwen4's cache data
   (reuse 0.912/0.923, cache-miss prefill 3.5%/3.7%, compaction 25.3%/22.4%, effort-switch
   effect), §8's tokens, speed, compaction counts, context shares, VRAM/paging and minutes.
6. Record the release state (v0.3.0 at
   https://github.com/ZHarvett/local-ai-research/releases/tag/v0.3.0 and effortctl's own
   repository https://github.com/ZHarvett/effortctl with release
   https://github.com/ZHarvett/effortctl/releases/tag/v0.1.0; effortctl 0.1.0; addendum
   with v0.3.0; release checks 17 of 17) and the environment (kernel 7.3.8-1-cachyos,
   driver 620.85.02, Docker 29.10.1, nvcc 13.5).

## 10. Release checklist (project plan section 2) with evidence

| plan §2 item | status | evidence |
|---|---|---|
| Standalone and usable: own repository, install path, permissive licence, tagged versioned release with changelog | done | `effortctl/README.md` install (`uv sync --frozen`, `effortctl serve`); `LICENSE` and `effortctl/LICENSE` (MIT), `LICENSE-DATA.md` (CC BY 4.0); `CHANGELOG.md` v0.3.0 entry and `effortctl/CHANGELOG.md` v0.1.0; split rehearsal `docs/recon/step2/split-rehearsal.md` PASS; own public repository https://github.com/ZHarvett/effortctl with release https://github.com/ZHarvett/effortctl/releases/tag/v0.1.0; umbrella release https://github.com/ZHarvett/local-ai-research/releases/tag/v0.3.0 (annotated tag v0.3.0 on `6560f04`, E-097 test-only fix) |
| Well documented: problem, how it works, install, configure, use, limitations | done | `effortctl/README.md`; `effortctl/docs/design.md`, `policy.md`, `dependencies.md`; `README.md` §Step 2: effortctl; `docs/bench/step2/methodology.md`; `docs/bench/step2/runbook.md`; limitations in `reports/step2-report.md` and `reports/step2-writeup.md` |
| Backed by evidence: results with CIs, exact hardware, configuration, commands and raw data | done | `reports/step2-report.md`; `reports/step2/s2-milestone.md`; `reports/step2/s2-tierb.md`; `data/bench/analysis/s2-milestone.json`; `data/bench/analysis/s2-tierb.json`; `configs/bench/step2/`; `docs/recon/bench-commands.env`; 248 attempt records; `data/bench/gpu-ledger-step2.jsonl`; `docs/bench/step2/measured-conditions.md` |
| Tested: automated tests and CI before release | done | `BENCH_CI_CMD` ran with no git identity: exit 0, 1856 passed, 5 deselected; effortctl 49 passed, 1 deselected (`docs/progress-log.md`); ruff check, ruff format check and shellcheck pass; `.github/workflows/ci.yml` runs the same suite; GitHub CI green on the umbrella tagged commit `6560f04` https://github.com/ZHarvett/local-ai-research/actions/runs/50662240796 and on the effortctl repository https://github.com/ZHarvett/effortctl/actions/runs/50658876353; releases https://github.com/ZHarvett/local-ai-research/releases/tag/v0.3.0 and https://github.com/ZHarvett/effortctl/releases/tag/v0.1.0 |
| Written up: public write-up | done | `reports/step2-writeup.md` (1,332 words) <!-- derived: wc -w reports/step2-writeup.md --> |
| Good upstream citizenship: guidelines, issue/discussion, evidence | prepared, nothing filed | `docs/upstream/llamacpp-reasoning-effort-cache.md`; `docs/upstream/dsh-reasoning-settings-purpose.md`; `docs/upstream/llamacpp-mtp-qwen4-output.md` (T-240); each with evidence and the contribution guidelines read; filing is Zack's decision |

## 11. Upstream re-check (read-only, 2026-12-20)

Method: GitHub REST API (llama.cpp releases and issues), npm registry (dsh), PyPI JSON API
(Harbor), Hugging Face API (the two model repositories) and the swe-rebench.com leaderboard
page, all read unauthenticated on 2026-12-20. No pin was changed.

- **llama.cpp.** Pinned **b13085** (commit `aa16847d7c49c1094d076dc8e1cdd2413b485a98`,
  GitHub publish 2026-12-09T02:17:28Z). Newest b-tag on 2026-12-20 is **b13547** (published
  2026-12-20T12:57:58Z), 462 builds past the pin <!-- derived: 13547 - 13085, GitHub releases API 2026-12-20 -->;
  the newest semver release is **v1.2.0** (published 2026-12-16T10:52:54Z) <!-- derived: GitHub releases API 2026-12-20 -->.
  Issue **#33673** is still open (created 2026-12-04T07:42:22Z; CUDA illegal memory access
  with draft-mtp depth >= 2 on Qwen4-35B-A3B); **#33682** is closed (created
  2026-12-04T10:06:44Z, closed 2026-12-07T17:48:38Z; CUDA sparse flash attention decode for
  a q8_0 K/V cache).
- **dsh.** Pinned **0.2.1-rc.5** (published 2026-10-29T14:15:23Z). npm `latest` and newest
  published version on 2026-12-20 is **0.3.0-rc.4** (2026-12-17T12:17:16Z), 3 days old, so
  not yet eligible under the 7-day rule; alpha is 0.3.0-alpha.1 (2026-12-11).
- **Harbor.** Pinned **0.26.0** (PyPI wheel 2026-11-13T23:49:05Z). Newest stable on PyPI on
  2026-12-20 is **0.30.0** (2026-12-18T19:12:47Z), 2 days old, so not yet eligible under the
  7-day rule; daily dev builds reach 0.30.1.dev202612192215 (2026-12-20T06:15:46Z).
- **Model repositories.**
  - `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF`: pin
    `5ad37d0645bfce69cab202c1077fad1243e25bed` (2026-12-08T09:39:40Z); main is now
    `38e9fe264223145a2c0b52e77d569da0a1161e9f` (2026-12-16T10:00:54Z; README updates and
    new quant files). The pinned file
    `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf` is unchanged: 15,537,914,144
    bytes, LFS oid `6c9edd5ee7913f23bb57160408b0f9c7acf9d92354b84dcaba7bdbc0a0e5b033`.
    No re-download.
  - `unsloth/Qwen4-35B-A3B-GGUF`: pin `252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c`; main
    is still `3260a77d6f04ad2a5b227b1915b6a1d148140fad` (2026-12-09T11:43:14Z). The pinned
    file `UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf` is unchanged:
    11,520,258,240 bytes, LFS oid
    `419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4`.
- **New public Python task window.** `nebius/SWE-rebench-leaderboard` on Hugging Face is
  unchanged (revision `34d5a58864acf91613740a09ec5d205228dcfa39`, 2026-07-28T09:59:05Z,
  860 tasks). The swe-rebench.com leaderboard now lists 1,070 unique tasks; its 2026-12-15
  news entry added 100 tasks created 2026-07-01 to 2026-10-29 (Rust 28, TypeScript 26, Go
  17, Python 16, Java 13). The site's Python dates end at 2026-10-23: 13 Python tasks
  were created on or after 2026-08-20 (after Ornith's release) and **0** after Qwen4's
  release (early December 2026), so no window contains tasks created after both models'
  release.
- **llama.cpp #34210 and PR #34213.** Issue **#34210** is open (created
  2026-12-09T16:23:56Z); PR **#34213** is open and unmerged (created 2026-12-09T16:48:59Z;
  `closed_at` null, `merged_at` null), both on the GitHub REST API read-only check on
  2026-12-20.
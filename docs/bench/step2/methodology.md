# Step 2 methodology: reasoning control with effortctl

<!-- sources: docs/decisions.md, docs/bench/step2/statistics.md, docs/bench/step2/run-protocol.md, docs/bench/step2/probe-tools.md, docs/bench/step2/measured-conditions.md, docs/bench/step2/pilot-decision.md, docs/bench/step2/decision-point.md, docs/bench/step2/b11-proxy-check.md, docs/bench/step2/tierb.md, docs/bench/step2/tierb-method.md, docs/bench/step2/runbook.md, configs/bench/step2/arms.toml, configs/bench/step2/model.toml, configs/bench/step2/server/qwen4-64k.toml, configs/bench/step2/limits.toml, configs/bench/step2/budget.toml, configs/bench/step2/series.toml, configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl, effortctl/docs/design.md, effortctl/docs/policy.md, reports/step2/s2-milestone.md, reports/step2/s2-tierb.md, reports/step2-report.md -->

Recorded 2026-12-20. Executor: see `docs/recon/executor-model.txt` (D27).

This document describes how Step 2 measures the two arms on Qwen4-35B-A3B. The decisions
(D21 to D35), rules (R20 to R34) and criteria (B8 to B16) are declared verbatim in the
Step 2 plan and `docs/decisions.md`; this file explains how a session runs them. Step 1's
methodology is `docs/bench/methodology.md`; Step 1's R8, R9, R11 (as amended by R22), R12
(as amended by R27), R15, R17, R18 and R19 apply as written there, with arms B and E in
place of S and T.

## The two arms (D23)

Both arms use:

- the D21 model, as pinned in `configs/bench/step2/model.toml` (Zack's choice of C2 under
  E-050: ISTA-DASLab's GSQ-RCO IQ3_XXS main weights with Unsloth's IQ4_NL per-layer
  embedding table, and the built-in MTP head);
- the pinned llama.cpp build in `configs/bench/step2/server/qwen4-64k.toml` (b13085 under
  E-053), with the configuration T-216 selected: 65,536 tokens in one slot, CPU experts
  with a 10,240 MiB VRAM expert cache, batch/ubatch 4,096, f16 K/V, flash attention on,
  cache-ram 4,096, PLE tensors on the CPU with lazy mode on, MTP off, `--jinja`, D21's
  thinking-mode sampling as server defaults and no global reasoning budget;
- plain dsh `0.2.1-rc.5` rendered by the Step 2 template
  `configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl`, which adds `reasoning: high` and
  the `reasoningEfforts` map to Step 0's template so dsh asks for the D23 level on every
  main and compaction request;
- a fresh effortctl proxy in the request path, started for every run and stopped after it
  (proxy first).

Arm B (baseline) runs the proxy in pass-through mode (`effortctl/policies/passthrough.toml`);
arm E (effortctl) runs it in policy mode with the frozen policy v2
(`effortctl/policies/v2.toml`). The proxy's mode is the only difference between the arms.
The baseline effort level is `high`. Policy v2 keeps the level `high` on every turn class
(R29 found switching inside a conversation cache-unsafe) and sets only the per-request
budget `reasoning_budget_tokens`: first 1024, success 2048, error 2048, other 2048,
compaction 2048, repeat none.

## How one attempt runs

The full protocol is in `docs/bench/step2/run-protocol.md`. In outline:

1. **Pre-flight.** The shared Step 2 pre-flight runs the E-019 idle link check, the E-022
   storage gate, the leftover-directory refusal, the GPU lock, the D35 GPU-busy flag and
   the wait for a running Tier B job container. An uncounted kind starts only within its D26
   cap.
2. **Ledger and server.** A ledger `start` line is flushed with the D26 kind and the R25
   reservation (cap + O), a fresh llama-server starts through
   `scripts/launch-server-step2.sh` with the cap + O watchdog, and `/props` must report one
   slot of 65,536 tokens or the run is not started and the series escalates. The server
   TOML's Step 2-only keys are rendered through the `LLAMA_ARG_*` environment by the Step 2
   launcher (T-228's first-light deviation, formalised in T-209).
3. **Proxy.** A fresh effortctl proxy starts on the server port + 1 with the arm's mode and
   flags; its `/effortctl/health` must answer before the agent starts. The container's unix
   socket bridge targets the proxy, never llama-server directly.
4. **Agent.** dsh runs headless in the task image with `--network none` until the agent-time
   cap or 200 completion requests; either limit makes the run unresolved. The agent is never
   told the cap as a readable number.
5. **Evaluation and records.** After the agent ends and before the server stops, each
   reply's reasoning text is sent to the server's `/tokenize` for the reasoning token count.
   The proxy is stopped first, then the server, then the ledger `end` line. The patch is
   evaluated in a fresh container. One append-only record per attempt keeps the R22 fields:
   request kind, per-request `timings` and `usage`, effort and budget as sent upstream, turn
   class, the three D31 delta times, HTTP status and R27 class, and the reasoning token
   count, paired by proxy `request_id` and never by order. The proxy log is compressed with
   `zstd --long=27` into the gitignored transcripts directory.
6. **Infrastructure errors.** Under R17/R27 an infrastructure error gets one automatic
   re-run of the unit when R25 allows; a unit is excluded after a second infrastructure
   error. A client disconnect at the cap is `client-closed`, not an infrastructure error
   (E-078): the unit counts by its first non-infrastructure attempt and later attempts are
   listed as not counted.

## Blocks, sessions and the cap (R25 to R27)

- Every Tier A task gets one block of 4 runs (2 per arm) in the order (a, b, b, a); every
  Tier B task gets the same, or (a, b) at 1 run per arm. The order is fixed by the public
  seed 20261208 and the task position.
- A run stops at the decided time cap (45 minutes) or 200 completion requests.
- `s2-measured` is a continuous series session with a crash-safe status file, heartbeat,
  stop request, watchdog, R12 link sampling and per-session environment snapshots; Zack
  starts it with `scripts/step2-campaign.sh start s2-measured` (D30, D35).
- The first 8 Tier A blocks are the pilot (R26). The pilot runs at 45 minutes and pools both
  arms before any statistic (R34). For each candidate cap c in {20, 30, 45} the pilot
  reports the share of valid runs above c, the pooled resolved rate re-scored at c, the
  projected block hours and the projected counted total. The cap rule is the smallest c
  whose exceed share is at most 25%; if none meets it, 45. Tier B runs per arm is 2 when the
  projected total at the chosen cap is at most the 65.0-hour soft target, otherwise 1.
- **Adaptive-cap caveat.** The cap was chosen by treatment-blinded adaptive cap selection
  from pooled data that also enter the results; the ordinary intervals do not account for
  the uncertainty of choosing the cap from the same data, and the results are never an
  independent fixed-cap validation.
- **Budget.** Counted kinds (pilot, milestone, tierb) have a hard cap (80.0 GPU hours
  originally, raised from 80 to 105 GPU hours after the pilot under E-080 because Qwen4's
  runs are longer than Step 1's and the pilot projected 99.87 counted hours at the
  45-minute cap). Uncounted kinds (recon, scouting, gate, probe, devsmoke, policy, setup,
  quant) are logged and reported against their own caps in
  `configs/bench/step2/budget.toml`. A block, or a re-run, starts only if the counted total
  plus its reservation fits the hard cap; projections above R25's pause threshold stop the
  series with status BUDGET.

## Statistics (R20, R21)

The formulas are in `docs/bench/step2/statistics.md`. Only the agent-time ratio and Δ are
results; everything else is exploratory.

- **Primary (agent-time ratio).** For task i and arm a, m_ia is the mean of ln t over valid
  runs; t is the observed agent time, or the cap for a run stopped by the time cap. The
  ratio is exp(mean over included tasks of (m_iE − m_iB)). Its headline is "effortctl
  changed agent time by x% (95% CI a% to b%)" with x = 100 × (1 − ratio) and the interval
  limits mapped the same way; a positive x means faster. The verdict is FASTER if the
  ratio's 95% upper limit is below 1, SLOWER if its lower limit is above 1, and NOT
  DETECTABLE otherwise.
- **Guard (Δ).** Δ = R_E − R_B in percentage points, with R_a the mean over included tasks
  of the per-task mean outcome, and the ratio R_E / R_B. The guard statement is "solved
  rate fell", "solved rate rose", or "no detectable change in solved rate; the design could
  detect a drop of &lt;SDD&gt; pp".
- **Intervals.** R9's two-level percentile bootstrap: 10,000 resamples, seed 20261116,
  resampling included tasks first and then each task's valid runs within each arm,
  independently per arm.
- **Truncation at the cap (R21).** A run stopped by the time cap has t = the cap, so the
  primary estimand is agent time truncated at the cap. Every time result is stated beside
  the pooled share of runs at the cap.
- **Censoring check (R21).** Computed only after the series is COMPLETE; a declared check,
  not a result. (a) runs at the cap per arm and their paired difference with a bootstrap
  interval; (b) a log-normal AFT model fitted by maximum likelihood with task fixed effects
  and one arm effect, right-censored at the cap, with 2,000 bootstrap resamples; tasks
  whose runs are all censored are left out and counted; more than 5% non-converged
  resamples reports "not estimable". The check flags "censoring may matter" if the fitted
  point estimate lies outside the primary time ratio's 95% interval or (a)'s interval
  excludes 0; the flag changes no result.
- **Sensitivity (B13).** After COMPLETE, the measured variance components give the achieved
  and projected complete-design standard errors and SDDs (2.80 × SE, one two-sided 5% test
  at 80% power) for Δ and for the time ratio, for Tier A and Tier B. There is no detection
  target.
- **Tier B at 1 run per arm.** Its within-task variances are taken from Tier A's
  decomposition and labelled so; Tier B is secondary and is never pooled with Tier A.

## Tier B tasks and admission (D25, R31)

Tier B tasks are synthetic Python tasks created after both models' release. Each injects
one bug into the code of a repository from the dev or milestone set at that task's admitted
base commit inside its admitted image, using D25's six mutation kinds in a standard-library
AST mutator (SWE-smith itself was unusable offline; see `docs/recon/step2/swe-smith.md`).
Only permissive-licence repositories are used, at most 2 tasks per repository, in the public
seed-20261208 shuffle order. A candidate is admitted only after R31's checks in its built
image: the FAIL_TO_PASS tests fail with the bug and pass with the reference fix, stable over
3 reruns each way; PASS_TO_PASS tests pass in both states; the repository is at a single
orphan root commit with no history, the original base commit object, other refs, reflog and
unreachable objects are gone, no `__pycache__` remains and no copy of the unmutated code or
a restored block remains anywhere in the image; the statement names no changed file and
gives no line of the reference fix away; and a fresh review subagent confirms the task is
real, observable and solvable. Problem statements are written by a fresh subagent from the
failing tests' names and assertion output only. Every admitted task has its own hub checked
end to end through the real evaluation path. The full method is
`docs/bench/step2/tierb-method.md` and the admissions are in `docs/bench/step2/tierb.md`.

## Decision point and policies (D32, R28, R29)

- **D32 decision point.** After the dev smoke runs, the shares of pooled agent time are
  computed from the R22 per-request fields: reasoning, output, cache-miss prefill, other
  prefill, compaction and non-server. Reasoning control stays the step's tool if the
  reasoning share is at least every other share and at least 15.0% of agent time. The result
  was KEEP (`docs/bench/step2/decision-point.md`).
- **Policy design (R28).** The policy is designed only from dev tasks and their proxy logs;
  no milestone, Tier B or Step 1 milestone transcript is read to design or tune it. Policy
  v2 is frozen (R28/R24).
- **Effort switching and the budget field (R29).** The 3-turn switching test compares a
  conversation with levels high, low, high against one with high on all three turns. If the
  switched conversation's cache read is at least 0.95 times the control's on turns 2 and 3,
  switching the level per request is cache-safe. If not, the policy keeps the D23 level for
  the whole conversation and controls reasoning only through the per-request budget,
  provided the budget field changes neither the rendered prompt nor the cache. T-215 found
  switching cache-unsafe (turn-2 ratio 0.00) and the budget field `reasoning_budget_tokens`
  both prompt-identical and cache-safe.
- **Reasoning re-attachment (R30).** dsh resends earlier reasoning as `reasoning_content`
  whenever a reply produced reasoning, so re-attachment is not used
  (`reattach_reasoning = false`).
- **Fallbacks (D23).** `enforce_effort` and `strip_sampling` stay false because dsh sends
  `reasoning_effort: high` on every main and compaction request and sends no sampling
  fields.

## Request integrity and B11 (R22, R27, E-086)

The run record keeps each request's effort and budget fields as sent upstream and each
request's R27 class: a connection failure or 5xx is `infrastructure`; a 400 naming a
reasoning or template field on a main or compaction request is `configuration_error`; a 400
naming the context limit is `context_overflow`; any other 4xx is `other_error`; a 2xx is
`ok`. B11 covers main and compaction requests only.

In pass-through mode the proxy never fills the run record's effort field, so the criteria
tool's B11 line for the measured series printed FAIL with 9,340 request(s) not at the
prescribed effort/budget. Under E-086 the records, ledger and reports stayed untouched and a
read-only check (`tools/step2_b11_proxy_check.py`) judged B11 for arm B from the request
bodies in the kept proxy logs, which pass-through forwards unchanged. It read all 248
attempts and checked 9,342 arm B main and compaction requests: all carry `reasoning_effort`
high and no budget field, with 0 configuration errors in either arm
(`docs/bench/step2/b11-proxy-check.md`). Both the tool's printed line and the E-086 note
are kept together in `reports/step2-report.md` and `docs/decisions.md`.

## Criteria B8 to B16

- B8 Completeness: every block in the decided scope has an effective result or an R17
  exclusion for each unit, and at most 5% of all units are excluded.
- B9 Validity: every Tier A task has an admission record passing R15 and every Tier B task
  one passing R31.
- B10 Context: every run record of both arms shows a per-slot context of 65,536 tokens from
  `/props`.
- B11 Request integrity: every main and compaction request reached llama-server with a
  template-valid reasoning effort and policy-allowed budget, and none met a configuration
  error (judged with E-086's evidence for arm B).
- B12 Window: arm B's resolved rate on Tier A lies between 20% and 80% inclusive; arm E is
  reported and flagged if outside.
- B13 Sensitivity: the report states the measured variance components and both SDDs for Δ
  and the time ratio, for Tier A and Tier B.
- B14 Budget: the counted total is at most 105.0 GPU hours (raised from 80 after the pilot
  under E-080) and every uncounted kind is within its D26 cap.
- B15 Proxy neutrality: tests prove pass-through forwards request and response bytes
  unchanged except for D23's fallbacks and R30, and T-215 recorded the proxy's measured
  overhead per request.
- B16 Release: the release checklist of T-226 is complete and v0.3.0 is published with
  green CI and the tool's own public repository.

## Conditions and reproducibility

Each session writes an environment snapshot and summary under
`data/bench/env/step2-sessions/`, checks R23 system identity at start and before every
block, checks R24 frozen code against the newest authorized segment, samples the PCIe link
every 30 seconds (R12), and records CPU use outside the run (D34) and Sunshine state. The
measured-series conditions are in `docs/bench/step2/measured-conditions.md`; the runbook is
`docs/bench/step2/runbook.md`.
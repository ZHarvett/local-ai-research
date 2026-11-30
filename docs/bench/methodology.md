# Benchmark methodology (Step 1)

<!-- sources: docs/bench/design.md, docs/decisions.md, docs/bench/run-record.md, docs/bench/dsh-agent.md, docs/bench/admission.md, docs/bench/statistics.md, docs/bench/runbook.md, docs/bench/endpoints.md, src/smallbench/report.py, src/smallbench/stats.py, configs/bench/arms.toml, configs/bench/limits.toml, configs/bench/budget.toml, data/bench/runs/milestone/scope.json, data/bench/env/baseline.json, docs/bench/milestone-conditions.md, reports/bench-report.md -->

Recorded 2026-11-30. Executor: see docs/recon/executor-model.txt (D18).

This document describes how `smallbench` measures the two arms. The measurement rules
(R8 to R19), decisions (D10 to D20) and success criteria (B1 to B7) are declared verbatim in
`docs/bench/design.md`; this file explains how a night runs them.

## How a run works

1. **Pre-flight.** The night checks the GPU budget, the deadline, the CPU/thermal state and
   the R13 system identity (`data/bench/env/baseline.json`), then the R12 link sampler is
   started and seen running. A benchmark night starts only from a clean committed tree and
   with no change under `src/`, `scripts/`, `configs/`, `pyproject.toml`, `uv.lock` or
   `docs/recon/bench-commands.env` since the campaign's first commit (R14).
2. **Server.** A fresh `llama-server` is started for every attempt through
   `scripts/launch-server.sh`, with an explicit port and the arm's TOML
   (`configs/bench/server/stock-64k.toml` or `tuned-64k.toml`). `/props` must report
   65,536 tokens per slot, otherwise the run is not started and the campaign escalates
   (R11). The server holds the GPU lock; an R16 ledger `start` line is flushed before it
   starts and an `end` line is written after it stops.
3. **Container.** A Harbor nop trial creates the task container from the admitted image with
   `--network none`. The only interface is loopback: a per-attempt unix socket under
   `/tmp/local-ai-research-bridge/` is bridged to the server. Mounts are the task working
   tree, the Node.js runtime and the dsh install (both read-only) and that socket; the
   Docker socket, home directories and host configuration are never mounted (R11).
4. **Agent.** dsh `0.2.1-rc.5` runs headless in `/testbed` under
   `timeout --signal=INT --kill-after=30 <cap_s>`, with the problem statement as the only
   text the agent sees and the Step 0 dsh config template rendered from `/props`. The agent
   is never told the cap as a number it can read. It stops at the cap or at 200 completion
   requests; either limit makes the run unresolved (D14, R8).
5. **Evaluation.** After the harness exits, the patch (`git diff HEAD`) is applied in a
   fresh evaluation container. The run is resolved only if every FAIL_TO_PASS and every
   PASS_TO_PASS test passes (R8). A harness crash or an empty patch is unresolved.
6. **Record.** One append-only file per attempt,
   `<task>__<arm>__<index>__a<n>.json`, keeps the six timestamps (server start, server ready,
   container ready, agent start, agent end, evaluation end), per-request `prompt_n`,
   `cache_n` where reported, `predicted_n` and server times, the response `usage` fields,
   telemetry and link samples. Records are never overwritten; transcripts and patches stay
   out of git (D17, R11, `docs/bench/run-record.md`).
7. **Infrastructure errors.** A failed pull or archive load, a failed container, an unhealthy
   server, an unstartable harness or an R12 stop is an infrastructure error (R17). The unit
   is re-run once in the same block if R16 allows; if it fails again it is excluded and
   counted under B1.

## Admission (R15)

Candidates are drawn from the approved Tier A source and put in the D12 order. Each candidate
is checked in its own pre-built image: the FAIL_TO_PASS tests must fail unchanged, the
reference solution must pass all tests, both results must repeat over three runs, no line of
the reference solution of 20 or more characters may appear in the problem text, the pinned
dsh must start and print `0.2.1-rc.5`, the image must be at most 10 GB with its id and digest
recorded and saved to the archive, and the repository must be at the task's base commit.
The admission record also carries the repository licence (`docs/bench/admission.md`).

## Sets (D12)

Candidates are canonicalised (lower-case owner/name plus the issue or PR number), duplicates
keep the SWE-rebench row, and the list is sorted by source then instance id. A public shuffle
with seed 20261116 then fixes one order. Admission walks that order and stops at 10 dev and
60 milestone tasks or after 100 candidates. Admitted tasks fill dev first (at most 2 per
repository), then milestone (at most 3 per repository). The milestone order is the campaign
order. Candidates never processed form the reserved pool, held back by rule rather than kept
secret; Step 1 draws no locked set and its results are results on the milestone set, not a
held-out evaluation.

## Blocks and the cap (D14, E-027)

Each task gets one block of four runs, two per arm, in the order (a, b, b, a) chosen by the
public seed and the task position. The decided scope for the milestone campaign is 43 tasks
and a 20-minute agent-time cap (E-027), with 2 runs per arm, each with up to 2 attempts, and
200 completion requests per attempt. The server's lifetime is limited to the cap plus the
6-minute overhead
reservation O; a watchdog stops it at that limit, and an attempt that cannot become healthy
within O − 2 minutes is an infrastructure error.

## Statistics (R9)

For task i and arm a, n_ia is the number of valid runs and p_ia is the mean outcome. A task
enters the paired calculations only if both arms have at least one valid run; every table
states the resulting N. The resolved rate of an arm is R_a = the mean over included tasks of
p_ia.

- **Primary.** Δ = R_T − R_S in percentage points, with the ratio R_T / R_S. The ratio's
  interval is reported only when R_S > 0 and R_S > 0 in at least 99% of bootstrap resamples.
- **Secondary.** The agent-time ratio: t is the observed agent seconds, or the cap for a run
  stopped by the time cap; m_ia is the mean of ln t over the task's valid runs; the ratio is
  exp(mean over included tasks of (m_iT − m_iS)). Infrastructure-error attempts never enter
  it.
- **Intervals.** A percentile bootstrap with 10,000 resamples and seed 20261116, resampling
  included tasks with replacement and then each task's valid runs within each arm,
  independently per arm.
- **Sensitivity (B5).** After COMPLETE, the measured variance components give both the
  achieved-design and projected complete-design standard errors, and the smallest detectable
  difference is 2.80 × SE (a two-sided 5% test at 80% power), reported in both versions.
- Only Δ and the agent-time ratio are called results; every other table is exploratory (R10).
  Pilot and smoke runs are never results.

`docs/bench/statistics.md` is the longer reference for the estimator and interval code.

## Re-scoring (R18)

A run measured with cap c0 is re-scored for a decided cap c ≤ c0 as: resolved if and only if
it was resolved and its agent time was at most c minutes; its time is min(t, c). The agent is
never told its cap, so this is exact. All analysis applies the decided cap to every run,
including the pilot's, which ran at 45 minutes and is re-scored at 20; pilot runs are milestone
data, not results of their own. The rendered report labels every agent-time table and heading
"agent time, capped at 20 minutes" and states the pooled share of runs recorded at the cap
(55 of 172 effective runs, 32.0%, including pilot runs re-scored from the 45-minute pilot cap).

## Adaptive cap selection and its caveat (D13)

The pilot is blind to the comparison: it pools both arms and shows no per-arm rate, per-arm
time or Δ. For each candidate cap it reports the pooled re-scored resolved rate, the pooled
distribution of resolved-run agent times, the share at the cap, projected block and total GPU
hours, and an illustrative smallest detectable difference built from variances fixed before
any pilot data ("assumption, not measured"). If at least 10 valid pilot runs resolved within
the pilot cap, the document recommends the smallest cap covering at least 90% of them.
Zack decided cap 20 minutes and N 43 from that document alone (E-027).

Because the cap was chosen from pooled data that also enter the results, the ordinary
intervals do not account for the uncertainty of choosing the cap from the same data. The
results are therefore described as treatment-blinded adaptive cap selection, never as an
independent fixed-cap validation. The empirical smallest detectable difference is computed
only after the campaign is COMPLETE.

## Night conditions (R12, R13, R14)

- **R12 link.** `scripts/bench-campaign.sh` samples
  `pcie.link.gen.current,pcie.link.width.current,power.draw,pstate` every 30 seconds for the
  whole night. A sample counts if power is at least 50 W or the pstate is P0/P1. A counted
  sample other than "4, 8" stops the night (except the single idle-to-load ramp sample), and
  fewer than 20 counted samples marks the night link-unverified and escalates.
- **R13 identity.** The kernel, driver and CUDA version, libcudart, llama-server, model,
  dsh lockfile and tree, Node.js runtime and bench-commands hashes are compared before every
  night; any difference refuses the night and escalates.
- **R14 frozen code.** Later nights refuse a committed change under `src/`, `scripts/`,
  `configs/`, `pyproject.toml`, `uv.lock` or `docs/recon/bench-commands.env` since the
  campaign's first commit. Data, docs, reports and workflow bookkeeping may change.
- Each night writes an environment snapshot with these values and the executor model line.

## Budget (R16)

Every Step 1 GPU use is in `data/bench/gpu-ledger.jsonl`, from server start to server stop,
including spike and smoke work. The hard cap is 60.0 GPU hours. A block starts only if the
ledger plus 4 × (cap + O) fits under the cap and before the deadline; after the pilot, a
projection above the approved scope plus 5.0 hours stops the campaign with status BUDGET.
The soft target is 45.0 GPU hours; the milestone scope was approved at a projected 44.58
hours (E-027) and finished at 47.81 total ledger hours, below the BUDGET threshold and the
hard cap.

## Running it on another machine

The quick start is `docs/bench/README.md`; the night runbook is `docs/bench/runbook.md`.
In outline: build llama.cpp, download and verify the model, install dsh from the pinned
lockfile, install Docker and Harbor, run the admission job, then launch nights with
`scripts/bench-campaign.sh` under `scripts/run-detached.sh`. The two arms are the only arms a
campaign accepts (`configs/bench/arms.toml`); change them only through a new decision.

## Running it against an endpoint (D20)

`smallbench run unit --endpoint FILE` runs one task against an OpenAI-compatible
chat-completions endpoint from a TOML file (base URL, model, key variable name, context
tokens). Token counts come from the responses' `usage` fields; no llama-server, GPU lock,
ledger, `/props` or telemetry is used. The feature is supported for the interface the stub
tests: streaming and non-streaming chat completions, tool calls in dsh's form, usage fields
including `prompt_tokens_details.cached_tokens`, and `GET /v1/models`. It is an integration
feature, never a benchmark arm: `run unit --endpoint` refuses a milestone campaign, and no
campaign code path accepts an endpoint file, so every measured S and T run goes through R11.
See `docs/bench/endpoints.md`.
# Does a tuned llama.cpp server make a local coding agent solve more tasks?

<!-- sources: reports/bench-report.md, reports/bench/milestone.md, data/bench/analysis/milestone.json, data/bench/runs/milestone/scope.json, data/bench/admission/records.jsonl, docs/bench/pilot-decision.md, docs/bench/milestone-conditions.md, docs/decisions.md, docs/bench/methodology.md, data/analysis/stage3/headline.md -->

Recorded 2026-11-30. Executor: see docs/recon/executor-model.txt (D18).

Step 0 answered a narrow question: with the same fixed turn, how much faster is a tuned
`llama-server` than stock? The answer was a lot — the tuned 64K configuration took about 69%
of the stock turn time. Step 1 asks the question that actually matters to a user: when a
coding agent works through real tasks, does the tuned server solve more of them, or solve
them faster? This is the write-up for a GitHub audience; the full evidence is in
`reports/bench-report.md` and `reports/bench/milestone.md`.

## The approach

I took 43 Python tasks from the public SWE-rebench leaderboard (the 215-id 2026 subset
approved in decision E-018) and ran both arms on every task with plain `dsh` as the agent.
The two arms differ only in the server configuration: **stock** is the model card's defaults
at 64K context, **tuned** is the Stage 2 winner at 64K — CPU expert offload with a 9,472 MiB
expert cache, 4,096 batch and ubatch, FP16 KV, and MTP draft length 1.

Each task got a block of four runs, two per arm, in an order fixed by a public seed. A fresh
server started for every run, the agent worked inside the task's own Docker image with no
network except a local socket to the server, and the resulting patch was evaluated in a fresh
container. A run counted as resolved only if every target test passed. Runs stopped at a
20-minute agent-time cap or 200 completion requests.

The cap was chosen from the pilot by a treatment-blinded adaptive rule: the pilot pooled both
arms and showed no per-arm outcome, and the smallest cap covering at least 90% of the pilot's
solves was 20 minutes. I then measured 43 tasks, not all 54 admitted, to stay near a 45-hour
GPU target. The scale is modest: 172 effective runs, 204 run records, 47.81 GPU hours.

## The results

The tuned arm resolved 40.7% of its runs and the stock arm 34.9% — a difference of
**5.81 percentage points** (95% CI [−5.81, 18.60]). The ratio was **1.167** (95% CI [0.852,
1.684]). The agent-time ratio was **0.974** (95% CI [0.863, 1.097]): tuned runs were about
2.6% faster on average. Both intervals include no difference.

That is the honest headline: **this benchmark cannot tell the two arms apart.** At 43 tasks
the smallest detectable difference is about **14 percentage points** on the resolved rate and
about **1.17** on the agent-time ratio; the observed effects are smaller than that. The
point estimates lean towards tuned, but the data do not support calling it a win.

The time result needs one more caveat. A 20-minute cap truncates the slowest runs, and 32.0%
of effective runs (55 of 172) are recorded at the cap after re-scoring. Slow runs therefore
pull the time ratio towards 1. Speed can still appear as a task solved, but not as a large
time ratio.

## What didn't work

- **The fresh-task plan fell through.** D11 wanted tasks created after the model's release.
  No source had 150 such Python tasks with pre-built images, so the approved fallback
  (E-018) used the 2026 subset of SWE-rebench. Every table carries the label "pre-release
  tasks, contamination not excluded".
- **The first pilot was thrown away.** Two configuration faults made its runs unusable — dsh's
  compaction could never fire at the 64K window, and the bridge cut any request whose prefill
  passed 10 seconds — so decision E-023 superseded it; the runs are kept on disk but excluded
  from every result.
- **Infrastructure fights.** Twelve admission pulls failed because Docker's containerd store
  filled the root filesystem; after moving it onto the capped SSD the twelve were re-processed
  and seven admitted. The second pilot's first attempts also failed 28 times on stale log
  directories; each was re-run once, so no unit was lost, but it cost about 20 seconds of GPU
  time in total.
- **One night stopped on a stale admission row.** The runner read the oldest admission record
  instead of the newest and refused to start a block. The five completed blocks stand; the
  loader was fixed, and the next night resumed from block 29. Its records enter the results.
- **The cap limits what the time comparison can say.** This is a deliberate trade: a tight cap
  buys more tasks within the budget and turns speed into solves, but it flattens the
  agent-time ratio.

## Limitations

- **Adaptive cap, not fixed-cap validation.** The cap was chosen from pooled data that also
  enter the results, so the intervals do not account for the cap-selection uncertainty. The
  numbers are not an independent fixed-cap validation.
- **Scale.** 43 tasks, two runs per arm. Effects below about 14 percentage points are invisible.
- **Scope.** 43 of 54 admitted tasks were run; the 11 unmeasured tasks and the 115 reserved
  candidates are not results. The reserved pool is held back by rule, not kept secret.
- **Generality.** One machine (RTX 5060 Ti, 16 GB), one model (Ornith-1.5-35B-A3B, Q4_K_M),
  one llama.cpp build (b12208), one harness (plain dsh) and one task source. The results do not
  transfer to other hardware, quantizations or agents.
- **Known limits.** Paging was present on both arms; cache reuse is not available from these
  records; the 16,384-token per-response limit ended 4 of the 28 pilot runs and is identical in
  both arms.

Step 1's contribution is not "tuned wins". It is a reproducible, paired, blind-to-the-comparison
measurement showing that on this machine and this model, the tuned server's advantage in
synthetic turns does not translate into a detectable advantage in agent task success at a
realistic scale — and a tool chain that can answer the question again when the model, the
quantization or the agent changes.
# Pilot conditions (T-221)

<!-- sources: data/bench/env/step2-sessions/s2-measured-20261213T110209Z-start.json, data/bench/env/step2-sessions/s2-measured-20261213T110209Z-summary.txt, data/bench/env/step2-sessions/s2-measured-20261213T182920Z-start.json, data/bench/env/step2-sessions/s2-measured-20261213T182920Z-summary.txt, data/bench/env/step2-sessions/s2-measured-20261213T234059Z-start.json, data/bench/env/step2-sessions/s2-measured-20261213T234059Z-summary.txt, data/bench/analysis/s2-pilot.json, data/bench/gpu-ledger-step2.jsonl, data/bench/runs/s2-milestone/plan.json, docs/decisions.md, docs/recon/executor-model.txt -->

Recorded 2026-12-14. The pilot is the first 8 blocks of campaign s2-milestone, the first 54-block
campaign plan, run at the 45-minute pilot cap; it ended with status INTERIM at 8/8 complete blocks.
It ran across three sessions of series s2-measured: two short sessions stopped by infrastructure
errors and the session that completed the pilot. Every figure here is pooled or a session total;
no per-arm figure is reported (R34), and pilot runs are not results (R20).

## Session identity

| session (UTC start) | stopped by | commit | kernel | NVIDIA driver | executor model |
|---|---|---|---|---|---|
| 2026-12-13 11:02:09 | infra-errors | f74cd4b | 7.3.8-1-cachyos | 620.85.02 | deepseek-v4.1-flash-1017 |
| 2026-12-13 18:29:20 | infra-errors | f74cd4b | 7.3.8-1-cachyos | 620.85.02 | deepseek-v4.1-flash-1017 |
| 2026-12-13 23:40:59 | interim (8/8 blocks) | f74cd4b | 7.3.8-1-cachyos | 620.85.02 | deepseek-v4.1-flash-1017 |

Every row comes from the session's start snapshot and summary; the three snapshots all record the
series' first commit `f74cd4b`, and the authorized segments under E-078 and E-079 are noted under
"Anything unusual". <!-- derived: data/bench/env/step2-sessions/s2-measured-*-start.json and *-summary.txt -->

## Session accounting

| session (UTC start) | ended (UTC) | wall (h) | GPU (h) | attempts | blocks done | infrastructure errors | re-runs | counted link samples (cumulative) | counted hours after (cumulative) |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-13 11:02:09 | 2026-12-13 12:33:46 | 1.53 | 1.51 | 2 | 0 | 2 | 1 | 180 | 1.51 | <!-- derived: start/end from the snapshot and summary; wall from start/end; GPU from the pilot ledger start/end pairs in the session window; attempts, blocks and errors from the run records and summaries; re-runs from the a2 records; link and counted hours from the session summary -->
| 2026-12-13 18:29:20 | 2026-12-13 20:27:50 | 1.98 | 1.96 | 3 | 0 | 2 | 1 | 412 | 3.46 | <!-- derived: as the row above -->
| 2026-12-13 23:40:59 | 2026-12-14 10:40:17 | 10.99 | 10.84 | 29 | 8 | 0 | 0 | 1,699 | 14.30 | <!-- derived: as the row above -->

The three sessions ran 34 attempts in total; the two early sessions stopped on R27's second
infrastructure error in one unit, and the third ran the remaining 29 attempts through blocks 1 to 7
and the rest of block 0. The pilot's counted GPU total is 14.30 hours, below the 20.0-hour pilot
limit of R26. <!-- derived: data/bench/analysis/s2-pilot.json; data/bench/gpu-ledger-step2.jsonl -->

## Link (R12)

All three session summaries report counted link samples at the end (180, 412 and 1,699 cumulative),
so every session had more than 20 counted samples and none was link unverified. Across the 34 run
records the counted samples total 1,679 and every one is "4, 8": no violation and no idle-to-load
ramp exception was needed. The remainder of the session counters was sampled between runs.
<!-- derived: data/bench/env/step2-sessions/s2-measured-*-summary.txt; link_samples lists in data/bench/runs/s2-milestone/ -->

## Infrastructure errors and re-runs

Two units of the pilot's first block were run twice after the 45-minute cap. The client (dsh) was
killed at the cap while a request was streaming; the proxy's write to the closed client failed and
it recorded that as an upstream 502, which the runner classed as an infrastructure error and re-ran
once under R17. That made four infrastructure attempts in all (two units, two attempts each), and
each early session stopped on R27's second-infrastructure-error rule. E-078 found that the four
requests were client disconnects at the cap, not upstream failures: the T-252 fix (segment 1)
classifies such requests as `client-closed` and settles each unit by its first non-infrastructure
attempt. The two first attempts are valid runs that hit the cap, which R27 calls unresolved; the
two second attempts stay in the records and the ledger as not counted, costing 1.51 counted GPU
hours that remain inside the pilot's counted total. No unit is excluded. <!-- derived: docs/decisions.md E-078; data/bench/runs/s2-milestone/ records; data/bench/gpu-ledger-step2.jsonl -->

## Watchdog events

No watchdog trigger fired in any session. The two early sessions stopped with reason `infra-errors`
under R27's infrastructure rule, and the third stopped with reason `interim` when the eighth block
completed; none stopped on a watchdog condition. <!-- derived: reason lines in the three session summaries -->

## CPU use outside the runs (D34)

Each run record carries the mean and 95th percentile of CPU use by processes outside the run,
sampled every 30 seconds. Across the 34 records the mean ranges from 0.03% to 6.19% (median 0.19%) <!-- derived: cpu_outside_run means in data/bench/runs/s2-milestone/ records -->
and the 95th percentile is at most 3.49%; no run's mean exceeds the 25% exploratory threshold. <!-- derived: cpu_outside_run p95 values in data/bench/runs/s2-milestone/ records -->
The session-start quiet check read 0.07%, 0.06% and 0.15% over 60 seconds, far below the 50% <!-- derived: quiet.mean in the three step2-sessions/s2-measured-*-start.json files -->
refusal line.

## Sunshine

All three start snapshots record Sunshine running, with no UDP socket in ports 47998 to 48010 and
no Sunshine process on the RTX card, so no active stream was seen and the health check raised no
Sunshine warning. <!-- derived: sunshine objects in the three step2-sessions/s2-measured-*-start.json files -->

## Anything unusual

- **E-078 defect and segment 1.** The four infrastructure attempts above were a misclassification
  of client disconnects at the time cap, fixed at the source by T-252; segment 1 covers
  `f74cd4b..39f9d24` and the policy, arms, model, server and series configuration were untouched.
- **E-079 identity entry and segment 2.** T-252's proxy change moved `effortctl_sha256`, which R23
  compares with the one baseline file; E-079 added a decision-gated identity entry that moves only
  that field, and segment 2 covers `39f9d24..bc8d1fc`. The baseline file was not rewritten, and the
  third session's identity check matched the entry (identity `1:E-079`). <!-- derived: docs/decisions.md E-079; series segments recorded in the third session's status line -->
- **One run ended at the response limit.** Of the 32 valid pilot runs, 1 ended because a reply hit
  the response limit (3.1%), below R26's 10% pause check; the pooled diagnostic of how runs ended
  is in `docs/bench/step2/pilot-decision.md`. <!-- derived: data/bench/analysis/s2-pilot.json -->
- **Longest session.** The third session ran 10.99 wall hours continuously and completed the pilot <!-- derived: start/end in data/bench/env/step2-sessions/s2-measured-20261213T234059Z-summary.txt -->
  without an infrastructure error.
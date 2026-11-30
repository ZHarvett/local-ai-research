# Milestone conditions (T-115)

<!-- sources: data/bench/env/nights/milestone-20261125T233425Z.json, data/bench/env/nights/milestone-20261126T191024Z.json, data/bench/env/nights/milestone-20261127T192522Z.json, data/bench/env/nights/milestone-20261128T135848Z.json, data/bench/env/nights/milestone-20261130T002328Z.json, data/bench/env/nights/milestone-20261130T140500Z.json, data/bench/runs/milestone/plan.json, data/bench/runs/milestone/scope.json, data/bench/runs/milestone/status.json, data/bench/env/baseline.json, data/bench/gpu-ledger.jsonl, data/bench/runs/superseded/pilot-v1-E-023/status.json, docs/recon/executor-model.txt, docs/decisions.md, escalations/E-032.md -->

Recorded 2026-11-30. Seven nights ran. The six after the superseded pilot v1 night produced the
campaign's 43 valid blocks under the decided scope (cap 20 minutes, N 43, E-027); `status.json`
reads COMPLETE with no excluded units. The first night ran pilot v1, which E-023 superseded, so
its eight blocks are recorded only as the superseded pilot and do not enter the results. The
decided cap is applied to every run in the report, including the pilot runs (R18).

## Night identity

| night (UTC start) | stopped by | commit | kernel | NVIDIA driver | executor model |
|---|---|---|---|---|---|
| 2026-11-25 23:34:25 | pilot-complete (INTERIM) | 5d22204 | 7.3.6-1-cachyos | 620.73.04 | Qwen4 Max Preview |
| 2026-11-26 19:10:24 | pilot-15h (INTERIM) | 1f50661 | 7.3.6-1-cachyos | 620.73.04 | deepseek-v4.1-flash-1017 |
| 2026-11-27 19:25:22 | hard-cap-or-deadline | 1f50661 | 7.3.6-1-cachyos | 620.73.04 | deepseek-v4.1-flash-1017 |
| 2026-11-28 13:58:48 | hard-cap-or-deadline | 1f50661 | 7.3.6-1-cachyos | 620.73.04 | deepseek-v4.1-flash-1017 |
| 2026-11-28 21:07:21 | error E-032, no final line | 1056447 | 7.3.6-1-cachyos | 620.73.04 | deepseek-v4.1-flash-1017 |
| 2026-11-30 00:23:28 | hard-cap-or-deadline | 2d8f637 | 7.3.6-1-cachyos | 620.73.04 | deepseek-v4.1-flash-1017 |
| 2026-11-30 14:05:00 | scope-complete (COMPLETE) | 2d8f637 | 7.3.6-1-cachyos | 620.73.04 | deepseek-v4.1-flash-1017 |

Every row comes from the night's snapshot, except the 2026-11-28 21:07 night, which wrote no
snapshot; its stop comes from E-032 and its commit and executor model from its 20 run records
(the kernel and driver are the baseline values every night compares under R13).
<!-- derived: records under data/bench/runs/milestone/ for the 2026-11-28 21:07 night; all other cells from the snapshots named in the sources line -->

## Night accounting

| night (UTC start) | window asked (h) | wall (h) | GPU (h) | blocks | infrastructure errors | re-runs | link counted samples | ledger after (h) |
|---|---|---|---|---|---|---|---|---|
| 2026-11-25 23:34:25 | 14.0 | 3.25 | 3.21 | 8 (superseded) | 0 | 0 | 366 | 4.20 | <!-- derived: start/end and asked from the snapshot; wall from start/end; GPU from the milestone ledger start lines in the window; blocks and errors from status.json and the superseded records; ledger after = all ledger ends to the night end -->
| 2026-11-26 19:10:24 | 14.0 | 8.59 | 8.57 | 7 | 28 | 28 | 998 | 12.90 | <!-- derived: start/end and asked from the snapshot; wall from start/end; GPU from the milestone ledger start lines in the window; blocks and errors from the records; ledger after = all ledger ends to the night end -->
| 2026-11-27 19:25:22 | 14.0 | 12.88 | 12.76 | 15 | 4 | 4 | 1417 | 25.66 | <!-- derived: start/end and asked from the snapshot; wall from start/end; GPU from the milestone ledger start lines in the window; blocks and errors from the records; ledger after = all ledger ends to the night end -->
| 2026-11-28 13:58:48 | 2.0 | 1.32 | 1.30 | 1 | 0 | 0 | 150 | 26.97 | <!-- derived: start/end and asked from the snapshot; wall from start/end; GPU from the milestone ledger start lines in the window; blocks and errors from the records; ledger after = all ledger ends to the night end -->
| 2026-11-28 21:07:21 | 13.0 | 5.47 | 5.41 | 5 | 0 | 0 | 557 | 32.38 | <!-- derived: start from E-032 and the records; asked 13 h from E-032; end and wall from the records; GPU from the milestone ledger start lines in the window; blocks and errors from the records; link from the records' samples (no snapshot); ledger after = all ledger ends to the night end -->
| 2026-11-30 00:23:28 | 14.0 | 12.58 | 12.49 | 12 | 0 | 0 | 1398 | 44.86 | <!-- derived: start/end and asked from the snapshot; wall from start/end; GPU from the milestone ledger start lines in the window; blocks and errors from the records; ledger after = all ledger ends to the night end -->
| 2026-11-30 14:05:00 | 4.0 | 2.96 | 2.94 | 3 | 0 | 0 | 316 | 47.81 | <!-- derived: start/end and asked from the snapshot; wall from start/end; GPU from the milestone ledger start lines in the window; blocks and errors from the records; ledger after = all ledger ends to the night end -->

The six snapshotted nights ran 216 milestone attempts (32 of them the superseded pilot v1 first
attempts); the 2026-11-28 21:07 night adds 20, so the milestone ledger starts 236 attempts.
<!-- derived: 216 start lines in the six snapshotted windows, 20 in the 2026-11-28 21:07 window --> The block count
excludes the pilot v1 blocks: the six later nights carry the 43 valid blocks (7 + 15 + 1 + 5 + 12 + 3).

## Link (R12)

Each of the six snapshots records `link_unverified` false, so every one of those nights had at
least 20 counted samples. Across all run records every counted sample is "4, 8": no violation was
seen and the idle-to-load ramp exception was never needed. The 2026-11-28 21:07 night has no
snapshot, so its 557 counted samples are taken from its 20 records; the sampler ran across the
whole night (E-032) and no counted sample was a violation. <!-- derived: counted from the link_samples lists of the run records; counts from the night snapshots -->

## Infrastructure errors and re-runs

- 32 attempts are infrastructure errors (R17): 28 `server-health` and 4 `container`. Each was
  re-run once as attempt 2 in the same block; every re-run completed. No unit was excluded; B1's
  exclusion count is 0 of 172 units.
- The 28 `server-health` errors are the pilot v2 night's first attempts. Pilot v1's per-run log
  directories still existed, so each a1 attempt stopped at `mkdir ... File exists` before the
  server was healthy. The ledger cost was about 20 s in total; every a2 re-run used a new
  directory and completed. E-027 rule 5 records them as R17 infrastructure errors needing no
  further action. <!-- derived: ledger start/end pairs for the 28 a1 attempts -->
- The 4 `container` errors are all `raullenchai__rapid-mlx-289` (plan position 7) in the
  2026-11-27 night: `agent container did not appear`. All four were re-run as a2 and completed.

## Ledger

- Milestone work 46.6827 GPU hours, smoke work 0.5247, spike work 0.5994: 47.8068 GPU hours in total (47.81 rounded), <!-- derived: summed from data/bench/gpu-ledger.jsonl by campaign/what -->
  below the 60.0-hour hard cap (B6). <!-- derived: summed from data/bench/gpu-ledger.jsonl by campaign/what -->
- The ledger holds a start and an end line for every attempt; no attempt is unclosed.

## Anything unusual

- **Pilot v1 was superseded.** The first night's eight blocks (32 records, commit `5d22204`,
  executor model Qwen4 Max Preview) were superseded by E-023 and moved to
  `data/bench/runs/superseded/pilot-v1-E-023/`, never deleted. Their 3.21 GPU hours remain in the <!-- derived: superseded records and the ledger -->
  ledger; the blocks do not enter the results. <!-- derived: superseded records and the ledger -->
- **Executor model switch.** Night 1 ran under Qwen4 Max Preview; every later night ran under
  deepseek-v4.1-flash-1017, the current line in `docs/recon/executor-model.txt`. T-121 calibrated
  the reviewer after the switch. The switch does not touch either measured arm (D18).
- **The 2026-11-28 21:07 night stopped on a stale admission row.** It completed five blocks
  (positions 23 to 27) and stopped at position 28 (block 29, `copier-org__copier-2646`) with
  `has no admitted record`, because the run loader read the first admission row rather than the
  newest. It wrote no final CAMPAIGN line, so it also wrote no snapshot and left `status.json` at
  RUNNING with the previous night's stop reason. E-032 handled it: T-124 changed `load_run_task`
  to `latest_records()` (with tests); R14's `first_commit` moved from `1f50661e` to `2d8f637` after
  a check that the only changed file under `src/` and `configs/` was the loader; the stale status
  was reset to STOPPED; the orphan R12 sampler was stopped; and E-032 rule 4's checks passed. The
  five blocks stand, and the nights resumed at block 29. Its five blocks were measured with the
  old loader, which returned the same record for all 28 already-measured and 10 not-yet-affected
  tasks (E-032 rule 4a).
- **The 2026-11-28 13:58 night used a two-hour window** and stopped after one block at a block
  boundary (`hard-cap-or-deadline`).
- **R13 identity held.** The six snapshots record the same baseline hashes, captured
  2026-11-24T12:39:29, so no night started against a changed identity. The 2026-11-28 21:07
  night has no snapshot, but it passed the same preflight R13 gate before it started.
- **No attempt escalated and no run exhausted the context.** Every one of the 204 milestone
  records has `escalate` false; the largest context it reached was 56,550 tokens against the
  65,536-token window. The superseded pilot v1 records reached at most 64,893 tokens, also
  below the window. <!-- derived: read from the run records and the superseded records -->
- **Report correction.** The report's per-turn token columns were corrected under E-033 before
  release, and the sources line under E-034; no measured outcome, timing or ledger value changed.

## Runs resolved before re-scoring with agent time at or above 20 minutes (E-035 rule 3)

Two effective runs were resolved before R18 re-scoring and had an agent time of at least 20
minutes. Both are units of one milestone task, `raullenchai__rapid-mlx-289` (plan position 7),
indexes 0 and 1, recorded under the 45-minute pilot cap; neither hit a limit.

- Index 0: agent time 1974 s (32.9 min), `limit_hit` null; re-scored at the decided 20-minute cap (R18) it is unresolved, with agent time capped to 20.0 min. <!-- derived: effective milestone run record raullenchai__rapid-mlx-289 index 0, R18 re-score at 20 min -->
- Index 1: agent time 1707 s (28.5 min), `limit_hit` null; re-scored at the decided 20-minute cap (R18) it is unresolved, with agent time capped to 20.0 min. <!-- derived: effective milestone run record raullenchai__rapid-mlx-289 index 1, R18 re-score at 20 min -->
- Rendered primary analysis: both count as unresolved in every primary figure. The report's resolved rates (0.349 and 0.407) correspond to 65 resolved effective runs of 172 pooled; the pre-re-scoring outcomes would have given 67, so neither run enters any primary figure as resolved. <!-- derived: data/bench/analysis/milestone.json arms rates 30/86 and 35/86; pre-re-scoring outcomes 32/86 and 35/86 -->

# Step 1 time breakdown — for the Step 2 planning chat

Date: 2026-12-01. Written at Step 1 close (v0.2.0 released). Every figure is either copied
from the named source files or derived from them on the same line; derived lines carry a
`<!-- derived: ... -->` marker. Live readings are marked as such.

<!-- sources: data/bench/gpu-ledger.jsonl, data/bench/analysis/milestone.json, data/bench/runs/milestone/status.json, data/bench/env/nights/milestone-20261125T233425Z.json, data/bench/env/nights/milestone-20261126T191024Z.json, data/bench/env/nights/milestone-20261127T192522Z.json, data/bench/env/nights/milestone-20261128T135848Z.json, data/bench/env/nights/milestone-20261130T002328Z.json, data/bench/env/nights/milestone-20261130T140500Z.json, reports/bench-report.md, docs/step-1-completion-report.md, docs/decisions.md, docs/bench/pilot-decision.md -->

## 1. GPU hours by activity

The GPU ledger (`data/bench/gpu-ledger.jsonl`) pairs a `start` and an `end` line per GPU
session and records the `end` duration in seconds. Grouped by the `what` field:

| Activity | GPU hours | Ledger sessions |
|---|---|---|
| Spike (T-106 runner spike) | 0.5994 | 4 |
| Smoke (T-108 smoke runs) | 0.5247 | 4 |
| Milestone work | 46.6827 | 236 |
| **Total** | **47.81** | **244** |

<!-- derived: sum of ledger end.seconds grouped by ledger what, divided by 3600; milestone work includes the superseded pilot v1 night -->

Milestone work includes the superseded pilot v1 night's 3.21 GPU hours; those hours were
spent and are not recoverable, so E-023 left them in the ledger.

## 2. The seven nights

Six nights wrote a snapshot under `data/bench/env/nights/`; the seventh (the 2026-11-28 21:07
night) did not, because it crashed on the run-loader bug fixed by E-032/T-124. The
snapshots give the real start and end of each night, not the requested hour limit.

| Night (snapshot) | Span | GPU hours | Sessions | Status | Stop reason | Counted link samples |
|---|---|---|---|---|---|---|
| 2026-11-25T23:34:25Z | 3.25 h | 3.2092 | 32 | INTERIM | pilot-complete | 366 | <!-- derived: span = end_utc - start_utc; GPU h = ledger sessions inside the window / 3600 -->
| 2026-11-26T19:10:24Z | 8.59 h | 8.5688 | 56 | INTERIM | pilot-15h | 998 | <!-- derived: span = end_utc - start_utc; GPU h = ledger sessions inside the window / 3600 -->
| 2026-11-27T19:25:22Z | 12.88 h | 12.7619 | 64 | STOPPED | hard-cap-or-deadline | 1417 | <!-- derived: span = end_utc - start_utc; GPU h = ledger sessions inside the window / 3600 -->
| 2026-11-28T13:58:48Z | 1.32 h | 1.3042 | 4 | STOPPED | hard-cap-or-deadline | 150 | <!-- derived: span = end_utc - start_utc; GPU h = ledger sessions inside the window / 3600 -->
| 2026-11-30T00:23:28Z | 12.58 h | 12.4861 | 48 | STOPPED | hard-cap-or-deadline | 1398 | <!-- derived: span = end_utc - start_utc; GPU h = ledger sessions inside the window / 3600 -->
| 2026-11-30T14:05:00Z | 2.96 h | 2.9442 | 12 | COMPLETE | scope-complete | 316 | <!-- derived: span = end_utc - start_utc; GPU h = ledger sessions inside the window / 3600 -->
| 2026-11-28 21:07 (no snapshot) | — | 6.5324 | 28 | — | — | — | <!-- derived: ledger sessions started outside all six snapshot windows, divided by 3600 -->

The six snapshots ran 216 milestone attempts, 32 of them pilot v1's; the 2026-11-28 night
added 20 attempts (`reports/bench-report.md`, night bullet). The ledger's 28 sessions for
that night are more than 20 because a retried attempt is a session of its own.

## 3. Where the milestone hours went

- 236 milestone ledger sessions = 216 inside the six snapshots + 20 on the snapshotless night.
- Current milestone run records: 204. Of these, 172 are effective units (43 tasks x 2 arms x
  2 runs) and 32 are infrastructure-error attempts, each re-run once (R17). No unit was
  excluded (B1).

<!-- derived: 172 = 43 x 2 x 2; 204 = current attempt files under data/bench/runs/milestone/; 32 infrastructure-error records, analysis infra_attempts.count -->

## 4. Inside a measured attempt

- **Agent time cap.** 20 minutes (E-027). 55 of 172 effective runs sit at the cap: 32.0%. <!-- derived: data/bench/analysis/milestone.json cap_share -->
- **At-cap detail.** 22 time-cap hits per arm and 3 request-cap hits per arm are explicit in
  the run records (`limit_hit`); the remaining 5 of the 55 are recorded at the cap after
  re-scoring (R18). <!-- derived: count of limit_hit by arm and kind in data/bench/runs/milestone/, vs analysis cap_share 55 -->
- **Minutes per attempt.** Mean server lifetime per attempt was 14.82 minutes; a measured
  four-run block cost about 0.97 GPU hours, about 10% above the pilot's 0.88-hour projection
  (`docs/step-1-completion-report.md` §7).
- **Agent time actually spent** on the 172 effective units: 42.21 GPU-side hours in total, <!-- derived: sum of agent_seconds over one effective record per unit (newest non-infrastructure attempt), divided by 3600; data/bench/runs/milestone/ -->
  mean 14.7 minutes, median 15.1 minutes; S 21.16 h, T 21.05 h. <!-- derived: same sum over the same 172 effective records; mean and median of agent_seconds -->
- **Server time.** Prefill 14,932,921.42 ms and generation 56,064,804.33 ms on stock; prefill <!-- derived: data/bench/analysis/milestone.json extras S.prefill_ms, S.generation_ms -->
  10,573,371.84 ms and generation 60,404,690.24 ms on tuned. Generation was 79.0% (S) and <!-- derived: data/bench/analysis/milestone.json extras T.prefill_ms, T.generation_ms -->
  85.1% (T) of prefill plus generation; tuned spent 29.2% less time in prefill and 7.7% more
  in generation, so total server processing time was almost equal.
- **Turns and tokens.** 6,860 turns on stock and 6,926 on tuned. New prompt tokens per turn:
  S 1,365.3, T 1,546.1. Generated tokens per turn: S 557.2, T 593.2. These are dsh usage
  counts per agent step; compaction requests are in the server totals, not in these columns. <!-- derived: data/bench/analysis/milestone.json extras turns, new_tokens_per_turn, generated_tokens_per_turn -->

## 5. Budget position

| Item | GPU hours |
|---|---|
| Milestone work (includes pilot v1's 3.21) | 46.6827 |
| Smoke | 0.5247 |
| Spike | 0.5994 |
| **Total** | **47.81** |
| Soft target | 45.0 |
| Approved projection (E-027) | 44.58 |
| BUDGET pause for the approved scope (E-027) | 49.58 |
| Hard cap | 60.0 |

The total ended 2.81 h over the soft target and 3.23 h over the projection, below the <!-- derived: 47.81 - 45.0 = 2.81; 47.81 - 44.58 = 3.23; docs/step-1-completion-report.md §7 -->
49.58-hour BUDGET pause, so no pause fired and no approval was needed.

For planning a Step 2 campaign on this hardware, the observed cost is about 0.97 GPU hours
per four-run block at a 20-minute cap, against 0.88 projected — budget about one GPU hour
per task block and expect roughly 10% overshoot.

## 6. What this breakdown does not include

- **CPU-only work.** Admission validation of 100 candidates (T-112) and image pulls, saves
  and archive loads use no GPU time and are not in the ledger.
- **Wall-clock outside the GPU lock.** Session setup, image loads before the lock, review
  cycles and reporting time are not GPU hours.
- **Superseded pilot v1's separate runs.** They are inside "milestone work" per E-023; their
  individual attempt records live under `data/bench/runs/superseded/pilot-v1-E-023/`.
- **The evaluation container.** It runs as part of each attempt and its time is inside the
  attempt's server session, not a separate ledger entry.
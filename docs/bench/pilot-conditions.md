# Pilot conditions (T-123, pilot v2)

<!-- sources: data/bench/env/nights/milestone-20261126T191024Z.json, data/bench/runs/milestone/plan.json, data/bench/runs/milestone/status.json, data/bench/gpu-ledger.jsonl, docs/recon/executor-model.txt -->

Recorded 2026-11-27. One pilot v2 night. This document is pooled: it contains no per-arm
outcome, per-arm time or difference between the arms (D13). Pilot v1 and its conditions
document are superseded by E-023 and preserved in git history; its 32 records are under
data/bench/runs/superseded/pilot-v1-E-023/.

## Night

| start (UTC) | end (UTC) | window asked (h) | wall (h) | GPU (h) | commit | kernel | NVIDIA driver | executor model | blocks | infrastructure errors | re-runs |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-11-26 19:10:24 | 2026-11-27 03:45:46 | 14.0 | 8.59 | 8.57 | 1f50661 | 7.3.6-1-cachyos | 620.73.04 | deepseek-v4.1-flash-1017 | 7 | 28 | 28 | <!-- derived: start, end, window, kernel, driver and executor model from the night snapshot; wall from start/end; GPU from the ledger's start lines at or after the night start; blocks and errors from status.json and the records; commit and executor model also on every record -->

- The plan holds 54 milestone tasks; the 8 pilot blocks are positions 0 to 7. The eighth pilot task was not started.
- The night stopped by itself after the seventh complete pilot block (`stop_reason` pilot-15h): the ledger stood at 12.91 GPU hours and the next block's reservation, 4 x (45 + 6) minutes, would have taken it past the 15-hour pilot limit. <!-- derived: ledger and status.json -->
- 56 attempt records exist: 28 units x 2 attempts. All 28 first attempts (`a1`) are
  infrastructure errors; all 28 second attempts (`a2`) completed and give the pilot's valid
  runs. No unit was excluded (`excluded_units` is empty in status.json).
- GPU accounting: the night's milestone entries total 8.57 GPU hours; the whole Step 1 ledger at the end of the night was 12.91 GPU hours (spike and smoke work included). <!-- derived: summed from data/bench/gpu-ledger.jsonl via campaign status -->
- R13 identity: the night compared every baseline value before starting; none differed.
  The baseline snapshot was captured 2026-11-24T12:39:29.

## Link (R12)

- 998 counted samples in the night snapshot; no counted sample was other than "4, 8", and
  `link_unverified` is false.
- Across the 28 completed run records, 1,006 samples are stored: 987 counted, all "4, 8",
  and 19 uncounted idle samples (P8 or P3), recorded and never judged. No violation was
  seen and the idle-to-load ramp exception was not needed. <!-- derived: counted from the link_samples lists of the 28 a2 records -->

## Anything unusual

- **Every first attempt failed on a stale run directory.** Pilot v1's per-run log
  directories under data/logs/ still existed when pilot v2 started; pilot v1's records had
  been moved to data/bench/runs/superseded/pilot-v1-E-023/ under E-023, but its gitignored
  log directories were not removed. Each a1 attempt therefore stopped before the server was
  healthy with `mkdir: cannot create directory ... File exists` (infra_kind `server-health`;
  about 0.7 s of ledger each). <!-- derived: ledger start/end pairs for the 28 a1 attempts --> Every unit was re-run once as `a2` under R17 with a new
  directory, and every a2 completed; nothing was excluded. The 28 infrastructure errors
  are therefore an operational collision, not a model or server fault. Their ledger cost is
  negligible (about 20 s in total); they count against B1 only as re-run units, and B1's
  exclusion count is 0.
- **Compaction fires.** The T-122 harness fix works: 19 of the 28 valid runs record at least
  one compaction event, and no run exhausted the 65,536-token context (the largest context
  reached was 54,367 tokens).
- No run ended in TRANSPORT (E-023 rule 5), no image pull or archive load failed, no server
  was unhealthy after the collision above, and no run set `escalate`.
- E-027 rule 5 confirms the 28 a1 attempts as R17 infrastructure errors, handled as R17 says
  and needing no further action.

## Leftover log directories (E-027 rule 3)

- Before T-115's gate opens, 32 pilot v1 `a1` log directories (the 8 pilot tasks x 4 units)
  were moved, never deleted, from data/logs/ into
  data/logs/superseded/pilot-v1-E-023/, keeping their names. <!-- derived: counted from the directory listing after the move -->
- The 36 remaining milestone tasks (plan positions 7 to 42), 4 units each, were then checked:
  none of the 144 expected `data/logs/bench-<task>__<arm>__<index>__a1` directories exists. <!-- derived: checked from data/bench/runs/milestone/plan.json and the data/logs listing -->
- The per-night pre-flight check of rule 3(c) is run manually by the session before each
  measured night, and its result is logged in the progress log, because E-023 rule 6 forbids
  the code change that would add it to the pre-flight.

## Pooled tables

### Termination categories (E-023 rule 4; 28 valid runs)

| category | definition in the record | runs |
|---|---|---|
| resolved | outcome `resolved` | 10 |
| unresolved, time cap | `limit_hit` `time-cap` | 2 |
| unresolved, request cap | `limit_hit` `request-cap` | 3 |
| unresolved, context exhausted | the diagnostic's v1 category; no such run in v2 | 0 |
| unresolved, other | turn ended (`completed` or `max-tokens`) and the tests did not pass | 13 | <!-- derived: tallied from the outcome, limit_hit and turn_end_reason fields of the 28 a2 records -->

Of the 13 "other" runs, 4 ended on dsh's per-turn max-tokens limit and 9 ended with a normal
turn end. <!-- derived: turn_end_reason "max-tokens" vs "completed" over the same records -->

### Compaction (E-024 rule 7; 28 valid runs, pooled)

| counter | min | median | max | total |
|---|---|---|---|---|
| compaction_events | 0 | 2 | 10 | 95 |
| compaction_completed | 0 | 2 | 9 | 90 | <!-- derived: min, median and sum over the compaction_events and compaction_completed fields of the 28 a2 records -->

Nine valid runs recorded no compaction event; every other valid run completed at least one. <!-- derived: count of records with compaction_events == 0 -->

## Run loader fix (T-124, E-032 rule 1)

<!-- sources: docs/decisions.md -->

- `load_run_task` (src/smallbench/run/unit.py) now takes each task's newest admission
  record through `latest_records()` (E-022 rule 3b), not the first record in the
  append-only file. For a task whose first record is also its newest the loaded record is
  unchanged, so the 28 measured blocks already run are unaffected (E-032 rule 4a).
- R14 re-baseline (E-032 rule 2): the original `first_commit` was `1f50661e`; the loader
  fix is commit `2d8f637`. Updating `first_commit` in
  data/bench/runs/milestone/status.json (E-032 rule 2c) is outside this card; the driver
  applied it under E-032 rules 2c and 3 (below).

### E-032 rule 4a check (recorded; resolves T-124 review F-1)

For each of the 28 measured tasks (plan positions 0–27) and the 10 remaining tasks not in
the affected table (positions 33–42), the first admission record and the newest admission
record are the same row. The five tasks whose first record differs (positions 28–32) are the
affected set and were never measured. <!-- derived: data/bench/admission/records.jsonl, data/bench/runs/milestone/plan.json -->

### R14 re-baseline and stale-status reset (E-032 rules 2–3, applied by the driver)

- Files under `src/` and `configs/` changed between `1f50661e` and the fix commit
  `2d8f637a…`: exactly `src/smallbench/run/unit.py`. The fix commit also changes
  `tests/bench/test_run.py`, which is outside the frozen paths. No other file appeared.
  <!-- derived: git diff --name-only 1f50661e..2d8f637 -- src/ configs/ -->
- `data/bench/runs/milestone/status.json`: `first_commit`
  `1f50661e832deb6ba74ecfb30d4e84cbd57046b7` → `2d8f637aab9033ea454070edd15557678f8e99ec`;
  `status` `RUNNING` → `STOPPED`; `stop_reason` `hard-cap-or-deadline` → `error-E-032`. The
  scripted edit asserted the old values before writing. <!-- derived: data/bench/runs/milestone/status.json -->
- Process and lock confirmation: no `smallbench campaign run`, no `llama-server`, no Docker
  containers, no R12 sampler from the 2026-11-28 night, and `.locks/gpu.lock` is free
  (`flock -n` succeeds).

### E-032 rule 4b–4c checks (recorded before the next night)

- **(4b)** No run record or attempt exists for copier-org__copier-2646,
  tobymao__sqlglot-7187, astronomy-commons__lsdb-1349, agronholm__anyio-1134 or
  delgan__loguru-1425: the night exited before their first unit.
- **(4c)** Ledger and records reconcile. The milestone ledger's completed-attempt total is
  112,508.8 s; the run records' `server_seconds` sum to 112,489.0 s; the 19.8 s difference
  is the 29 attempts whose server never started (record `server_seconds` null, ledger ~0.7 s
  each). The smoke ledger total equals its records exactly (1,889.0 s). Ledger-only: 2,157.8 s
  of spike work; record-only: 187 s of test stub records. <!-- derived: data/bench/gpu-ledger.jsonl, data/bench/runs/* -->

E-032 rule 6 budget check: 32.38 GPU hours after 28 blocks is about 0.93 h per measured block
(0.88 projected); 15 blocks remain, so the expected total is about 46.3 GPU hours, below the
49.58-hour BUDGET pause and the 60-hour hard cap.
Superseded by decision E-023 (pilot v1)
# Pilot conditions (T-114)

<!-- sources: data/bench/env/nights/milestone-20261125T233425Z.json, data/bench/runs/milestone/plan.json, data/bench/runs/superseded/pilot-v1-E-023/status.json, data/bench/gpu-ledger.jsonl, docs/recon/executor-model.txt -->

Recorded 2026-11-26. One pilot night. This document is pooled: it contains no per-arm
outcome, per-arm time or difference between the arms (D13).

## Night

| start (UTC) | end (UTC) | window asked (h) | wall (h) | GPU (h) | commit | kernel | NVIDIA driver | executor model | blocks | infrastructure errors | re-runs |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-11-25 23:34:25 | 2026-11-26 02:49:30 | 14.0 | 3.25 | 3.21 | 5d22204 | 7.3.6-1-cachyos | 620.73.04 | Qwen4 Max Preview | 8 | 0 | 0 | <!-- derived: start, end, window, kernel, driver and executor model from the night snapshot; wall from start/end; GPU from the ledger's 32 milestone entries; blocks and errors from status.json and the records -->

- The plan holds 54 milestone tasks; the 8 pilot blocks are positions 0 to 7. The night
  stopped by itself after the eighth complete pilot block (`stop_reason` pilot-complete).
- 32 attempt records exist for the 8 blocks x 4 units. Every record is attempt `a1`; no
  unit was re-run and no unit was excluded (`excluded_units` is empty in status.json).
- GPU accounting: the night's 32 milestone entries total 3.21 GPU hours; the whole Step 1 ledger at the end of the night was 4.21 GPU hours (spike and smoke work included). <!-- derived: summed from data/bench/gpu-ledger.jsonl via campaign status -->
- R13 identity: the night compared every baseline value before starting; none differed.
  The baseline snapshot was captured 2026-11-24T12:39:29.

## Link (R12)

- 366 counted samples out of 390 samples; no counted sample was other than "4, 8".
  One uncounted idle sample (P5, about 11 W) was recorded and never judged; the
  idle-to-load ramp exception was not needed.
- `link_unverified` is false (366 counted samples, well above the minimum of 20).

## Anything unusual

- Nothing stopped or excluded a run. No image pull or archive load failed, no server was
  unhealthy, no limit was hit, and no run set `escalate`.
- The executor model line changed from Qwen4 Max Preview (the pilot night) to
  deepseek-v4.1-flash-1017 on 2026-11-26, after the night and before this analysis.
  docs/recon/executor-model.txt records the switch and its date; the model under test was
  Ornith in both arms throughout.
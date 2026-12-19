# Measured-series conditions (T-254)

<!-- sources: configs/bench/step2/budget.toml, docs/bench/step2/pilot-decision.md, docs/bench/step2/b11-proxy-check.md, docs/decisions.md, docs/recon/step2/ornith-archive.txt, configs/model.toml, data/bench/env/step2-sessions/s2-measured-20261213T110209Z-start.json, data/bench/env/step2-sessions/s2-measured-20261213T110209Z-summary.txt, data/bench/env/step2-sessions/s2-measured-20261213T182920Z-start.json, data/bench/env/step2-sessions/s2-measured-20261213T182920Z-summary.txt, data/bench/env/step2-sessions/s2-measured-20261213T234059Z-start.json, data/bench/env/step2-sessions/s2-measured-20261213T234059Z-summary.txt, data/bench/env/step2-sessions/s2-measured-20261214T164507Z-start.json, data/bench/env/step2-sessions/s2-measured-20261214T164507Z-summary.txt, data/bench/env/step2-sessions/s2-measured-20261215T160827Z-start.json, data/bench/env/step2-sessions/s2-measured-20261215T160827Z-summary.txt, data/bench/env/step2-sessions/s2-measured-20261218T085730Z-start.json, data/bench/env/step2-sessions/s2-measured-20261218T085730Z-summary.txt, data/bench/env/step2-sessions/s2-measured-20261218T141639Z-start.json, data/bench/env/step2-sessions/s2-measured-20261218T141639Z-summary.txt -->

Recorded 2026-12-19. Series s2-measured ended COMPLETE with 69/69 blocks, 248 attempt
records, 0 excluded units, 5 segments and counted GPU hours 82.92 (uncounted 24.91), under the
scope of decision E-080. Every figure below is pooled or a session total; no per-arm figure is
reported here.

## Session identity

| session (UTC start) | ended (UTC) | stopped by | commit | kernel | NVIDIA driver | executor model |
|---|---|---|---|---|---|---|
| 2026-12-13 11:02:09 | 2026-12-13 12:33:46 | infra-errors | f74cd4b | 7.3.8-1-cachyos | 620.85.02 | deepseek-v4.1-flash-1017 | <!-- derived: start/end from the snapshot and summary; other columns from the start snapshot -->
| 2026-12-13 18:29:20 | 2026-12-13 20:27:50 | infra-errors | f74cd4b | 7.3.8-1-cachyos | 620.85.02 | deepseek-v4.1-flash-1017 | <!-- derived: as the row above -->
| 2026-12-13 23:40:59 | 2026-12-14 10:40:17 | interim (8/8 blocks) | f74cd4b | 7.3.8-1-cachyos | 620.85.02 | deepseek-v4.1-flash-1017 | <!-- derived: as the row above -->
| 2026-12-14 16:45:07 | 2026-12-15 07:46:54 | stop-request | f74cd4b | 7.3.8-1-cachyos | 620.85.02 | deepseek-v4.1-flash-1017 | <!-- derived: as the row above -->
| 2026-12-15 16:08:27 | 2026-12-16 23:18:12 | none (crash) | f74cd4b | 7.3.8-1-cachyos | 620.85.02 | deepseek-v4.1-flash-1017 | <!-- derived: as the row above -->
| 2026-12-18 08:57:30 | 2026-12-18 08:57:53 | escalate-config | f74cd4b | 7.3.8-1-cachyos | 620.85.02 | deepseek-v4.1-flash-1017 | <!-- derived: as the row above -->
| 2026-12-18 14:16:39 | 2026-12-19 14:00:29 | complete (69/69 blocks) | f74cd4b | 7.3.8-1-cachyos | 620.85.02 | deepseek-v4.1-flash-1017 | <!-- derived: as the row above -->

All seven start snapshots record the series' first commit `f74cd4b`; the authorized segments
are listed under "Anything unusual". <!-- derived: commit fields in data/bench/env/step2-sessions/s2-measured-*-start.json -->

## Session accounting

| session (UTC start) | wall (h) | GPU counted (h) | attempts | blocks done (session / total) | infrastructure errors (at the time) | re-runs (session) | counted link samples (cumulative) | counted hours after (cumulative) |
|---|---|---|---|---|---|---|---|---|
| 2026-12-13 11:02:09 | 1.53 | 1.51 | 2 | 0 / 0 | 2 | 1 | 180 | 1.51 | <!-- derived: wall from start/end; GPU from ledger start/end pairs and any adds in the session window; attempts and re-runs from the run records; blocks and cumulative figures from the session summaries; infra errors from the pilot conditions and the summaries -->
| 2026-12-13 18:29:20 | 1.98 | 1.96 | 3 | 0 / 0 | 2 | 1 | 412 | 3.46 | <!-- derived: as the row above -->
| 2026-12-13 23:40:59 | 10.99 | 10.84 | 29 | 8 / 8 | 0 | 0 | 1,699 | 14.30 | <!-- derived: as the row above -->
| 2026-12-14 16:45:07 | 15.03 | 14.71 | 58 | 14 / 22 | 0 | 0 | 3,248 | 29.01 | <!-- derived: as the row above -->
| 2026-12-15 16:08:27 | 31.16 | 30.71 | 69 | 17 / 39 | 0 | 0 | 6,436 | 59.72 | <!-- derived: as the row above -->
| 2026-12-18 08:57:30 | 0.01 | 0.00 | 0 | 0 / 39 | 0 | 0 | 6,436 | 59.72 | <!-- derived: as the row above -->
| 2026-12-18 14:16:39 | 23.73 | 23.20 | 87 | 30 / 69 | 0 | 0 | 8,969 | 82.92 | <!-- derived: as the row above -->

Across the whole series the seven sessions ran 248 attempts in 84.43 wall hours and 82.92 counted <!-- derived: summaries, ledger -->
GPU hours. The two early sessions stopped on R27's second infrastructure error in one unit and
were recorded as excluding 1 and then 2 units at the time; under E-078 those four requests were
reclassified as client disconnects at the cap, and the final status and both reports show 0
excluded units. <!-- derived: summaries, ledger and docs/decisions.md E-078 -->

## Ledger totals by kind

| kind | counted | hours | cap (h) |
|---|---|---|---|
| pilot | yes | 14.30 | none | <!-- derived: ledger kinds -->
| milestone | yes | 67.11 | none | <!-- derived: ledger kinds -->
| tierb | yes | 1.51 | none | <!-- derived: ledger kinds -->
| recon | no | 0.65 | 4.00 | <!-- derived: ledger kinds -->
| scouting | no | 0.66 | 4.00 | <!-- derived: ledger kinds -->
| gate | no | 0.06 | 1.00 | <!-- derived: ledger kinds -->
| probe | no | 1.54 | 6.00 | <!-- derived: ledger kinds -->
| devsmoke | no | 3.43 | 9.00 | <!-- derived: ledger kinds -->
| policy | no | 5.08 | 9.00 | <!-- derived: ledger kinds -->
| quant | no | 13.50 | 30.00 | <!-- derived: ledger kinds -->

Counted total: 82.92 GPU hours against the 105.0-hour hard cap; uncounted total: 24.91 GPU hours
(kind hours are rounded individually, so they sum to 24.92 before rounding). <!-- derived: rounding --> `setup` has no
ledger lines. <!-- derived: uv run python -m smallbench ledger kinds and ledger total on data/bench/gpu-ledger-step2.jsonl; status line counted_hours=82.92 uncounted_hours=24.91 -->

The counted budget was raised from 80 to 105.0 GPU hours after the pilot under decision E-080
because Qwen4's runs are longer than Step 1's: the pilot projected 99.87 counted hours at the
45-minute cap, as recorded in configs/bench/step2/budget.toml and
docs/bench/step2/pilot-decision.md.

## Infrastructure errors and re-runs

The first two sessions stopped on R27's infrastructure rule after four infrastructure attempts
in two units (two units, two attempts each, one re-run in each session). Under E-078 the proxy's
old 502 text was recognised as a client disconnect at the time cap, not an upstream failure, so
both re-runs are kept as not-counted attempts and no unit is excluded: the s2-milestone report
lists 2 not-counted attempts (both a2, time-cap) and 0 infrastructure-error attempts, and the
s2-tierb report lists 0 of each. No infrastructure error occurred after those two early
sessions. <!-- derived: reports/step2/s2-milestone.md, reports/step2/s2-tierb.md, session summaries, docs/decisions.md E-078 -->

## Link (R12)

Each session summary ends with counted link samples (cumulative) 180, 412, 1,699, 3,248, 6,436,
6,436 and 8,969, so every session had more than 20 counted samples and none was link unverified
(status `link_unverified: false`, `short_session: false`). Across the 248 run records there are
9,720 link samples: 8,741 counted, every one "4, 8", and 979 uncounted (865 "1, 8", 79 "4, 8",
35 "2, 8"). The series link log has 10,128 samples: 8,969 counted, every one "4, 8" (matching
the final session summary), and 1,159 uncounted (1,026 "1, 8", 92 "4, 8", 41 "2, 8"); it has no
error lines. Every counted sample is "4, 8", so no violation and no idle-to-load ramp exception
was needed. <!-- derived: session summaries; link_samples lists in the 248 run records; data/bench/cache/step2-series/s2-measured/link.csv -->

## Watchdog events

No watchdog trigger fired in any session. The seven sessions stopped with reasons
`infra-errors` (twice), `interim`, `stop-request`, `none` (the E-083 crash), `escalate-config`
(the leftover directory refusal) and `complete`; none stopped on a watchdog condition.
<!-- derived: reason lines in the seven session summaries; E-083 session logs -->

## CPU use outside the runs (D34)

Each run record carries the mean and 95th percentile of CPU use by processes outside the run,
sampled every 30 seconds. Across the 248 records the mean ranges from 0.03% to 6.46% (median <!-- derived: cpu_outside_run -->
0.42%) and the 95th percentile is at most 7.07%; no run's mean exceeds the 25% exploratory <!-- derived: cpu_outside_run -->
threshold. The session-start quiet check read 0.07%, 0.06%, 0.15%, 0.06%, 0.10%, 0.03% and 0.03% <!-- derived: quiet.mean -->
over 60 seconds, far below the 50% refusal line. <!-- derived: cpu_outside_run in the 248 run records; quiet.mean in the seven step2-sessions/s2-measured-*-start.json files -->

## Per-session resources (CPU, VRAM, page faults, Sunshine)

| session (UTC start) | min free VRAM (MiB) | major page faults (sum) | CPU outside mean range | CPU p95 max | quiet check | Sunshine |
|---|---|---|---|---|---|---|
| 2026-12-13 11:02:09 | 585.0 | 1,005,499 | 0.18% to 0.19% | 0.72% | 0.07% | running, no UDP, not on GPU | <!-- derived: telemetry, cpu_outside_run and sunshine in the session's start snapshot and run records -->
| 2026-12-13 18:29:20 | 583.0 | 57,303 | 0.03% to 0.14% | 0.58% | 0.06% | running, no UDP, not on GPU | <!-- derived: as the row above -->
| 2026-12-13 23:40:59 | 577.0 | 865,779 | 0.08% to 6.19% | 3.49% | 0.15% | running, no UDP, not on GPU | <!-- derived: as the row above -->
| 2026-12-14 16:45:07 | 573.0 | 1,298,324 | 0.18% to 3.56% | 6.79% | 0.06% | running, no UDP, not on GPU | <!-- derived: as the row above -->
| 2026-12-15 16:08:27 | 573.0 | 1,308,189 | 0.03% to 6.46% | 7.07% | 0.10% | running, no UDP, not on GPU | <!-- derived: as the row above -->
| 2026-12-18 08:57:30 | no runs | no runs | no runs | no runs | 0.03% | running, no UDP, not on GPU | <!-- derived: as the row above -->
| 2026-12-18 14:16:39 | 571.0 | 941,372 | 0.03% to 6.34% | 6.37% | 0.03% | running, no UDP, not on GPU | <!-- derived: as the row above -->

Across all 248 records the minimum free VRAM is 571.0 MiB, above the 256 MiB low-VRAM warning <!-- derived: telemetry in the 248 run records -->
line; major page faults total 5,476,466 (5,047,622 over the 246 counted records and 428,844 over
the 2 not-counted attempts), with a maximum of 581,055 in one run. All seven start snapshots
record Sunshine running, with no UDP socket in ports 47998 to 48010 and no Sunshine process on
the RTX card; no Sunshine warning was raised. <!-- derived: telemetry, cpu_outside_run and sunshine in the 248 run records and seven start snapshots -->

## Ornith archive

`docs/recon/step2/ornith-archive.txt` does **not** end with `ARCHIVE OK`: its last line is the
script's note `note: the archive copy is re-creatable (D16)`. The archive itself succeeded: the
archive file is at `/mnt/hdd/local-ai-model-archive/ornith/f60452672689e0040be350560267a614cc172a18/Ornith-1.5-35B-Q4_K_M.gguf`
with size 21,713,463,040 bytes, and `archive_sha256` is
`42739874cc2ccfdb8523b23fbe52e29b2a7555c8176737ca9ca0b5d59859d41f`, matching `source_sha256` and
`configs/model.toml`. A `test -e` on the original path
`/mnt/data/local-ai-research/models/Ornith-1.5-35B-Q4_K_M.gguf` returned false: the original
file is not on the SSD. <!-- derived: docs/recon/step2/ornith-archive.txt and configs/model.toml; test -e on the original file path -->

## Anything unusual

- **Segments and identity entries.** Five segments covered the series: segment 1 E-078
  (`f74cd4b..39f9d24`), segment 2 E-079 (`39f9d24..bc8d1fc`), segment 3 E-080
  (`bc8d1fc..4b9685e`, `configs/bench/step2/budget.toml`), and segment 4 E-083
  (`4b9685e..be418b8`, the decoding fix files). Identity entries are 1 (E-079,
  `effortctl_sha256`) and 2 (E-080, `effortctl_sha256` and `configs_step2_sha256`); no
  rebaseline was run under E-083 because the identity check passed. <!-- derived: status.json and reports/step2/s2-milestone.md Segments table -->
- **E-083 crash, orphaned attempt and re-run (no per-arm figures).** In the fifth session the
  runner crashed on a strict UTF-8 decode of evaluation output (byte `0xe0`) for
  `astropy__astropy-19438__E__1__a1`; the session ended `STOPPED reason=none` and wrote no record.
  That orphaned attempt is ledger lines 854 and 855, 2,717 counted seconds, with no record; its
  logs were moved aside and kept under `data/bench/cache/superseded/E-083/`. The next start was
  refused on the leftover directory (`ESCALATE reason=escalate-config`) and ran nothing. The unit
  was re-run at the start of the final session and settled with one record; the decoding fix
  (tolerant decoding of container output and unexpected attempt exceptions escalating instead of
  aborting) is segment 4 (E-083, E-084, tested under E-085), after which the series resumed and
  completed. <!-- derived: docs/decisions.md E-083/E-084/E-085, docs/recon/step2/E-083-orphan.md, data/bench/gpu-ledger-step2.jsonl lines 854-855 -->
- **Ornith archive script output.** The archive script's last line is its `note:` line, not
  `ARCHIVE OK`; the original file is no longer on the SSD (see "Ornith archive").
  <!-- derived: docs/recon/step2/ornith-archive.txt; test -e on original path -->

B11 for arm B is judged from the request bodies in the kept proxy logs under E-086 because
passthrough run records do not record the effort field (a recording gap; no record was edited):
9342 main and compaction requests in arm B all carry reasoning_effort high and no budget field,
with 0 configuration errors in either arm (docs/bench/step2/b11-proxy-check.md); the tool's B11
line is kept as printed.
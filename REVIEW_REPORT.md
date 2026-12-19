# Review T-254 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1214. The same model executed the task, so every statement
below was re-derived from the card, the committed data, the analysis and report renderers,
the decisions and my own re-run — not from the executor's chat reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-254` myself: run 2 appended to
`.workflow/acceptance/T-254.json`, commit `083d44f`, **failures: 0**.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Re-ran `uv run python -m smallbench step2 series verify s2-measured` → `VERIFY s2-measured problems=0`, exit 0; `step2 series status s2-measured` → `COMPLETE blocks=69/69 runs=248 excluded=0 counted_hours=82.92 uncounted_hours=24.91 reason=complete ... segments=5`. |
| A2 | PASS | Re-ran all seven `step2 criteria check --series s2-measured B8..B14`: B8/B9/B10/B12/B13/B14 PASS, `B11 FAIL 9340 request(s)...`. The seven lines in `docs/decisions.md` under `## Step 2 criteria, measured series` match verbatim, followed by the B14 note (E-080 / 105.0) and the E-086 note. |
| A3 | PASS (with a tool limit) | Re-ran `check_doc_numbers.py` on all three docs → exit 0 (`measured-conditions.md`: `9 numbers verified, 20 sources`; both reports: `no decimal numbers to check`, because every report number line carries a `<!-- derived: ... -->` marker which the checker skips, `tools/check_doc_numbers.py:55-56`). I therefore re-rendered both reports with `step2 report render --out-dir /tmp/rr`: the `.md` files are byte-identical to the committed reports and the `.json` files differ only in `generated_utc`; the reports do trace to the analysis files. |
| A4 | PASS | Re-ran `ledger total --counted` → `GPU_HOURS 82.92` (≤ 105.0), total 107.82, uncounted 24.91; B14 PASS confirms every uncounted kind is within its cap. |
| A5 | PASS | `grep` found `E-080` and `105` in `docs/bench/step2/measured-conditions.md:58-65` and `- Note: B14 is judged ... (105.0 GPU hours, raised from 80.0 ... E-080)` at `docs/decisions.md:2839`. |
| A6 | PASS (with F-1) | Every A6 clause re-derived: reports are byte-identical to a fresh render from `data/bench/analysis/s2-*.json`; only the time ratio and Δ are called results and all other sections say exploratory/not a result; the R21 censoring check and AFT fit are shown (`flag` is `null` in both analysis files and `report.py:563` prints a Flag line only when non-null, so no flag line appears); all 248 run records have `cap_minutes: 45.0` (including the 34 `ledger_kind: "pilot"` records, matching `scope.json`); every table carries its D24 label; excluded units table is present with `none` (0 excluded); only the two E-078 `a2` attempts and the E-083 orphan retry appear, nothing re-run beyond R17; conditions log and B14 note state the E-080 raise and 105.0 cap. Separately, the conditions log's link-summary sentence is factually wrong (F-1), and the step-2 reports omit E-080 rule 4's sentence (F-3); neither changes the A6 clauses as written. |

Re-derived beyond the mechanical items:

- `step2 report render` output matches the committed reports and analysis (only `generated_utc`
  differs in the JSONs); report hashes match the acceptance evidence (`dc80445e…`, `9c83773d…`).
- B11 arm B proxy-log check re-run with `--out-json/--out-md` into `/tmp`: outputs identical to
  the committed files except `generated_utc`; 5 tests pass; ruff and format clean; repo-wide
  ruff clean. An independent scan of all 124 arm B proxy logs found 9,342 main/compaction
  bodies, all `reasoning_effort: "high"`, 0 budget fields (the 98 `low` entries are
  `kind: "other"` title requests, outside B11's main/compaction scope). Only 3 count
  differences exist, all client-disconnected entries absent from the record
  (`psd-tools…B__0`, `psd-tools…E__0`, `spack…B__0`), confirmed by reading those logs/records.
  `effortctl.proxy._transform` returns `raw` unchanged when not active (passthrough), so the
  logged request body is what was sent upstream.
- Conditions-log aggregates re-derived from the 248 run records and ledger: per-session wall,
  GPU hours (session windows), attempts, blocks, summary cumulative counted link samples
  (180…8,969), CPU mean range 0.03–6.46% (median 0.41%), p95 max 7.07%, min free VRAM 571.0
  MiB, major page faults 5,476,466 (5,047,622 over the 246 counted records + 428,844 over the
  2 not-counted attempts), per-session VRAM/faults/CPU/quiet/Sunshine, and ledger kinds all
  match. Ornith archive: `ornith-archive.txt` ends with `note: ...` not `ARCHIVE OK`; archived
  file exists at 21,713,463,040 bytes, sha recorded matches `configs/model.toml`, original SSD
  path absent (`test -e` false). Ledger lines 854–855 are the orphan 2,717 s attempt. All
  commits named T-254 touch only `data/`, docs, analysis, tests, tool, escalations and kit
  state; no `src/`, `effortctl/`, `scripts/` or `configs/` change; run records and ledger lines
  were only appended.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MAJOR | FIX-DOC | `docs/bench/step2/measured-conditions.md:81-84`; `data/bench/runs/s2-{milestone,tierb}/*.json` `link_samples`; `data/bench/cache/step2-series/s2-measured/link.csv` | The sentence "Across the 248 run records the counted link samples total 9,720 and every one is '4, 8'" contradicts the data and the doc's own cumulative 8,969. Across the 248 run records there are 9,720 link samples in total, of which **8,741** are marked `counted: true` (all gen 4, width 8) and 979 are uncounted (865 `1, 8`, 79 `4, 8` at low power/P8, 35 `2, 8`). The series `link.csv` has 8,969 counted samples (all `4, 8`, matching the final session summary) and 1,159 uncounted (1,026 `1, 8`, 92 `4, 8`, 41 `2, 8`). Rewrite the sentence to state both totals correctly, say only that every counted sample is `4, 8` and no violation/idle-to-load exception was needed, and do not claim uncounted values are only `1, 8`/`2, 8`. Then re-run `check_doc_numbers.py` on the file. |
| F-2 | MINOR | FIX-DOC | `docs/progress-log.md:1932` (`executor model: deepseek-v4.1-flash-1017`) vs `docs/progress-log.md:1917` (`deepseek-v4.1-flash-1214`) and the review session model (same model for executor and reviewer) | Correct the T-254 progress-log entry's `executor model:` line to `deepseek-v4.1-flash-1214` (1017 is the campaign run model recorded in snapshots and records, not the task executor's line in the preceding T-254 entry). |
| F-3 | NOTE | DECIDE | `docs/decisions.md:2759` (E-080 rule 4), `reports/step2/s2-milestone.md`, `reports/step2/s2-tierb.md`, `docs/bench/step2/measured-conditions.md:62-65` | E-080 rule 4 says "Every Step 2 report and the write-up state, in one sentence each, that the counted budget was raised from 80 to 105 hours after the pilot under E-080, and why." The two rendered reports carry no such sentence; T-254's card S2 placed it in `measured-conditions.md` and required the reports left exactly as rendered (the renderer `report.py` is frozen). Decide whether the rendered reports must be changed later (report.py change/authorized segment) or whether the `measured-conditions.md` sentence plus T-224's write-up satisfies E-080 rule 4; carry the answer into T-224. |
| F-4 | NOTE | FIX-CODE | `tools/step2_b11_proxy_check.py:179-186,309` | `sha256_mismatches` is recorded and printed but never appended to `failures`, so `passed` (and exit code) stays True on a proxy-log hash mismatch. E-086 rule 3 does not list hash mismatch as a failure condition and this run has 0 mismatches, so the T-254 result is unaffected; if the tool is reused as a gate, add mismatches to `failures`. |

## Task verdict

changes-requested

## What I did not verify

- No GPU work was run or needed: the series was already `COMPLETE` and no gpu/exclusive-machine
  task was in progress; I did not re-measure anything (and the card forbade re-runs).
- I did not recompute the sha256 of the 21 GB Ornith archive file or re-hash every proxy log
  byte-by-byte myself beyond the tool's check and sample reads; I relied on the recorded
  hashes matching `configs/model.toml` and the run records' `proxy_log_sha256` (tool reported
  0 mismatches).
- I did not run the full non-GPU pytest suite or the effortctl suite (only the 5 new B11
  tests and repo-wide ruff check); no `src/`, `effortctl/`, `scripts/` or `configs/` files
  changed in T-254 commits.
- I did not read all 248 run records or all 248 proxy logs entry by entry; I used
  `series verify`, re-rendered analysis/reports, an independent arm B body scan, and targeted
  reads of the three allowed count-difference attempts.
- I did not verify the watchdog "no trigger" claim from raw session logs (located only as
  summary/status files; old `/tmp` session logs are gone); I relied on the summaries and
  `status.json`.
- I did not re-derive E-078's reclassification decision or E-086's escalation provenance
  except from `docs/decisions.md`; I did re-check the resulting reports/records.
- `check_doc_numbers.py` does not check report numbers (every line is derived-marked); report
  tracing was verified structurally by byte-identical re-render instead.
- I did not audit the other per-run exploratory metrics beyond the aggregates listed above,
  nor T-224's future write-up.
- `.workflow/acceptance/T-254.json` gained run 2 from `wf.sh accept`; `review-verdict` will
  archive this report and touch kit state.
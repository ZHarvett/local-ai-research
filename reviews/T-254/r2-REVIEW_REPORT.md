# Review T-254 (cycle 2)

## Model

Running as: deepseek-v4.1-flash-1214. The same model executed the task, so every statement
below was re-derived from the card, the committed data, the analysis and report renderers,
the decisions and my own re-runs — not from the executor's chat reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-254` myself: run 4 appended to
`.workflow/acceptance/T-254.json`, commit `969945e` tree plus kit state, **failures: 0**.
(The card's acceptance commands and evidence are unchanged from cycle 1; the only T-254 file
changed since cycle 1 accept is `docs/bench/step2/measured-conditions.md`'s link paragraph.)

| item | verdict | note |
|---|---|---|
| A1 | PASS | Re-ran `uv run python -m smallbench step2 series verify s2-measured` via `wf.sh accept` → exit 0; series still `COMPLETE blocks=69/69 runs=248 excluded=0 counted_hours=82.92 uncounted_hours=24.91`. |
| A2 | PASS | All seven `B8..B14` lines present in `docs/decisions.md` under the measured-series heading (B11 kept as printed `FAIL`, with E-086 note after B14 note); unchanged since cycle 1. |
| A3 | PASS | `wf.sh accept` re-ran `tools/check_doc_numbers.py` on both rendered reports and `measured-conditions.md` → exit 0; `measured-conditions.md`: `9 numbers verified, 20 sources`. The tightened link paragraph ends with a `derived:` marker, and its integers were re-derived directly (below). |
| A4 | PASS | `ledger total --counted` ≤ 105.0 (82.92 GPU hours) as re-run by accept; no ledger change since cycle 1. |
| A5 | PASS | `grep` checks for `E-080`, `105` and `- Note:.*E-080` pass; unchanged since cycle 1. |
| A6 | PASS | All clause items re-derived in cycle 1 and unchanged: reports and analysis hashes are identical to the recorded evidence (`dc80445e…`, `9c83773d…`, `c3266918…`); no changes to `reports/step2/` or `data/bench/analysis/` after cycle 1. The edited link paragraph now states only verified data (below). |

## Cycle-1 findings re-checked

| id | status | re-derivation |
|---|---|---|
| F-1 | FIXED | Recomputed both totals independently from raw data and code (`parse_link_sample` rule: `power >= 50.0` or pstate P0/P1). 248 run records: 9,720 samples — 8,741 counted (all `4, 8`), 979 uncounted (865 `1, 8`, 79 `4, 8`, 35 `2, 8`). `data/bench/cache/step2-series/s2-measured/link.csv`: 10,128 lines — 8,969 counted (all `4, 8`), 1,159 uncounted (1,026 `1, 8`, 92 `4, 8`, 41 `2, 8`), zero lines not matching `^\S+\t[124], 8`. Every number in the rewritten paragraph matches; the false "counted total 9,720 / uncounted only 1,8 or 2,8" sentence is gone. |
| F-2 | FIXED | `docs/progress-log.md:1932` now reads `executor model: deepseek-v4.1-flash-1214`, matching the T-254 entry's own model line at `docs/progress-log.md:1917`; the remaining `1017` lines (1879, 1908) belong to earlier E-081/E-082/T-255 entries, not T-254. |
| F-3 | DECIDED (E-087) | E-087 amends E-080 rule 4 explicitly, keeps the rendered reports untouched, leaves nothing to change under T-254, and binds T-224's S1/S2. Consistent with the cycle-2 diff: no report, analysis or renderer change after the decision. |
| F-4 | FIXED | `tools/step2_b11_proxy_check.py:179-186` now appends a `proxy_log_sha256` entry to `failures` on mismatch; new test `test_proxy_log_sha256_mismatch_fails` added. Re-ran `uv run pytest -q tests/bench/test_step2_b11_proxy_check.py` → `6 passed`; `ruff check` → `All checks passed!`; `ruff format --check` → `2 files already formatted`. Re-ran the tool into `/tmp`: summary unchanged (`PASS attempts=248 arm_b_requests=9342 arm_b_failures=0 config_errors=0 allowed_diffs=3 unexplained_diffs=0 sha256_mismatches=0`), regenerated JSON is identical to `data/bench/analysis/s2-b11-proxy.json` apart from `generated_utc`, regenerated markdown identical apart from the Generated timestamp line. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|

No open findings.

## Task verdict

accepted

## What I did not verify

- No GPU work was run or needed; the series was already `COMPLETE` and no re-measurement was
  permitted or done.
- I did not re-run the full non-GPU pytest suite; I ran the 6 B11 proxy-check tests and the
  acceptance commands, and linted the two changed files. No `src/`, `effortctl/`, `scripts/`
  or `configs/` files changed since cycle 1.
- I did not re-render the two reports again in cycle 2 (they are byte-identical to the hashes
  verified in cycle 1 and untouched since); I re-verified their SHA-256 through `wf.sh accept`.
- I did not re-hash the 21 GB Ornith archive or every proxy-log byte; the tool's 248-attempt
  check reported 0 sha256 mismatches and the committed outputs reproduce.
- I did not audit the other exploratory metrics beyond the link totals and B11 checker outputs
  changed in cycle 2.
- `review-open` was already performed for cycle 2 in commit `2d8b54c` (state
  `review_cycles.T-254 = 2`, status `in-review`); I did not call it again since it requires
  status `done`.
- `.workflow/acceptance/T-254.json` gained run 4 from `wf.sh accept`; `review-verdict` will
  archive this report and touch kit state.
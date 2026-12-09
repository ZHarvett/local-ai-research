# Review T-211 (cycle 2)

## Model

deepseek-v4.1-flash-1017 (the same model line the config records for executor and reviewer).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-211` myself (run 4, failures 0). All items are light
CPU work; T-213 (lane 1, GPU scouting) is in progress but T-211 has no heavy item, so nothing
was DEFERRED and no GPU state was touched. `wf.sh review-open T-211` correctly refused with
"in-review": cycle 2 had already been opened by `/address-review` after the MAJOR fixes
(state event `review-opened`, seq 1140).

| item | verdict | note |
|---|---|---|
| A1 `pytest -q <four new files> tests/bench -m "not gpu and not docker"` | PASS | `wf.sh accept` A1 PASS; run directly: `493 passed, 3 deselected in 26.61s`. The four new files alone: `50 passed in 2.14s`. |
| A2 `ruff check`, `ruff format --check`, `git diff --quiet step-1-final -- <Step 1 tests>` | PASS | `All checks passed!`; `118 files already formatted`; the Step 1 test-file diff exits 0 (no existing test changed). |
| A3 `step2 render-check` | PASS | `RENDER-CHECK identical ignored=1`, matches the card's regex. |
| A4 `check_doc_numbers statistics.md` + frozen paths clean | PASS | `check_doc_numbers: docs/bench/step2/statistics.md: 5 numbers verified, 13 sources`; `git status --porcelain -- pyproject.toml uv.lock src/smallpc` empty. (The `step-1-final` diff on `uv.lock` is T-207's, not this task's; `git diff` of T-211's commits has neither file.) |
| A5 pilot-analyze/criteria/devcheck `--help` | PASS | `series` in pilot-analyze usage; `B11` in criteria help; devcheck help exits 0. |
| A6 manual (R9/R18/R20/R21/R25/R26/R34/D32 word for word; blindness; only ratio+Δ results; realistic fixtures; no new dependency; Step 1 unchanged; every item tested) | PASS | Every cycle-1 finding is fixed and re-derived (below). The reversal is gone in both doc and report, the rendered reports now pass the real `check_doc_numbers.py`, B9 rejects missing checks, reduced scope is applied, B12's E flag, bare `PASS`, the R9 infra/extras tables and the 80% pause test are present. |

## Findings

No BLOCKER, MAJOR or MINOR findings remain. The eight cycle-1 findings were checked one by
one, against the code and by execution:

| cycle-1 id | state | evidence |
|---|---|---|
| F-1 MAJOR | fixed | `docs/bench/step2/statistics.md:33-36` labels the time ratio primary and Δ the guard; `src/smallbench/step2/report.py:404,419` render `## Primary: agent-time ratio E / B` and `## Guard: Δ`; test asserts both and that the old `### Secondary:` heading is gone (`tests/bench/test_step2_report.py:315-317`). |
| F-2 MAJOR | fixed | Every numeric report line carries `<!-- derived: data/bench/analysis/<campaign>.json -->`. I rendered both fixture reports and ran the real tool: both exit 0 (no unmarked decimal remains). Regression test runs the tool on both rendered reports (`tests/bench/test_step2_report.py:839`). |
| F-3 MAJOR | fixed | `criteria.py:36-42` now requires a present, explicitly-true value; `check_b9` requires every letter in `abcdefg`/`abcdefghi` (`criteria.py:107,116`), so `{}` and a missing key both fail. Test `tests/bench/test_step2_report.py:399`. |
| F-4 MAJOR | fixed | `report.py:262-266` filters the campaign's records to `scope-reduced.json`'s blocks (same per-campaign shape as `series.in_scope_blocks`) and names the decision in the report. Test `tests/bench/test_step2_report.py:769` asserts 3 included tasks and `E-099` in the text. |
| F-5 MINOR | fixed | Report prints a bold B12 flag when arm E is outside 20-80% (`report.py` B12 block) and `check_b12` adds the E note (`criteria.py:206-215`). Test `tests/bench/test_step2_report.py:790`. |
| F-6 MINOR | fixed | `cli_analysis.py:95-99` prints exactly `B<n> PASS` on success and `B<n> FAIL <reason>` otherwise. |
| F-7 MINOR | fixed | New "Infrastructure-error attempts" (count, server seconds, by kind) and "R9 extras" (turns, new/gen tok per turn, prefill/gen ms, cache reuse, max context/near-65536, VRAM/paging, cap hits) sections, mirroring Step 1's renderer; the record fields exist (`record.py`, `run/unit.py:telemetry_summary`). Test `tests/bench/test_step2_report.py:808`. |
| F-8 MINOR | fixed | `test_pause_quality_gate_above_80_percent` (`tests/bench/test_step2_pilot.py:150`) asserts the upper bound pauses with `quality-gate`. |

Two non-blocking notes (not findings, no action required this cycle):

- `docs/bench/step2/statistics.md:39` reads "if `R_B > 0` and `R_B > 0` in at least 99% of the
  bootstrap resamples"; the intended reading is the point estimate positive plus the resampled
  positive fraction ≥ 99%, which is what `stats.py` implements. Terse, not contradictory.
- `data/bench/analysis/s2-pilot.json` still carries additive context keys beyond D35
  (`pilot.py` result dict). This was the cycle-1 judgement call, is documented as
  consumer-ignored, and is unchanged; D35's listed keys are all present.

## Task verdict

accepted

## What I did not verify

- No real campaign, pilot or dev data exists yet. The report, pilot, shares, devcheck and
  criteria paths were exercised through the test fixtures; I rendered both fixture reports and
  ran the real `check_doc_numbers.py` on them, but did not render real campaign files.
- Did not run a real llama-server. The request/record field names used by the report and shares
  (`prompt_n`, `cache_n`, `t_first_reasoning_delta`, `dsh_usages.inputTokens`, telemetry keys)
  were checked against `src/smallbench/step2/record.py`, `run.py` and `run/unit.py`, not
  observed on a live run.
- Did not stress the EM fit on campaign-sized data beyond the committed 200-replication
  recovery test; the 10,000-resample bootstrap was exercised only at the reduced resample
  counts the tests pass in.
- T-213 (lane 1, GPU) is in progress. It has no bearing on T-211's CPU-only acceptance, and I
  did not inspect it or its lane merge.
- Did not verify T-220's future admission-record key names against B9 beyond the fixture
  convention (`checks[c] = {"pass": true}` for a-g / a-i); T-220 writes those records.
- Did not read the executor's reasoning (by design, and it was not available).
- Did not reconstruct the earlier missing-acceptance-record history; I only confirmed the
  record is now committed (bookkeeping commits `09c0509`, `80a789b`) and that my `wf.sh accept`
  run 4 appended to it.
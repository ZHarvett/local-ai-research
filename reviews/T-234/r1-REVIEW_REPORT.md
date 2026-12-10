# Review T-234 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1017.

Transcribed verbatim by the driver from the reviewer session's output: the headless session
completed the analysis but its `Write` tool was refused by the harness ("requested permissions
… you haven't granted it yet"), so it could not write this file itself.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-234` in the lane-2 worktree: run 2, `git_commit c40d28c…`,
0 failures. It matches the executor's run: A1 27.2 s vs 27.1 s, same 693-byte output; the hash
differs only because pytest prints its own elapsed time.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `tests/test_step2_runlog.py` + `tests/bench -m "not gpu and not docker"` → exit 0; 499 passed, 3 deselected. (First attempt stalled >11 min with 4 s CPU; stopped it and re-ran; the same suite in the main checkout passed in 26.66 s.) |
| A2 | PASS | ruff check/format and the `step-1-final` test diff → exit 0; no Step 1 test changed. |
| A3 | PASS | `data/bench/runs` clean; progress log names T-234/replacement under E-045/stray stub record. |
| A4 | PASS | Judgement re-derived: naming wired in `run.py:328-333` and `series.py:1413-1419`; old-name fallback in `step2-health.py:184-208` and `record.py:98-106`; launcher refusal unchanged at `launch-server-step2.sh:123`; the three S2 scenarios are tested. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | NOTE | FIX-DOC | `docs/bench/step2/run-protocol.md:22-25`, `record.py:98-106` | `record.find_server_run_dir` has no production caller (only its test); the health check is the one real reader and mirrors it because it must stay stdlib-only. The doc's "other readers fall back" slightly overstates. Cheapest: say "the health check falls back", or delete the helper. Not blocking. |
| F-2 | NOTE | FIX-CODE | `tests/test_step2_runlog.py:16-34`, `run.py:328-333`, `series.py:1413-1419` | Tests cover the helper and launcher refusal but not the wiring: the fake server ignores `run_id`, so a regression passing an old-style id would not fail. Optional: record `run_id` in the fake and assert the campaign. Not blocking. |

No BLOCKER or MAJOR finding.

## Task verdict

accepted

## What I did not verify

- The stall's root cause (not reproduced; outside the diff).
- The 3 GPU/docker-deselected tests.
- A live llama-server.
- The fallback against a real on-disk pre-T-234 directory (unit test and code reading only).
- E-045's own execution beyond its decision record and commit `e3c353b`.
- No merge-lanes or lane bookkeeping.
- The run-2 acceptance record I produced is uncommitted in the lane-2 worktree.
# Review T-124 (cycle 1)

## Model

deepseek-v4.1-flash-1017 — the same model configured for executor and reviewer
(`.workflow/config.toml: model_note`); reviewed adversarially by re-deriving the evidence.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-124` myself (run 2, HEAD `f31cd4c`, 0 failures) and
transferred the results to the task's recorded run only after checking that the working-tree
files hash to the acceptance evidence (unit.py `04e3974405fa`, test_run.py `784734e86647`).

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest tests/bench/test_run.py -m "not gpu" -q` → `41 passed in 1.26s`, exit 0. Re-ran independently, same result. |
| A2 | PASS | `uv run ruff check src/smallbench/run/unit.py tests/bench/test_run.py` → `All checks passed!`, exit 0. |
| A3 | PASS | `latest_records` is imported at unit.py:31 and used in `load_run_task` at unit.py:170. |
| A4 | PASS | Loader uses `latest_records`; the four fixture tests exist (test_run.py:810, 817, 822, 830) and pass. `git diff --stat 2d8f637^..2d8f637 -- src/ configs/` shows only `src/smallbench/run/unit.py | 6 ++++--` (one import line, the `rec` lookup), so nothing else in unit.py changed. |

Diff substance: `rec` now comes from `latest_records(read_records())`, and `latest_records`
keeps the last (append-only) row per `task` (src/smallbench/admit/job.py:59-61). Cases (i) and
(iv) would return the rejected/older row under the pre-fix one-liner, so those two tests are
meaningful, not tautological.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | NOTE | FIX-DOC | docs/bench/pilot-conditions.md:95 | The doc asserts the 28 measured blocks are unaffected and cites E-032 rule 4a but does not record the rule 4a check itself. I re-derived it: no measured task has more than one admission record (the 7 first-rejected/newest-admitted tasks are plan positions 28-32, of which 5 are in the 43-task scope, and 52-53, out of scope; none is in the measured set), so the claim holds. Optionally append that result; not required for acceptance. |
| F-2 | NOTE | DECIDE | data/bench/runs/milestone/status.json:4,6 | Outside this card's `files_write`: E-032 rules 2c/3 are still outstanding — `first_commit` is `1f50661e` (working tree, from the 2026-11-28 night, is `status: RUNNING`, uncommitted) instead of the T-124 commit `2d8f637`, and the stale RUNNING status is not reset. R14 will refuse T-115's next night until the scripted edits of rules 2c/3 are applied. Decide who applies them before the next night. |

## Task verdict

accepted

## What I did not verify

- Only `tests/bench/test_run.py` was re-run (as the card specifies); the rest of the bench
  suite (`uv run pytest -m "not gpu"`) was not.
- I did not execute the four new tests against the pre-fix loader to prove them failing; that
  two of them distinguish old from new is reasoned from the diff, not observed.
- I did not re-derive the 28 "already run" blocks from their run records or the GPU ledger;
  I checked the narrower factual claim that no measured task has more than one admission row.
- I did not verify E-032 rules 3, 4b or 4c, and did not inspect the executor's chat reasoning.
- No GPU or exclusive-machine work ran; the task is light and none was needed.
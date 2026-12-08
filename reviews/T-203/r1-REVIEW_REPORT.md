# Review T-203 (cycle 1)

## Model

deepseek-v4.1-flash-1017 — the same model configured for executor and reviewer
(`.workflow/config.toml: model_note`); reviewed adversarially from the lane-2 worktree at HEAD
`baa56b9` (T-203's own commits are `385ff4d` to `60b8c58`), re-deriving the acceptance from the
pre-fix commit, a fresh temporary export, the committed tests and the recon, without the
executor's chat reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-203` myself at `baa56b9` (run 4 of the lane record): 6 items,
0 failures, evidence files unchanged from the first record (recon `98e60a0fdd2a`, tests
`d8b338d1675f`). T-202 is marked in-progress with `resources: gpu`, but its claim pid 12405 is
not alive, no llama-server is running and no machine lock exists, so no heavy work was in
progress; T-203 has no gpu/exclusive acceptance item in any case. Nothing was DEFERRED.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest -q tests/test_wf_step2_fixes.py tests/test_wf_step1_fixes.py` → `47 passed in 6.17s`; `uv run pytest -q workflow-kit/tests` → `116 passed in 23.31s`, exit 0. Matches the recon's S5 counts. |
| A2 | PASS | `source docs/recon/commands.env && eval "$CI_CMD"` → exit 0 (`uv sync --frozen`, `ruff check`, `ruff format --check`, `pytest -m "not gpu"`, `shellcheck scripts/*.sh`). The kit records only the output hash, not the count; the suite's own summary was not captured in the record. |
| A3 | PASS | `shellcheck scripts/wf.sh scripts/wf-loop.sh scripts/wf-escalate.sh scripts/wf-decision.sh scripts/wf-plan-import.sh scripts/wf-guard.sh`; `ruff check scripts/_wf.py tests/test_wf_step2_fixes.py`; `ruff format --check tests/test_wf_step2_fixes.py` → `All checks passed!`, `1 file already formatted`, exit 0. |
| A4 | PASS | The mirror loop exits 0. Note what it does not cover: it only compares a kit copy that was byte-identical to `scripts/<f>` at the start hash, so `scripts/_wf.py` (already different at start) and `scripts/wf-loop.sh` (no kit copy) are outside the check. I compared the changed functions directly instead — see the note below. |
| A5 | PASS | `plan-added-kept`, `step-reset` and `unblock-to-todo` are present in both expected files, and the recon is non-empty. I also re-read every cited pre-fix line number against `d5bbabb:scripts/_wf.py` and `d5bbabb:scripts/wf-loop.sh`; the citations in the recon match the actual pre-fix code. |
| A6 | PASS | Judgement re-derived below. The one literal exception is fix 5, disclosed in the recon and recorded as F-1. |

### A4/A6 evidence (re-derived, not copied)

- **Pre-fix reproduction.** Exported `385ff4d` (the S1 commit: tests written, no fixes) with
  `git archive` to a fresh `/tmp` directory and ran `uv run pytest -q tests/test_wf_step2_fixes.py`
  → `14 failed, 5 passed in 2.21s`, exactly the recon's `14 failed, 5 passed`. The 14 failures
  include the primary test for fixes 1–4, 6–8, 9, 10 and three of the four fix-11 cases. Post-fix
  the same file is `19 passed` (also inside A1's 47). Each fix the task makes therefore has a test
  that failed before it.
- **Fix 5 is not a T-203 fix.** Both fix-5 tests are among the five that pass at `385ff4d`: T-102
  (commit `094f073`) already made the loop select the last outstanding `/review` and
  `/address-review`; `docs/recon/T-102-kit-fixes.md:42-74` has the recorded pre-fix failures for
  the same cases. T-203 adds regression coverage and no code. The recon says this explicitly.
- **Fixes 9 and 10 are present, not deferred**, each with a test that fails pre-fix
  (`test_taskless_decision_records_note`, `test_review_verdict_commits_its_archive`).
- **Kit mirror.** `workflow-kit/scripts/_wf.py` carries the changes. Comparing the changed
  functions between the two copies: `_amend_state`, `_registered_worktrees`, `_empty_dir`,
  `cmd_step_reset`, `cmd_unblock_to_todo`, `append_event_note` and `cmd_supersede` are identical;
  `ensure_lane_worktree` differs only by the pre-existing T-022 stale-worktree auto-merge block,
  and `cmd_review_verdict` only by the pre-existing `blocked_from` extra. The E-041 logic and the
  review-archive commit are present in both.
- **Files changed.** `git log --name-only d5bbabb..60b8c58` lists exactly the card's
  `files_write` paths plus `.workflow/lanes/2.json` and `.workflow/acceptance/T-203.json` — the
  kit-written bookkeeping that `start`/`step-done`/`done`/`accept` produce and that S5 requires to
  be committed. `docs/decisions.md` and `PROGRESS.md` appear in a `start..HEAD` diff only because
  the lane merged main (`baa56b9`); T-203's own commits do not touch them.
- **Transitions and live state.** `TRANSITIONS` is unchanged. The two new commands write the
  status/step list directly, like `restore-status`, and are documented as outside `TRANSITIONS`.
  No `plan-import`, `merge-lanes` or other state-changing command ran against the live state; the
  lane's own claim/start/step-done/done events are the only state changes. `scripts/wf-guard.sh`
  passes at HEAD.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | NOTE | FIX-DOC | `docs/recon/T-203-kit-fixes.md` ("Problem 5"); pre-fix run above; T-102 recon `42-74` | Fix 5 needed no code and its two tests pass at the pre-fix hash, so A6's "each with a test that failed before the fix" is met by the fixes T-203 makes (1–4, 6–11) and by regression coverage for fix 5. The recon already states this; no further change is required. Flagged so the planning chat reads the exception rather than assuming a silent gap. |
| F-2 | NOTE | FIX-CODE | `scripts/_wf.py:620-637`; `_wf.py:229` (`in_main`) | The executor-model shape check sits inside `if in_main(repo)`, so `wf-guard.sh` run from a lane worktree skips it. The file is repo-tracked and the main checkout's guard is the check of record, so this is an optional follow-up (move the check outside the block) and not required for this card. |

## Task verdict

accepted

## What I did not verify

- I did not read or request the executor's chat reasoning; all checks above are from the tree,
  the test run and the recon.
- I did not re-run the fix-5 tests against a pre-T-102 tree; I relied on `094f073`'s presence and
  T-102's recorded pre-fix failures, plus the fact that the tests pass at T-203's pre-fix hash.
- I did not re-count the full CI pytest summary: A2's kit record keeps only the output hash, and
  I did not wait for a separate full-suite count before writing this report. A2's exit 0 and the
  targeted re-runs are the evidence I used.
- I did not exercise fix 11 against a real root-owned or stale directory, only the temporary-repo
  fixture; I did not test case d (registered but missing) at all.
- I did not run `plan-import`, `merge-lanes` or the new commands against the live state; all
  command tests use temporary repositories.
- I did not verify the provenance of DECISION E-041: its recorded timestamp (18:33Z) is after the
  lane implemented fix 11, and the recon calls it out-of-band. I verified that its text authorises
  fix 11 and that the implementation matches its rule.
- I did not inspect the `.claude/commands/` files (listed in `files_write` but unchanged) or
  GitHub CI.
- The lane worktree is dirty from acceptance/CI side effects (`data/bench/images/index.json`
  modified; several untracked `data/bench/runs/stub/` records), including from this review's own
  accept re-run. None of that is committed by T-203 and none of it is task code; I did not
  attribute which run produced which record.
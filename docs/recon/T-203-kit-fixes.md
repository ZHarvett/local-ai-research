# T-203 — Kit fixes queued after Step 1: recon and evidence

<!-- sources: scripts/_wf.py, scripts/wf-loop.sh, scripts/wf-guard.sh, tests/test_wf_step2_fixes.py, docs/recon/step-0-closeout.md, docs/decisions.md -->

Start hash: `docs/recon/T-203-start.txt` (re-read from the worktree tree; all line
numbers below were re-read from the current code at that hash, not taken from
older documents). Every test lives in `tests/test_wf_step2_fixes.py` and runs on
throwaway repositories and state copies in `tmp_path` (`WF_REPO`, `WF_LOOP_*`
overrides); none touches the live `.workflow/` state or the real machine lock.
The fixture environment carries E-039's dummy git identity
(`wf-test` / `wf-test@example.invalid`), never Zack's.

Fix 11 is authorised by DECISION E-041 (out of band: it has no state
escalation and is not recorded with `wf-decision.sh`); it is checked against
E-041's rule, not against the card's list of ten.

## Problem 1 — `plan-import --amend` deletes added cards missing from PLAN.md (E-030)

Evidence: `scripts/_wf.py:1309-1312` — after processing the plan's cards, the
amend deletes **every** task not in `plan["cards"]` (`del state["tasks"][tid]`),
whatever its source. `cmd_add_task` records added cards as `source="added"`
(`scripts/_wf.py:2331-2333`), while a card that came from PLAN.md is recorded as
`source="plan"` (`scripts/_wf.py:1334`). So a card added with `add-task` and not
folded into the new PLAN.md is silently removed.

Failing test: `test_amend_keeps_added_card_missing_from_plan` — add T-090 with
`add-task`, amend PLAN.md (version line only): the task is gone and no
`plan-added-kept` event exists.
Behaviour tests: `test_amend_drop_flag_removes_added_card` (the new repeatable
`--drop T-NNN` removes it) and `test_amend_refuses_drop_of_plan_card`
(`--drop` may not name a card present in PLAN.md).

## Problem 2 — an added card keeps its stale hash/source from PLAN-ADDED.md (E-031)

Evidence: `scripts/_wf.py:1279-1280` — when a card present in PLAN.md hashes the
same as the stored record, the amend `continue`s without touching
`card_sha256` or `source`. For a card added with `add-task` both were computed
from PLAN-ADDED.md (`scripts/_wf.py:2331`). `card_of_task` then prefers
PLAN-ADDED.md for `source="added"` (`scripts/_wf.py:1568-1586`), so a
PLAN-ADDED.md re-issue shadows the authoritative PLAN.md text even though
PLAN.md is the approved plan.

Failing test: `test_amend_takes_hash_and_source_from_plan` — add T-090, fold the
same card into PLAN.md, amend, then re-issue T-090's step text in PLAN-ADDED.md:
`card_steps` must still return PLAN.md's step (before the fix it returns the
PLAN-ADDED.md text, and `source` stays `added`). The test also asserts the
stored hash and source after the amend.

## Problem 3 — blocked-decision cannot return to todo (E-030)

Evidence: `scripts/_wf.py:131-141` — `TRANSITIONS["blocked-decision"]` lists
`ready`, `claimed`, `in-progress`, `awaiting-gate`, `done`, `in-review`,
`changes-requested`, `superseded`, `cancelled`, but **not** `todo`. `cmd_unblock`
(`scripts/_wf.py:2091-2119`) only restores `blocked_from` (an active/review
status), and its fallback to `todo` would call `mutate` with an illegal
transition (`scripts/_wf.py:2107-2111`). There is no command that moves a
blocked task to todo with the decision recorded.

Failing test: `test_unblock_to_todo_moves_and_names_decision` — argument parsing
fails today (`invalid choice: 'unblock-to-todo'`).

## Problem 4 — no step-reset command (E-026)

Evidence: `scripts/_wf.py:1643-1668` — `cmd_step_done` only appends a step;
nothing removes steps from `steps_done`. `build_parser` (`scripts/_wf.py:2666-2848`)
has no reset subcommand. The only reset is `plan-import --reset`, which resets a
whole task through an amend of PLAN.md, not the recorded steps of an in-progress
task.

Failing test: `test_step_reset_removes_named_step_and_later` — argument parsing
fails today (`invalid choice: 'step-reset'`).

## Problem 5 — wf-loop and the last review cycle

Evidence: `scripts/wf-loop.sh:296-335`. The selector already implements T-102
fix 2 (`last_cycle_outstanding`): `address` accepts a changes-requested task
with `cycles < max_cycles` **or** a last cycle whose verdict is recorded and no
disposition is (`scripts/wf-loop.sh:331`); `inflight` accepts an in-review task
with a last cycle whose `review-opened` has no verdict
(`scripts/wf-loop.sh:332`, `319-328`); `exhausted` only fires when that one
session already happened (`scripts/wf-loop.sh:335`). This was fixed by T-102
(commit `094f073`), whose recorded pre-fix failures are in
`docs/recon/T-102-kit-fixes.md` ("Problem 2 — the last review cycle is never
finished", with `test_last_cycle_in_review_gets_its_review` and
`test_last_cycle_changes_requested_gets_its_address`). No T-203 code change is
needed; the new regression test below passes at the start hash too.

Test: `test_loop_finishes_the_last_review_cycle` — in-review at `cycles=2` with
its `review-opened` event gets `/review`; changes-requested at `cycles=2` with
its verdict and no dispositions gets `/address-review`.

## Problem 6 — the stranded-task scan takes the lowest id first

Evidence: `scripts/wf-loop.sh:384-413` — `stranded = sorted(...)` then
`tid = stranded[0]`; only that one task is checked for an orphaned, redo-safe
resume condition. If the lowest id is claimed or its next step is not redo-safe,
the loop stops even though a later stranded task could be resumed safely.

Failing test: `test_stranded_scan_prefers_redo_safe` — T-001 claimed and T-005
in-progress with a redo-safe first step: the loop stops with no session instead
of resuming T-005.

## Problem 7 — no shape check on docs/recon/executor-model.txt (E-025)

Evidence: `scripts/wf-guard.sh` delegates to `wf.sh guard`, i.e. `guard()` at
`scripts/_wf.py:597-669`. The guard checks the PLAN.md hash, state checksums,
PROGRESS.md, lane files and locks; it never reads
`docs/recon/executor-model.txt`. E-025 rule 3 requires exactly one line, no
`=`, no spaces at either end.

Failing test: `test_guard_rejects_bad_executor_model` — a two-line file (then a
file with `=` and one with a trailing space) yields `guard: OK` (exit 0) today.
Regression test: `test_guard_accepts_valid_executor_model` passes before and
after.

## Problem 8 — supersede does not re-point dependents (E-030)

Evidence: `scripts/_wf.py:2349-2366` — `cmd_supersede` records
`superseded_by=args.by` and mutates the replaced task; it never edits any other
task's `depends_on`. E-026/E-030 require the replacement to satisfy the old
dependents.

Failing test: `test_supersede_repoints_dependents` — add T-090, supersede T-002
`--by T-090`: T-004 still depends on T-002 (a superseded task that can never be
accepted) and no `dependency-repointed` event exists.

## Problem 9 — a task-less decision fails on its event note (E-031)

Evidence: `scripts/_wf.py:2282` — `cmd_decision` ends with
`append_event_note(repo, tid or "-", ...)`; `append_event_note`
(`scripts/_wf.py:2067-2070`) calls `find_task(repo, "-")`, which dies with
"task - is not in the state or any lane file". The decision itself is already
written, so the command exits non-zero after succeeding at its main job.

Failing test: `test_taskless_decision_records_note` — a task-less escalation's
decision writes `docs/decisions.md` but then exits 1 with "task - is not in the
state"; no note event is recorded.

## Problem 10 — review commands do not commit their own artifacts

Evidence: `scripts/_wf.py:2005-2020` — `cmd_review_verdict` archives the report
with `shutil.copyfile` into `reviews/T-xxx/rN-REVIEW_REPORT.md` and mutates the
state, but never commits the archived file (`cmd_review_open` and
`cmd_review_disposition` write no repository file of their own). Recorded as
open in `docs/recon/step-0-closeout.md` §7 item 9.

Failing test: `test_review_verdict_commits_its_archive` — after `review-verdict`,
`git log --name-only` does not list `reviews/T-001/r1-REVIEW_REPORT.md`.

## Problem 11 — ensure_lane_worktree treats an existing directory as a registered worktree (E-041)

Evidence: `scripts/_wf.py:1513-1535` — `ensure_lane_worktree` tests only
`worktree.is_dir()` (`scripts/_wf.py:1518`). An existing, non-empty, **not
registered** directory therefore skips `git worktree add` and the command goes
on to run `git rev-list` inside it (`scripts/_wf.py:1527`); the lane then works
in a stale or empty directory. The escalation cited `scripts/_wf.py:1518`; the
current code has the same test there. The fix must refuse such a path, never
clean it up (the kit never deletes anything).

Failing tests: `test_ensure_lane_worktree_registered_is_untouched` (no
`git worktree add` for a registered worktree),
`test_ensure_lane_worktree_adds_empty_dir` (an empty directory is added),
`test_ensure_lane_worktree_refuses_stale_dir` (a non-empty unregistered
directory fails with a message naming the path, leaves its contents and the
state file untouched), `test_ensure_lane_worktree_refuses_file_path` (a file at
the path is refused).

## Pre-fix run (before any fix, at the start hash plus the S1 commit)

Command: `uv run pytest -q tests/test_wf_step2_fixes.py`.
Verbatim summary line: `14 failed, 5 passed in 2.18s`. The failures reproduce
problems 1-4 and 6-11. The five passes are the two fix-5 regression tests
(already fixed by T-102), the valid-executor-model guard regression, the
registered-worktree case (case a of fix 11), and `--drop` on a plan card
(which fails today only because the flag is unrecognised; it is re-checked
after the fix).

## Step log

- S1: start hash recorded (`docs/recon/T-203-start.txt`); this document and
  `tests/test_wf_step2_fixes.py` written; pre-fix run: 14 failed, 5 passed.
- S2: fixes 1-4 in `scripts/_wf.py` (`--drop` and added-card keep, PLAN.md hash
  and source for re-issued added cards, `unblock-to-todo`, `step-reset`).
  7/7 problem tests pass; `tests/test_wf_step1_fixes.py` and
  `tests/test_wf_loop.py` still pass.
- S3: fix 6 (stranded scan prefers a resumable task, `scripts/wf-loop.sh`),
  fix 7 (guard executor-model shape, `scripts/_wf.py`), fix 8 (supersede
  re-points dependents, `scripts/_wf.py`) and E-041's fix 11
  (`ensure_lane_worktree` refuses an unregistered stale path, `scripts/_wf.py`).
  Fix 5 needed no code change (present since T-102). 8/8 S3 tests pass; the
  step1 and loop suites still pass.
- S4: fix 9 (task-less decision note, `append_event_note`) and fix 10
  (`review-verdict` commits its archived report) in `scripts/_wf.py`. Neither
  is deferred. 2/2 S4 tests pass; the whole T-203 file is 19 passed and the
  step1 and loop suites still pass.
- S5: the identical logical changes are applied to
  `workflow-kit/scripts/_wf.py` (fixes 1-4 and 7-11; `wf-loop.sh` has no kit
  copy). `docs/WORKFLOW.md` documents `--drop`, the kept added cards,
  `supersede --by` re-pointing, `unblock-to-todo`, `step-reset`, the
  executor-model guard check, the `review-verdict` archive commit and the
  lane-worktree refusal.
- S5 checks: `uv run pytest -q tests/test_wf_step2_fixes.py
  tests/test_wf_step1_fixes.py` -> 47 passed; `uv run pytest -q
  workflow-kit/tests` -> 116 passed; `uv run ruff check` and `ruff format
  --check` clean on all three changed Python files and the repo; `shellcheck
  scripts/*.sh` clean; the full `pytest -m "not gpu"` suite -> 1418 passed,
  2 deselected.

### Environment note (lane worktree tool cache)

The first full-suite run in this lane worktree failed 9 Docker/sandbox tests
because Docker created `third_party/` (and empty `node`, `node-runtime`) as
root during the bind mounts, so `mkdir third_party/harness-state` and the dsh
node runtime failed. This is a lane-worktree runtime gap, not a code change:
rule 4 keeps those large tool caches in the main checkout only. I renamed the
root-owned directory to `third_party.root-owned-E041` (nothing deleted; Zack
may remove it) and linked `third_party/node` and `third_party/node-runtime`
read-only from the main checkout; test state (`harness-state`, `npm-cache`)
stays inside the worktree. All 9 tests then passed. No tracked file changed
outside `files_write`.
The Docker tests also wrote three untracked stub records under
`data/bench/runs/stub/` and advanced `data/bench/images/index.json`'s
`last_used`; I restored that index line to HEAD and left the three untracked
records in place (nothing deleted, nothing committed from `data/`).

### Changed-line accounting

At this commit `git diff --numstat <start>..HEAD` shows the implementation as
`scripts/_wf.py` 160/3, `scripts/wf-loop.sh` 33/27, the mandated kit mirror
`workflow-kit/scripts/_wf.py` 157/3 and `docs/WORKFLOW.md` 18/2: 368 insertions
and 35 deletions including the mirror, 211 insertions without it. The test file
(483 lines) and this document are evidence, not implementation, as in T-102.
The implementation total is under the card's ~450-line limit; fix 11 is
included and is not deferred.

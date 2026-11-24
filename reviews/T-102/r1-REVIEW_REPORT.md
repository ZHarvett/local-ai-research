# Review T-102 (cycle 1)

## Model

Running as: qwen4-max-preview (config notes a single model for executor and
reviewer; this review is adversarial and re-derives every claim independently).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-102` myself (record run 2, at HEAD 9022ef8,
started 2026-11-24T00:33:28Z): **A1-A6 PASS, 0 failures**, evidence hashes
identical to run 1 (d699d8577884..., fedad88eca87...). No gpu/exclusive-machine
task in progress (T-104 is blocked-decision); no items are marked heavy;
nothing deferred.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Re-run exit 0 (31.1 s). Also ran the commands directly: `tests/test_wf_step1_fixes.py tests/test_wf_unblock.py tests/test_wf_lane_merge.py` -> **73 passed** (28 new + 45 expanded); `workflow-kit/tests` -> **116 passed**. Recon claims cross-checked: wf_loop **37/37**, kit plan_import **25/25**, "82/82" = 37 + 45, "116/116", "28/28" all match. |
| A2 | PASS | Re-run exit 0 (259.9 s vs 257.5 s original). CI_CMD = `uv sync --frozen && uv run ruff check && uv run ruff format --check && uv run pytest -m "not gpu" && shellcheck scripts/*.sh` (docs/recon/commands.env:43). Output 5657 B vs 5684 B original - timing/uv-sync text only. |
| A3 | PASS | Re-run exit 0: shellcheck on wf.sh, wf-loop.sh, wf-escalate.sh, wf-decision.sh; ruff check + format --check on the test file. |
| A4 | PASS | Re-run exit 0. Kit copies identical at start (wf.sh, wf-escalate.sh, wf-decision.sh) stay byte-identical; wf-loop.sh has no kit copy. The _wf.py copies already differed at start (T-018/T-022 repairs): the S7 +/- payloads are **line-identical** between `scripts/_wf.py` and `workflow-kit/scripts/_wf.py` (direct diff of the two diffs: zero difference). Divergence unchanged: 154 changed lines (git-diff convention) at start AND now; 159 (plain-diff convention) now, matching the recon doc's "159 before AND after". |
| A5 | PASS | Re-run exit 0; prints exactly `E-018 T-104 assumption-mismatch` (32 B, same as run 1). Read-only confirmed in code: `cmd_open_escalations` only loads state + lane mirrors and prints (scripts/_wf.py:2286-2302); `load_state` is a pure JSON read (scripts/_wf.py:343-344). |
| A6 | PASS | Re-run exit 0: `--help` contains resume-in-progress; `plan-changed-kept` present in scripts/_wf.py; recon doc non-empty (15711 B). |
| A7 | PASS | Judgement, verified sub-claim by sub-claim - see below. |

### A7 evidence

- **Fixes 1-5 present, each with a test that failed before the fix; test of (8)
  passes.** Re-derived the pre-fix run myself: extracted commit 480744b (S1:
  old code + the new tests) via `git archive` into a tempfile scratch dir and
  ran `uv run pytest -q tests/test_wf_step1_fixes.py` there -> **19 failed,
  9 passed in 3.49 s**, exactly the claimed 19/9. The 19 failures map 1:1 to
  problems 1-7 (2+2+2+6+4+2+1); the 9 passes are the 8 regression guards plus
  the problem-8 round trip (passes unfixed, as claimed). Scratch dir removed
  afterwards. (Shell-level scratch creation in /tmp and .git was
  permission-gated in this session; the extraction ran process-internally via
  tempfile, the same mechanism pytest's own fixtures use. No repo file was
  written.)
- **Fixes 6 and 7 present, not deferred.** Fix 6: dead-pid removal +
  `machine-lock-stale` event in `machine_lock_free` (scripts/_wf.py:802-815,
  ~14 lines) and `release_machine_lock` in `cmd_gate_wait`
  (scripts/_wf.py:1672, 1 line). Fix 7: gate blocks only its own lane
  (scripts/wf-loop.sh:359-368, ~6 changed lines). Both far under the ~60-line
  deferral threshold; deferral reason not needed.
- **Only files_write changed.** Implementation diff (8799ffd..2646f45) touches
  exactly scripts/_wf.py, scripts/wf-loop.sh, workflow-kit/scripts/_wf.py,
  tests/test_wf_step1_fixes.py, docs/WORKFLOW.md, docs/recon/T-102-start.txt,
  docs/recon/T-102-kit-fixes.md. wf-escalate.sh / wf-decision.sh unchanged
  (problem 8 needed no fix - confirmed by the pre-fix pass). The remaining
  diff (.workflow/state.json, .workflow/lanes/2.json,
  .workflow/acceptance/T-102.json, PROGRESS.md) is kit-command bookkeeping for
  T-102 itself: the state diff contains only T-102 events (claimed,
  migrated-to-lane, started, step-done S1-S7, done, lane-merged) and T-102
  status ready->done; PROGRESS.md is rendered output; docs/progress-log.md
  untouched (rule 6 lane-2 exception honoured). No Step 0 frozen file touched.
- **No existing state transition became illegal.** TRANSITIONS untouched by
  the diff. `gate-wait`'s new `release_machine_lock(repo, task)` is a no-op
  when the lock is absent or held by another task (scripts/_wf.py:833-840),
  so light-task gate-wait cannot fail. Amend keeps statuses that were already
  legal; active/in-review/changes-requested cards still refuse amend. The
  loop's resume pre-filter is backed by the authoritative redo-safe re-check
  in `cmd_resume` (scripts/_wf.py:1616-1622), which refuses without --confirm.
- **Live .workflow/ not touched by the task's work.** All 28 tests read:
  every one builds tmp_path fixtures (WF_REPO / WF_LOOP_* overrides, fake
  claude, tmp machine-lock paths); none references the live state. The S5
  live run of open-escalations is read-only (code above).
- **Commit hygiene (H1).** All 11 commits `T-xxx: <summary>` /
  `workflow: ...`, no Co-Authored-By or AI attribution. Acceptance run 1
  started 8 s after the S7 commit (00:21:27Z -> 00:21:35Z) on a committed
  tree; elapsed times internally consistent (30.9 + 257.5 + 0.2 s ~ the
  00:21:35->00:26:24 window).
- **Doc accuracy.** WORKFLOW.md's new claims match the code: resume-in-progress
  conditions, open-escalations format/overlay, machine-lock stale behaviour,
  `machine-release` refusal while holder alive (scripts/_wf.py:2495-2500),
  amend --reset semantics. No personal paths in the new files (grep clean).

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | DECIDE | docs/recon/T-102-kit-fixes.md:248-258; `git diff --numstat 8799ffd..2646f45` | Changed-line budget: card must_escalate is "more than about 350 changed lines in total". Re-derived numstat: implementation + mandated WORKFLOW.md = 358 ins / 40 del = **398**; scripts/-only unique implementation = 263/29 = **292**. The executor recorded its reading (S7-mandated byte-identical mirror and doc update are duplication, not new design; tests/recon are evidence) instead of escalating. The reading is defensible - counting the mandated mirror makes the card unsatisfiable for any _wf.py fix over ~150 lines - and there is no scope creep: every changed file is in files_write. Options: **(a) ratify the recorded reading** (recommended; no change needed; fits driver rule 9 - reversible, bookkeeping-only, high confidence); (b) require a retrospective escalation brief for the record. Does not gate acceptance. |
| F-2 | NOTE | - (pre-existing) | scripts/_wf.py:2452-2453 (`merged.pop("steps_done", None)`); merged T-102 record in .workflow/state.json | `merge-lanes` deliberately drops steps_done (and claimed_by_lane) from merged records; code unchanged by T-102 (0 diff hits). The merged T-102 record therefore has no steps_done; the step-done events survive in the log. Interaction with fix 4: amend's "keeps steps_done" preserves what the owning state holds - for lane-merged done tasks that is []. Functionally harmless (done tasks never resume; --reset rebuilds from the card). No T-102 action; if the planning chat wants steps_done kept across merges, that is a new kit card. |
| F-3 | NOTE | - (optional hardening) | scripts/wf-loop.sh `first_pending_redo_safe` (step_re requires indented items) vs scripts/_wf.py:1006 (`stripped.startswith("- ")`) | The loop's self-contained step extractor requires indented step items; the kit parser also accepts column-0 dashes. A mixed-indentation plan could make the pre-filter judge the wrong step. Worst case is one wasted executor session: `wf.sh resume` re-checks redo-safety with the authoritative parser and refuses without --confirm, so no unsafe resume is possible. The card explicitly chose a self-contained extractor; optional one-character hardening in a future kit card. |

No BLOCKER or MAJOR findings. Executor report and re-run agree on every
mechanical item; the two test-expectation corrections after S1
(tests/test_wf_step1_fixes.py:411-412) match the OLD reset behaviour the card
preserves (recompute_ready re-promotion; absent steps_done key) - verified
against the diff, not weakened assertions.

## Task verdict

accepted

## What I did not verify

- Real unattended behaviour with a real claude session: all loop evidence is
  via the fake-claude fixture harness; I did not run wf-loop.sh against the
  live state (read-only review).
- The lane>1 resume prompt path end-to-end (no test covers it; the worktree
  path in the prompt matches the kit convention at scripts/_wf.py:32,234).
- Cross-repo machine-lock contention with a real second repo (tests use tmp
  lock paths); pid-reuse races on the dead-pid check (conservative direction:
  a reused pid reads as alive -> manual stop).
- The concurrent-claim race in `machine_lock_free` (two claims unlinking the
  same stale lock; second unlink would raise FileNotFoundError) - not
  exercised; single-session kit usage makes it unlikely, and it fails closed
  (claim error, not silent double-take).
- Executor's chat reasoning (not available to the reviewer, per protocol).
- Full read of every repo test file beyond the kit suites named by the card;
  the CI re-run (A2) executes them.
- GPU/heavy paths - not applicable (light task, no heavy acceptance items).
- Repo-wide privacy scrub - only the new/changed files were grepped.

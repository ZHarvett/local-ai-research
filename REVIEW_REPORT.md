# Review T-126 (cycle 1)

## Model

deepseek-v4.1-flash-1017 — the same model configured for executor and reviewer
(`.workflow/config.toml: model_note`); reviewed adversarially from the committed tree at HEAD
`9398bff`, re-deriving the acceptance from `git archive` of the pre-fix commit, the no-identity
environment, the committed test files and the progress log, without the executor's reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-126` myself at HEAD `9398bff` (run 2 of the record): **0
failures**, and re-ran the full CI pytest and `scripts/release-check.sh` separately. No gpu,
exclusive-machine or campaign task was in progress (`pgrep -af 'smallbench campaign run'` found
no campaign; no GPU lock file; T-119 is in-progress but is the release/push task blocked by
E-039, not heavy), so nothing was DEFERRED.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `env -u EMAIL -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 uv run pytest -q tests/test_wf_step1_fixes.py tests/test_wf_loop.py` → `65 passed in 8.17s`, exit 0. Matches the progress log's 65. |
| A2 | PASS | Same no-identity environment, `source docs/recon/bench-commands.env && eval "$BENCH_CI_CMD"` → exit 0. The pytest step alone re-ran to `1396 passed, 5 deselected in 331.01s`; the progress log's "1396 passed, 5 deselected" matches (its 328.06s is within normal timing noise). |
| A3 | PASS | `uv run ruff check` and `uv run ruff format --check` on both changed files → clean, `2 files already formatted`, exit 0. Also covered inside A2. |
| A4 | PASS | `bash scripts/release-check.sh` → `release-check: all checks PASS` (a–k), exit 0, 46s. |
| A5 | PASS | Judgement re-derived below. The four dummy variables are present; the two named tests fail pre-fix and pass post-fix; no real name or email is added; no hand-authored file outside `files_write` changed; nothing was pushed. |

### A5 evidence (re-derived, not copied)

- **Fixture environment.** `tests/test_wf_loop.py:136-141` adds `GIT_AUTHOR_NAME=wf-test`,
  `GIT_AUTHOR_EMAIL=wf-test@example.invalid`, `GIT_COMMITTER_NAME=wf-test`,
  `GIT_COMMITTER_EMAIL=wf-test@example.invalid` to the `env` dict returned by `make_fixture`
  (after `**os.environ`, so they override any host values). `run_loop` (`tests/test_wf_loop.py:147`)
  passes that dict to `subprocess.run`, so the loop's own `git commit` uses it. Nothing in
  `scripts/` or `.github/` changed (`git show --stat 9398bff`).
- **Pre-fix failure proved.** Exported the pre-fix commit `298dff7` with `git archive` to a fresh
  `/tmp` dir and ran the two named tests under the same no-identity environment:
  `pytest -q tests/ -k "bookkeeping_churn or bookkeeping_commit_names"` → `2 failed, 1399
  deselected`, both with `wf-loop: STOP — bookkeeping commit failed`, `Author identity unknown`
  and `fatal: unable to auto-detect email address`. Post-fix the same two tests are inside the
  `65 passed` A1 run. The reproduction is real, not asserted.
- **Import fallback.** `tests/test_wf_step1_fixes.py:20-38` now tries the bare `test_wf_loop`
  import and falls back to `tests.test_wf_loop`. This is an extra change beyond E-039's four
  variables, but it is exactly DECISION E-040's rule (docs/decisions.md:2103-2113), which limits
  it to this one import and keeps T-126's acceptance commands unchanged; the progress log lists
  it. Not a same-cause fix under E-039, and not presented as one.
- **No real identity.** The only added literals are `wf-test` and `wf-test@example.invalid`. The
  pre-existing `"Zack says go"` at `tests/test_wf_step1_fixes.py:588` is a gate-message fixture and
  was not added by this task.
- **No push.** `origin/main` is at `a4723a3`; local `main` is five commits ahead (`0dcd4ce`,
  `0126cf0`, `1f2361e`, `298dff7`, `9398bff`), so T-126 did not push. The task commit message is
  `T-126: loop tests independent of the host git identity`, with no `Co-Authored-By` or AI
  attribution.
- **Outside `files_write`.** The commit also contains `.workflow/acceptance/T-126.json`,
  `.workflow/state.json` and `PROGRESS.md`. These are kit-written state (the acceptance record and
  `wf.sh done`'s own bookkeeping), disclosed in the progress log, and match how prior task commits
  (e.g. the T-115/T-125 commit `014c067`) are shaped; they are not hand-authored changes.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | NOTE | none | `git show --stat 9398bff` | The commit bundles kit-managed `.workflow/state.json`, `.workflow/acceptance/T-126.json` and `PROGRESS.md` with the three `files_write` paths. This is the established kit pattern and is disclosed in the progress log, so A5's "no file outside files_write changed" holds for hand-authored files. No change requested. |
| F-2 | NOTE | none | `tests/test_wf_step1_fixes.py:20-38`; `docs/decisions.md:2103` | The import fallback is not part of E-039 rule 2 ("nothing else changes"); it is authorised separately by E-040 and listed in the progress log. No change requested; noted so a later reader does not read it as scope creep. |
| F-3 | NOTE | none | `tests/test_wf_loop.py:136-137` | The comment says "the loop's own bookkeeping commit uses the host identity" — the pre-fix behaviour being overridden. Accurate as the reason for the override, mildly ambiguous as a description of the post-fix state. Cosmetic only. |

## Task verdict

accepted

All four mechanical acceptance commands pass on an independent re-run, and every part of the A5
judgement is re-derived: the fixture sets the four dummy variables, the two named tests genuinely
fail at the pre-fix commit under the no-identity environment and pass after, no real identity is
introduced, no hand-authored file outside `files_write` changed, and nothing was pushed. The
import fallback is covered by DECISION E-040. No finding touches the fix's correctness or its
acceptance commands.

## What I did not verify

- I did not run the card's exact A1 command against the pre-fix tree; it fails at collection there
  for the separate E-040 import cause, as the progress log discloses. I reproduced the named
  tests with `pytest tests/ -k ...` under the same no-identity environment instead.
- I did not inspect the executor's `/tmp` export or its logs; I re-derived the pre-fix failure from
  `git archive 298dff7`.
- I did not verify T-119's state beyond confirming it is still `in-progress`; resuming it is
  E-039 rule 4's job after this acceptance, not this review's.
- I did not check GitHub CI; T-126 does not push, and `origin/main` is behind `HEAD`.
- I did not run `shellcheck` standalone; it is part of the A2 `BENCH_CI_CMD`, which exited 0.
- My `wf.sh accept` re-run rewrote `.workflow/acceptance/T-126.json` (run 2, at `9398bff`); I left
  it for the normal bookkeeping commit, as the reviewer is not permitted to commit.
# Review T-229 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1017 (the single configured executor/reviewer model, D27).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-229` myself (record `.workflow/acceptance/T-229.json` in
the task's lane-3 worktree, run 2, `git_commit d9fa644…`, 0 failures). One row per acceptance
item:

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest -q tests/bench/test_tierb.py tests/bench -m "not gpu and not docker"` -> exit 0 (27.4 s). I also ran the E-043 tests directly: `uv run pytest -q tests/bench/test_tierb.py -k "baseline or r31 or resume_after_60 or complete_at_20 or candidate_limit"` -> `22 passed, 23 deselected`. |
| A2 | PASS | `uv run python -m smallbench tierb status` printed `TIERB RUNNING processed=63 validated=12 rejected=51 reason=running`, which matches the card's regex (exit 0). The job is asleep on the GPU lock (T-230's quant run), not stale: `heartbeat.txt` is fresh and the pid in `pid.txt` is alive. |
| A3 | PASS | `uv run ruff check src/smallbench tests/bench && uv run ruff format --check ... && git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench)` -> exit 0. No step-1-final test file changed; `test_tierb.py` is a T-208 file. |
| A4 | PASS | `resumed under E-043` present; exactly two `^commit [0-9a-f]{40}$` lines (`44e472d...` from T-208, `e92430f...` from T-229); `git status --porcelain -- data` empty (job state is gitignored cache). |
| A5 | PASS | Judgement item, checked against the repository, not only the record: see the five points below. |

A5 in detail:

- (i) The `job.py` diff contains only rules (a)-(c): the baseline intersection at `job.py:546`,
  the `baseline_passing` filter on PASS_TO_PASS at `job.py:568-573`, the `baseline_failing`
  field at `job.py:518`/`:526`, the lettered reason at `job.py:620-622`/`:652`, and
  `CANDIDATE_LIMIT = 160` at `job.py:43`. `TARGET_VALIDATED`, the 10-minute `OP_TIMEOUT_S`,
  `PER_REPO_*`, the seed order, the GPU check and the R31 checks are untouched.
- (ii) The 10 earlier validated candidates' lists equal their stored records; the recorded
  baseline runs show 0 failing, which is arithmetically consistent: psd-tools `10+96 = 106`
  baseline passing; conan `3+18 = 21`; toqito `13+2 = 15` and `4+11 = 15`; django-environ
  `37+2 = 39` and `33+6 = 39`; haystack `3+23 = 26`. With no baseline failures, rule (a)
  leaves both lists unchanged.
- (iii) `records.jsonl` has 63 records and 63 unique candidate labels - no reprocessing. The
  first post-resume labels are the next repository in seed order (databricks, repo index 12,
  after newton at index 11), and the loop skips labels already in `processed_ids`
  (`job.py:818`).
- (iv) The running job really is the new code: `/proc/1032297/cwd` is `.../tierb-job/code`, the
  copy's `.venv` editable path points at `.../code/src`, and
  `sha256sum code/src/smallbench/tierb/job.py` equals
  `git show e92430f:src/smallbench/tierb/job.py` (`f49d6dea...`). The detached record
  `.../lane-3/data/logs/jobs/t229-tierb-20261209T171837Z/status.json` matches the recon lines
  (`t229-tierb-20261209T171837Z`, start `2026-12-09T17:18:37Z`, and the same
  `uv run --directory .../code python -m smallbench tierb run`).
- (v) Each acceptance item is a command/check, and the requested behaviours have fake-docker
  tests; the manual claims above each have a recorded check.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | NOTE | FIX-DOC | `docs/bench/step2/tierb-method.md:66-69,111` vs `data/bench/cache/tierb-job/records.jsonl` | The method text now says baseline-failing tests "are recorded as `baseline_failing`" and R31 rejections use `r31-failed-<letter>`. Records written before E-043 do not: the 10 earlier validated records have no `baseline_failing` key, and the 8 `stravalib__stravalib-709_interface-*` rejections still read `reason: "r31-failed"`. That is correct for append-only data (`docs/recon/step2/tierb-job.txt` documents all 10 baselines as 0 failing), but the doc could mislead a reader skimming old records. Cheapest fix: one sentence in tierb-method.md that the field/reason format applies to records written from E-043 on. Not blocking. |

No BLOCKER or MAJOR finding. The mechanical items and the manual claims all hold on
re-derivation.

## Task verdict

accepted

## What I did not verify

- The five per-repository baseline suites were not independently re-run. That needs docker
  containers, and a GPU task is in progress (T-230's `quant C1 crux`, `llama-server` under the
  GPU lock at the time of this review), so I treated it as DEFERRED. I accepted the recorded
  check in `docs/recon/step2/tierb-job.txt` after corroborating it arithmetically against the
  stored FAIL_TO_PASS/PASS_TO_PASS sizes; that arithmetic cannot prove the suites were run,
  only that the reported "0 failing" is consistent with the committed lists.
- The resumed job has not run to completion. It is asleep on the GPU lock (`job.log` from
  `17:22:58`), status `RUNNING processed=63`; T-220 records the final status per the card. I
  did not wait for it.
- I did not re-run the 160-candidate limit or any long job (S3 is `not redo-safe`); the limit
  behaviour rests on the fake-docker test `test_candidate_limit_stops_with_too_few` and the
  constant at `job.py:43`.
- I did not audit the pre-T-229 parts of `test_tierb.py` or `job.py` beyond the diff and the
  code paths the change touches, and I did not re-derive the mutation-ordering determinism of
  `mutate.repo_candidates`; I read it, and the live run's continuation (databricks at seed
  position 12) is consistent with it.
- I did not read the executor's chat reasoning (not available by design) and did not read
  `PLAN.md`; the card was the only task text used.
- The `quant` ledger `start` line at `17:28:29` has no `end` yet, so the GPU lock may outlive
  this review; that is T-230's state, not T-229's.

# Review T-208 (cycle 1)

## Model

deepseek-v4.1-flash-1017 — the same model configured for executor and reviewer
(`.workflow/config.toml: model_note`); reviewed adversarially from the committed tree at HEAD
`acf407f` (work commits `44e472d`, `710c15f`), re-deriving every acceptance item from the
card, the acceptance record, the committed evidence, the durable job artifacts and the code —
without the executor's reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-208` myself (run 2, failures: 0). The four evidence-file
hashes still match the record. A1/A2 output hashes differ from run 1 only because pytest and
the job log print timing-dependent text; the substance matches. One row per item:

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest -q tests/bench/test_tierb.py tests/bench/test_tierb_images.py tests/bench -m "not gpu and not docker"` → `321 passed, 3 deselected in 7.70s`, exit 0. The new files alone: `50 passed in 0.13s`. |
| A2 | PASS | `uv run python -m smallbench tierb status` → `TIERB COMPLETE processed=60 validated=10 rejected=50 reason=candidate-limit`, exit 0; `grep -c` = 1. Matches the card's RUNNING\|COMPLETE pattern and S3's COMPLETE/candidate-limit rule (60 processed and ≥10 validated). |
| A3 | PASS | `ruff check` → `All checks passed!`; `ruff format --check` → `72 files already formatted`; `tools/check_doc_numbers.py docs/bench/step2/tierb-method.md` → `2 numbers verified, 6 sources`; `git diff --quiet step-1-final -- <Step 1 test files>` exit 0. `src/smallbench/images/manager.py` is byte-identical to its pre-task version, and the only test-file change is the two new files. |
| A4 | PASS | `docs/recon/step2/tierb-job.txt` has a 40-hex `commit 44e472d…` line; the code copy's eight changed source/test files hash-match their `44e472d` blobs; the copy has no `.git` and no S5 record (it is frozen at the exported commit); `git status --porcelain -- data` is empty and `data/bench/cache/` is gitignored. |
| A5 | PASS | Met in substance; F-2…F-7 record where the manual wording is looser than the implemented checks. Re-derived: `load_repos` reads only `dev.json`/`milestone.json` (52 eligible repositories, reproduced in the card's seed-20260808 order exactly as the job log shows) and never `reserved.json`; the 10 validated records all pass every R31 (h) sub-check with `git rev-list --all --count` = 1 and the base object absent; the job's code copy is hash-identical to `44e472d`; every suite command carries `timeout 600`/`nice -n 10` and every docker call has a 600 s bound; no Step 1 test file changed; each acceptance item has a re-run or a recorded job check. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `docs/recon/step2/tierb-job.txt:3`; `data/bench/cache/tierb-job/job.log` | The recorded log path is `/mnt/data/local-ai-research/.workflow/worktrees/lane-3/data/logs/jobs/t208-tierb-20261208T220248Z/job.log`, which no longer exists (the lane worktree was removed when lane 3 merged). The durable job log is `data/bench/cache/tierb-job/job.log`. Point the record at the durable log, or state that the run-detached wrapper directory lived under the lane worktree and was removed on merge. |
| F-2 | MINOR | FIX-CODE | `src/smallbench/tierb/scan_blocks.py:9-10,41-58`; `docs/bench/step2/tierb-method.md:99-103`; R31 (h) | The restored-block scan skips files over `MAX_BYTES = 5_000_000` (and the repo `.git`), while R31 says "searching the whole container filesystem except /proc, /sys and /dev" and the method doc repeats "the whole container filesystem". The equal-file SHA search does cover all sizes, so a full unmutated copy is still caught; the residual gap is a >5 MB file containing a restored block but not the whole original. Remove/raise the cap and re-scan the 10 archived validated images, or disclose the limit in the method doc as an accepted shortcut. |
| F-3 | MINOR | FIX-CODE | `tests/bench/test_tierb.py:449-471`, `:129-207`; `src/smallbench/tierb/checks.py:152-167` | The A5 claim "every R31 check the job applies has a test with a candidate built to fail it" is not fully true: no test drives `no-stash`, `no-orig-head`, `no-unreachable` or `only-head-ref` to failure, and the `branch`/`tag`/`remote-tracking-ref`/`parent-commit` parametrization all simulate the same `git rev-list --all --count = 2`, so it does not exercise the four reachability shapes. Add FakeRunner failure modes (non-empty stash/fsck, an `ORIG_HEAD`, an extra ref) and one test per sub-check; make the four reachability cases produce those states rather than only count = 2. |
| F-4 | MINOR | FIX-CODE | `src/smallbench/tierb/job.py:592-614`; `data/bench/cache/tierb-job/candidates/stravalib__stravalib-709_interface-00{0..7}/` | Candidates that fail R31 are recorded as `rejected("r31-failed")` and the computed `checks_result` is discarded; their directories hold only a stub `candidate.json` (no `checks`, no bug/fix patches), although S2 asks for the candidate's directory with check results for each kept candidate. Include `checks_result` in the rejection record and write the bug/fix patches for every candidate that reaches R31. The archived images make re-analysis possible, but recording it is the cheap fix. |
| F-5 | MINOR | FIX-CODE | `src/smallbench/tierb/job.py:556-562`; `data/bench/cache/tierb-job/records.jsonl`; `docs/bench/step2/tierb-method.md:58-62` | The reference-fix gate requires every bug-run failure to be `PASSED` in the fix run, not restored to its baseline status. A repository with any pre-existing failing or skipped test in the selected files can therefore never validate a candidate: all 8 lsdb attempts were rejected `fix-does-not-restore-tests`, and the baseline status map is not recorded, so the cause cannot be re-derived from the artifacts. Record the baseline status map in `prepare` and require the fix to restore it (or skip repos with baseline failures). The 10 validated tasks are unaffected; this is a search-quality fix, and the method doc's "makes every failing test pass" is untrue on a dirty baseline. |
| F-6 | NOTE | FIX-DOC | `docs/bench/step2/tierb-method.md:109-118`; `src/smallbench/images/manager.py:36`; `data/bench/cache/uv` | The A5/method wording "writes only to its gitignored directory" is imprecise: the job state is under `data/bench/cache/tierb-job/`, but image archives are written to `/mnt/hdd/local-ai-docker-archive` (the card requires saving to the archive) and `uv run` populates `data/bench/cache/uv`. All are gitignored or sanctioned; say "job state is under its directory; the image archive goes to the image manager's archive". |
| F-7 | NOTE | FIX-CODE | `src/smallbench/tierb/job.py:434-436,534-535,608-611` | The GPU-work probe precedes suites, container starts, builds and archive saves, but not `runner.stop` (`docker rm -f`), `mgr.forget_on_disk` (`docker rmi`) or `docker cp`. S2 says "before each" container/image operation. The 10-minute promise still holds because every long operation is guarded and the unguarded calls are short. Either add `wait_for_idle` before those calls, or document that only suite/start/build/archive operations are probed. |

No BLOCKER or MAJOR finding. The evidence content supports the substantive acceptance claims:
the 60-line record file, status/heartbeat files, 18 archived images (10 validated + 8 R31
rejects), the 10 validated candidates' R31 results, the frozen code copy, and the reserved-pool
and image-set selection all re-derive from durable artifacts; the numbers in the method doc
(52 repositories, 51 without a SWE-smith profile, 8 attempts/repo, 20/60 limits, 10 GB cap)
match the code and the data. The 10-validated result is the card's minimum for COMPLETE and
sits below the plan's "about 15" Tier B tasks; T-220 will have 10 to work from, which is a
downstream planning note, not a T-208 defect.

## Task verdict

accepted

## What I did not verify

- Did not load the 18 archived Tier B images from `/mnt/hdd/local-ai-docker-archive` to re-run
  the in-image git/R31 checks myself. I verified the job's recorded per-check results, the
  `build_tierb`/`check_history`/`check_copies` code, and the frozen code copy instead. Loading
  ~5 GB images would take several minutes and touch shared docker/SSD state; no GPU or
  exclusive-machine task was in progress, so this was a judgment call, not a deferral.
- Did not re-run the 31-minute generation job (impossible); I verified its durable artifacts
  (`status.txt`, `heartbeat.txt`, `records.jsonl`, `job.log`, `candidates/`, archive files) and
  the code copy hash-matching `44e472d`.
- Did not read the runner-detached `status.json`/wrapper log: it lived under the removed lane-3
  worktree (F-1). The job's own `job.log` is complete.
- Did not verify the SWE-smith upstream facts in `docs/recon/step2/swe-smith.md` (licence,
  release dates, profile registry, the "51 of 52" search) against GitHub/PyPI; took the recon's
  quoted values on trust.
- Did not verify why each of the 8 `r31-failed` stravalib candidates failed (the checks were
  discarded; F-4), nor re-derive the lsdb baseline-failure hypothesis behind F-5 (the baseline
  status map is not recorded).
- Did not inspect the archive tar contents; confirmed each indexed archive file exists with the
  recorded size.
- Did not decide whether 10 validated Tier B tasks are enough for T-220's ~15; that is T-220's
  and the planning chat's call.
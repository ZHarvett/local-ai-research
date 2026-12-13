# Review T-251 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1017. The same model executed the task; this review
re-derived every claim it could from the code, the machine and the evidence, and did not
read the executor's chat reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-251` myself (run 2, `finished_utc 2026-12-13T01:25:44Z`,
0 failures). All mechanical items passed.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Exit 0. The exact no-identity `BENCH_CI_CMD` (`uv sync --frozen`, ruff, ruff format, root pytest, effortctl pytest, shellcheck) passed in 359.5 s; output 9552 bytes. The evidence hash differs from run 1 (`8dbf1c80…` vs `28ab9ee2…`) only because timings differ; both runs exited 0. I separately confirmed `uv sync --frozen` into a fresh scratch environment leaves `effortctl.policy` and `effortctl.turns` importable from `/mnt/data/local-ai-research/effortctl/src/effortctl/`. |
| A2 | PASS | Exit 0. `git diff --quiet 550f12c -- docs/recon/bench-commands.env .github/workflows/ci.yml` is silent and `sha256sum docs/recon/bench-commands.env` is `5aca36c1d164a943601c55302fc6114d92d070a0f28c2c19a94fb3afa1b336bb`, as the card requires. |
| A3 | PASS | Exit 0. `pgrep -x llama-server` empty; `step2 series status s2-measured` prints `NOT-STARTED`; `docs/progress-log.md` names T-251 (entries at lines 1781 and 1791). No series was started and no baseline was written. |
| A4 | JUDGEMENT → PASS | Re-derived from the diff, not taken on trust. `pyproject.toml` changed only by `"effortctl"` in `[project].dependencies` (line 15) and `[tool.uv.sources] effortctl = { workspace = true }` (lines 34-35). `uv.lock` changed by exactly two lines, both inside the `smallpc` entry (`{ name = "effortctl" }` in `dependencies`, `{ name = "effortctl", editable = "effortctl" }` in `requires-dist`); no other package or version moved. `git diff --stat 6e6080d..HEAD` touches only the card files, the E-077 test file approved by decision, and kit state. The E-077 test fix (`tests/test_wf_unblock.py:24-30`) changes no assertion and no product code, and is committed on its own (`4467816`). |

Cross-checks beyond the mechanical items:

- `docs/progress-log.md` entry names E-076 and E-077, records the two-line lock diff, the
  clean-sync import output, the exact no-identity command's `EXIT=0` (`1817 passed,
  5 deselected`), and the executor-model line. The counts are internally consistent with
  the recorded failed run (`collected 1822`: `4 failed + 1813 passed + 5 deselected`).
- The failed-run job `data/logs/jobs/t251-ci-20261213T005305Z` exists and its log ends
  `4 failed, 1813 passed, 5 deselected in 360.67s`, matching E-077's brief.
- `.github/workflows/ci.yml` contains no `user.name`/`user.email` setup, so the no-identity
  environment does mirror a clean runner.
- `uv run --package effortctl pytest -q effortctl/tests` reproduces the logged
  `45 passed, 1 deselected in 0.82s`.
- No test anywhere asserts the absence of a git identity, so the module-level dummy
  identity does not suppress an existing check (`grep` over `tests/`).

## Findings

| # | severity | finding | evidence | action |
|---|---|---|---|---|
| 1 | NOTE | After acceptance run 1, commit `4de759b` added an "Acceptance:" bullet to the T-251 progress-log entry, and commit `d4b7dc6` deleted it so the file would again hash to the value run 1 recorded (`afc9474e…`). The end state is honest (the entry still says "all acceptance PASS" and the canonical record is `.workflow/acceptance/T-251.json`), but editing an append-only log to chase an evidence hash is the wrong lever: the next `accept` run re-records the hash, so byte-identity is not a requirement. | `git show d4b7dc6`; `.workflow/acceptance/T-251.json` run 2 evidence hash `afc9474e…` | None required (NOTE). If the entry is edited again, re-add the acceptance line and let the next accept re-record the hash (FIX-DOC). |
| 2 | NOTE | E-077 rule 1 offered a repo-local identity in `make_repo` or dummy variables in `run_wf`'s environment. The fix instead sets four `GIT_AUTHOR_*`/`GIT_COMMITTER_*` variables process-wide at test-module import (`os.environ.setdefault`). That is equivalent for today's suite (pytest imports all selected modules at collection) and does not weaken any assertion, but a future test that deliberately exercises a missing identity in the same process would inherit the dummy values. | `tests/test_wf_unblock.py:24-30`; `4467816` | None now (NOTE). If such a test is added, scope the variables to `run_wf`'s `env` (FIX-CODE). |

No BLOCKER or MAJOR findings. The claim that a clean sync keeps `effortctl` is true: I
re-ran it into a fresh `/dev/shm` environment and imported both modules successfully.

## Task verdict

accepted

## What I did not verify

- The executor's chat reasoning (not available, by design).
- The full passing-run test output text. I re-ran A1 (exit 0) and the effortctl suite
  count, but did not re-read all 1817 test names or the run-1 elapsed time in the log
  (`355.85 s`); run 2 measured `359.5 s`.
- That no GPU was used during the original session. Every recorded command is CPU-only,
  no `llama-server` is running, and the task is classified `no GPU`; I did not audit the
  GPU ledger for the session window.
- T-220's follow-up S5/S6 under E-076/E-077, which is out of T-251's scope.
- The real GitHub runner's behaviour (E-077's brief already flags this as unverified).
- My scratch environment cleanup: `rm -rf /dev/shm/local-ai-research-review-env` was
  denied by the permission layer, so that 445 MB tmpfs directory remains. Zack can remove
  it with `rm -rf /dev/shm/local-ai-research-review-env`; it is outside the repo and
  contains only installed packages.
- My required re-run appended a second acceptance record to `.workflow/acceptance/T-251.json`
  (and `review-open` touched kit state); these are left uncommitted, as the reviewer makes
  no state changes outside the kit.
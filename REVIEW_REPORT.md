# Review T-242 (cycle 1)

## Model

deepseek-v4.1-flash-1017 (executor and reviewer share one configured model).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-242` myself (run 3, commit `bb19ce3`, failures 0): A1–A4
exit 0, A5 is the judgement item. Evidence hashes matched (`tests/bench/test_step2_link_sampler.py`
`4046a87bdd97`, `docs/bench/step2/runbook.md` `6ef2446ff68f`). I also re-derived the S1 cause,
the argv parity, the live query and the parse/count behaviour directly (see A2/A5).

| item | verdict | note |
|---|---|---|
| A1 | PASS | My run 3: `uv run pytest -q -m "not gpu" && uv run ruff check && uv run ruff format --check` exit 0 in 384.4 s, 0 failures (run 2 was the same, 386.2 s). The suite is green only after E-060's test-only fixture fix (`d4524ff`), which the decision authorizes. |
| A2 | PASS | Live: `sessions.link_query()` → `'1, 8, 7.39 W, P8'`, and separately `unit._nvidia_link_query()` → the same string; both have 4 comma-separated fields. `LINK_QUERY` equals `unit._nvidia_link_query`'s inline argv element-for-element. |
| A3 | PASS | The E-061 amendment is sound, not a goalpost moved past the intent: `git rev-parse 9ca70c2^` = `80fb933` (last commit before T-242's work), `git log 80fb933..HEAD -- src/smallbench/run/unit.py` is empty, and `git log step-1-final..HEAD -- src/smallbench/run/unit.py` lists only T-239's `1723d15` (4+/1−, authorized by its own card). The first two clauses still cover the 12 `step-1-final` test files and passed. |
| A4 | PASS | No `llama-server`; `STEP2 s2-devpolicy NOT-STARTED`; `docs/progress-log.md` contains the T-242 entry. The series state files (`s2-devsmoke/heartbeat`, `link.csv`, `status.json`) have mtimes ~1h48m before T-242's first commit, so no series state was written by this task. `git status` shows only `.workflow/acceptance/T-242.json` (my own accept re-run). |
| A5 | PASS | Re-derived, not taken on trust: (a) S1's cause reproduces in one process — `subprocess.run('1, 8, 7.39 W, P8')` raises `FileNotFoundError`, which the old `_run` swallowed to `""`, so every old line was empty; the old `series.py:937` double-applied the query and old `sessions.py:253` was `raw = _run(self.query())`; (b) `sessions.py:225` `link_query()` runs the shared argv once and raises on a non-zero exit; `sessions.py:266` `sample()` writes `ERROR link query failed: <reason>` and logs it, `parse_link_sample` (`sessions.py:303`) rejects it, so a failure cannot pass as an empty sample; (c) the three recorded live outputs (`1, 8, 7.38 W, P8` ×3) all parse to sample dicts (`counted: False` at idle, as expected); (d) the runbook text matches the code, and stderr is redirected to the `/tmp` session log, which `scripts/step2-campaign.sh` and the health check read; (e) the 6 new tests cover fake/empty/failing/missing `nvidia-smi`, the recorded-not-executed reproduction and argv parity. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | NOTE | FIX-DOC | `tests/bench/test_step2_report.py:662`; `docs/decisions.md` (DECISION E-060, rule 1) | The E-060 fix also changes `_dev_root()` (4 of the 6 failures), while rule 1's text names only `_root()`. It is within the decision's file scope, necessary for A1=0, and explicitly disclosed in the progress log. No code change; optionally note `_dev_root()` in the E-060 wording. |
| F-2 | NOTE | FIX-DOC | `.workflow/state.json` T-242 `files_write`; `PLAN-ADDED.md` T-242 card; DECISION E-060 "Scope" | E-060 says `tests/bench/test_step2_report.py` is "added to T-242's files_write", but neither the card nor kit state lists it. The decision is the authority and `wf.sh` does not enforce `files_write`, so nothing functional is wrong; if the list is meant to be the record, add it to the card in `PLAN-ADDED.md` (never hand-edit `.workflow/`). |

## Task verdict

accepted

## What I did not verify

- The executor's specific 65-second pre-fix `LinkSampler` run and the paths it wrote (the
  progress log names timestamps but not the target); I reproduced the cause logic instead.
- The full content of the original `s2-devsmoke/link.csv` (E-058's 420 empty lines); I checked
  its size and mtime, not every line.
- The executor's three live `link_query()` outputs themselves; I ran my own (same shape, 7.39 W).
- That `test_query_output_is_recorded_not_executed` actually fails at `80fb933` when run against
  the old code; I reasoned it from the old `sample()` implementation rather than checking out
  and running the old commit.
- The internals of the other 1744+ tests behind A1's exit 0; I did not inspect the suite output
  test by test.
- The E-060 fixture helper against a future `arms.toml` shape (e.g. a section header with a
  trailing comment); the current fixture copy works.
- No heavy (GPU or exclusive-machine) items were deferred: no GPU task was in progress, T-242's
  acceptance is light, and A2's `nvidia-smi` query is not GPU work.
# Review T-245 (cycle 1)

## Model

deepseek-v4.1-flash-1017 (the config records a single model for executor and reviewer).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-245` myself (run 2, 2026-12-12T15:14:23Z–15:20:52Z, failures 0).

| item | verdict | note |
|---|---|---|
| A1 | PASS | Full suite re-ran: `1771 passed, 2 deselected` (388.9 s); `ruff check`, `ruff format --check` and `shellcheck scripts/step2-campaign.sh` all exit 0. The new tests also pass directly: 13 selected watchdog/infra/sequence tests pass. |
| A2 | PASS | Both `git diff --quiet` checks exit 0; no Step 1 test file changed (A2 output hash `e3b0c4...` = empty). |
| A3 | PASS | `pgrep -x llama-server` empty; `STEP2 s2-devpolicy STOPPED blocks=5/10 runs=6 ... reason=infra-errors` unchanged; `T-245` present in `docs/progress-log.md`. Status/records mtimes are all before the card started (15:05:15Z); last GPU-ledger line is 12:58:51Z, so the no-GPU/no-series-touched claim holds. |
| A4 | PASS (under E-067 rule 3) | S1(a) is re-derivable as a real pre-fix defect: a4070a7's diff shows old `evaluate()` returning `proxy-died` for `phase="starting"` with no proxy, and old `snapshot()` had no `proxy_started`. S1(b) is recorded as “not reproducible from the committed code”; I re-derived the branch analysis from `series.py` and the six records/status file and agree the three candidate branches cannot produce `STOPPED/reason=infra-errors` with `current.attempt=1` and `excluded_units=[]`. E-067 rule 3 explicitly directs judging A4 on that finding. The E-067 rule-2 scratch artifacts survive (`/tmp/t245-scratch-TeoNqg`): runner sid/pgid 2681871 vs server sid 2681906/pgid 2681913, runner alive after `abort_proxy`; SIGINT root recorded `STOPPED reason=none` with a summary, SIGTERM root stayed `RUNNING` with no summary. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `docs/progress-log.md` T-245 entry, “E-067 rule 1” bullet vs `src/smallbench/step2/series.py:1068` | The entry says “current lines” but cites `_infra_reason` at `series.py:1057` (actual 1068 — the function moved by the +11-line edits at 853–875), and the writer list omits `src/smallbench/campaign/run.py:174/193/195/200/262` (`_NightStop("STOPPED", …)`) and `src/smallbench/tierb/job.py:179/184` (`status_line("STOPPED", …)`). Neither affects the series-stop analysis (different status files), but E-067 rule 1 asked for every writer. Record the correction in the next append-only progress-log entry; no code change. |
| F-2 | NOTE | FIX-CODE | `src/smallbench/step2/series.py:1476-1481`, `tests/bench/test_step2_series.py:test_incomplete_blocks_stop_is_distinct_and_logged` | `_incomplete_blocks_stop` logs `attempt=len(attempts)`, i.e. the number of stored attempts, while every other branch logs the attempt number that failed. A unit that never started therefore prints `attempt=0`, which is not a D14 attempt number (1 or 2). Diagnostic only; one-line change to `len(attempts) + 1` (or `-`) plus the test expectation. |
| F-3 | NOTE | FIX-DOC | `docs/bench/step2/runbook.md:179-192`; `/tmp/t245-scratch-TeoNqg/sigterm-root-rRJali/.../status.json` | “Every session stop writes one line” holds for every path that reaches `_session`'s `finally`. A SIGTERM to the runner leaves `RUNNING` and writes no line (recorded by E-067 rule 2); recovery is `reset-stale`, which the runbook already documents at lines 56–65. Worth one clause in the runbook so the guarantee's boundary is explicit. |

No BLOCKER or MAJOR findings. The two fixes in a4070a7 match the card: the watchdog now requires `proxy_started` before `proxy-died` (starting-phase model load is bounded by launch-server's health timeout and W), the old fall-through is the distinct `incomplete-blocks` stop, and every `_Stop` site carries a branch that reaches the one `SESSION-STOP` line. The R17 re-run itself pre-existed and is now covered by `test_recorded_sequence_reruns_the_infra_attempt`.

## Task verdict

accepted

## What I did not verify

- I did not observe the executor's pre-fix test run; I re-derived the S1(a) failure from the a4070a7 diff instead.
- I did not re-run the E-067 rule-2 real-process experiments; I inspected the surviving `/tmp/t245-scratch-TeoNqg` artifacts (runner.log, fake scripts, SIGINT/SIGTERM status files) and read the launch/stop scripts (`setsid -f _supervise.sh`, single-pid SIGINT in `stop-server.sh`), but did not reproduce the signal delivery myself.
- I did not determine the true cause of the historical s2-devpolicy stop; I only confirmed that the recorded finding (“not reproducible from the committed code”) is consistent with the code and the six records/status file.
- I did not read all of `series.py`; I read the stop paths, attempt numbering, `unit_settled`/`units_of`/`block_complete`, and the `_session` finally.
- I did not re-run the full suite beyond the A1 command's pass/fail summary, and I did not inspect the executor's chat reasoning.
- No GPU or heavy item was deferred: this card is `light`/no-GPU, and no GPU or exclusive-machine task was in progress when I ran acceptance.

Operational note for the resume (not a finding): if fromager's `a2` is also an infrastructure error, the session stops with `infra-excluded` and blocks 6–9 do not run; `fromager` is then in `excluded_units`, so the next `start` skips block 6 and runs blocks 7–10.
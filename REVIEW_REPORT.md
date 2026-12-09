# Review T-210 (cycle 2)

## Model

DeepSeek V4.1 Flash 1017 (`deepseek-v4.1-flash-1017`), the single model configured for
executor and reviewer. This reviewer ran a fresh session and did not see the executor's
chat reasoning. Cycle 2 was already open when this session started (`review-opened` event,
seq 1096); `wf.sh review-open` therefore refused with "task T-210 is in-review", which is the
expected state, not an exhausted cycle.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-210` myself (acceptance record run 6, failures: 0). One
row per acceptance item:

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest -q tests/bench/test_step2_series.py tests/bench/test_step2_health.py -m "not gpu and not docker"` exit 0 (65 passed, 0.89 s). Re-ran the 11 fix-targeted tests verbosely: all pass. |
| A2 | PASS | shellcheck, `ruff check`, `ruff format --check` and `git diff --quiet step-1-final -- <step-1 test files>` all exit 0. |
| A3 | PASS | `step2 series status s2-devsmoke` prints exactly `STEP2 s2-devsmoke NOT-STARTED blocks=0/10 runs=0 excluded=0 counted_hours=0.00 uncounted_hours=0.05 reason=none`. |
| A4 | PASS | `step2-campaign.sh health` under `env -i PATH=/usr/bin:/bin HOME=…` ends with `HEALTH STOPPED no-series`, a valid verdict line. |
| A5 | PASS | `tools/check_doc_numbers.py docs/bench/step2/runbook.md` exit 0. |
| A6 | PASS | All cycle-1 findings F-1 to F-9 are implemented as dispositioned and each has a test or a recorded check; see the findings for three non-blocking notes. |

The executor's evidence (run 6) and my re-run agree on every item: the re-run's evidence
hashes equal the working-tree hashes at HEAD `74b58d6`.

## Findings

Cycle-1 findings F-1 to F-9 were re-derived against the fix diff `4eeb5a0..11a4b6a`:

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | NOTE | FIX-DOC | `.workflow/acceptance/T-210.json` run 5 | Run 5 (11:31:02Z) records `git_commit=4eeb5a0` but its evidence hashes (`a23e3f3c…`, `7014b64d…`, `c821cdbf…`) are of the fixes committed later in `11a4b6a`; at `4eeb5a0` those files still hash `e2459ca8…`/`10a44098…`. Run 6 (HEAD `74b58d6`) is consistent and is the authoritative record. No code change; run acceptance after committing (or note that run 6 supersedes run 5 at task close). |
| F-2 | NOTE | FIX-CODE | `tests/bench/test_step2_health.py:205` | The `"__e__" not in lowered.split()` / `"__b__" not in …` assertions are vacuous (the token is `task-7__e__0__a1`, not `__e__`), so that test alone would not catch the F-1 regression. `test_redact_strips_the_record_attempt_name` does assert `"__E__" not in redacted` and is effective, so the behaviour is covered; optionally tighten the weak assertion (assert the bare token is absent from the whole output). |
| F-3 | NOTE | FIX-DOC | `docs/bench/step2/runbook.md:63` and card A6 | A6 says R12, R23-R27 and R34 are implemented "word for word". Crash recovery is the one deliberate deviation: R27 says the interrupted attempt is marked as an infrastructure error of kind `interrupted`, while the implementation records the interruption at the status level (`status.json` `interrupted`, reason `interrupted`, attempt dir renamed aside) and writes no R22 attempt record because `record.INFRA_KINDS` has no such kind and `record.py` is outside T-210's `files_write`. The runbook now states this honestly and the behavioural effect matches (unit unsettled, R17 re-run applies). Treat "word for word" as approximate in the close-out; no further change needed. |

All cycle-1 findings verified fixed:

- F-1 (MAJOR): `scripts/step2-health.py:355-358` strips `__[BE]__` in `redact()`, applied to
  every `LOG` line; direct test passes.
- F-2 (MAJOR): `series.py:1343-1346` stops with `ESCALATE/escalate-config` on `run_unit` rc 2;
  `series.py:1395-1401` raises `COMPLETE` only when every in-scope block is complete. Dev and
  measured tests pass; a refused executor now yields `ESCALATE`, not `COMPLETE`, in both.
- F-3 (MAJOR): `series.py:1511-1514` refuses `reset_stale` unless the status is `RUNNING`
  (STALE) after the runner/process/GPU-lock checks; parameterised test covers every other
  state.
- F-4 (MINOR): documented at `docs/bench/step2/runbook.md:63-69`.
- F-5 (MINOR): `scripts/step2-health.py:229-263` computes the major-fault delta over the last
  300 s from `telemetry.csv` (`t_rel_s`, `majflt`), which `src/smallbench/step2/run.py:371`
  writes; test proves an early burst does not dominate.
- F-6 (MINOR): `series.py:1220` and the final `_write_status` write `short_session: true`; the
  runbook states the field; tests assert true and false cases.
- F-7 (MINOR): `tests/bench/test_step2_series.py:473-514` exercise a real 4-run measured block:
  `stop` lets the block finish, `stop-soon` stops after the current unit and the next session
  resumes the remaining units in plan order.
- F-8 (NOTE): `card_present`/`compute_process` and `attempt_elapsed_s` relabelled; a real
  `--query-compute-apps` query was added.
- F-9 (NOTE): dead `sessions.redact` removed; `block_interrupted` kept and documented.

## Task verdict

accepted

## What I did not verify

- No heavy (GPU or exclusive-machine) acceptance item exists for T-210, so nothing was
  deferred. T-213 (lane 1 scouting, a GPU task) is in progress, so I ran no GPU command and
  started no session, server, proxy or container.
- I did not run a real series session or `scripts/step2-campaign.sh start` end to end (it would
  start a GPU session); I ran only its read-only paths (`status`, `health`) and the Python
  paths exercised by the tests. The pre-flight, live watchdog `AttemptProbe` (pid files,
  process patterns) and real `run_unit` return codes were checked by reading
  `preflight.py`/`run.py`/`watchdog.py`, not by execution.
- I did not reproduce the cycle-1 bugs against a running campaign; I verified their fixes by
  diff, by the targeted tests, and by the acceptance re-run on synthetic fixtures only.
- I did not re-review the whole 5,550-line initial implementation from scratch; this cycle
  reviewed the fix diff and re-derived the acceptance. The cycle-1 report covered the rest.
- I did not assess R23's identity values themselves (T-220 writes the baseline) or the Tier B
  job's side of the GPU-busy flag (T-208).
- I did not modify or repair anything: the worktree differs from HEAD only in
  `.workflow/acceptance/T-210.json` (my accept run 6) and this report.
# Review T-210 (cycle 1)

## Model

DeepSeek V4.1 Flash 1017 (`deepseek-v4.1-flash-1017`), the single model configured for
executor and reviewer. This reviewer ran a fresh session and did not see the executor's
chat reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-210` myself (acceptance record run 4, failures: 0). One
row per acceptance item:

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest -q tests/bench/test_step2_series.py tests/bench/test_step2_health.py -m "not gpu and not docker"` exit 0. |
| A2 | PASS | shellcheck, ruff check, ruff format --check and the step-1-final test-file diff all exit 0. |
| A3 | PASS | `step2 series status s2-devsmoke` prints exactly `STEP2 s2-devsmoke NOT-STARTED blocks=0/10 runs=0 excluded=0 counted_hours=0.00 uncounted_hours=0.05 reason=none`. |
| A4 | PASS | `step2-campaign.sh health` under `env -i PATH=/usr/bin:/bin HOME=…` ends with a syntactically valid `HEALTH …` line. |
| A5 | PASS | `tools/check_doc_numbers.py docs/bench/step2/runbook.md` exit 0. |
| A6 | FAIL | The manual claim does not hold. R34 is violated by the health check (F-1); the runner can report COMPLETE with unsettled units (F-2); reset-stale does not refuse outside the crash state (F-3); crash recovery's "infrastructure error of kind interrupted" marking is not written (F-4). The "short" session marker, the 5-minute page-fault window and a meaningful stop-vs-stop-soon test are also missing (F-5 to F-7). |

The executor's acceptance evidence and my re-run agree on every mechanical item; the failure
is in the manual item, which the mechanical checks cannot see.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MAJOR | FIX-CODE | scripts/step2-health.py:501 | T-210 must never reveal the arm (R34, card S4, runbook "The health check never prints the arm"). The health check prints the last error lines from the session log through `redact()`, which only rewrites `arm B`/`arm E`, `passthrough` and `policy`. `run_unit` prints `RECORD <task>__<arm>__<index>__a<n> outcome=infrastructure-error …`; that line matches the error regex and carries the arm in `__B__`/`__E__`. Demonstrated: a log line `RECORD task-7__E__0__a1 outcome=infrastructure-error kind=proxy escalate=False` is printed verbatim as `LOG RECORD task-7__E__0__a1 …` with verdict `HEALTH WARNING log-error`. Extend `redact()` to strip `__[BE]__` (or the whole attempt name) and add a test using the real RECORD format. |
| F-2 | MAJOR | FIX-CODE | src/smallbench/step2/series.py:1400 | A run-unit refusal (return code 2, no record written) is swallowed: the unit is abandoned, the loop moves on, and the session reaches the unconditional `_Stop("COMPLETE", "complete")` even though units have no record. Demonstrated with the test fixtures: a run_unit stub returning 2 for all 10 dev tasks yields `status=COMPLETE reason=complete`, 10 calls, 0 records. This contradicts the runbook's COMPLETE definition and R27's "until the series is COMPLETE". Treat rc 2 as a stop (ESCALATE/STOPPED with a reason) and only raise COMPLETE when every in-scope unit is settled; add tests for both a dev and a measured series. |
| F-3 | MAJOR | FIX-CODE | src/smallbench/step2/series.py:1490 | Card S3: reset-stale "does exactly what R27's crash recovery says and refuses otherwise"; the runbook says it is for "the runner is gone but the status still says RUNNING". `reset_stale` never checks the status: it accepts any series and overwrites the status with STOPPED/interrupted. Demonstrated on a never-started `s2-devsmoke` (`RESET s2-devsmoke status=STOPPED reason=interrupted`; the state file was removed afterwards). On a real series this erases a recorded ESCALATE, BUDGET or INTERIM reason and bypasses the planning-chat decision path. Refuse unless the status is RUNNING with no live runner (the STALE state), and add a test per refused state. |
| F-4 | MINOR | FIX-DOC | src/smallbench/step2/series.py:1512 | R27 says reset-stale "marks the interrupted attempt as an infrastructure error of kind `interrupted`". The code renames the attempt working directory aside and records `interrupted` in status.json only; no attempt record is written, and `record.INFRA_KINDS` (src/smallbench/step2/record.py:21) has no `interrupted` kind, so `check_record` could not accept one. R17's re-run works only because the unit stays unsettled. Either document the status-level marking in the runbook or escalate the R22-schema gap to the planning chat; the card's must_escalate clause covers clauses that cannot be implemented as written. |
| F-5 | MINOR | FIX-CODE | scripts/step2-health.py:222 | Card S4 requires "the server's major page-fault rate over the last 5 minutes". `pagefault_rate` divides the server's lifetime major-fault count by its whole uptime, so an early burst dominates and the value is not a 5-minute rate. The telemetry CSV already has `majflt` and `t_rel_s`, so the window can be computed without new data. |
| F-6 | MINOR | FIX-CODE | src/smallbench/step2/series.py:1214 | R27: "a shorter session is recorded as 'short, link unverified'". Only `link_unverified: true` is written; nothing records that the session was short (the runbook at docs/bench/step2/runbook.md:171 claims "recorded as short"). Add a short/session-length flag to the final status (or correct the documentation). |
| F-7 | MINOR | FIX-CODE | tests/bench/test_step2_series.py:447 | The stop-vs-stop-soon distinction is not tested. Both tests use a one-run dev block, where the two levels are identical (the test says so itself). Add a 4-run measured block: `stop` written mid-block must let the block's remaining runs finish; `stop-soon` must stop after the current run and the next session must resume the remaining units in plan order. |
| F-8 | NOTE | FIX-DOC | scripts/step2-health.py:132 | S4 asks for "whether a GPU process is present"; the report prints `GPU present=True` (the card exists and answers nvidia-smi), not whether a compute process is running. It also labels attempt time (from the attempt's `started_utc`) as "elapsed" against the cap rather than agent time. Both are cosmetic; align the wording. |
| F-9 | NOTE | FIX-CODE | src/smallbench/step2/series.py:1376 | `block_interrupted` is written to status.json but nothing reads it (resume recomputes from records), and `sessions.redact` (src/smallbench/step2/sessions.py:371) is dead code. Harmless, but one of the two should go; if R27's "the records mark block_interrupted" means attempt records, this is unfilled like F-4. |

## Task verdict

changes-requested

## What I did not verify

- No heavy (GPU or exclusive-machine) acceptance item exists for T-210, so nothing was
  deferred. T-213 (lane 1 scouting) was in progress; I ran no GPU command.
- I did not run a real series session, launch llama-server, the effortctl proxy or Docker
  containers. The pre-flight, the live watchdog probe (`AttemptProbe._stamp`, pid files,
  process patterns), and the real run-unit return codes were checked by reading
  `preflight.py`, `run.py`, `proxy.py`, `server.py` and `launch-server-step2.sh`, not by
  execution.
- I did not exercise `scripts/step2-campaign.sh start` end to end (it would start a GPU
  session); I ran its read-only paths (`status`, `health`, `reset-stale` preconditions) and
  the `--check identity` / `--check ready` Python paths, which both return OK in this
  checkout.
- I did not verify the numbers in the runbook against hardware, since the documents'
  numbers are declarations from configs and the doc-number tool passes.
- F-2 and F-1 were demonstrated with synthetic fixtures/log lines (no measurement data);
  I did not reproduce them against a running campaign. F-3 was demonstrated on the real,
  never-started dev series and the created `data/bench/cache/step2-series/s2-devsmoke/`
  state was removed afterwards; the worktree differs from HEAD only in
  `.workflow/acceptance/T-210.json` (the added accept run).
- I did not assess R23's identity values themselves (T-220 writes the baseline) or the
  Tier B job's side of the GPU-busy flag (T-208).
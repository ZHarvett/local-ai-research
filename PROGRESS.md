# PROGRESS — GENERATED, DO NOT EDIT BY HAND

Rendered by `wf-progress.sh render` from `.workflow/state.json` and the lane
files; change them through the scripts only.

**Plan:** Step 2: reasoning control for Qwen4 (effortctl, Tier B tasks, release v0.3.0)  
**Phase:** P3

## Tasks

| id | title | status | lane | review |
|---|---|---|---|---|
| T-201 | Housekeeping after the Step 2 import | done | 1 | none |
| T-202 | Recon (read-only, plus the fallback canary) | done | 1 | none |
| T-203 | Kit fixes queued after Step 1 | accepted (judgement) | 2 | post |
| T-204 | Step 1 re-derivations: per-request usage and the creation-month table | accepted (judgement) | 2 | post |
| T-205 | Pinned llama.cpp builds beside b12208 | accepted (judgement) | 1 | post |
| T-206 | Download Qwen4-35B-A3B, check its MTP heads and record its pin | done | 3 | none |
| T-207 | effortctl skeleton: the pass-through proxy with full logging | accepted (judgement) | 1 | post |
| T-208 | Tier B: the generation job | accepted (judgement) | 3 | post |
| T-209 | Step 2 run executor: arms B and E with the proxy in the path | accepted (judgement) | 1 | post |
| T-210 | Continuous sessions: start, graceful stop, health check and watchdog | accepted (judgement) | 2 | post |
| T-211 | Step 2 statistics, pilot rule, shares, report and criteria | accepted (judgement) | 3 | post |
| T-212 | Probe tools: speed, MTP check, switching, leak and overhead tests | accepted (judgement) | 2 | post |
| T-213 | Scouting with dsh on the newest build (daytime; never evidence) | done | 1 | none |
| T-214 | Pin day: llama.cpp tag, model re-check and canary | done | 1 | none |
| T-215 | Official recon on the pinned build | accepted (judgement) | 1 | post |
| T-216 | Tuning probe: stock, vendor-recommended features only | accepted (judgement) | 1 | post |
| T-217 | Speed gate | done | 1 | none |
| T-218 | Dev smoke runs, the decision point and policy v1 | superseded (judgement) | 1 | post |
| T-219 | Policy check on dev tasks, and freeze | in-progress | 1 | post |
| T-220 | Tier B admission, campaign plans, identity baseline and pre-measurement checks | todo | 1 | post |
| T-221 | Pilot, quality gate and scope | todo | 1 | post |
| T-222 | Ornith archive script | done | 2 | none |
| T-223 | Measured campaign, report and criteria | todo | 1 | post |
| T-224 | README, Step 2 report, write-up, effortctl docs, addendum, changelog | todo | 1 | post |
| T-225 | Scrub, release checks and a rehearsal of the tool's split | todo | 1 | post |
| T-226 | Completion report and planning-chat review | todo | 1 | none |
| T-227 | Release v0.3.0 and the tool's own repository | todo | 1 | none |
| T-228 | First light: Qwen4 on the newest build (not evidence) | done | 1 | none |
| T-229 | Tier B: baseline-failing tests, R31 sub-check reasons and a 160-candidate limit | accepted | 3 | post |
| T-230 | Quant study, layer 1: speed, memory, closeness to UD-Q4_K_XL and CRUXEval-O (not evidence) | done (judgement) | 1 | none |
| T-231 | Quant study, layer 2: the dev tasks on the baseline and Zack's finalists (not evidence) | done (judgement) | 1 | none |
| T-232 | Quant study controls: does our setup compute the models correctly? (not evidence) | done (judgement) | 1 | none |
| T-233 | Step 2 run logs: the campaign in the directory name, and the stray stub record | superseded | 2 | post |
| T-234 | Step 2 run logs: the campaign in the directory name (replaces T-233) | accepted (judgement) | 2 | post |
| T-235 | Quant study: clean closeness of C2 and C6 to UD-Q4_K_XL (not evidence) | done (judgement) | 1 | none |
| T-236 | Quant head-to-head, preparation: cleanup, downloads, MTP head check, BigCodeBench-Hard setup (no GPU) | done (judgement) | 1 | none |
| T-237 | Quant head-to-head, stage 1: C2 against C6 on BigCodeBench-Hard (not evidence) | done (judgement) | 1 | none |
| T-238 | Model switch to C2: pin, head record and cleanup (no GPU) | done (judgement) | 1 | none |
| T-239 | Tests must not write run records into the repo's data/ (no GPU) | done (judgement) | 1 | none |
| T-240 | MTP diagnosis on the pinned build, and MTP at depth 1 if the differences are numerical noise | accepted (judgement) | 1 | post |
| T-241 | Series tools: the runner must not see its own wrappers, start confirms the runner, health units and free space (no GPU) | accepted (judgement) | 1 | post |
| T-242 | The series link sampler records real samples (no GPU) | accepted (judgement) | 1 | post |
| T-243 | Close T-218 under E-058 and E-059: check its decision point and policy v1, with the dev smoke series' ESCALATE status accepted | accepted (judgement) | 1 | post |
| T-244 | Policy revision before the policy check: D31's compaction classifier, budget options from dev data, policy v2 (no GPU) | accepted (judgement) | 1 | post |
| T-245 | Series runner: no watchdog kill during model load, and R17's re-run after an infrastructure error (no GPU) | done (judgement) | 1 | post |

## READY (grouped by lane)

_(none)_

## Escalation queue

_(none)_

## Review queue

_(none)_

## Lanes

| lane | lock | worktree | tasks |
|---|---|---|---|
| 1 | pid 2676735 | - | - |

## Last events

- 2026-12-12T14:42:22Z resumed T-245 — from S1
- 2026-12-12T14:48:56Z step-done T-245 — S1: S1(a) reproduced: tests/bench/test_step2_watchdog.py::test_starting_phase_without_proxy_is_not_proxy_died, ::test_slow_model_load_is_not_killed and ::test_watchdog_aborts_nothing_while_the_model_loads fail on the committed code with 'proxy-died' (watchdog.py:65-69,167-176,217-231); agent proxy death still triggers. S1(b) under E-067 rule 3: not reproducible from the committed code. Reproductions: five complete dev blocks then one infra attempt re-runs as a2 (test_recorded_sequence_reruns_the_infra_attempt passes). Rule 1 writers of the series STOPPED state: series.py:1215-1217 (from _Stop at 1212, 1288, 1362, 1374, 1376, 1403, 1406, 1413) and series.py:1235 (finally, incl. KeyboardInterrupt); also non-series status files campaign/book.py:240, campaign/run.py:242/300/303, admit/job.py:293, tierb/job.py:887; stop request scripts/step2-campaign.sh:245; reset-stale series.py:1540/1544. Rule 2 real-process scratch test: real Step2Server.launch + watchdog.abort_proxy topology has runner sid/pgid 2681871 and server pid 2681913 sid 2681906 pgid 2681913; stop-server.sh method=sigint exit_code=130, runner alive and received no signal (separate session). SIGINT to the runner during an attempt records STOPPED reason=none with summary (not infra-errors); SIGTERM leaves RUNNING with no summary. Neither reproduces the recorded state.
- 2026-12-12T15:04:30Z step-done T-245 — S2: Watchdog: Snapshot.proxy_started; evaluate() returns proxy-died only when proxy_started and not proxy_alive; AttemptProbe records proxy_started from proxy.jsonl or a live proxy pid, so the starting/loading phase is bounded only by launch-server's health timeout and W. Series: the three infra stops now name branches infra-excluded (two attempts, unit excluded), infra-consecutive (three consecutive) and incomplete-blocks (the old 1413 fall-through, distinct reason); every session end prints SESSION-STOP series=... status=... reason=... branch=... unit=... attempt=... from _session's finally (link overrides named). Tests: tests/bench/test_step2_watchdog.py (starting phase, slow load, abort not run, agent proxy death) and tests/bench/test_step2_series.py (recorded-sequence a2, infra-excluded log, infra-consecutive log, incomplete-blocks stop) all pass; runbook updated.
- 2026-12-12T15:05:13Z step-done T-245 — S3: A1: pytest 1771 passed, 2 deselected (388.20s), ruff check passed, ruff format --check 623 files already formatted, shellcheck step2-campaign.sh exit 0. A2: both git diff --quiet checks exit 0. A3: no llama-server and the recorded status line is unchanged. Committed a4070a7; progress-log entry names E-066, E-067, S1(a), the S1(b) not-reproducible finding and both causes. No series started, reset or stopped; no record, log or series state edited.
- 2026-12-12T15:11:50Z done T-245 — accept run at 2026-12-12T15:05:15Z

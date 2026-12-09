# Review T-211 (cycle 1)

## Model

deepseek-v4.1-flash-1017 (the same model line the config records for executor and reviewer).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-211` myself (run 1, failures 0) and ran the light
commands directly. No acceptance item is heavy: T-213 (lane 1, GPU, in progress) has no
bearing here, so nothing was DEFERRED.

| item | verdict | note |
|---|---|---|
| A1 `pytest -q <four new files> tests/bench -m "not gpu and not docker"` | PASS | `wf.sh accept` A1 PASS; the four new files alone: `44 passed in 1.47s`. |
| A2 `ruff check`, `ruff format --check`, `git diff --quiet step-1-final -- <Step 1 tests>` | PASS | `All checks passed!`; `118 files already formatted`; test-file diff exit 0. Step 1's tests are unchanged. |
| A3 `step2 render-check` | PASS | `RENDER-CHECK identical ignored=1`, matches `^RENDER-CHECK identical ignored=[0-9]+$`. |
| A4 `check_doc_numbers statistics.md` + clean frozen deps | PASS | `5 numbers verified, 13 sources`; `git status --porcelain -- pyproject.toml uv.lock src/smallpc` empty. |
| A5 pilot-analyze/criteria/devcheck `--help` | PASS | All three greps satisfied. |
| A6 manual (R9/R18/R20/R21/R25/R26/R34/D32 word for word; blindness; only ratio+Δ results; realistic fixtures; no new dependency; Step 1 unchanged; every item tested) | FAIL | R20's primary/guard designation is reversed in both the doc and the generated report (F-1); the generated report fails `check_doc_numbers` (F-2); B9 passes an admission record with no checks (F-3); the report ignores `scope-reduced.json` (F-4); B12's arm-E flag is missing (F-5); the criteria PASS line is not the card's exact output (F-6); R9's infra/extra reporting is incomplete (F-7); the pilot quality-gate upper bound is untested (F-8). Blinding, the six D32 shares, the EM censoring fit, the pilot cap/margin/Tier B rules and the no-new-dependency/Step-1-unchanged claims held. |

Note: the executor's own `.workflow/acceptance/T-211.json` was absent from the merged tree
(`git log --all -- .workflow/acceptance/T-211.json` is empty); my `wf.sh accept` created run 1,
which is untracked. `wf.sh done` requires a record, so one existed in the lane-3 worktree but
was never committed. Not a code defect, but the task's acceptance evidence is regenerable
only because the reviewer re-ran it.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MAJOR | FIX-CODE | `docs/bench/step2/statistics.md:33-35`; `src/smallbench/step2/report.py:362,390` | R20 says "The primary result is the agent-time ratio E/B on Tier A … The guard is Δ"; T-223's manual criterion repeats "the time ratio (primary) and Δ (guard)". The doc labels Δ "primary" and the time ratio "secondary", and the rendered report headings say `## Primary: Δ …` / `### Secondary: agent-time ratio`. Relabel in both: time ratio = primary result, Δ = guard. |
| F-2 | MAJOR | FIX-CODE | `src/smallbench/step2/report.py:372-381,401-410,435-437` (and the other table-row appends); `tools/check_doc_numbers.py` | Generating the report from the test fixture and running `check_doc_numbers` gives `32 of 47 numbers unverified` (s2-milestone) and `34 of 47` (s2-tierb); e.g. `| outcome | 0.12 | 0.25 | …` fails. Rule 1 requires every number to trace, and T-223's acceptance runs `check_doc_numbers.py` on both reports. Table rows carry the derived marker only on the line after the table; put `{d}` on every numeric row (or on the table header isn't enough). |
| F-3 | MAJOR | FIX-CODE | `src/smallbench/step2/criteria.py:36-42,106,115`; test gap `tests/bench/test_step2_report.py:384` | `_all_pass(None)` returns `True`, so a B9 record `{"task": "b0", "verdict": "admitted"}` with zero checks passes. Demonstrated: `criteria.check("B9", …)` returned `(True, '6 Tier A and 2 Tier B tasks admitted')`. Require every R15/R31 check key to be present and passing (e.g. `.get(c) or {}` with an explicit `"pass"` test), and add the missing-check test. |
| F-4 | MAJOR | FIX-CODE | `src/smallbench/step2/report.py:225-226,275-276,557-559` | D35: `scope-reduced.json` "replaces scope.json's block count for status, verify, the criteria and the reports". `analyze_campaign` loads every record of the campaign and only notes that a reduction exists; after `set-scope --reduce-to-done`, partial runs from dropped blocks would enter the headline analysis, while `criteria` B8 uses `in_scope_blocks()`. Filter tasks/records to the reduced blocks for the campaign and name the decision id in the note. |
| F-5 | MINOR | FIX-CODE | `src/smallbench/step2/criteria.py:198-210`; `src/smallbench/step2/report.py` per-arm table | B12: "Arm E is reported and flagged if outside [20%, 80%]". The report shows E's rate but nothing flags it when outside, and `check_b12` only checks B. Add the flag (report line and/or criteria reason). |
| F-6 | MINOR | FIX-CODE | `src/smallbench/step2/cli_analysis.py:95` | The card says the command prints one line, `B<n> PASS` or `B<n> FAIL <reason>`. The implementation prints `B8 PASS 32 units complete, 0 excluded`. Print the bare `PASS` word on success. |
| F-7 | MINOR | FIX-CODE | `src/smallbench/step2/report.py` (no infra section; `_per_arm_extras` at 160-200) | R20 applies R9 as written, which reports infrastructure-error attempts' count and server time separately and lists per-step new/generated tokens, prefill vs generation time, max context/near-65,536 share, VRAM/paging and time/request-cap hits. The new report has none of these (the Step 1 report has an "Infrastructure-error attempts" and "Exploratory extras" table). T-223's conditions log lists infra errors and re-runs but not their server time. Add the Step-1-style tables; the record fields already exist. |
| F-8 | MINOR | FIX-CODE | `tests/bench/test_step2_pilot.py:143` | The card asks for tests of "every pause condition". Only the quality gate's below-25% direction is tested; the above-80% direction (and its `quality-gate` reason) is untested. Add the upper-bound case. |

Judgement calls recorded rather than raised as findings: `s2-pilot.json` carries extra
context keys beyond D35 (`pilot.py:211-219`) — additive and documented as consumer-ignored,
so likely acceptable, but D35 is a frozen interface and this was a decision the card did not
explicitly grant; the censoring bootstrap prints a CI from the converged subset even when
`not_estimable` is true (edge case); `stats.outcome`'s undefined-ratio message says "arm B's
resolved rate is 0" for the n=0 case (edge case); the `context_overflow` fixture is asserted
not to appear in the report rather than to be handled in a specific way.

## Task verdict

changes-requested

## What I did not verify

- No real campaign or pilot data exists yet. The report, pilot, shares and criteria paths
  were exercised through the test fixtures and static reading; I did not render any real
  `s2-milestone.json`/`s2-tierb.json`/`s2-pilot.json`. The creation-month table's 54-task id
  coverage against `data/bench/sources/pool-2026.json` was checked; its rendering was not.
- The censoring EM fit was re-derived by reading, and its 200-replication recovery test was
  run; I did not run a larger Monte Carlo or stress its 500-iteration/1e-8 convergence limit
  on realistic campaign sizes.
- I ran the four new test files (44 passed) and each mechanical acceptance command; I relied
  on `wf.sh accept` for the wider `tests/bench -m "not gpu and not docker"` run rather than
  re-running the full suite a second time.
- T-213 (lane 1, GPU scouting) is in progress. T-211's acceptance items are all CPU, so no
  heavy item was deferred and no GPU work was run. I did not inspect T-213 or the lane merge.
- The future Tier B admission record written by T-220 was not checked against B9's expected
  shape beyond the card's "every R31 check, the verdict" wording; T-220 may use different key
  names/verdict values. B9 is also broken for missing checks (F-3) independently of that.
- I did not run a real llama-server, so the request-field names used by the shares/pilot/
  report are checked against T-209's record builder and the proxy design doc, not observed
  values.
- I did not verify the origin of the missing executor acceptance record (the lane-3 worktree
  is gone); I only established that it is not in any commit.
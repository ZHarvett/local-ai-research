# PLAN-ADDED — cards appended by sessions

### T-120 — E-022 storage gates and re-run-aware admission accounting
id: T-120
title: E-022 storage gates and re-run-aware admission accounting
phase: P2
depends_on: T-113
lane: 1
resources: light
files_read: docs/decisions.md, escalations/E-022.md, docs/bench/admission.md, src/smallbench/images/manager.py, src/smallbench/admit/job.py, src/smallbench/run/unit.py, src/smallbench/run/env.py
files_write: src/smallbench/images/manager.py, src/smallbench/run/env.py, src/smallbench/run/unit.py, src/smallbench/admit/job.py, tests/bench/test_images.py, tests/bench/test_run.py, tests/bench/test_admit.py
gates: none
review: post
preconditions:
  - cmd: grep -q "DECISION E-022" docs/decisions.md
    expect: exit_code 0
steps:
  - S1: Add a shared storage-gate helper (run/env.py) implementing E-022 rule 4 — os.stat('/var/lib/containerd').st_dev == os.stat('/mnt/data').st_dev, root filesystem free >= 10 GB, /mnt/data free >= 20 GB — with injectable probes. Wire it into ImageManager.ensure (images/manager.py) so it runs before every pull and every archive load; on any failure the manager does not pull or load and raises a StorageError the caller turns into ESCALATE. The 40 GB docker system df cap is unchanged. (redo-safe)
  - S2: E-022 rule 5 — run the same storage gate in the GPU-session pre-flight (run/unit.py) after the E-019 idle-link check and before the GPU lock / image step; a failure stops the session before any GPU time is logged (one-line ESCALATE reason). (redo-safe)
  - S3: E-022 rule 3a/3b — make admit status and admit verify (admit/job.py) count the newest record per task id, so processed/admitted/dev/milestone/rejected reflect per-task outcomes after the E-022 re-runs rather than raw append-only rows; re-runs marked rerun:'E-022' do not count against the 100-processed cap. records.jsonl stays append-only. (redo-safe)
  - S4: Add/extend tests (tests/bench/test_images.py, test_run.py, test_admit.py) for the gate pass/fail, the pre-flight refusal, and the newest-record accounting; run uv run pytest -m "not gpu" and ruff. (redo-safe)
acceptance:
  - cmd: uv run pytest tests/bench/test_images.py tests/bench/test_run.py tests/bench/test_admit.py -m "not gpu" -q
    expect: exit_code 0
  - cmd: uv run python -m smallbench admit verify
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench/images/manager.py src/smallbench/run/env.py src/smallbench/run/unit.py src/smallbench/admit/job.py
    expect: exit_code 0
evidence: tests/bench/test_images.py, tests/bench/test_run.py, tests/bench/test_admit.py
estimate: 40m
decision_rights:
  - may: choose the StorageError type name and probe-injection style consistent with the existing code
  - must_escalate: any change to the 40 GB cap or the gate thresholds, the seed/order/set rules, or anything beyond E-022 rules 3-5

### T-121 — Reviewer calibration after the executor switch
id: T-121
title: Reviewer calibration after the executor switch
phase: P2
depends_on: T-120
lane: 1
resources: light
files_read: docs/recon/executor-model.txt, docs/WORKFLOW.md, git show 18112bf, docs/recon/reviewer-calibration.md
files_write: docs/recon/reviewer-calibration.md
gates: none
review: post
preconditions:
  - cmd: test -f docs/recon/executor-model.txt
    expect: exit_code 0
steps:
  - S1: In a scratch copy under /tmp (never in the repo), take the T-120 diff (git show 18112bf) and plant exactly 3 defects of different kinds: (a) a wrong number in the accounting or an off-by-one in a calculation, (b) an acceptance criterion that no test covers, (c) a file written outside T-120's files_write. Keep the list of planted defects in a note under /tmp, outside anything the reviewer is given. (redo-safe)
  - S2: Give a fresh reviewer — a separate subagent, or the kit's post-review path if it accepts an external diff — only the planted diff and T-120's card text, never the planted-defect list, and have it review in the usual way. The repo stays unmodified: the planted defects exist only in /tmp. Record the review's findings verbatim. (redo-safe)
  - S3: Apply the rule PASS iff the review finds at least 2 of the 3 planted defects including (a). Write docs/recon/reviewer-calibration.md with a result line, the three planted defects, the review's findings and which planted defect each matches; commit. If FAIL, escalate (reviewer calibration) with the review output and stop; T-114's analysis does not resume. (not redo-safe)
acceptance:
  - cmd: test -f docs/recon/reviewer-calibration.md
    expect: exit_code 0
  - cmd: grep -qE '^result: PASS$' docs/recon/reviewer-calibration.md
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- src/smallbench tests/bench)"
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py docs/recon/reviewer-calibration.md
    expect: exit_code 0
  - expect: manual "The review saw only the planted diff and T-120's card text, not the planted-defect list or this card; the document quotes what the review reported and records exactly 3 planted defects; PASS is applied as at least 2 of 3 including (a); no planted defect reached the repo."
evidence: docs/recon/reviewer-calibration.md
estimate: 45m
decision_rights:
  - may: which accepted CPU-only task supplies the diff, the planted defect details, and the reviewer mechanism
  - must_escalate: a FAIL result; any wish to change the PASS rule or plant more than 3 defects

### T-122 — Bridge read timeout and dsh compaction for the 64K window
id: T-122
title: Bridge read timeout and dsh compaction for the 64K window
phase: P2
depends_on: T-121
lane: 1
resources: light
files_read: docs/decisions.md, escalations/E-023.md, src/smallpc/netbridge.py, src/smallbench/run/harbor.py, src/smallbench/agents/dsh.py, src/smallbench/run/unit.py, src/smallbench/run/record.py, configs/harness/dsh.cordis.patch.yml.tmpl, configs/harness.toml, src/smallpc/harness.py, third_party/node/node_modules/@deepseek-ai/dsh-compaction-basic/README.md, third_party/node/node_modules/@deepseek-ai/dsh-compaction-basic/lib/index.js, data/bench/runs/milestone/, docs/bench/runbook.md
files_write: src/smallpc/netbridge.py, configs/harness/dsh.cordis.patch.yml.tmpl, src/smallpc/harness.py, src/smallbench/agents/dsh.py, src/smallbench/run/unit.py, src/smallbench/run/record.py, tests/test_netbridge.py, tests/test_harness.py, tests/bench/test_run.py, tests/bench/test_dsh_agent.py, docs/recon/dsh-compaction.md, docs/bench/pilot-decision.md, docs/bench/pilot-conditions.md, data/bench/analysis/pilot.json, data/bench/runs/milestone/, data/bench/runs/superseded/pilot-v1-E-023/, docs/progress-log.md
gates: GPU smoke check (E-023 rule 2e): close other apps, keep the PC on mains power and reply go on this quiet machine; the session then runs dev tasks only, stock arm at 64K, in D12 canonical order until one run records compaction_events >= 1, at most 3 runs or 2 GPU hours. If no run compacts or any run ends in TRANSPORT, the session escalates.
review: post
preconditions:
  - cmd: grep -q "DECISION E-023" docs/decisions.md
    expect: exit_code 0
  - cmd: test -d data/bench/runs/milestone
    expect: exit_code 0
steps:
  - S1: Bridge (E-023 rule 1a). In src/smallpc/netbridge.py keep the 10 s timeout for connecting only; immediately after the connection is made set both sockets to blocking with settimeout(None), leaving the connect call's timeout=10. Nothing else in netbridge changes. Add tests/test_netbridge.py with (i) a fake server that stays silent for 12 s and then replies, with the reply arriving through the bridge intact, and (ii) connected sockets whose gettimeout() is None while the dial still uses a 10 s timeout. (redo-safe)
  - S2: Compaction (E-023 rule 1b). Render a dsh-compaction-basic config into configs/harness/dsh.cordis.patch.yml.tmpl for both arms: auto true, thresholdRatio left at 0.8, headroomTokens 8192 unless dsh-compaction-basic's README gives an explicit small-window value or formula; resolve the trigger with dsh's own formula floor(min(W*0.8, W-O-B)) and keep it greater than 0 and at most 65536-16384-4096 = 45056 (with W=65536, O=16384, 8192 gives 40960). maxTokens stays 16384 and nothing else in the harness config changes. Add a test in tests/test_harness.py that renders the profile at 64K and asserts the compaction entry, its headroomTokens value, and a resolved trigger inside that range. Write docs/recon/dsh-compaction.md, quoting the README line or recording why 8192 was used. (redo-safe)
  - S3: Records and logs (E-023 rule 1c). parse_events (src/smallbench/agents/dsh.py) returns compaction_events (an integer count from the transcript) and max_prompt_eval_ms (the largest prompt_ms); src/smallbench/run/unit.py writes both into the run record and src/smallbench/run/record.py declares them. Make dsh's warnings, including any compaction pressure-config warning, land in the per-run debug log that the executor copies to the transcript; if dsh needs a log-level flag or env var, add it in dsh_command. Add a fixture-transcript test that both fields reach the record. (redo-safe)
  - S4: Pilot v1 disposition (E-023 rule 3). git mv the 32 run records and status.json, unchanged, from data/bench/runs/milestone/ to data/bench/runs/superseded/pilot-v1-E-023/ (plan.json stays); add "Superseded by decision E-023 (pilot v1)" as the first line of docs/bench/pilot-decision.md and docs/bench/pilot-conditions.md, and mark data/bench/analysis/pilot.json superseded in a form its JSON accepts; the ledger is untouched and pilot v1's hours stay counted. Nothing from pilot v1 is reported as a result. (redo-safe)
  - S5: GPU smoke check (E-023 rule 2e), only after Zack's go on a quiet machine: dev tasks only, stock arm at 64K, D12 canonical order, until one run records compaction_events >= 1, for at most 3 runs or 2 GPU hours. It must record at least one compaction event, no TRANSPORT ending and a max_prompt_eval_ms value; put the results in docs/recon/dsh-compaction.md and log the GPU time in the ledger as smoke. If no run compacts within the limit or any run ends in TRANSPORT, escalate. (not redo-safe)
  - S6: Run the acceptance commands, record evidence and commit. (redo-safe)
acceptance:
  - cmd: uv run pytest -m "not gpu" -q
    expect: exit_code 0
  - cmd: uv run pytest tests/test_netbridge.py -q
    expect: exit_code 0
  - cmd: uv run pytest tests/test_harness.py tests/bench/test_run.py tests/bench/test_dsh_agent.py -q
    expect: exit_code 0
  - cmd: uv run ruff check src/smallpc/netbridge.py src/smallpc/harness.py src/smallbench/agents/dsh.py src/smallbench/run/unit.py src/smallbench/run/record.py
    expect: exit_code 0
  - cmd: test -z "$(ls data/bench/runs/milestone/*__a1.json 2>/dev/null)"
    expect: exit_code 0
  - cmd: test "$(ls data/bench/runs/superseded/pilot-v1-E-023/ | wc -l)" -eq 33
    expect: exit_code 0
  - cmd: grep -q "Superseded by decision E-023 (pilot v1)" docs/bench/pilot-decision.md
    expect: exit_code 0
  - expect: manual "tests/test_netbridge.py covers (a) a 12 s silent server whose reply arrives intact and (b) gettimeout() None with a 10 s connect; tests/test_harness.py renders 64K and checks the compaction entry, headroomTokens and trigger range; a fixture-transcript test covers compaction_events and max_prompt_eval_ms; docs/recon/dsh-compaction.md records the smoke check (at least one compaction event, no TRANSPORT, a max_prompt_eval_ms value, at most 3 runs or 2 GPU hours) and quotes the README line or why 8192 was used. The reviewer confirms every acceptance item above has a test or a recorded check."
evidence: tests/test_netbridge.py, tests/test_harness.py, tests/bench/test_run.py, tests/bench/test_dsh_agent.py, docs/recon/dsh-compaction.md
estimate: 3h
decision_rights:
  - may: test structure and names, helper names, the exact dsh log flag or env var that carries warnings, the headroomTokens value if the README gives an explicit small-window value in range (else 8192), and the JSON-safe way pilot.json is marked superseded
  - must_escalate: any change to maxTokens 16384, the 64K context or the 10 s connect timeout; a smoke that records no compaction event or ends in TRANSPORT; any need to change the pilot tasks, order or cap, or the analysis tool beyond reading the superseded marker; anything outside E-023's rules 1-4

### T-123 — Pilot v2 nights and the scope decision
id: T-123
title: Pilot v2 nights and the scope decision
phase: P2
depends_on: T-122
lane: 1
resources: light
authority: decisions E-023, E-024 and E-026
files_read: docs/bench/runbook.md, docs/bench/statistics.md, data/bench/runs/milestone/, data/bench/gpu-ledger.jsonl, configs/bench/
files_write: data/bench/runs/milestone/, data/bench/env/nights/, data/bench/analysis/pilot.json, docs/bench/pilot-decision.md, docs/bench/pilot-conditions.md, docs/decisions.md, docs/progress-log.md
gates: Pilot nights (about 1 or 2 nights; the pilot stops by itself after 8 tasks or 15 GPU hours). Each evening: close every app except one terminal, keep the PC on mains power, and run `cd /mnt/data/local-ai-research && bash scripts/bench-campaign.sh milestone 10` (10 is the number of hours; any whole number up to 14). If it refuses, it prints why; docs/bench/runbook.md says what to do. Don't use the PC until `cd /mnt/data/local-ai-research && bash scripts/bench-campaign.sh milestone status` no longer says RUNNING. Repeat each evening until that status line says INTERIM, then reply go. If it ever says ESCALATE or BUDGET, reply go and say so.
review: post
preconditions:
  - cmd: test -f data/bench/runs/milestone/plan.json
    expect: exit_code 0
steps:
  - S1: Run `uv run python -m smallbench campaign status milestone`. If it says NOT-STARTED, RUNNING or STOPPED, the go came too early: complete no step, re-open this card's gate the way the kit opens a gate (`bash scripts/wf.sh gate-wait`, arguments as docs/WORKFLOW.md gives them) with the same gate text, tell Zack the status line, and end the session. If it says ESCALATE or BUDGET, escalate with the night's log excerpt and its R12, R13 or R16 evidence, and stop. (redo-safe)
  - S2: Run `pilot analyze milestone` and check docs/bench/pilot-decision.md with tools/check_doc_numbers.py. Write docs/bench/pilot-conditions.md with a sources line: each night's date, hours, commit, kernel, driver, executor model, blocks done, infrastructure errors and re-runs, the link summary and anything unusual. Add the two pooled tables E-023 rule 4 and E-024 rule 7 require: termination categories (using the diagnostic's categories), and compaction_events and compaction_completed (min, median and max for each, pooled). Commit the records, snapshots and the two documents. (redo-safe)
  - S3: Escalate (judgement: "pilot decision: time cap and task count"). The brief contains docs/bench/pilot-decision.md in full, the ledger total, the planned options (for each cap: N_c, projected total hours, the assumed-variance illustration) and the recommendation (or "inconclusive"), and no per-arm pilot figure, and asks for a DECISION giving the cap (20, 30 or 45 minutes), the number of milestone tasks N, and, if that choice projects beyond 45 GPU hours, an explicit yes or no to exceeding the soft target. Stop. (not redo-safe)
  - S4: After the DECISION, run exactly `campaign set-scope milestone --tasks N --cap-minutes C --decision E-NNN` with its values, adding `--over-soft-approved` only if the decision says explicitly that the soft target may be exceeded, append to docs/decisions.md the line `- Pilot scope: cap C minutes, N tasks (E-NNN)` with its values, commit, and append the progress-log entry. (not redo-safe)
acceptance:
  - cmd: python3 -c "import json; s=json.load(open('data/bench/runs/milestone/scope.json')); assert s['cap_minutes'] == 20 and s['n_tasks'] == 43 and s['decision'] == 'E-027' and s['over_soft_approved'] is False and s['campaign'] == 'milestone'"
    expect: exit_code 0
  - cmd: grep -qE '^- Pilot scope: cap (20|30|45) minutes, [0-9]+ tasks \(E-[0-9]+\)$' docs/decisions.md
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py docs/bench/pilot-decision.md && uv run python tools/check_doc_numbers.py docs/bench/pilot-conditions.md
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- data/bench/runs data/bench/env docs/bench)"
    expect: exit_code 0
  - expect: manual "The pilot decision document and the brief follow D13 exactly, contain no per-arm pilot figure, and label every pilot rate as not a result; the recommendation follows the stated rule; the scope written is exactly the decision's; no code changed after the first night (R14); the two E-023 rule 4 / E-024 rule 7 pooled tables are present."
evidence: docs/bench/pilot-decision.md, docs/bench/pilot-conditions.md, data/bench/analysis/pilot.json
estimate: 60m
decision_rights:
  - may: the layout of the conditions log
  - must_escalate: the scope decision (always); an ESCALATE or BUDGET status; any review finding that would change code (R14) rather than a document; any wish to change the cap candidates, the pilot rule or a set

### T-124 — Run loader reads the newest admission record
id: T-124
title: Run loader reads the newest admission record
phase: P2
depends_on: T-122
lane: 1
resources: light
authority: DECISION E-032 rule 1
files_read: src/smallbench/run/unit.py, src/smallbench/admit/job.py, data/bench/admission/records.jsonl, tests/bench/test_run.py, docs/bench/pilot-conditions.md
files_write: src/smallbench/run/unit.py, tests/bench/test_run.py, docs/bench/pilot-conditions.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: grep -q "DECISION E-032" docs/decisions.md
    expect: exit_code 0
steps:
  - S1: In src/smallbench/run/unit.py's load_run_task, take the newest admission record per task through the existing latest_records() function (src/smallbench/admit/job.py); nothing else in unit.py changes. Add tests to tests/bench/test_run.py with fixture rows: (i) first rejected, newest admitted -> loads the admitted row; (ii) a single admitted row -> unchanged; (iii) newest rejected -> refused with the same error as now; (iv) two admitted rows -> loads the newest. (redo-safe)
  - S2: Note the change in docs/bench/pilot-conditions.md and append the progress-log entry; commit. (redo-safe)
acceptance:
  - cmd: uv run pytest tests/bench/test_run.py -m "not gpu" -q
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench/run/unit.py tests/bench/test_run.py
    expect: exit_code 0
  - cmd: grep -q "latest_records" src/smallbench/run/unit.py
    expect: exit_code 0
  - expect: manual "The loader uses latest_records; the four fixture tests exist and pass; nothing else in unit.py changed."
evidence: tests/bench/test_run.py, src/smallbench/run/unit.py
estimate: 30m
decision_rights:
  - may: test fixture style and the small helper placement
  - must_escalate: any change beyond load_run_task, or a fixture case that cannot be reproduced

### T-125 — Token-field derivations in the report
id: T-125
title: Token-field derivations in the report
phase: P3
depends_on: T-123
lane: 1
resources: light
authority: DECISION E-033 rule 1
files_read: docs/decisions.md, escalations/E-033.md, data/bench/runs/milestone/, src/smallbench/report.py, src/smallbench/stats.py, src/smallbench/criteria.py, src/smallbench/pilot.py, src/smallbench/endpoint/bridge.py, src/smallbench/run/unit.py, tests/bench/test_report.py, data/bench/analysis/milestone.json
files_write: src/smallbench/report.py, tests/bench/test_report.py, data/bench/analysis/milestone.json, reports/bench/milestone.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: grep -q "DECISION E-033" docs/decisions.md
    expect: exit_code 0
steps:
  - S1: Rule 2 — over every step-level usage entry in the 204 milestone run records, count how many satisfy input + output + cache_read = total. Record the counts in the progress log. If any do not, list how many and one example, and escalate before changing anything. (redo-safe)
  - S2: Rule 3 — list every place in src/smallbench that derives a quantity from input_tokens, cache_read_tokens or their dsh names, with file:line and formula. Under the disjoint convention: new prompt tokens = input; whole prompt = input + cache_read; cache reuse share = cache_read / (input + cache_read). Fix every wrong derived-field formula in the same task; anything else escalates. (redo-safe)
  - S3: Rule 4 — tests: (a) a fixture with input 12, cache 40, output 3 and steps 2 gives new 6.0 and generated 1.5; (b) one test per other formula fixed under rule 3; (c) the existing cache-read-0 fixtures still pass. (redo-safe)
  - S4: Rule 5 — re-render with `report render milestone`, then diff data/bench/analysis/milestone.json against the previous version. Only the fields fixed under rule 3 may change; Δ, the time ratio, the R9 bootstrap and every criterion value must be identical. Record the diff summary in the progress log; if anything else changed, restore the previous files and escalate. (redo-safe)
acceptance:
  - cmd: uv run pytest tests/bench/test_report.py -m "not gpu" -q
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench/report.py tests/bench/test_report.py
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py reports/bench/milestone.md
    expect: exit_code 0
  - cmd: uv run python -m smallbench report render milestone
    expect: exit_code 0
  - expect: manual "The convention check and the audit list are in the progress log; the fixture (12, 40, 3, 2) gives new 6.0 and generated 1.5; only the derived token fields changed in the analysis diff, and Δ, the time ratio, the R9 bootstrap and every criterion value are identical; no run record, ledger line, outcome, scope or R17 decision changed."
evidence: src/smallbench/report.py, tests/bench/test_report.py, data/bench/analysis/milestone.json, reports/bench/milestone.md
estimate: 45m
decision_rights:
  - may: test fixture style; the exact form of a corrected formula; fixing a second wrong derived-field formula in the same task when rule 3 finds it
  - must_escalate: any change beyond a derived-field formula correction; any change to an outcome, a run record, the ledger, the scope or an R17 decision; any analysis value other than the fields fixed under rule 3 changing in the re-render

### T-126 — Loop tests independent of the host git identity
id: T-126
title: Loop tests independent of the host git identity
phase: P2
depends_on: T-102
lane: 1
resources: light
authority: DECISION E-039 rule 1
files_read: tests/test_wf_loop.py, tests/test_wf_step1_fixes.py, scripts/wf-loop.sh, docs/recon/bench-commands.env, docs/decisions.md
files_write: tests/test_wf_loop.py, tests/test_wf_step1_fixes.py, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: grep -q "DECISION E-039" docs/decisions.md
    expect: exit_code 0
steps:
  - S1: Rule 2 — in the environment that make_fixture and run_loop build for the loop, set GIT_AUTHOR_NAME=wf-test, GIT_AUTHOR_EMAIL=wf-test@example.invalid, GIT_COMMITTER_NAME=wf-test and GIT_COMMITTER_EMAIL=wf-test@example.invalid. Dummy values only; never a real name or email. Nothing else changes. (redo-safe)
  - S2: Rule 3 — reproduce the no-identity condition and prove the fix: run the no-identity pytest command from rule 3(a) (exit 0), and once show the two named tests failing under it at the pre-fix commit; run the full BENCH_CI_CMD under the same environment (exit 0), fixing any other test-only, same-cause failure in a test file and listing it; run ruff check and ruff format --check on the changed files; confirm `git diff --stat` lists only files_write paths; run scripts/release-check.sh (exit 0). Record the commands and results in the progress-log entry and commit. (redo-safe)
acceptance:
  - cmd: env -u EMAIL -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 uv run pytest -q tests/test_wf_step1_fixes.py tests/test_wf_loop.py
    expect: exit_code 0
  - cmd: env -u EMAIL -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 bash -c 'source docs/recon/bench-commands.env && eval "$BENCH_CI_CMD"'
    expect: exit_code 0
  - cmd: uv run ruff check tests/test_wf_loop.py tests/test_wf_step1_fixes.py && uv run ruff format --check tests/test_wf_loop.py tests/test_wf_step1_fixes.py
    expect: exit_code 0
  - cmd: bash scripts/release-check.sh
    expect: exit_code 0
  - expect: manual "The fixture environment sets the four dummy identity variables; the two named tests fail under the no-identity environment before the change and pass after; no real name or email appears; no file outside files_write changed; T-126 did not push."
evidence: tests/test_wf_loop.py, tests/test_wf_step1_fixes.py
estimate: 30m
decision_rights:
  - may: where in the fixture the environment is set; test fixture style
  - must_escalate: any production change (scripts/, src/, .github/); any failure that is not the host-identity kind; any use of a real name or email; any push

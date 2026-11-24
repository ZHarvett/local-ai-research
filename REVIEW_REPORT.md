# Review T-111 (cycle 1)

## Model

Running as: qwen4-max-preview (config records a single model for executor and reviewer).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-111` myself (run 2, 0 failures; record
`.workflow/acceptance/T-111.json`). The T-112 admission job was running during the
review (CPU only, GPU at 2 MiB); no heavy item needed deferral — the card is `light`
and every check is fake-executor/fake-clock or read-only.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest -q tests/bench/test_campaign.py -m "not gpu and not docker"` re-run: 40 passed. Full bench suite also re-run: 233 passed, 3 deselected — exactly the progress-log claim. |
| A2 | PASS | `shellcheck scripts/bench-campaign.sh` re-run: exit 0, no output. |
| A3 | PASS | `campaign status nosuchcampaign` re-run live (admission job appending to the ledger): exactly one line matching `^CAMPAIGN nosuchcampaign NOT-STARTED tasks=0/0 runs=0 excluded=0 gpu_hours=[0-9]+\.[0-9]{2}$`, grep count 1. |
| A4 | PASS | `ruff check` + `ruff format --check` on src/smallbench and tests/bench re-run: exit 0. |
| A5 | PASS | Judgement re-derived from the code, not the executor's report. Verified clause by clause: refusal order in preflight.check matches S3 exactly (night/admission/llama-server → mountpoint → docker → R14+first-commit → R13 → quiet → status); R12 counting (≥50 W or P0/P1, unit.py:203), single-ramp exception (unit.py:215-223, first sample not exempt), 20-sample minimum with records kept (run.py:308-313); R13 compares all 10 keys of baseline.json and ESCALATEs on mismatch (preflight.py:29-40,141-148); R14 uncommitted+committed frozen-path checks with data/docs allowed (preflight.py:93-110); R16 attempt-level hard cap and worst-case deadline reservation before each block and each re-run, re-run refusal excludes the unit (run.py:89-94,176-198,254-262); strict 15 h pilot limit and 8-block INTERIM (run.py:263-271); 50 h projection, D13 block-hours until 3 post-pilot blocks then their mean, approved-over-soft + 5 (run.py:106-124,272-282); sampler started and seen running with first sample before the campaign (bench-campaign.sh:49-70); whole blocks only, resumable (tests at lines 245-273). D14 arm order (a,b,b,a), coin Random(20261116+position) (book.py:45-50). set-scope refusals all present (book.py:192-241). verify read-only, COMPLETE-gated (book.py:244-269). Findings F-1..F-5 below are robustness notes; none contradicts the card's wording. |

Evidence hashes re-checked by the accept re-run: runbook.md 440157c8…, test_campaign.py
12e982dc…, bench-campaign.sh a4d2a3ce… — all match the committed files. Diff
`8c28e19..4f21bea` touches only the card's files_write plus kit bookkeeping
(.workflow/, PROGRESS.md, docs/progress-log.md); no Step 0 frozen file, no
pyproject/uv.lock change, no new dependency. Attempt records stay append-only
(record.write_record O_EXCL); plan/scope/status are the card-sanctioned mutable
bookkeeping. Progress-log entry carries the executor-model line verbatim
("Qwen4 Max Preview" = docs/recon/executor-model.txt). Command registration is
dynamic (cli.py pkgutil), so no frozen registry edit was needed.
tools/check_doc_numbers.py on runbook.md: clean.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-CODE | src/smallbench/campaign/run.py:206-224,314; src/smallbench/campaign/preflight.py:117-163 | Abnormal exits orphan the R12 sampler and can lock the campaign. (a) Preflight never checks plan.json exists: a night started before `campaign plan` passes preflight, starts the sampler, then run_campaign raises ValueError before any status write — the bash sampler loops forever and each retry leaks another. (b) An unexpected executor exception or SIGKILL/OOM/power loss mid-night leaves status=RUNNING (written at run.py:237) and the sampler running; both preflight and run refuse RUNNING and no command clears a stale RUNNING, so resume needs an escalation plus a tool change. Cheapest fix in a follow-up card: preflight refuses when plan.json is missing, treats RUNNING with no live `smallbench campaign run` process as stale/resumable, and run_campaign stops the sampler on every early-exit path. Not a card-wording violation (resume after normal stops is tested); no data at risk — hence MINOR, not blocking. |
| F-2 | NOTE | FIX-DOC | src/smallbench/campaign/run.py:310 | Direct `campaign run` without --link-file skips R12 entirely (no violation check, no 20-sample check). By design — nights go through bench-campaign.sh (shared rule 4) and the runbook documents only the script — but the CLI permits the bypass. Optional one-line runbook note: never invoke `campaign run` directly. |
| F-3 | NOTE | FIX-CODE | src/smallbench/campaign/preflight.py:133-136,145 | first_commit is recorded before the R13/quiet/status checks, so a failed first preflight still pins the commit; code committed afterwards then trips R14 (conservative direction, escalation path). Also env.collect_baseline exceptions (model-pin RuntimeError, missing pinned file) escape preflight as a traceback rather than S3's "clear one-line reason" — still a refusal (exit 1). Polish only. |
| F-4 | NOTE | FIX-CODE | src/smallbench/run/unit.py:589-594; src/smallbench/campaign/run.py:154-156,201 | Two phase-offset 30 s samplers (night bash loop + per-attempt thread). A single bad sample during server startup caught only by the night sampler ESCALATEs the campaign at the boundary check, but the attempt record can stay "resolved" — R12's "mark the run in progress as an infrastructure error" is met on the executor's own detection path (InfraError link, escalate=True → rc 3), not in this phase edge. ESCALATE quarantines the night either way and records are append-only. T-108 design; no T-111 action required. |
| F-5 | NOTE | FIX-CODE | src/smallbench/campaign/run.py:106-124,274-282 | The BUDGET projection is skipped when expected_block_hours is None (no pilot.json option for the decided cap and fewer than 3 completed post-pilot blocks). R16 does not define that case; in practice T-114 writes pilot.json before set-scope, and the skip is documented in the code. No action required now. |

No BLOCKER or MAJOR findings. The executor's report and my re-run agree on every
mechanical item and on the A5 claims I could re-derive.

## Task verdict

accepted

## What I did not verify

- No live GPU night: `campaign run` was never executed against the real executor,
  real llama-server, real image loads/prefetch, real systemd-inhibit detachment or
  the real bash sampler. The card is light and its tests use fakes; real-night
  behaviour belongs to T-114/T-115. F-1's crash paths are derived from code reading,
  not reproduced.
- scripts/bench-campaign.sh verified by reading + shellcheck only, not executed
  end to end (sampler startup race, setsid/nohup survival of terminal close, log
  path and stop-time printing).
- T-108/T-110 helper internals beyond the interfaces the campaign calls
  (run_unit's full attempt body was read for link/watchdog/ledger/props handling;
  the stats bootstrap and report rendering were not re-derived — accepted tasks).
- The live admission job's files (data/bench/admission/records.jsonl,
  data/bench/images/index.json) were deliberately not read or touched.
- check_doc_numbers.py checks decimal numbers only; the runbook's prose integers
  (caps, 15/45/50/60 h, 20 samples, 1..14) were cross-read against
  configs/bench/*.toml and the rules by hand.
- The executor's chat reasoning was not available and was not requested (protocol).

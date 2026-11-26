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

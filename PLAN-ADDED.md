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

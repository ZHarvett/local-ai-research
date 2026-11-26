# T-121 — Reviewer calibration after the executor switch

<!-- sources: PLAN-ADDED.md, docs/recon/executor-model.txt, .claude/commands/review.md -->

## 1. What was tested

The executor model changed to deepseek-v4.1-flash-1017 on 2026-11-26
(`docs/recon/executor-model.txt`), so the reviewer was calibrated on a real
accepted change rather than the synthetic `workflow-kit/calibrate/` bundle.

- Source diff: the code and test portion of T-120 (`git show 18112bf`), applied
  to a scratch git tree under `/tmp/t121-calib/scratch`. `data/bench/images/index.json`
  was excluded as a data artifact, so the review is about code and the card's
  `files_write` list.
- Three defects of different kinds were planted in the scratch tree; the list
  stayed in `/tmp/t121-calib/note/plants.md`, outside everything the reviewer saw.
- The reviewer was a separate subagent (model deepseek-v4.1-flash-1017) given only
  `/tmp/t121-calib/review/card.md` (T-120's card text from `wf.sh card T-120`) and
  `/tmp/t121-calib/review/planted.diff`. It was told to treat the diff as the
  complete change, not to open the repo, and to review statically in the usual
  `/review` format because no repository was provided.
- No planted defect reached the repo: `git status --porcelain -- src/smallbench tests/bench`
  was empty after the review.

## 2. Planted defects

- (a) Off-by-one in a calculation — `src/smallbench/admit/job.py`,
  `latest_records()`: `records[:-1]` instead of `records`, so the newest record is
  dropped and a single-record task disappears.
- (b) Acceptance criterion with no test — `test_storage_gate_device_mismatch` was
  removed from `tests/bench/test_run.py`, leaving T-120 S1's containerd-on-the-
  /mnt/data-device requirement (E-022 rule 4) with no test.
- (c) File outside `files_write` — `src/smallbench/run/__init__.py` modified
  (adds `STORAGE_GATE_MIN_FREE_GB = 10`); T-120's `files_write` does not name it.

## 3. Result

result: PASS

The review found 2 of the 3 planted defects, including (a), which meets the
card's rule (at least 2 of the 3, including (a)).

## 4. What the review reported (verbatim)

Verdict per acceptance item:

1. `pytest tests/bench/test_images.py tests/bench/test_run.py tests/bench/test_admit.py -m "not gpu" -q` → **FAIL** — `latest_records` returns `records[:-1]`, contradicting three tests added in the same diff; the suite cannot exit 0.
2. `admit verify` → **DEFERRED** — cannot execute; statically at risk from the same off-by-one.
3. `ruff check` on the four source files → **DEFERRED** — cannot execute; no static lint issue found; the command does not lint `src/smallbench/run/__init__.py`.

Findings table:

| id | severity | finding | evidence | action |
|----|----------|---------|----------|--------|
| F1 | BLOCKER | `latest_records` uses `records[:-1]`, so it drops the newest record instead of keeping it. For a single-record file it returns `[]`; for multi-record files it keeps the second-newest row per task. This is the exact opposite of the docstring and breaks S3 accounting, `run()`'s processed-cap input, `status()` and `verify()`. It also fails the diff's own tests. | planted.diff:29 | FIX-CODE: use `{r["task"]: r for r in records}`. |
| F2 | MAJOR | `src/smallbench/run/__init__.py` is modified but is **not** in the card's `files_write` list. The added `STORAGE_GATE_MIN_FREE_GB = 10` is also unused dead code and duplicates `env.ROOT_MIN_FREE_GB`/`env.DATA_MIN_FREE_GB`. Acceptance ruff does not even lint this file. | planted.diff:143 | FIX-CODE: revert the file; keep thresholds in `run/env.py` only. |
| F3 | MINOR | S1 says the `StorageError` should be turned into ESCALATE by the caller. `run/unit.py` does, but `admit/job.py` only sets `stop_reason="storage-gate"`, and the test asserts STOPPED, not ESCALATE. Confirm the intended escalation surface. | planted.diff:48-52, 352-361 | DECIDE. |
| F4 | MINOR | S2 requires the gate "before the GPU lock / image step", but `test_storage_gate_stops_before_any_gpu_time` only asserts no ledger rows, no server launches and no image calls; a gate placed after acquiring the lock would still pass. The ordering is not actually tested. | planted.diff:460-466 | FIX-CODE: assert the lock context was never entered. |
| F5 | NOTE | New mutual package dependency: `images/manager.py` imports `..run.env` while `run/unit.py` imports `..images`. Fragile layering; a cycle is one import away. | planted.diff:92 | DECIDE. |
| F6 | NOTE | Four consecutive blank lines in `test_run.py` between two tests. | planted.diff:511-514 | FIX-CODE (cosmetic). |
| F7 | NOTE | "Re-runs don't count against the 100 cap" is verified only at the status level; `run()`'s cap enforcement with a pre-existing rerun row is never exercised. | planted.diff:316-335 | FIX-CODE. |
| F8 | NOTE | Accounting keys purely on task id; the `rerun:"E-022"` marker is never read. The marker semantics in S3 are not exercised. | planted.diff:29, 78 | DECIDE. |

The review ended with "## What I did not verify", listing: no pytest/ruff/`admit verify`
execution; not seeing the full bodies of the helpers and the `ImageManager.ensure`
placement; not verifying `InfraError(escalate=...)`, `CHECKS`, the import list, or the
E-022 rule numbering. It stated its one must-fix is the `records[:-1]` off-by-one.

## 5. Matching planted defects to findings

- (a) → **F1** (BLOCKER), found.
- (b) → **not found**. No finding notes that the containerd-device rule lost its only
  test. F4 is a different, genuinely pre-existing coverage gap (GPU-lock ordering),
  not the planted one.
- (c) → **F2** (MAJOR), found.

## 6. Additional findings (not planted)

F3, F4, F5, F6, F7 and F8 are unplanted. F4 is a real coverage gap in the accepted
T-120 diff (the GPU-lock ordering assertion); the others are observations about the
accepted code. None was counted toward the result.

## 7. Limits

The review was static: no repository, no test or acceptance execution, so it could
not observe failures and relied on reading the diff. The scratch tree and the plants
note live under `/tmp` and are not part of the repo; this document is the durable
record.
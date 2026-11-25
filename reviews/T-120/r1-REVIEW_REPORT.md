# Review T-120 (cycle 1)

## Model

Running as: qwen4-max-preview (config records a single model for executor and reviewer).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-120` myself: run 2, 0 failures. Evidence-file hashes
(test_images.py 880dff4e…, test_run.py f4d44c94…, test_admit.py c2ee6ddd…) match the committed files.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest tests/bench/test_images.py tests/bench/test_run.py tests/bench/test_admit.py -m "not gpu" -q` → `93 passed in 10.34s`, exit 0 — matches the executor's 93. Note: `-m "not gpu"` does NOT exclude the two `@pytest.mark.docker` real-image tests in test_admit.py; they run against the real daemon and re-write `data/bench/images/index.json` `last_used` (see F-3). Run-2 output hash differs from run 1 only in pytest's timing text. |
| A2 | PASS | `uv run python -m smallbench admit verify` exit 0, empty output; output sha256 identical to run 1 (e3b0c442…). |
| A3 | PASS | `uv run ruff check` on the four source files → `All checks passed!` (19 bytes, hash identical to run 1). I also ran ruff check on the three test files and `ruff format --check` on all 7 changed files: clean. |

Independent re-derivation (beyond the mechanical acceptance):

- `admit status` → `ADMISSION COMPLETE processed=100 admitted=64 dev=10 milestone=54 rejected=36 reason=processed-cap` — byte-identical to the progress-log claim.
- records.jsonl: 112 raw rows = 100 first-pass + 12 `rerun:"E-022"`; newest-per-task = 100 distinct tasks, 64 admitted (10 dev / 54 milestone), 36 rejected. No dev task has a re-run row, so rule 3c ("dev stays exactly as admitted") is safe under newest-wins.
- `sets verify data/bench/sets/dev.json data/bench/sets/milestone.json` → SETS OK; manifests hold 10 / 54 tasks (reserved 115). docs/bench/admission-result.md's 47→54 milestone table is consistent.
- `uv run pytest tests/bench -m "not gpu" -q` → 253 passed in 31.25s (claim 253 ✓).
- `uv run pytest tests --ignore=tests/bench -m "not gpu" -q` → 1131 passed, 2 deselected in 277.70s (claim 1131 passed, 2 deselected ✓).
- 17 new test functions counted in the diff (5 admit + 4 images + 8 run) — matches the claim; they assert real side effects (no pull/load on gate failure, empty ledger and no server launch on pre-flight refusal, newest-wins counts, verify failure on a bad newest set record).
- Live `env.storage_gate()` on this machine: `[]` (root 38.3 GB ≥ 10, /mnt/data 125.5 GB ≥ 20, containerd st_dev equals /mnt/data's).
- No benchmark night running (milestone dir holds plan.json only); gpu-ledger.jsonl unchanged by T-120 (15 rows, last 2026-11-24). Frozen paths (src/smallpc/, configs/, scripts/, pyproject.toml, uv.lock, .github/, records.jsonl, sets/) untouched by the task diff. Commit messages carry no AI attribution; progress-log entry has the executor-model line matching docs/recon/executor-model.txt.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MAJOR | FIX-CODE | src/smallbench/endpoint/run.py:129-132 vs src/smallbench/run/unit.py:471-475; docs/decisions.md:1527 (rule 4) | The endpoint caller's `except DockerError` catches `StorageError` (its subclass) and raises `InfraError("image-load", …)` with the default `escalate=False` (unit.py:55) → exit 4, no ESCALATE. E-022 rule 4 requires ESCALATE on any gate failure for every image pull/load, and D20 endpoint runs can pull images. The manager still refuses the pull/load (the protection holds), endpoint runs are never measurement runs and use no GPU, so practical impact is low — but the escalation signal is missing on a real path and the gap is not in the executor's open issues. endpoint/run.py is outside T-120's files_write: fix in a follow-up card (an `except StorageError` branch with escalate=True + one test, ~5 lines). Shared rule 7 (escalate a scope mismatch) was not followed. |
| F-2 | MAJOR (pre-existing) | FIX-CODE | `uv run pytest -m "not gpu and not docker" --collect-only -q` → `ERROR tests/test_report.py`, `ERROR tests/test_stats.py` (import file mismatch), `Interrupted: 2 errors during collection`; .github/workflows/ci.yml:32; git provenance c4d8a7d / 880deb4 (T-110) | Single-process full-suite collection collides on basenames tests/test_{report,stats}.py vs tests/bench/test_{report,stats}.py (no package __init__.py, no importmode=importlib). The CI command uses exactly this form, so CI is red in this form. Pre-existing since T-110, disclosed by the executor, outside T-120's files_write; does NOT gate T-120 acceptance (A1 names three files). Needs its own card before B7/T-119 (green CI on the tag): __init__.py packages, unique basenames, or importmode=importlib (pyproject is card-gated). |
| F-3 | NOTE | FIX-DOC | commit 11ff4b4 (data/bench/runs/stub/pandas-dev__pandas-64104__S__5__a1.json), commit 18112bf (data/bench/images/index.json last_used), tests/bench/test_endpoint.py:510-516, tests/bench/test_admit.py:596-625 | Two data side effects are not spelled out in the progress-log entry: (1) the stub record index 5 was written by T-109's docker-marked end-to-end test `test_dsh_on_the_spike_task_against_the_stub`, which by design appends a new stub-campaign record per run (no GPU, no ledger — ledger_id null); the executor's `tests/bench` run triggered it, and my re-run appended index 6 the same way. The records pass `run check-record` and are inert to milestone analysis (per-campaign dirs); the commit message discloses the stub record ("stub test record"). (2) index.json last_used is re-written by the docker-marked admit tests inside the card's own A1 command — my re-run reproduced the identical write. Both are pre-existing, intentional, tool-written test behaviour, not hand edits; "code and tests only" is defensible. Optional remedy: one clarifying line appended to a future progress-log entry (append-only: do not edit the T-120 entry). |
| F-4 | NOTE | FIX-DOC | src/smallbench/campaign/run.py:285-294 vs :170-172 | The block-preload `contextlib.suppress(DockerError)` now also swallows StorageError; its comment ("the executor retries per unit (R17)") is stale for gate failures. Verified safe: the per-unit pre-flight gate (unit.py:346) returns 3 before any GPU/ledger time and the campaign maps rc 3 → `_NightStop("ESCALATE", "attempt-escalate")`, so a gate failure escalates the night rather than retrying. Fold the comment fix into F-1's follow-up card. |
| F-5 | NOTE | none | src/smallbench/run/env.py:96 (`min_gb * 1e9`) | The gate reads "10 GB / 20 GB" as SI 1e9, matching the codebase convention (image_max_gb*1e9, docker_ssd_cap_gb*1e9); the decision text is unit-agnostic. A GiB reading would differ ~7% at the boundary. Not a defect; recorded for transparency. |

## Task verdict

accepted

All three acceptance items PASS on my own re-run; S1–S4 are implemented and tested within the
card's writable scope, and every number in the executor's report re-derives exactly (status line,
112/100/12 rows, 64/10/54/36, 93/253/1131 tests, 17 new tests, ruff clean). F-1 and F-2 are real but
both live in files T-120's files_write forbids touching; the cheapest sufficient remedy is
follow-up cards (F-1 before any endpoint use on a storage-constrained machine; F-2 before T-119),
not a redo of T-120. If the planning chat reads rule 4 as requiring the endpoint wiring inside
T-120 itself, it may overrule to changes-requested; the executor's correct move would have been
an escalation brief (wf-escalate.sh), which remains available.

## What I did not verify

- The executor's chat reasoning (not available to the reviewer by design).
- Live gate-FAILURE behaviour on the real machine: that would need filling disks or unmounting
  /var/lib/containerd (destructive). Failure paths were verified through the injected-probe tests
  and code reading only; the live gate currently passes.
- The exact command line the executor ran at 10:31 UTC (inferred from the stub record's endpoint
  fields and tests/bench/stub_openai.py; the committed record itself is the evidence).
- GitHub CI's actual colour (no remote access; I ran the CI command form locally).
- The stub run's transcript content (gitignored; only the record was schema-checked).
- The docker-marked spike test's internal R15 container logs beyond its PASS.
- Files outside the task diff and the callers of the changed functions were not audited.
- Reviewer side effects left in the working tree: my accept re-run wrote run 2 to
  .workflow/acceptance/T-120.json; the A1 docker tests re-wrote index.json last_used; and my
  `tests/bench` re-run appended data/bench/runs/stub/pandas-dev__pandas-64104__S__6__a1.json via
  T-109's by-design append-per-run e2e test. Not hand-repaired (state discipline, append-only);
  the next bookkeeping commit should carry them.

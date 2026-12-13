# Review T-250 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1017. The same model executed the task; this review
re-derived every claim it could from the code, the machine and the evidence, and did not
read the executor's chat reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-250` myself (run 2, 0 failures). All mechanical items
passed; the judgement item was re-derived from this machine's real output.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Re-run exit 0: `pytest -m "not gpu"` selected 1820 tests (`1820/1822 collected, 2 deselected`), matching the progress log's `1820 passed, 2 deselected`; `ruff check` → `All checks passed!`; `ruff format --check` → `665 files already formatted`; `git diff --quiet step-1-final -- src/smallpc` silent. A1 took 379.7 s, under the 8-minute detach rule. |
| A2 | PASS | Re-run exit 0. Independently called `collect_identity(REPO_ROOT, full=True)`: all 13 `SCALAR_IDENTITY` keys non-null and `driver_cuda_version == "13.5"`. Every value in the progress log's S2 list reproduced exactly, including `nvidia_driver=620.85.02`, `kernel=7.3.8-1-cachyos`, `nvcc_version=13.5`, `docker_version=29.10.1`, `libcudart_sha256=778df777…ec749`, `llama_server_sha256=7cae8656…bb2bd6`. |
| A3 | PASS | Both commands silent: Step 1 test files unchanged from `step-1-final` (except the two the card excludes), and `test_admit.py`/`test_endpoint.py` unchanged from `1723d15`. |
| A4 | PASS | `pgrep -x llama-server` empty; `docs/progress-log.md:1759` holds the T-250 entry. |
| A5 | JUDGEMENT → PASS | This machine's real `nvidia-smi` prints `CUDA UMD Version: 13.5` and `nvidia-smi -q -x` prints `<cuda_version>13.5</cuda_version>`, matching E-075 and `docs/recon/T-202.md:145`. The new `_banner_cuda_version` (`series.py:593-596`, wired at `series.py:623`) accepts both `CUDA UMD Version:` and the older `CUDA Version:` form; the three tests in `tests/bench/test_step2_identity.py` pass. The diff changes only the parse — R23's key set and `compare_identity` are untouched. `data/bench/env/step2-baseline.json` has mtime `2026-12-13 02:02:43 +0200` (00:02:43Z), before the session start `00:21:19Z`, so T-250 neither wrote nor edited it. Every acceptance item is a command or this recorded judgement. |

Cross-checks beyond the mechanical items:

- `git diff --stat 478b920..HEAD` touches only the card's three files (`src/smallbench/step2/series.py`, `tests/bench/test_step2_identity.py`, `docs/progress-log.md`) plus kit state (`PROGRESS.md`, `.workflow/`).
- The progress log names E-075, lists every `SCALAR_IDENTITY` value, and carries the executor-model line; the recorded values all re-derived exactly (see A2).
- `docs/decisions.md` E-075 chooses option A and its rule 3 assigns regenerating the uncommitted baseline to T-220, matching the card's scope.
- The old banner form still parses (`CUDA Version: 12.2` → `12.2`) and a banner with no CUDA field returns `None`, as the tests assert.
- No other Python code parses this banner; the only other `CUDA Version` reference is `scripts/inventory.sh:313`, a frozen Step 0 inventory regex unrelated to R23.

## Findings

No findings.

## Task verdict

accepted

## What I did not verify

- The executor's chat reasoning (not available, by design).
- That T-220 will actually regenerate `data/bench/env/step2-baseline.json` with the fixed collector: the on-disk file is still the uncommitted T-220 baseline with `driver_cuda_version: null`. E-075 rule 3 assigns that to T-220, so it is not a T-250 defect, but it must happen before the freeze.
- `scripts/inventory.sh:313`'s own banner regex, which does not accept the UMD form; it is frozen Step 0 code and not part of R23.
- The full test suite's pass output text (I confirmed the selected count by collection and that the whole suite exited 0; I did not re-read all 1820 test names).
- No GPU item was deferred: the task is CPU-only and no series, llama-server or GPU lock was active.
- Series/Tier B state under `data/bench/cache/` and any lane worktree.
- My required re-run appended a second acceptance record to `.workflow/acceptance/T-250.json`; it is left uncommitted, as the reviewer makes no state changes outside the kit.
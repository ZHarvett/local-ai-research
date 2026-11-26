# Review T-122 (cycle 1)

## Model

deepseek-v4.1-flash-1017 (same model executed the work; reviewed adversarially, read-only).

## Acceptance verdicts

Guard passed (`guard: OK`). No GPU or exclusive-machine task was running (`pgrep` found no
llama-server/smallbench; `.locks/gpu.lock` not held), so nothing was deferred. I re-ran
`bash scripts/wf.sh accept T-122` myself: run 3, started `2026-11-26T12:43:56Z` at HEAD
`e25ecea`, **failures: 0**, evidence hashes identical to the recorded run 2.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Full non-GPU suite exit 0, 350.6 s (A1 alone is ~6 min). It appended `data/bench/runs/stub/pandas-dev__pandas-64104__S__11__a1.json` and changed `data/bench/images/index.json` — see N-2. |
| A2 | PASS | `tests/test_netbridge.py`: 2 passed in 12.2 s; the 12 s silent-server test really waits 12 s and receives the reply intact. |
| A3 | PASS | Exit 0, 1.5 s. The executor's run 1 failed this item (exit 2); see N-3 and F-2. |
| A4 | PASS | `ruff check` on the five named source files exit 0 (full `uv run ruff check` also passes). |
| A5 | PASS | `data/bench/runs/milestone/` holds only `plan.json`; no `*__a1.json`. |
| A6 | PASS | 33 files in `data/bench/runs/superseded/pilot-v1-E-023/` (32 run records + `status.json`), all pure renames (0-line changes in `67c5dcf`). |
| A7 | PASS | `docs/bench/pilot-decision.md` first line; `pilot-conditions.md` has the same first line too (S4 asked for both). |
| A8 | PASS (judgement) | Verified each described claim: netbridge 12 s + `gettimeout() is None` with dial timeout 10; `tests/test_harness.py` renders 64K and checks the compaction entry, `headroomTokens: 8192` and trigger 40,960; fixture tests cover `compaction_events`, `compaction_completed`, `max_prompt_eval_ms`; `docs/recon/dsh-compaction.md` records 1 run, 480 s (0.13 GPU h), `compaction/start` 1, `compaction/summary` 1, `max_prompt_eval_ms` 37,948.0, turn end `completed`, no TRANSPORT. The raw smoke record, ledger line 80-81 and the copied session log (start 1 / summary 1 / end 1) agree with the doc. |

The executor's report and my re-run agree on every acceptance item.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MAJOR | FIX-CODE | `uv run ruff format --check` → `3 files would be reformatted, 393 files already formatted`: `tests/test_netbridge.py:42,75`, `tests/bench/test_run.py:73,635`, `tests/bench/test_dsh_agent.py:86-88`. CI runs this step (`.github/workflows/ci.yml`, "Format check"), and all three files are T-122 additions/edits. | Run `uv run ruff format` on the three test files; re-run A1/A3 and `ruff format --check`. The card's A4 only runs `ruff check`, so it did not catch this. |
| F-2 | MAJOR | FIX-CODE | New empty `tests/__init__.py` (added in `67c5dcf`, not in the card's `files_write`) switches pytest to package import, so `from conftest import ...` now fails whenever a top-level test module is collected alone. `uv run pytest tests/test_render.py --collect-only` → `ModuleNotFoundError: No module named 'conftest'`; same for `tests/test_config.py`. 41 `from conftest import` lines exist. Only `tests/test_harness.py` was made self-contained, leaving the rest broken. | Delete `tests/__init__.py` (keep the local `REPO` in `test_harness.py`), then re-run A1/A3 and a single-file collection. The new tests do not need the package file. |
| F-3 | MAJOR | FIX-CODE | The new tests hard-import the Python 3.14-only stdlib module: `tests/bench/test_run.py:18` and `tests/bench/test_dsh_agent.py:10` `from compression import zstd`. `pyproject.toml:7` declares `requires-python = ">=3.12"`, `docs/plans/step-0-baseline.md:361` says "Python 3.12 or later", ruff targets `py312`, and CI uses the system interpreter (`python-downloads = "never"`). On a 3.12/3.13 runner A1/A3 fail at collection. The src decoder already falls back to the `zstd` CLI (`src/smallbench/agents/dsh.py:113-118`); the tests do not. | Build the fixture with a helper that falls back to the CLI (or `pytest.importorskip`), mirroring the src fallback; alternatively raise the declared floor to 3.14 and the ruff target. The former is cheaper and keeps the documented 3.12 promise. |
| F-4 | MAJOR | DECIDE | The smoke record and its ledger entry store the whole two-line file as `executor_model`: `EXECUTOR_MODEL="deepseek-v4.1-flash-1017"\n# History: Qwen4 Max Preview ...` at `data/bench/runs/smoke/pandas-dev__pandas-64104__S__0__a2.json:1409` and `data/bench/gpu-ledger.jsonl:80-81`, because `unit.executor_model()` (`src/smallbench/run/unit.py:158-159`) and `ledger._executor_model()` (`src/smallbench/ledger.py:20`) read the whole of `docs/recon/executor-model.txt`. The progress log claims the executor model is `deepseek-v4.1-flash-1017`; pilot v1 records say `Qwen4 Max Preview`. Root cause is T-121's `c530192`, but T-122's S5 is the first run data that carries it and every run from now on will. | Options: (a) FIX-DOC — make `docs/recon/executor-model.txt` a single line `deepseek-v4.1-flash-1017`, move the history note to a doc/progress log; (b) FIX-CODE — parse the `EXECUTOR_MODEL="..."` assignment in `unit.py` and `ledger.py`; (c) accept and document the raw line as the field value. (a)/(b) touch a file outside this card's `files_write`, hence DECIDE. The already-written smoke record is append-only and stays as-is; fix before T-114's pilot v2. |
| F-5 | MINOR | FIX-DOC | `docs/bench/pilot-conditions.md:4` still lists `data/bench/runs/milestone/status.json`, which S4 moved to `superseded/pilot-v1-E-023/status.json`; `uv run python tools/check_doc_numbers.py docs/bench/pilot-conditions.md` → `cannot read source: .../data/bench/runs/milestone/status.json`. T-114 S2 rewrites this file, but the committed repo currently fails a project check. | Point the sources line at the superseded path (or drop `status.json` from it). |

### Notes (not findings)

- **N-1** E-023 rule 5 (a run whose dsh log ends in TRANSPORT is an R17 infrastructure error:
  re-run once, then exclude) is not implemented; the progress log discloses it. Not a T-122
  acceptance item, but it must bind before T-114's pilot v2.
- **N-2** The acceptance suite is not hermetic: A1 writes `data/bench/runs/stub/...` and updates
  `data/bench/images/index.json` `last_used`. The executor committed S__8-10; my re-run left
  `data/bench/runs/stub/...S__11__a1.json` untracked and the index modified in the working tree
  (I did not revert append-only data). Confirm they are committed in the next bookkeeping commit
  and that the `stub` campaign is not analysed.
- **N-3** A3 failed on the executor's run 1 and passed after `tests/test_harness.py` was made
  self-contained. The edit is benign and does not weaken assertions, but it masks F-2 rather than
  removing `tests/__init__.py`.
- **N-4** `data/bench/analysis/pilot.json` is marked `superseded_by`, but
  `campaign/run.py:_read_pilot_json` does not read that marker, so it would still supply pilot
  v1's projected block hours until T-114 S2 rewrites the file. This is an internal R16 projection,
  not a reported result; confirm it before pilot v2.

## Task verdict

changes-requested

## What I did not verify

- The GPU smoke (S5) was not re-executed. I verified the run record, the ledger entry, the copied
  session log and `docs/recon/dsh-compaction.md` agree, but I did not start a model or repeat a
  GPU run.
- The real llama-server/netbridge path was not exercised; the bridge fix rests on the unit tests
  and the 37,948 ms prompt-eval in the smoke record.
- The CI runner's Python version is unknown (F-3 depends on it); the local interpreter is 3.14.10.
  I did not run the full CI (`uv sync --frozen`, shellcheck); I ran `ruff check` (pass),
  `ruff format --check` (fail, F-1), the acceptance suite and `check_doc_numbers.py` on the two
  pilot docs.
- I did not audit the dsh session-log format beyond the smoke log's event types and the
  concatenated-frame test.
- I did not check the archive/release/scrub steps, and I did not read the executor's chat
  reasoning (per protocol).
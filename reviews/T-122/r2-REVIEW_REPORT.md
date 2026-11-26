# Review T-122 (cycle 2)

## Model

deepseek-v4.1-flash-1017 (the same model executed the work; reviewed adversarially, read-only).

## Cycle context

Cycle 1 (`reviews/T-122/r1-REVIEW_REPORT.md`) returned `changes-requested` with F-1 to F-5
(MAJOR/MAJOR/MAJOR/MAJOR/MINOR). F-4 was escalated as **E-025** and decided option A (restore
`docs/recon/executor-model.txt` to one line). The kit shows `review_cycles["T-122"] = 2` and
`status = in-review`, i.e. cycle 2 was already opened at 13:04Z and the task was un-blocked after
E-025; I did not re-run `review-open` (it moves `done -> in-review` and would exceed the configured
`max_review_cycles = 2`).

## Acceptance verdicts

I re-ran `bash scripts/wf.sh accept T-122` myself on `main` at HEAD `bced9ee`, started
`2026-11-26T16:15Z`, finished `2026-11-26T16:21:25Z`: **run 6, failures: 0**. Its evidence hashes are
identical to the recorded run 5, and I re-hashed the five evidence files independently (same
sha256 prefixes below). No GPU or exclusive-machine task was running (`pgrep` found no
llama-server / `smallbench campaign run`; the GPU lock was not held), so nothing was deferred.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest -m "not gpu" -q` exit 0, 352.7 s, 1647 bytes of output. It appended `data/bench/runs/stub/pandas-dev__pandas-64104__S__13__a1.json` and changed `data/bench/images/index.json` — see F-6. |
| A2 | PASS | `tests/test_netbridge.py` exit 0, 12.2 s (the 12 s silent-server test really waits and the reply arrives intact). |
| A3 | PASS | `test_harness.py + test_run.py + test_dsh_agent.py` exit 0, 1.5 s; I collected them separately: 62 tests. |
| A4 | PASS | `ruff check` on the five named source files exit 0. I also ran `uv run ruff check` (all) and `uv run ruff format --check`: 398 files already formatted (cycle-1 F-1 fixed). |
| A5 | PASS | `data/bench/runs/milestone/` contains only `plan.json`; independently `ls .../*__a1.json` → 0. |
| A6 | PASS | 33 files in `data/bench/runs/superseded/pilot-v1-E-023/`; `git show 67c5dcf --name-status -M` reports 33 × `R100` (byte-identical renames) — 32 records + `status.json`. |
| A7 | PASS | First line of `docs/bench/pilot-decision.md` and of `docs/bench/pilot-conditions.md` is `Superseded by decision E-023 (pilot v1)`. |
| A8 | PASS (judgement) | Verified every clause: netbridge 12 s + `gettimeout() is None` with dial timeout 10 (`tests/test_netbridge.py:22,47`); `test_harness.py` renders 64K and asserts the compaction entry, `headroomTokens: 8192` and trigger 40,960; fixture tests cover `compaction_events`, `compaction_completed`, `max_prompt_eval_ms` and the `session-log` infra error; `docs/recon/dsh-compaction.md` records 1 run, 480 s (0.13 GPU h), start/summary/end 1/1/1, `max_prompt_eval_ms` 37,948.0, turn end `completed`, no TRANSPORT, and quotes the README formula and small-window line. I re-decoded the stored session log (1 start / 1 summary / 1 end) and re-derived `max_prompt_eval_ms` = max `prompt_ms` over the 57 requests = 37,948.0. |

### Cycle-1 findings: disposition on re-verification

| id | cycle-1 action | verdict now | evidence |
|---|---|---|---|
| F-1 | FIX-CODE | RESOLVED | `uv run ruff format --check` → exit 0, "398 files already formatted" (commit `19b4b1f`). |
| F-2 | FIX-CODE | RESOLVED, different remedy | The executor kept `tests/__init__.py` and added `sys.modules.setdefault("conftest", ...)` in `tests/conftest.py:12` instead of deleting the file as the recorded disposition said. Verified: `pytest tests/test_render.py` → 24 passed, `pytest tests/test_config.py --collect-only` → 48 collected, `pytest tests/test_harness.py --collect-only` → 18, and `pytest --collect-only -q` (whole suite) → 1392 tests collected with no "import file mismatch". The kept package file also removes T-120's recorded duplicate-basename collision. See F-2 below for the files_write point. |
| F-3 | FIX-CODE | RESOLVED | `tests/bench/test_run.py` and `tests/bench/test_dsh_agent.py` now build fixtures through a local `zstd_compress()` that falls back to the `zstd` CLI, mirroring `dsh.decode_session_log`; the hard `from compression import zstd` is gone from module scope. |
| F-4 | DECIDE → E-025 | RESOLVED | `docs/recon/executor-model.txt` is exactly one non-empty line (`wc -l` = 1, no `=`, no newline). A fresh read by `smallbench.run.unit.executor_model()` and `smallbench.ledger._executor_model()` both return `'deepseek-v4.1-flash-1017'`. The two-line smoke record and ledger lines 80-81 are unchanged (append-only), as E-025 rule 2 requires. |
| F-5 | FIX-DOC | RESOLVED | `docs/bench/pilot-conditions.md` sources line now names `data/bench/runs/superseded/pilot-v1-E-023/status.json`; `check_doc_numbers.py` on that file → "1 numbers verified, 5 sources". |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `docs/decisions.md:1605` (E-025 rule 4) says the `executor_model` newline/`=` pre-start check "is listed as a follow-up for T-119's pre-release checks, together with F-1 and F-2". No such listing exists: the T-122 open-issues block at `docs/progress-log.md:1011` names only E-023 rule 5, the smoke `a2`, and the post-review; no other file records it (`grep newline` hits only the decision text). | Append one line to the T-122 progress-log entry (append-only) listing the T-119 pre-release follow-up for the executor-model check, and recording that F-1/F-2 are fixed. Carried: it affects no acceptance item and should land before T-114's pilot v2 / T-119. |
| F-2 | NOTE | — | `tests/__init__.py` (new) and `tests/conftest.py:12` (modified) are outside the card's `files_write`, and the recorded cycle-1 F-2 disposition says "delete `tests/__init__.py`". The executor kept it and fixed the import instead. | No action. The deviation is justified and verified (full and single-file collection both work, and it removes T-120's basename collision); the card's `decision_rights` grants "test structure and names". |
| F-3 | NOTE | — | `docs/bench/run-record.md:77` lists `turn_end_reason` but not the three new public record fields (`compaction_events`, `compaction_completed`, `max_prompt_eval_ms`). The file is outside `files_write`. | Carry to T-114/T-116 when the record schema doc is next edited; no code or data impact. |
| F-4 | NOTE | — | `src/smallbench/agents/dsh.py:107` requires a log basename starting with `session`. `_write_artifacts` flattens the relative path (`--testbed--/session-….zstd` → `--testbed--__session-….zstd`), so a later re-parse of the *stored* transcript file against `is_session_log` returns False (my direct call on the flattened name gave 0/0). The live path is correct: the record stores the counts computed before flattening, and the run log is `session-…`, so the smoke record's 1/1 is right. | No action now; if a future analysis re-reads stored session logs, strip the flattened prefix or match on `session*.jsonl[.zstd]` anywhere in the name. |
| F-5 | NOTE | — | Commit `67c5dcf` is titled "compaction counts from the dsh session log (E-024 S3)" but also carries all 33 S4 renames. Content is correct (all `R100`); only the message is under-scoped. | No action. |
| F-6 | NOTE | — | The acceptance suite is not hermetic: run 6 appended `data/bench/runs/stub/pandas-dev__pandas-64104__S__13__a1.json` and modified `data/bench/images/index.json` (`last_used`); both are still in the working tree because `data/` is append-only. | Commit the stub artifact in the next bookkeeping commit (as runs 1-5 did) and do not analyse the `stub` campaign. |

## Task verdict

accepted

## E-025 rule 3 checks (as the decision requires in these notes)

- `docs/recon/executor-model.txt`: exactly one non-empty line, `deepseek-v4.1-flash-1017` (no `=`,
  no history line).
- `smallbench.run.unit.executor_model()` → `'deepseek-v4.1-flash-1017'`.
- `smallbench.ledger._executor_model()` → `'deepseek-v4.1-flash-1017'`.
- F-4 is resolved by E-025; the smoke record and ledger lines 80-81 keep the old two-line value
  (append-only) and must be mapped in any grouping, per E-025 rule 2.

## What I did not verify

- **The GPU smoke (S5) was not re-executed.** I cross-checked the run record, ledger lines 80-81,
  the stored session log, the events transcript and `docs/recon/dsh-compaction.md` against each
  other, but did not start a model.
- **The real path through Docker, `docker cp`, netbridge and a live dsh was not exercised.** The
  session-log copy, the `is_session_log` filter on real filenames and the bridge timeout rest on the
  unit tests, code inspection and the single recorded smoke run.
- **Python 3.12/3.13 was not available** (local interpreter is 3.14.10), so cycle-1 F-3's CLI
  fallback was inspected and is import-guarded, but not executed on 3.12/3.13; the CI runner's
  interpreter is still unknown.
- **CI was not run** (`uv sync --frozen`, shellcheck); I ran the acceptance suite, `ruff check`,
  `ruff format --check` and `check_doc_numbers.py` on the three changed docs.
- **E-025 rule 1's authorship** (that Zack, not the session, made the file edit) cannot be
  re-derived from the repo; the commit exists with the normal git identity.
- I did not audit the dsh README beyond the quoted formula and small-window lines, did not read the
  upstream dsh source, and did not read the executor's chat reasoning (per protocol).
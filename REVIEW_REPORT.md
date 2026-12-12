# Review T-248 (cycle 2)

## Model

deepseek-v4.1-flash-1017. The same model executed the task; I re-derived the
result from the card, the committed code and tests, the E-072 decision and my
own acceptance run, not from the executor's chat reasoning.

Cycle 2 was already open when this review started (`review_cycles.T-248 = 2`,
event `review-opened cycle 2` at 2026-12-12T22:15:58Z); `bash scripts/wf.sh
review-open T-248` therefore correctly refused with "task T-248 is in-review;
review-open needs done". No new cycle was opened.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-248` myself (record:
`.workflow/acceptance/T-248.json`, run 4, commit `e0e8145`, `failures: 0`):

| item | verdict | note |
|---|---|---|
| A1 | PASS | `tierb sets --help` and `tierb verify --help` exit 0; `data/bench/sets/tierb.json` still does not exist. |
| A2 | PASS | Re-ran: exit 0 in 380.8 s (full `pytest -q -m "not gpu"`, `ruff check`, `ruff format --check`, both Step 1 test-diff checks). |
| A3 | PASS | Re-ran: no `llama-server`; `docs/progress-log.md` carries the T-248 entry; `git status --porcelain -- data/bench` is empty. |
| A4 | PASS | Re-derived by reading the code and tests: `tierb sets`/`tierb verify` implement T-220 S3's text and its acceptance item 1; all seven S2 failure cases plus the two F-1 additions have tests (12 test functions); `src/smallbench/sets.py`, `src/smallbench/admit/` and the other Step 1 files are byte-identical to `step-1-final`; no GPU and no real Tier B data. |

Cycle-1 dispositions re-checked: F-1 (MAJOR, FIX-CODE) is fixed — the writer now
emits `records` alongside `records_file`, `verify` requires and checks both, and
`test_a_set_written_by_sets_drives_load_campaign_task` calls
`loader.load_campaign_task("s2-tierb", ...)` on a manifest the writer wrote (the
test would fail without the key, because the loader's fallback path does not
exist in the fixture tree). F-3 (NOTE, FIX-DOC) is fixed — the doc now names the
eight per-task files as the contract T-220 writes. F-2 was escalated as E-072
and decided as option A: T-220 writes the record in T-248's documented shape
(task = Tier B id, source_task = source task id, plus image and hub_dir);
T-248's code and `tierb-method.md` stay as they are, which matches the tree.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | NOTE | FIX-DOC | `docs/progress-log.md:1715-1716`; `tests/bench/test_tierb_sets.py` | The T-248 entry still says "10 tests" and describes the writer as naming only `records_file`; the final file has 12 tests and the writer also emits the `records` key (the cycle-1 F-1 fix, commit `a7510b7`). The entry is an accurate snapshot of commit `6cbfe2c`, so this is a stale-history note, not a false result. Cheapest: append one line to the progress log noting the cycle-1 fixes (append-only; do not rewrite the entry). Not blocking. |
| F-2 | NOTE | FIX-CODE | `src/smallbench/tierb/sets.py:106-111` | `verify` does `Path(data[key])` before any type check. A manifest whose `records`/`records_file` value is a non-string (e.g. an int in a hand-edited file) raises `TypeError` and the CLI tracebacks instead of printing a problem line; every S2 case still behaves correctly. Static reading only — the scratch-dir probe was refused by the environment, so this is not empirically observed. Cheapest: an `isinstance(data[key], str)` guard that appends a problem. Not blocking. |

## Task verdict

accepted

## What I did not verify

- Did not run `tierb sets` on real Tier B records: none exist
  (`data/bench/admission/tierb-records.jsonl` and `data/bench/tierb/` are
  absent), and the card forbids it; T-220 owns that run.
- Did not execute an `s2-tierb` unit or E-072 rule 3's dry load. The loader test
  proves the manifest key wiring with a fixture hub, not real Tier B files.
- Did not verify that T-220's executor will write `image` and `hub_dir` in each
  record. E-072 rule 1 requires them, but `tierb-method.md`'s record sentence
  does not list them and `tierb verify` does not check them (the decision
  deliberately leaves code and doc unchanged); rule 3's dry load is the stated
  guard, and that belongs to T-220's review.
- Did not inspect the full `pytest` output; I relied on the acceptance command's
  exit 0 and the recorded `1805 passed, 2 deselected`. Did not re-run the
  ad-hoc edge-case probe (permission refused), so F-2 is from reading the code.
- Did not read `PLAN.md` whole; read T-248's card, the E-072 escalation and
  decision, and the files the card names.
- No heavy items were deferred: T-248 is `light`, no GPU or exclusive-machine
  task was running (no `llama-server`, machine lock free), and every acceptance
  command is light.
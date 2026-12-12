# Review T-248 (cycle 1)

## Model

deepseek-v4.1-flash-1017. The same model executed the task; I re-derived the
result from the card, the committed code, the tests and my own acceptance run,
not from the executor's chat reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-248` myself (record: `.workflow/acceptance/T-248.json`,
run 2, `failures: 0`, commit `873f087`):

| item | verdict | note |
|---|---|---|
| A1 | PASS | `tierb sets --help` and `tierb verify --help` exit 0; `data/bench/sets/tierb.json` does not exist. |
| A2 | PASS | Re-ran: exit 0 in 380.9 s (full `pytest -q -m "not gpu"`, `ruff check`, `ruff format --check`, both Step 1 test-diff checks). |
| A3 | PASS | Re-ran: no `llama-server`; `docs/progress-log.md` carries the T-248 entry; `data/bench` clean. |
| A4 | PASS | The commands do what T-220 S3's text and its acceptance item 1 say; the ten fixture tests cover every failure S2 lists; the diff touches no Step 1 file; no real Tier B data and no GPU. Caveat in F-1: the manifest is not consumable by the campaign's own task loader, which the card's named readers do not cover. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MAJOR | FIX-CODE | `src/smallbench/step2/loader.py:66-72`; `src/smallbench/tierb/sets.py:66,87`; `tests/bench/test_step2_run.py:442`; `src/smallbench/step2/run.py:111-113` | The manifest `tierb sets` writes cannot drive an `s2-tierb` unit. `load_campaign_task` reads `manifest.get("records", DEFAULT_RECORDS)`, and `DEFAULT_RECORDS` is the Tier A `data/bench/admission/records.jsonl`; the writer emits only `records_file`, and `verify` rejects any other key set (`set(data) != {"tasks", "records_file", "sha256"}`). Loading a Tier B task therefore finds no record and raises `TaskError: task ... has no record ...`. The existing Tier B manifest fixture uses `"records"` (`test_step2_run.py:442`), so the established reader contract is the one the writer misses. Emit `records` with the same path alongside `records_file` (keep the card's key too), accept/require it in `verify`, and add a test that calls `loader.load_campaign_task("s2-tierb", <id>, root)` on a set the writer wrote. If the planning chat prefers changing `loader.py` instead, that file is outside T-248's `files_write` and needs a decision/card. |
| F-2 | MINOR | DECIDE | `src/smallbench/tierb/sets.py:62`; `src/smallbench/tierb/job.py:520-521`; `data/bench/cache/tierb-job/records.jsonl`; `PLAN.md:965`; `docs/bench/step2/tierb-method.md:154-159` | The admission-record schema T-248 assumes (`task` = Tier B id, separate `source_task`) is defined only in T-248's new doc. The existing job records use `candidate` for the Tier B label and `task` for the source task, and T-220's card names only "every R31 check, the verdict, the image id, the licence". If T-220 adapts the job records as-is and adds `verdict: admitted`, `tierb sets` keys the set by the source id and writes `source_task: null`; `verify` then rejects the file it just wrote ("every task field must be a string"). Options: (a) T-220 is required to write `task` = Tier B label plus `source_task` = source id, as `tierb-method.md` now documents; or (b) `tierb sets` accepts the job shape (`candidate`/`task`) and refuses clearly when neither shape matches. The record also needs `image` and `hub_dir` (or the set entries do), otherwise `load_campaign_task` falls back to `load_tasks()`/`ensure_hub(task_id)`, which would try a network `harbor download` for a Tier B id (`loader.py:73-82`, `admit/checks.py:94-109`). This is a planning-chat call before T-220 S3. |
| F-3 | NOTE | FIX-DOC | `docs/bench/step2/tierb-method.md:181-188` | The per-task file names (`statement.md`, `bug.patch`, `fix.patch`, `fail_to_pass.json`, `pass_to_pass.json`, `source_task.txt`, `licence.txt`, `generation_date.txt`) are a new contract: T-220's card lists contents, not names. No code change needed; T-220 already reads this document, so its executor must use these exact names. |

## Task verdict

changes-requested

## What I did not verify

- Did not run `tierb sets` on real Tier B records (forbidden by the card; the
  file deliberately does not exist and T-220 owns that run).
- Did not execute an `s2-tierb` unit or T-220 S3/S4 end to end. F-1 is derived
  from `loader.py` and the manifest code, not observed against real records; no
  Tier B admission records or per-task directories exist yet.
- Did not inspect the full `pytest` output; I relied on the acceptance command's
  exit 0 (the progress log reports 1805 passed, which I did not re-read).
- Did not read `PLAN.md` whole; read T-248's card, T-220's S3 and `files_read`,
  and the E-071 escalation/decision only.
- No heavy items were deferred: no GPU or exclusive-machine task was running
  (no GPU lock; `wf.sh status` shows T-220 in progress but not on the GPU), and
  every acceptance command is light.
- Did not verify the contents of the per-task files (none exist), nor the exact
  per-check shapes T-220 will write (`_all_pass` was tested only with
  `{"pass": true}` and boolean values).
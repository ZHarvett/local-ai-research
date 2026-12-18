# Review T-255 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1214. The same model executed the task, so every claim below
was re-derived from the card, the committed code, the acceptance record, the escalation
decisions and my own re-run — not from the executor's chat reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-255` myself: run 2 appended to
`.workflow/acceptance/T-255.json`, started `2026-12-18T13:33:21Z`, commit `69436f5`,
**failures: 0**. (The first recorded run was at `9614da3`.)

| item | verdict | note |
|---|---|---|
| A1 | PASS | Exit 0 in 380.0 s (full non-GPU suite, effortctl suite, ruff check and format). Independently: `uv run pytest -q -m "not gpu" --collect-only` → `1853/1855 tests collected (2 deselected)`; `uv run --package effortctl pytest -q effortctl/tests` → `47 passed, 1 deselected`; `uv run ruff check` → `All checks passed!`; `uv run ruff format --check` → `693 files already formatted`. |
| A2 | PASS | Exit 0. Reproduced directly: `uv run python -m smallbench step2 series derive s2-measured` → `DERIVED settled=159 excluded=0 not_counted=2 next=astropy__astropy-19438/E/1`. |
| A3 | PASS | Exit 0. Protected paths unchanged since `4b9685e`; `step-1-final` tests unchanged except `test_admit.py`/`test_endpoint.py`, which match `1723d15`. |
| A4 | PASS | Exit 0. Verified both originals are gone and both moved paths exist under `data/bench/cache/superseded/E-083/` with the recorded repo-relative paths; sizes match (`97,456,778` and `248,873`); both orphan docs exist and are non-empty; no `llama-server` running; `git status --porcelain -- data/bench/runs data/bench/env data/bench/gpu-ledger-step2.jsonl` empty; `docs/progress-log.md` names T-255. |
| A5 | PASS (with F-1) | Re-derived: 30 strict `text=True` calls on the series run path across nine files now use `errors="replace"`; the new static AST check reports 30 strict calls on those nine files at `4b9685e` (same list as the progress log) and 0 on the fixed tree; an independent AST scan of the four packages at `4b9685e` found 42 hits (30 fixed, 12 off-path/decode hits), matching the audit's two tables (off-path `admit/checks.py:104` is the fixed-tree line; old line was 101). `series._session` catches `Exception` after `_Stop`, sets `ESCALATE` / `unexpected-error` / branch `unexpected-error`, prints `UNEXPECTED-ERROR ... <Type>: <msg>` and the traceback (stdout/stderr are redirected to the session log by `scripts/step2-campaign.sh:197-205`), writes the error line into the session summary, and `run.py`'s `cleanup()` does not delete `attempt_dir`; the test asserts attempt dir remains, no record is written, and R17 classification code is untouched. The two moved paths' hashes match the document exactly (`proxy.jsonl` `36760338…`, dsh session log `284730b4…`, `server.log` `bafd14e6…`, both `/tmp` runner logs match); ledger lines 854/855 are verbatim the same as the document (`id 501a39de234a4dd5a6bbe2d30421cfb2`, 2717 s); the `s2-measured` status is still `ESCALATE blocks=39/69 runs=161 ... reason=escalate-config ... segments=4` with `status.json` mtime 2026-12-18 10:57 local (before this task) and the ledger mtime 2026-12-17, so no series start, `authorize-change`, record or ledger edit occurred. E-084's five-file edit is exactly the 11 calls in rule 1, no other lines; E-085's fixed budget matches `963f679^:configs/bench/step2/budget.toml` field-for-field (hard cap 80.0, others equal), no assertion/expected number changed, `963f679` differs from its parent only in `budget.toml`, the five named tests pass now (`5 passed in 0.36s`), and the audit's "Tests reading the live budget (E-085)" list covers the other readers of `configs/bench/step2/budget.toml` (the only other gap candidate, `test_campaign.py`, copies `configs/bench/budget.toml`, the Step 1 file). |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `docs/progress-log.md` T-255 S1 bullet ("`tests/bench/test_step2_decode.py` has 11 tests"); `uv run pytest tests/bench/test_step2_decode.py --collect-only -q` → `10 tests collected` (6 test functions, of which 4 are parametrized into 9 cases, plus the static check = 10) | Correct "11 tests" to "10 tests" (or describe them as 6 test functions / 10 cases) in the progress-log entry. No code change needed: all 10 cases pass and cover S1(a), S1(b) and E-084 rule 3. |

No BLOCKER or MAJOR. The E-085 fixed-budget constant is supplied through the existing shared
fixtures (`make_root`, `_root`, `repo`), so the other tests in those three files also get the
80 h test budget; they all pass, none asserts a cap value, and E-085 rule 2 explicitly allows
keeping the budget "in the test files or a fixture inside them", so this is noted rather than
raised as a finding.

## Task verdict

accepted

## What I did not verify

- That no GPU was used during the executor session beyond the card's checks: no `llama-server`
  is running, the ledger is untouched since Dec 17 and the series status predates T-255; I did
  not audit GPU kernel logs or process history for the session window.
- E-085 rule 1's five-test pass/fail matrix at `963f679^` and `963f679` in a throwaway clone. I
  re-derived the cause structurally (`963f679` changes only `budget.toml` 80→105; the tests
  assert 80 h numbers) and ran the five tests at HEAD (`5 passed`), but did not re-run the
  three-commit matrix myself.
- The literal pytest summary text inside `accept` run 2 (the kit stores only output hash/bytes);
  I checked collection count (`1853/1855`), the five E-085 tests, effortctl, ruff and ruff
  format separately.
- The resumed `s2-measured` campaign (E-083 rule 3) — forbidden in this task and not run.
- The orphan-search claim beyond name matching for `astropy__astropy-19438*E__1*` under `data/`,
  `/tmp` and `/dev/shm`; no other such path was found.
- The `.workflow` kit internals beyond what this review ran. Accept run 2 appended to
  `.workflow/acceptance/T-255.json`; `review-verdict` will archive this report and touch kit
  state.
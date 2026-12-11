# Review T-241 (cycle 2)

## Model

deepseek-v4.1-flash-1017 (executor and reviewer share one configured model).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-241` myself (run 4, git HEAD `7cbb889`, failures 0,
16:06:18Z to 16:12:38Z). A1-A4 exit 0; A1 was 379.1 s and 2094 bytes, the same byte size as
the executor's runs. I also re-derived A2/A3/A4 by hand and ran the three new test files.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Full command exit 0 (shellcheck + 1750/1752 tests, 2 deselected + `ruff check` clean). I re-derived the collection count (1750/1752) and `shellcheck` separately. `ruff format --check` says 600 files on the committed tree, not the 599 in the progress-log entry (F-1). |
| A2 | PASS | Re-ran verbatim: exit 0. `tests/bench/test_step2_series.py` and `test_step2_health.py` did not exist at `step-1-final` (`git cat-file -e` fails), so editing them does not violate the rule; the two allowed files (admit/endpoint) are the only tagged changes. |
| A3 | PASS | Re-ran verbatim: exit 0; `SPACE root_gb=25.8 data_gb=69.6 containerd_gb=69.6`, `MEMORY ram_used_mib=7560`. A separate read of `/proc/meminfo` computed 7564 MiB (7,745,912 kB), so the value is in MiB and the label is honest. |
| A4 | PASS | Re-ran: no `llama-server`; `STEP2 s2-devsmoke NOT-STARTED`; `docs/progress-log.md` names T-241. `data/bench/cache/step2-series` does not exist, and `gpu-busy` (mtime 17:13 local, content `2026-12-11T15:33:00Z`) predates the task's claim at 15:28Z, so no series was started and the flag was not edited. |
| A5 | PASS | Every clause re-derived. Ancestor exclusion is observable: in the same wrapper scenario the real `_real_process_problems()` prints `PROBLEMS: []`, while simulating the pre-fix `own = {os.getpid()}` in the child prints `PROBLEMS: ['another session']`; the fixed assertion (`"another session" not in done.stdout`, `b35309c`) therefore fails on a regression. `confirm_start` gates STARTED on `word == RUNNING`, and the failed-runner test proves no early STARTED. MiB units verified; A2 covers the step-1-final test check; S1-S3 have tests and S4 has the recorded health output. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `docs/progress-log.md:1610` | The Tests line says "`ruff format --check` reported 599 files already formatted". Both HEAD and a `git archive` copy of the accepted tree `89380cd` return **600 files** (`uv run ruff format --check`). Correct or annotate the count (append a correction if the log is append-only). Acceptance is unaffected: A1 exits 0 and the 1750/1752 test count matches. |

Cycle-1 F-2 (GPU booleans printed as `card_present=1.00 compute_process=0.00`) is still
visible in the health output. It is pre-existing, out of this card's scope, and was
dispositioned in cycle 1 (rejected), so I do not re-file it.

## Task verdict

accepted

## What I did not verify

- No GPU or exclusive-machine task was in progress (`nvidia-smi` compute apps empty), and the
  card is `resources: light`, so nothing was deferred. I did not start, reset or stop a series.
- I did not read the executor's chat reasoning (unavailable by design) and did not watch the
  work happen.
- I did not exercise the handshake against the real `uv`/`systemd-inhibit` launch chain end to
  end. I did verify the PID assumption it relies on: `( exec setsid sleep 2 ) &` keeps the
  `$!` PID alive through `exec` in a non-interactive shell and it is reaped after exit, so
  `kill -0 "$launch_pid"` distinguishes alive from exited. The fake-runner tests cover all
  three outcomes. E-057 records that both wrappers stay alive as parents while the runner
  runs, which the handshake requires.
- I did not run the new tests concurrently with the full suite. Focused runs: the three
  process tests in `test_step2_series.py` passed, `test_step2_start_handshake.py` 3 passed,
  `test_step2_health.py` 16 passed.
- I did not re-derive the historical health snapshot quoted in the progress log (7194 MiB);
  only the current run and its arithmetic were checked.
- I did not compare the card with the planning chat's `~/Downloads/E-057-cards.md` (permission
  denied in cycle 1; not retried). The card matches `docs/decisions.md` DECISION E-057 in
  scope and rights.
- The 599/600 discrepancy was checked at HEAD and at `89380cd`; I cannot reconstruct a tree
  that yields 599 (possibly the lint ran before the handshake test file existed), but the
  claim does not describe the committed tree.
- Review cycle 2 was already opened by the workflow at 16:05:12Z (`.workflow/state.json`
  event `review-opened`), so I did not run `wf.sh review-open` again; that command refuses
  when the task is already `in-review`.
- Acceptance run 4 modified the tracked `.workflow/acceptance/T-241.json` and left it
  uncommitted, as the prescribed `wf.sh accept` side effect.
# Review T-241 (cycle 1)

## Model

deepseek-v4.1-flash-1017 (executor and reviewer share one configured model).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-241` myself (run 2, `.workflow/acceptance/T-241.json`,
git HEAD 7d85375). A1–A4 exit 0; A1 output was 2094 bytes, the same size as the executor's run.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `shellcheck`, full `pytest -m "not gpu"`, `ruff check` and `ruff format --check` all exit 0 (390.6 s). Collection confirms 1750/1752 tests (2 deselected); `ruff format --check` reports 599 files — both match the progress log. |
| A2 | PASS | Re-ran: no file under `tests/bench` that existed at `step-1-final` changed (admit/endpoint baseline unchanged). Exit 0. |
| A3 | PASS | Re-ran: `ram_used_mib=7221`, `SPACE root_gb=25.8 data_gb=69.6 containerd_gb=69.6`, no `*_gb=none`. Exit 0. |
| A4 | PASS | `pgrep -x llama-server` clean, `s2-devsmoke` still `NOT-STARTED`, progress log names T-241. Exit 0. |
| A5 | FAIL | Five clauses hold (no GPU/series activity; STARTED gating; MiB units; no step-1-final test changed; checks recorded). The ancestor-exclusion clause is unsupported: its only negative test asserts nothing (F-1). |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MAJOR | FIX-CODE | `tests/bench/test_step2_series.py:1233` | The assertion `assert "another session" not in done.stdout.split()` is vacuously true: `.split()` yields single words, so a two-word label can never be an element. It passes whether or not the ancestor is excluded. Change it to `assert "another session" not in done.stdout` and re-run that test. I re-derived the production behaviour independently: in the same wrapper scenario the child printed `PROBLEMS: []` while raw `pgrep -f "smallbench step2 series run"` returned ancestors, so `_ancestor_pids()` is correct — only the test's assertion is wrong. |
| F-2 | NOTE | FIX-CODE | `scripts/step2-health.py:524`, progress-log health output | Pre-existing, not introduced by T-241: the GPU line formats the booleans `present`/`compute_process` with `_value`'s default `{:.2f}`, printing `card_present=1.00 compute_process=0.00`. T-241 only moved this line before the no-series return. Out of card scope; fix on a later card if desired. |

F-1 matters because S1 is the core E-057 defect (the runner refusing on its own launch
chain). With the current test, a regression that reintroduced the bug would still be green,
and the A5 manual claim "the ancestor exclusion is tested with real processes" would not be
detected as false. The fix is one line plus a re-run of the same test.

## Task verdict

changes-requested

## What I did not verify

- I did not read the executor's chat reasoning (unavailable by design) and did not watch the
  work happen.
- No heavy/GPU items existed to defer: the card is `resources: light`, no GPU job and no
  series was running (`pgrep`, `nvidia-smi` compute apps empty). I did not start, reset or
  stop any series, and did not touch `data/bench/cache/gpu-busy` (mtime 17:13, content
  `2026-12-11T15:33:00Z`, both pre-date the task).
- I could not compare the card with the planning chat's `~/Downloads/E-057-cards.md`
  (permission denied); the card matches `docs/decisions.md` DECISION E-057 in scope.
- I did not exercise the real `uv`/`systemd-inhibit` launch chain end to end. I did verify in
  `/tmp` that the `( ... exec setsid ... ) &` subshell keeps its PID through `exec`, so the
  handshake's `kill -0 "$launch_pid"` assumption holds in a non-interactive shell; the fake
  runners cover all three handshake outcomes.
- I did not revert S1 to prove the vacuous test still passes; the `.split()` semantics were
  demonstrated directly on both empty and populated output, and the live wrapper scenario
  above shows the assertion cannot observe the fix.
- A1's captured output content is not stored, only its SHA-256; I compared byte size and
  re-derived the counts with `pytest --collect-only` and `ruff format --check` instead.
- The re-run produced `.workflow/acceptance/T-241.json` run 2 (tracked-file change); that is
  the prescribed `wf.sh accept` side effect, left uncommitted.
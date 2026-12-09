# Review T-209 (cycle 1)

## Model

deepseek-v4.1-flash-1017 — the single model configured for executor and reviewer
(`.workflow/config.toml:5`). Reviewed from the committed tree (`01df200`, work commits
`bb48571..01df200`) against the card, the acceptance record, the evidence files and the code,
without the executor's reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-209` myself (run 2, failures: 0). The four evidence-file
hashes still match the record. Also re-derived independently: the milestone render diff is
exactly `generated_utc` (I rendered into `/tmp` and diffed it myself), the real
`configs/bench/step2/server/qwen4-64k.toml` renders through the Step 0 renderer (stripped copy
→ full argv), the ledger backfill seconds match their sources (16 s, 147 s), the Tier B
container label matches `smallbench.tierb-job`, and the new test files collect 21 tests
(`342 passed, 3 deselected` for the A1 command).

| item | verdict | note |
|---|---|---|
| A1 | PASS | `21 passed` for the three new files; the full A1 command gives `342 passed, 3 deselected in 7.78s`, exit 0. Matches the progress-log counts. |
| A2 | PASS | `GPU_HOURS 0.00`; the step2 ledger has only the recon (16 s) and scouting (147 s) uncounted backfill lines, both matching `docs/recon/T-202.md:445` and `docs/recon/step2/first-light.md:164`. |
| A3 | PASS | `KIND recon hours=0.00 cap=4.00`; the `kinds` output and cap come from `configs/bench/step2/budget.toml`, which matches D26's counted kinds and uncounted caps. |
| A4 | PASS | `RENDER-CHECK identical ignored=1`; independently recomputed diffs = `['generated_utc']`, a render time. |
| A5 | PASS | ruff, format, the step-1-final test-file diff and `BENCH_CI_CMD` all exit 0 (re-run through `wf accept`). `src/smallbench/run/unit.py` is unchanged; only new Step 2 files and the four named Step 1 files changed. |
| A6 | PASS | Verified by inspection and tests: per-request fields are keyed by proxy `request_id` (`record.build_requests`), the bridge/agent port is the proxy port (test) and the rendered dsh endpoint is the proxy port (`run.py:369`), `step2` discovers `cli_*.py` (A4 exercises it), R22's field list is all present, no Step 1 test file changed. One test-coverage miss in the S5 interleaving fixture (F-2). |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-CODE | `src/smallbench/step2/run.py:614-620`; R22 (`prompt_tokens = prompt_n + cache_n` expected) | The `max_context_tokens` fallback adds `prompt_tokens + prompt_tokens_details.cached_tokens`. Under R22's expected identity both `prompt_tokens` and `cached_tokens` already contain the cached prefill, so a run with a warm cache is reported at `prompt_n + 2*cache_n` (only when dsh's step events carry no `totalTokens`). Use `prompt_tokens` (or `prompt_n + cache_n`) once, and test the fallback with a non-zero `cache_n`. |
| F-2 | MINOR | FIX-CODE | `tests/bench/test_step2_run.py:26-98,466-472`; card S5 | S5 asks for exact pairing "three requests, a compaction request and a title request between them, non-zero cache reads". The fixture has three requests and a title (`kind="other"`) but no compaction entry, and it never checks that dsh's `step_usages` stay out of `requests`. Add a `kind="compaction"` entry and a non-empty dsh usage set, then assert `kind`, per-id timings/usage and the separate list. |
| F-3 | MINOR | FIX-DOC | `docs/progress-log.md:1360`; `src/smallbench/step2/run.py:1-41`; `git diff bb48571..01df200 -- src/smallbench/run` | The log says the executor "reuses Step 1's executor by import". In fact `step2/run.py` is a 756-line copy of the executor flow that imports only Step 1's helpers (`InfraError`, `gpu_lock`, link/telemetry helpers); `src/smallbench/run/` is unchanged. Record that Step 2 has its own executor and name the divergence risk (future Step 1 fixes will not flow into it); the card asked for the reuse method to be named. |
| F-4 | NOTE | FIX-CODE | `src/smallbench/step2/record.py:256-266`; `src/smallbench/step2/cli_run.py:43-49` | `step2 check-record DIR` exits 0 when `DIR` is missing or has no `*.json` (vacuous "every record matches"), printing `records=0`. A mistyped path would pass T-210's verify. Return 1 when the directory does not exist or has no records. |
| F-5 | NOTE | FIX-DOC | `src/smallbench/step2/run.py:455-460,468-482`; `docs/bench/step2/run-protocol.md:34`; card S4 | S4 lists "evaluation in a fresh container; ledger end line", but the code (and the protocol) write the ledger end right after the server stops, before evaluation. R25 only requires the end line after the stop and the recorded `server_seconds` is unaffected, so accounting is correct; align the card/protocol wording or the order so the deviation is explicit. |
| F-6 | NOTE | FIX-DOC | `src/smallbench/step2/server.py:97-114`; `docs/recon/bench-commands.env:43` | S4 says the server runs "through STEP2_LAUNCH_CMD"; the executor invokes `scripts/launch-server-step2.sh` directly with the same arguments (plus the `LLAMA_ARG_*` environment), bypassing the documented cross-card command string. If a later card edits `STEP2_LAUNCH_CMD` (e.g. adds `--machine`), this path will silently diverge. State the duplication in the protocol or source the env file. |
| F-7 | NOTE | FIX-DOC | `docs/bench/step2/run-protocol.md:63-90`; compare `diff -u configs/harness/dsh.cordis.patch.yml.tmpl configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl` | S3 asks to "record `diff -u` against Step 0's template". The doc shows a hand-trimmed excerpt with a synthetic `- apiKeyEnv`/`+ apiKeyEnv` context pair and hides the comment-block changes (mentioned only in prose). Paste the real `diff -u` output; it is the evidence T-213/T-215 need to bound the template change. |

No BLOCKER or MAJOR finding. The mechanical acceptance is honest: the evidence files hash-match
and their content supports the claims, the render check re-derives to the single ignored render
time, the executor's order (server → proxy → bridge/agent → proxy stop → server stop) is
asserted by the tests, and every R22 field is present in the record schema and populated in the
success path. The findings above are precision/test-coverage issues, not measurement-integrity
problems.

## Task verdict

accepted

## What I did not verify

- Did not run a real `step2 run-unit` against a live llama-server + effortctl (no GPU use; the
  card's S5/acceptance are fakes-only). Real proxy/launcher/bridge integration, the
  `/tokenize` reasoning counts and `zstd` compression are unexercised here; no GPU or
  exclusive-machine task was in progress, so this was my judgement call on cost, not a
  deferral.
- Did not re-derive effortctl's end-to-end request logging; I compared its log-entry keys
  (`effortctl/src/effortctl/proxy.py:391-415`) with `record.build_requests` and they match, but
  did not run the proxy against the model.
- Did not exercise the Tier B wait path (docker label query) or the idle-link/storage gates;
  verified their wiring by reading `preflight.py`, the label constant and the flag format.
- Did not verify the T-202 canary / T-228 first-light measurements themselves; I only checked
  the ledger seconds equal the values recorded in those documents.
- Did not separately capture the 1527-test count of `BENCH_CI_CMD`; I ran A5 through `wf accept`
  (exit 0) and independently counted the 342-test subset and the 21 new tests.
- Did not test arm E with a policy (it is empty until T-218; a policy-mode start without one
  currently exits as a proxy infrastructure error by design).
- Did not assess the T-215 usage/timings identity (F-1 uses R22's stated expectation, not a
  measured row).
- Did not review the arm-B runtime behaviour of `--policy effortctl/policies/passthrough.toml`
  in passthrough mode; the CLI accepts mode + policy together and T-207's tests cover the
  proxy, so I took the classifier wiring on trust.
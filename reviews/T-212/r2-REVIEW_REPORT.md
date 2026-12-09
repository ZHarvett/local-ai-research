# Review — T-212 (cycle 2)

Running as: deepseek-v4.1-flash-1017

- Task: T-212 — Probe tools: speed, MTP check, switching, leak and overhead tests (lane 2, review: post).
- Work commits: `59af888` (initial implementation), `59d7f3c` (cycle-1 fixes); acceptance/lane state `c3a29f5`. Reviewed in the main checkout (the lane-2 branch was merged in `d21a0ff`/`f6a94d9`).
- Read: the card, `.workflow/acceptance/T-212.json`, `reviews/T-212/r1-REVIEW_REPORT.md`, `git diff 59af888..HEAD`, the five probe modules and `cli_probe.py`, `tests/bench/test_step2_probe.py`, `docs/bench/step2/probe-tools.md`, `configs/bench/step2/probe-plan.toml`, `configs/bench/step2/server/qwen4-64k.toml`, `configs/bench/step2/model.toml`, and the shared plumbing the tools call (`preflight.py`, `server.py`, `loader.py`, `admit/checks.py`, `launch-server-step2.sh`). I did not see the executor's chat reasoning.
- Re-ran acceptance: `bash scripts/wf.sh accept T-212` (run 3, failures 0); the three mechanical commands were also run directly. Evidence hashes still match: `docs/bench/step2/probe-tools.md` `2a1dce09…`, `tests/bench/test_step2_probe.py` `56ac855b…`.

## Acceptance re-run

| Item | Verdict | Evidence |
| --- | --- | --- |
| A1 `uv run pytest -q tests/bench/test_step2_probe.py -m "not gpu and not docker"` | PASS | `36 passed in 16.08s`, exit 0. The cycle-1 run had 28 tests; the 8 added tests cover the fixes below. |
| A2 `ruff check`, `ruff format --check`, `check_doc_numbers.py` | PASS | `All checks passed!`; `106 files already formatted`; `check_doc_numbers: … 6 numbers verified, 14 sources`; exit 0. |
| A3 tomllib `probe-plan.toml` has `knobs` | PASS | `knobs: 6 ['ple_placement', 'kv_cache', 'expert_cache', 'batch_ubatch', 'flash_attn', 'cache_ram']`, exit 0. |
| A4 manual: R29/R32/R33 word for word; GPU lock and ledger kind; leak check catches a leak; every item has a test or recorded check | PASS | R29's cache-safe and budget-field rules and R33's token-identity/32-token/0.5-nat/soak rules are now implemented as written (details below); every tool starts its only server inside `server_session()`'s pre-flight and writes its ledger kind; the stub leak test catches a planted cross-conversation canary; the doc's recorded-check table names an existing test for each item. One residual robustness note (F-11) is recorded below. |

No acceptance item is heavy. T-213 (lane 1, GPU scouting) is in progress; this review neither used the GPU nor started a server, so nothing was DEFERRED.

## Cycle-1 findings re-check

All ten cycle-1 findings were re-derived from the current code and the diff, not taken from the executor's report.

- F-1 (run ids): fixed. `base.run_token()` (`base.py:107`) plus `tuning.measure_candidate`'s `run_id=f"probe-{safe}-{run_token()}"` (`tuning.py:124`) make a repeated candidate start a fresh run directory; `test_measure_candidate_is_redo_safe_and_sanitises_the_label` asserts two calls give two distinct run ids.
- F-2 (slash in labels): fixed. `base.safe_label()` (`base.py:112`) collapses `/` to `-`; it is applied to the server tool name, the run id, the prepared-config name and both raw-JSON paths. The same test asserts a slash-free run id and the `batch_ubatch-4096-4096.json` file.
- F-3 (MTP identity): fixed. `mtp.compare` now counts identity by the token stream and treats an empty stream as not identical (`mtp.py:96-106`), the same representation used for divergence and the 0.5-nat gap. `test_mtp_identity_is_the_token_stream` and `test_mtp_content_match_cannot_hide_a_token_divergence` cover both directions.
- F-4 (pre-flight swallowed): fixed. `measure_candidate` re-raises `PreflightError` (`tuning.py:183`) and `cli_probe._guard` reports it with the right exit code (`cli_probe.py:144`); `test_measure_candidate_reraises_preflight_errors` and `test_cli_guard_reports_a_preflight_error` cover it.
- F-5 (zero control): fixed. `_ratio` returns `None` for `test > 0, control == 0` (`switching.py:37`) and `_need` refuses as inconclusive (`switching.py:44`); `test_switch_refuses_when_the_control_reads_no_cache` and `test_ratio_is_inconclusive_when_the_control_reads_no_cache` cover it.
- F-6 (approximate 8,192-token depth): fixed. The doc now says "about 8,192 … within one copy" (`probe-tools.md:153-157`) and `measure_candidate` records the request's actual `prefill_prompt_n` and `prefill_cache_n` (`tuning.py:193-194`); the production-path test asserts both keys.
- F-7 (paging download): fixed. `base.cached_hub` refuses a task that is not already in `data/bench/cache/hub` (`base.py:473`) and is passed as the loader's `hub` (`base.py:491`); `test_paging_refuses_a_task_that_is_not_cached` covers it. Both dev tasks are present in the main checkout's cache.
- F-8 ("same messages"): fixed. Y runs first, its assistant replies are replayed in X and in the budget conversation, and each conversation appends exactly those replies (`switching.py:86`, `switching.py:107`). `test_switch_safe` asserts `x_messages == y_messages`; the stub returns different replies per call, so the assertion fails without the replay.
- F-9 (ledger coverage / production path untested): fixed. The recorded-check row now names the speed, MTP, switch, leak and overhead ledger assertions and the real `measure_candidate` test (`probe-tools.md:196`); that test exercises the run id, raw writes and the ledger pair.
- F-10 (post-MTP headroom recheck): fixed. The doc records the reduced-plan/second-run recipe that lets T-216 re-check with the chosen MTP setting (`probe-tools.md:171-174`); `test_probe_expert_cache_scan_and_headroom_recheck` proves a reduced plan with only the `expert_cache` knob runs the scan and the final re-check.

## Findings

| ID | Severity | Action | Evidence | Summary |
| --- | --- | --- | --- | --- |
| F-11 | NOTE | FIX-CODE | `src/smallbench/step2/probe/leak.py:75-83`; `src/smallbench/step2/probe/base.py:320-321`; `docs/bench/step2/probe-tools.md:134`; `src/smallbench/step2/record.py:129` | The leak check searches only `message.content`. With `level="high"` and `max_tokens=64`, a reasoning model can spend the whole budget on reasoning and return an empty or truncated `content`; `other[name] in reply` is then false and the check can PASS vacuously. A leak that surfaces only in `reasoning_content` is likewise invisible. The card's stub test only exercises content, so nothing here fails. Cheapest fix: search `content` plus `reasoning_content` (the project already reads it in `record.py`) and require the reply's own canary as a positive control; add a stub case where the other canary appears only in `reasoning_content` or the content is empty. T-215 runs this tool officially (`PLAN.md` T-215 S2: "`step2 leak-check` (must PASS)"), so confirming the reading there is worthwhile even if the tool is left as is. |

No BLOCKER or MAJOR remains, and no cycle-1 finding was missed. F-11 is advisory rather than a card violation: the card's stub-level statement ("the leak check would catch a cross-conversation leak in the stub") is true, and the doc's "reply" can be read as the final `content`.

## Task verdict

accepted (cycle 2, 1 finding)

## What I did not verify

- No GPU run and no real llama-server. The tools were not executed against a server; R29/R32/R33 behaviour is re-derived from the code, the stub suite and the doc. In particular, whether llama-server's `logprobs.content` covers reasoning tokens (the premise of F-3's fix) remains for T-215 to record; comparing the token stream is the correct reading either way.
- The pinned build's actual `--help` flag names (`-lzm/--lazy-mode`, `--spec-draft-*`, reasoning/sampling env names) were not checked. The probe plan leaves `lazy_mode_flag` empty and the lazy candidates are correctly dropped until T-216 fills it; the plan's comment quoting the scout b13085 build is informational only.
- The probe's GPU behaviour was not exercised: the paging check with two real containers, the `nvidia-smi` VRAM sampler, the swap/major-fault reads, and whether the full T-216 candidate set fits the 6-hour probe cap. The ledger's uncounted-cap check would refuse/escalate before a start that exceeds the cap, but the number of starts was not projected.
- I did not run the wider Step 1 test suite; T-212 adds only new modules and a new test file, and `ruff`/the probe suite pass, but the rest of `tests/bench` was not re-run.
- F-11 assumes a reasoning model can return empty `content` at `max_tokens=64`; that is a static reading of `leak.py`, not observed on Qwen4. T-215's recorded raw `leak.json` (and the server's `finish_reason`) would settle it.
- I did not review T-213 or the lane merge itself. The `wf accept` re-run leaves `.workflow/acceptance/T-212.json` modified with run 3 in the worktree, as in cycle 1.
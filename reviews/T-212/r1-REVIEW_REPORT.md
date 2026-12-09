# Review — T-212 (cycle 1)

Running as: deepseek-v4.1-flash-1017

- Task: T-212 — Probe tools: speed, MTP check, switching, leak and overhead tests (lane 2, review: post).
- Work commit: `59af888` (acceptance/lane state: `c880da3`); branch `lane-2`, reviewed in the lane worktree.
- Read: card, `.workflow/acceptance/T-212.json`, `git diff 3cb1aa1..HEAD`, `docs/bench/step2/probe-tools.md`, the five probe modules, the plan, the tests, and the shared plumbing (`server.py`, `preflight.py`, `proxy.py`, `ledger.py`, `budget.py`, `launch-server-step2.sh`). I did not see the executor's chat reasoning.
- Re-ran acceptance: `bash scripts/wf.sh accept T-212` (run 2, failures 0). The executor's run 1 and this run agree on every mechanical item.

## Acceptance re-run

| Item | Verdict | Evidence |
| --- | --- | --- |
| A1 `uv run pytest -q tests/bench/test_step2_probe.py -m "not gpu and not docker"` | PASS | `28 passed in 14.32s`, exit 0. 28 tests, none skipped. |
| A2 `ruff check`, `ruff format --check`, `check_doc_numbers.py` | PASS | `All checks passed!`; `106 files already formatted`; `check_doc_numbers: … 6 numbers verified, 14 sources`; exit 0. |
| A3 tomllib `probe-plan.toml` has `knobs` | PASS | `knobs: 6`, exit 0. |
| A4 manual: R29/R32/R33 word for word; GPU lock and ledger kind; leak check catches a leak; every item has a test or recorded check | FAIL | R33's identity check is not the token-level check the rule specifies (F-3); R29's switch test does not keep the messages identical and mishandles a zero control (F-5, F-8). GPU lock + ledger kind (all tools go through `server_session()`), the leak stub, and the doc's recorded-check table are otherwise supported (F-9 is a coverage gap, not a false claim). |

No acceptance item was heavy; T-213 (GPU scouting, lane 1) is in progress, but it did not block or affect this review and nothing was DEFERRED.

## Findings

| ID | Severity | Action | Evidence | Summary |
| --- | --- | --- | --- | --- |
| F-1 | MAJOR | FIX-CODE | `src/smallbench/step2/probe/tuning.py:118`; `src/smallbench/step2/probe/base.py:133`; `scripts/launch-server-step2.sh:121-123` | The probe's server run id is `probe-{label}` with no time component, so a second run of the same candidate fails at `mkdir "$LOG_ROOT/$run_id"` ("run directory already exists"). This violates the card's "(redo-safe)" and T-216's right to repeat a spoiled measurement, and breaks the S2 headroom recheck with the chosen MTP setting. |
| F-2 | MAJOR | FIX-CODE | `tuning.py:327`; `tuning.py:118`; `base.py:132`; `tuning.py:180,194`; `base.py:360-363` | The `batch_ubatch` candidates are named `4096/4096`, `2048/2048`, `4096/1024`; the derived label contains `/`, which is used as a server run id, a prepared-config path and a raw-JSON filename. `mkdir` and `write_raw` need the missing parent and raise `FileNotFoundError`, so the mandatory S1 knob 4 can never run. Demonstrated: `write_raw(…, "batch_ubatch-4096/4096.json", …)` → `FileNotFoundError`; `mkdir logs/probe-batch_ubatch-4096/4096` → `FileNotFoundError`. |
| F-3 | MAJOR | FIX-CODE | `src/smallbench/step2/probe/mtp.py:100-102` vs `mtp.py:84-93`; `mtp.py:68-71` | R33 counts an output "identical" by `message.content`, but checks divergence on the `logprobs` token stream. For a reasoning model at effort high, the final content can be empty or equal while the reasoning tokens diverge early; the code then reports `identical=20/20`, never applies the 32-token/0.5-nat rule, and PASSes. The two halves of the rule must use one representation (the token stream). |
| F-4 | MINOR | FIX-CODE | `tuning.py:177-181`; `src/smallbench/step2/preflight.py:86-108` | `measure_candidate` catches every `Exception` and records it as a candidate that did not fit. A `PreflightError` (GPU lock held, idle link check, storage gate, Tier B container) is therefore swallowed and the probe eventually escalates with the wrong reason ("no candidate started" / "expert cache does not fit") instead of the real pre-flight refusal. |
| F-5 | MINOR | FIX-CODE | `src/smallbench/step2/probe/switching.py:36-39` | `_ratio` returns `0.0` when the control (`Y`'s `cache_n`) is 0 and the test is positive. R29's inequality `X ≥ 0.95 × Y` is trivially satisfied when `Y = 0`, so this reports UNSAFE/FAIL on a cold-cache control where the rule says safe; it should return an inconclusive result instead. |
| F-6 | MINOR | FIX-CODE | `tuning.py:203-211`, `tuning.py:182-193`; `docs/bench/step2/probe-tools.md:143` | The "24K" and "32K" prompts are built by appending whole base chunks, so the "8,192 new tokens at 24K depth" figure is approximate (up to one chunk, roughly ±1K tokens), and the metrics do not record the deep request's `prompt_n`/`cache_n`. The doc states 8,192 as exact. |
| F-7 | MINOR | FIX-CODE | `src/smallbench/step2/probe/base.py:469-471`; `src/smallbench/admit/checks.py:94-109` | The paging check loads the first two dev tasks inside the server session. `data/bench/cache/hub` holds `pandas-dev__pandas-64104` but not `oemof__tespy-921`, so `ensure_hub` runs `harbor download` mid-probe. Without network the check fails for every candidate and the probe escalates for an unrelated reason. |
| F-8 | MINOR | FIX-CODE | `src/smallbench/step2/probe/switching.py:51-74`; `docs/bench/step2/probe-tools.md:104` | R29 says X and Y run "with the same messages". The implementation appends each conversation's own generated assistant replies, so from turn 2 on X's (low) and Y's (high) histories differ; the turn-3 cache ratio compares different messages and can report a safe switch as UNSAFE. |
| F-9 | NOTE | FIX-DOC | `docs/bench/step2/probe-tools.md:176`; `tests/bench/test_step2_probe.py:691-810` | The recorded-check row says "every tool writes its ledger kind" but lists only speed/MTP/leak. The probe tests inject a fake measure, so the real `measure_candidate` path (run id, raw writes, ledger pair) is never exercised — this is how F-1 and F-2 passed. |
| F-10 | NOTE | FIX-DOC | `docs/bench/step2/probe-tools.md:152-161`; `tuning.py:336-341` | The doc says the built-in recheck uses "the MTP setting the base config carries", while T-216 S2 requires the recheck "with the chosen MTP setting". No CLI recipe for the post-MTP recheck is documented (a reduced plan with only the `expert_cache` knob and a `--server-config` carrying the chosen MTP would work). |

### F-1 detail — deterministic run ids break redo

`server_session()` gives every tool a stamped default (`probe-{tool}-{utc_stamp()}`, `base.py:133`), but `measure_candidate()` overrides it with `run_id=f"probe-{label}"` (`tuning.py:118`). The launch script does `run_dir="$LOG_ROOT/$run_id"; mkdir "$run_dir" || die "run directory already exists"` (`launch-server-step2.sh:121-123`). Within one probe run labels are unique, so the first S1 run works; a second run (T-216 repeating a spoiled candidate, or the S2 recheck of `expert_cache-*`) fails every launch, and the scan turns that into "no candidate started" / "expert cache does not fit" (escalate). Fix: append `utc_stamp()` (or another per-run token) to the probe run id; add a test that two calls with the same label produce two distinct run ids.

### F-2 detail — slash in the batch/ubatch label

`run_probe` builds the label as `f"{knob['name']}-{candidate['name']}"` (`tuning.py:327`). All three `batch_ubatch` candidate names contain `/` (plan lines 72-81). The label is used as:

- the server run id (`tuning.py:118`) → `mkdir` fails (parent missing);
- the prepared-config path `raw_dir/"configs"/f"{label}.toml"` → this one happens to work (`prepare_config` uses `parents=True`);
- the raw result path `f"{label}.json"` (`tuning.py:180,194`) → `write_raw` only creates `raw_dir`, so `write_text` raises `FileNotFoundError` (`base.py:360-363`).

The launch failure is caught, the failure-path `write_raw` then raises out of `measure_candidate`, and `_guard` exits 2. Even if the server started, the success-path `write_raw` would do the same. Fix: sanitise labels for paths (e.g. `label.replace("/", "-")`) or use an index in run ids and filenames, and add a production-path test using the real `measure_candidate` against a stub server.

### F-3 detail — identity is content, divergence is tokens

`_generation` returns `content` and the `logprobs` token list (`mtp.py:68-71`). `compare` counts identical outputs by `a["content"] == b["content"]` (`mtp.py:101`), but computes the first divergence and the 0.5-nat gap on the token lists (`mtp.py:84-93`). With reasoning enabled (R33 says effort high), the server separates reasoning from content (`src/smallbench/step2/record.py:129` reads `reasoning_content`); two generations can share a final answer while their reasoning token streams diverge at token 10, and the code counts them identical. If both outputs are all reasoning and end with empty content, it reports 20/20 and PASSes regardless. R33's "outputs are identical" and "first diverges after its 32nd token" are token-stream statements. Fix: compare `tokens` for identity too, and add a stub test where content matches but tokens differ (and one where both contents are empty). Worth confirming with T-215 which stream `logprobs` covers; the token comparison is correct either way.

### F-4 detail — pre-flight errors become candidate failures

`measure_candidate`'s `except Exception` (`tuning.py:179`) is meant for candidates that cannot start (the doc's example is an expert cache that does not fit), but `server_session` raises `PreflightError` from inside the `with` too. A held GPU lock or a failed storage gate is therefore recorded as a candidate failure and retried for every candidate; the final escalation names the knob, not the pre-flight. Re-raise `PreflightError` (and keep re-raising `Refusal`).

### F-5 detail — zero control

R29: "X's `cache_n` is at least 0.95 × Y's". `_ratio(test, control)` returns `1.0` only when both are 0, and `0.0` when `test > 0, control == 0`. The inequality is true for any `test ≥ 0` when `control == 0`; the tool should report the result as inconclusive (not UNSAFE/FAIL) rather than inventing a 0.0 ratio. Same helper is used by the budget-field check.

### F-8 detail — "with the same messages"

`_conversation` starts both conversations from the same system prompt and `USERS`, but appends the model's own reply to each (`switching.py:73`). X's turn-2 reply is generated at `low`, Y's at `high`, so the turn-3 prompts differ in assistant content as well as level. The turn-2 ratio is clean (turn-1 replies are both high; with `temperature=0` they should match); the turn-3 ratio is not. To match R29 literally, generate one conversation's assistant turns first and replay them in both, varying only the level. If the executor believes "same messages" means "same user messages", the doc must say so and the turn-3 evidence must be labelled.

## Task verdict

changes-requested (cycle 1, 10 findings)

## What I did not verify

- No GPU run and no real llama-server: I did not execute the tools against a server. R32/R33/R29 behaviour is derived from the code and the stub tests. In particular, whether `logprobs.content` covers reasoning tokens (F-3's premise) is for T-215 to record; comparing the token stream for identity is the correct reading either way.
- The pinned build's actual `--help` flag and environment names (`lazy-mode`, `spec-draft-model`, `reasoning_effort`) were not checked — T-214/T-215's job. I only verified that the Step 2 renderer accepts the config keys used.
- The probe's GPU behaviour was not exercised: paging check with two real containers, the `nvidia-smi` VRAM sampler, swap/major-fault reads, and the 6-hour probe cap versus the candidate count. F-6 and F-7 are static findings from the code and the cache state, not measured.
- I did not verify whether the `harbor download` in F-7 is permitted by the plan's download rules; I only observed that the cache holds one of the two dev tasks.
- I did not review the lane merge or the main-checkout state; the review is of `lane-2` at `c880da3`. The `wf accept` re-run leaves `.workflow/acceptance/T-212.json` modified (run 2) in the worktree.
- T-213 (lane 1, GPU scouting) is in progress; I did not inspect it and it did not affect this review.
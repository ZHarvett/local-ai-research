# Step 2 probe tools (T-212)

<!-- sources: src/smallbench/step2/probe/base.py, src/smallbench/step2/probe/speed.py, src/smallbench/step2/probe/mtp.py, src/smallbench/step2/probe/switching.py, src/smallbench/step2/probe/leak.py, src/smallbench/step2/probe/overhead.py, src/smallbench/step2/probe/tuning.py, src/smallbench/step2/cli_probe.py, configs/bench/step2/probe-plan.toml, configs/bench/step2/server/qwen4-64k.toml, configs/bench/step2/model.toml, configs/bench/step2/budget.toml, docs/recon/step2/model.md, tests/bench/test_step2_probe.py -->

The probe tools are `smallbench step2` subcommands in `src/smallbench/step2/probe/`, registered by
`src/smallbench/step2/cli_probe.py`. They are used by T-215 (recon) and T-216 (the tuning probe).
Every tool starts its own llama-server through `STEP2_LAUNCH_CMD` (whose script is
`scripts/launch-server-step2.sh`) under the shared GPU pre-flight of
`src/smallbench/step2/preflight.py`: the E-019 idle link check, the E-022 storage gate, the GPU
lock, the D35 GPU-busy flag and the wait for a running Tier B job container.

## Ledger and raw results

- One ledger start/end pair is written per server start to
  `data/bench/gpu-ledger-step2.jsonl`, with the kind given on the command line and R25's
  reservation: 1.5 times the expected server lifetime, at most 30 minutes. An uncounted kind
  starts only if its D26 total plus the reservation fits its cap.
- The expected server lifetime per tool (the `expected lifetime` the reservation is built from):

```text
speed       8 min    reserve 12 min
mtp-check   25 min   reserve 30 min (the R25 cap)
soak        30 min   reserve 30 min (the R25 cap)
switch-test 12 min   reserve 18 min
leak-check  8 min    reserve 12 min
overhead    8 min    reserve 12 min
probe       20 min per candidate start, reserve 30 min per start
```

- Raw requests, responses and the prepared server config are kept under
  `data/bench/probe/step2/<tool>-<UTC>/`; nothing is overwritten. `probe` keeps one directory per
  run and one JSON file per candidate.
- Every server run id carries a per-run token, so repeating a candidate (T-216's rerun of a
  spoiled measurement) starts a fresh run directory. Candidate names are made filesystem-safe
  for run ids and raw filenames (`4096/4096` becomes `4096-4096`).
- A process outside the GPU lock never starts a server: all tools go through
  `server_session()`, which refuses an unknown D26 kind and an uncounted cap that would be
  exceeded.

## Result lines

Each tool prints its result line(s) to stdout and exits 0 when the measurement ran, whatever the
verdict; refusals and escalations go to stderr with exit 2 or 3.

```text
step2 speed --server-config F --prompt P --repeats 5 --kind K
SPEED median_tps=<x.x> n=<5>

step2 mtp-check --server-config F --prompts P --depth D --head builtin|q8 --kind K
MTP-CHECK depth=<d> head=<h> identical=<n>/20 divergences_ok=<yes|no> verdict=<PASS|FAIL>

step2 soak --server-config F --depth D --head H --kind K [--prompt P]
SOAK depth=<d> head=<h> generations=<n> errors=<n> verdict=<PASS|FAIL>

step2 switch-test --server-config F --kind K
SWITCH verdict=<SAFE|UNSAFE> turn2=<x.xx> turn3=<x.xx>
BUDGET-FIELD name=<field or none> prompt_identical=<yes|no> cache_ratio=<x.xx> verdict=<OK|FAIL>

step2 leak-check --server-config F --kind K
LEAK alternations=5 leaks=<n> restores_reused=<n>/<m> verdict=<PASS|FAIL>

step2 overhead --server-config F --kind K
OVERHEAD median_ms=<x.x> p95_ms=<x.x> n=20

step2 probe --plan configs/bench/step2/probe-plan.toml --kind probe --out F
PROBE <knob> chosen=<value>        (one line per knob, in plan order)
```

`--server-config` is the server TOML to start; `probe` also takes one (default
`configs/bench/step2/server/qwen4-64k.toml`) and writes the chosen configuration to `--out`.

## Prompt files (built by T-215)

- `--prompt P` for `speed` and `soak`: a JSON object with a non-empty `prompt` string, e.g.
  `{"prompt": "..."}`.
- `--prompts P` for `mtp-check`: JSON Lines, one object per line with a non-empty `prompt`
  string. R33 fixes the count at 20; any other count is refused.

## R32 speed

After one warm-up request (the same request shape, excluded from the median), the tool sends
`--repeats` requests (default 5). Each request carries the fixed prompt, reasoning effort high,
D21's thinking-mode sampling from `configs/bench/step2/model.toml`, `max_tokens` 1024 and
`cache_prompt: false`, so no earlier prompt is reused. The speed of a request is the server's
`timings.predicted_per_second`; the line reports the median to one decimal.

## R33 MTP output check and soak

`mtp-check` starts two servers from the same config: MTP on (`spec_type = "draft-mtp"` and
`spec_draft_n_max` set to `--depth`) and MTP off (`spec_type = "none"`, no depth key). With
`--head q8` the separate head from `configs/bench/step2/model.toml`'s `[mtp_head].path` is passed
as `LLAMA_ARG_SPEC_DRAFT_MODEL`; with `--head builtin` the head inside the main GGUF is used.

Each server answers the 20 fixed prompts with reasoning effort high, temperature 0, top_k 1, 256
tokens and OpenAI-style log probabilities (`logprobs` with `top_logprobs` 2). "Identical" means
the generated token stream (`logprobs.content`) is equal, the same representation the divergence
rule uses; a reasoning model's final `content` can match while its reasoning tokens diverge, and
an empty token stream cannot prove identity. The check passes if at least 18 of the 20 outputs
are identical and every divergent output first diverges after its 32nd token at a position
where the MTP-off top-2 log-probability gap is below 0.5 nats.

`soak` runs 10 generations of 2048 tokens on the speed-gate prompt through one MTP server with
`--depth` and `--head`, then checks that the server is alive and that its log holds no CUDA error
and no illegal-memory-access message. `generations` counts the successful requests; `errors`
counts the failed ones. The two dev-task runs of R33 are run by the card with `step2 run-unit`.

## R29 switching and the budget field

`switch-test` runs conversation X with levels high, low and high on turns 1 to 3 and conversation
Y with high on all three, with the same messages. Y runs first and its assistant replies are
replayed in X (and in the budget conversation), so on every turn both carry the same user and
assistant messages and only the effort level differs. Each turn's prompt cache read
(`timings.cache_n`) is recorded. Switching is `SAFE` when, on turns 2 and 3, X's cache read is at
least 0.95 times Y's; `turn2` and `turn3` print that ratio. When the control (Y) reads no cache on
a turn while X does, the ratio is undefined: the tool refuses with an `inconclusive` message
rather than reporting `UNSAFE`. The effort field name is `arms.toml`'s `effort_field`
(`reasoning_effort` while it is empty).

The budget-field check uses `arms.toml`'s `budget_field`. When it is empty or `none`, the line is
`name=none prompt_identical=yes cache_ratio=1.00 verdict=OK` (there is no field to check, so every
budget in the policy is none). Otherwise the tool:

1. sends the same messages to `/apply-template` with and without the field set to 2048 and
   compares the rendered prompt (`prompt_identical`);
2. runs the same 3-turn conversation with the field set on every turn and compares its cache reads
   with Y's on turns 2 and 3 (`cache_ratio`, the smaller of the two ratios).

`verdict=OK` requires an identical prompt and a ratio of at least 0.95.

## Leak check

Two conversations carry different canary strings in their system messages and are alternated 5
times each with the RAM prompt cache on (`cache_ram` is set to 2048 if the server config disables
it). Every reply is searched for the *other* conversation's canary (`leaks`). A request from turn
2 onward is a restore; `restores_reused` counts the restores whose `timings.cache_n` is greater
than 0. `verdict=PASS` requires no leak and every restore reusing the cache. The stub suite
proves the check fails when a reply carries the other canary and when one restore misses.

## Overhead

The tool starts the server, then a pass-through effortctl proxy on the server's port + 1 with
`effortctl/policies/passthrough.toml`. After one warm-up through each path, it sends 20 identical
short requests direct and through the proxy, in pairs. `median_ms` and `p95_ms` are the paired
added latency (proxy duration minus direct duration); `n` is 20. The proxy is stopped first.

## The probe (T-216's knobs)

`step2 probe` reads the plan, runs the knobs in file order, and writes the chosen values over the
base server config to `--out`. For each knob it applies the candidates on top of the choices made
so far (so later knobs measure with earlier choices in force) and measures every candidate:

- decode tokens per second on the speed-gate prompt;
- prefill tokens per second for about 8,192 new tokens at a 24K depth: a prompt of about 24K
  tokens warms the prefix, then a prompt of about 32K tokens reports `timings.prompt_per_second`
  for the new tokens. The prompts are grown from whole copies of the speed-gate prompt, so each
  depth is within one copy of its target; the request's actual `prompt_n` and `cache_n` are
  recorded with the candidate's metrics;
- peak VRAM and minimum free VRAM at a full 64K context (nvidia-smi sampled during the request);
- the paging check: decode speed, swap growth (`/proc/meminfo`) and the server's major page
  faults (`/proc/<pid>/stat`) while two dev-task test suites run in their containers. Those two
  dev tasks must already be cached in `data/bench/cache/hub`; the probe never downloads, and a
  missing task refuses with its id.

Selection is each knob's stated metric; values within 2% of the best are a tie, and the tie goes
to the candidate closest to llama-server's default. The expert cache is the exception its card
states: the largest value in 256 MiB steps that leaves at least 512 MiB free at a full 64K
context (its decode speed is recorded). The scan binary-searches the step grid. After all knobs
the probe re-checks the chosen expert cache's headroom at a full 64K context with the MTP setting
the base config carries and lowers it in 256 MiB steps if needed.

T-216 S2 re-checks the headroom with the *chosen* MTP setting instead. The built-in recheck
cannot know that setting, so the recipe is a second `step2 probe` run with a `--server-config`
that already carries the chosen MTP keys and a reduced plan holding only the `expert_cache` knob:
the scan re-measures the fit and the final headroom recheck then runs with that MTP setting.

`configs/bench/step2/probe-plan.toml` holds T-216's six knobs: per-layer embedding placement,
KV cache type, expert cache, batch/ubatch, flash attention and cache-ram. The PLE knob's `-ot`
pattern is `configs/bench/step2/model.toml`'s `ple_tensors`. The lazy-mode flag's name in
`[ple].lazy_mode_flag` is filled by T-216 from the pinned build's `--help`; while it is empty the
lazy-mode candidates are dropped and only `-ot` CPU placement against the build's default
placement is measured.

## Recorded checks

The suite in `tests/bench/test_step2_probe.py` runs against a stub llama-server (chat completions
with timings and log probabilities, `/apply-template`, `/tokenize`, and constructed cache reads)
and needs no GPU and no container. Every acceptance item has a test or a recorded check:

| Acceptance item | Test or recorded check |
| --- | --- |
| every result line's format | the `*_RE` patterns and the exact-line tests in the suite |
| speed median | `test_speed_line_and_median` |
| the output-check rule (32 tokens, 0.5 nats) | `test_mtp_identical_passes`, `test_mtp_divergence_after_32_with_near_tie_passes`, `test_mtp_early_divergence_fails`, `test_mtp_wide_gap_divergence_fails`, `test_mtp_too_few_identical_fails`, `test_mtp_identity_is_the_token_stream`, `test_mtp_content_match_cannot_hide_a_token_divergence` |
| the switch and budget-field rules of R29 | `test_switch_safe`, `test_switch_unsafe_on_a_cache_drop`, `test_switch_refuses_when_the_control_reads_no_cache`, `test_budget_field_changes_the_prompt`, `test_budget_field_cache_drop_fails`; `test_switch_safe` also asserts both conversations send the same messages |
| the leak rule and that a cross-conversation leak is caught | `test_leak_passes_when_no_cross_canary_and_all_restores_reuse`, `test_leak_catches_a_cross_conversation_leak`, `test_leak_fails_when_a_restore_does_not_reuse_cache` |
| every tool writes its ledger kind | `assert_ledger_kind` after the speed, MTP, switch, leak and overhead runs; `test_measure_candidate_is_redo_safe_and_sanitises_the_label` exercises the probe's real `measure_candidate` path (run id, raw writes, ledger pair) |
| the probe's tie rule and order | `test_choose_best_prefers_the_default_within_2pct`, `test_choose_best_takes_a_clear_winner`, `test_choose_best_within_2pct_largest_respects_swap`, `test_probe_prints_in_order_and_writes_the_chosen_config` |
| redo-safe candidate labels and paging inputs | `test_measure_candidate_is_redo_safe_and_sanitises_the_label` (two calls, same label, distinct run ids, slash-free paths), `test_paging_refuses_a_task_that_is_not_cached`, `test_measure_candidate_reraises_preflight_errors` |
| the probe's re-check of VRAM headroom after the MTP choice | `test_probe_expert_cache_scan_and_headroom_recheck` |
| the plan names model.toml's PLE tensor and T-216's knobs | `test_probe_plan_names_model_tomls_ple_tensor`, `test_probe_plan_drops_lazy_candidates_until_the_flag_is_named` |
| R29, R32 and R33 implemented as written | the doc sections above are read against the two rules; the code paths are the tests listed here |
| every tool takes the GPU lock | all tools use `server_session()`, whose only server start is inside `preflight()`; the suite injects a fake pre-flight and the ledger assertions prove the pair |

## Privacy

The tools write raw probe data only: prompts come from T-215's public files and server responses
carry no transcripts. Nothing here writes a home path, an account name or a hostname.
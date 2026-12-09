# First light on an unpinned build; not evidence

T-228, 9 December 2026. The first run of Qwen4-35B-A3B on this PC, on the newest scout build.
Nothing measured here is evidence (D22): the build is not the pin, no run is compared with
another, and the D33 band below is a forecast, not a gate result. The gate was released
("Zack said go", 2026-12-09T09:55:05Z) and the E-019 idle link check read `4, 8` before any
GPU use.

<!-- sources: data/env/step2/build-info-scout-b13085.json, data/env/step2/first-light-results.json, data/env/step2/first-light-props.json, configs/bench/step2/model.toml, configs/bench/server/tuned-64k.toml, docs/recon/T-202.md -->

## Build and model

S1 built the newest b-tag of the day, b13085, into `third_party/llama.cpp-scout-b13085/`
with `scripts/build-llama-pinned.sh b13085 --scout`, detached through `scripts/run-detached.sh`.
The build took 379 s; the binary's SHA-256 is
`609d273f76ee06f77aec33107b12464dacad26cea261684e2578e710f72e817b`; nvcc is 13.5 V13.5.79 and
gcc 16.2.1 (all in the build-info file). b12208 was not touched.

The model is the D21 pin: Qwen4-35B-A3B UD-Q4_K_XL, revision
`252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c`, both main shards, with the built-in MTP head
(`blk.40.*`, Q5_K). The separate Q8_0 head was not used. `/props` reports
`build_info b13085-aa16847d7`.

## Configuration and a tooling deviation

The effective configuration is the one S2 asks for: context 65,536, one slot, all experts on
the CPU, the tuned expert cache as a starting point, batch and ubatch 4,096, f16 KV, flash
attention on, cache-ram 2,048 MiB, MTP draft depth 1 with the built-in head, `--jinja`, the D21
thinking-mode sampling as server defaults, and no `--reasoning-budget`.

**Deviation.** The Step 0 renderer that `scripts/launch-server-step2.sh` uses
(`src/smallpc/config.py` `ServerConfig`, `src/smallpc/render.py` `FLAG_TABLE`) has no fields for
`-ot`, `--lazy-mode`, `--jinja` or sampling flags, and it rejects unknown TOML keys. The four
settings therefore went to the server through llama-server's own documented environment
interface (`LLAMA_ARG_*`, listed by `llama-server --help` of b13085), while everything the
renderer supports stayed in the scratch TOML. The scratch files are
`data/bench/cache/scratch/first-light.toml` and `first-light-run.sh` (gitignored). T-209 must
formalise these settings in `configs/bench/step2/server/qwen4-64k.toml` and its Step 2
renderer; until then the launcher cannot express them.

Effective environment of every start:

```text
LLAMA_ARG_OVERRIDE_TENSOR=per_layer_token_embd.weight=CPU
LLAMA_ARG_LAZY_MODE=on
LLAMA_ARG_JINJA=1
LLAMA_ARG_TEMPERATURE=1.0
LLAMA_ARG_TOP_P=0.95
LLAMA_ARG_TOP_K=20
LLAMA_ARG_MIN_P=0.0
LLAMA_ARG_PRESENCE_PENALTY=0.0
LLAMA_ARG_REPEAT_PENALTY=1.0
reasoning_budget: not set (server default -1)
```

The rendered argv (scratch TOML, before the environment above):

```text
llama-server -m .../Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf --host 127.0.0.1 --port 8080 \
  -c 65536 -cmoe --moe-cache-mib 7424 -b 4096 -ub 4096 -ctk f16 -ctv f16 -fa on -np 1 \
  --spec-type draft-mtp --spec-draft-n-max 1 --cache-ram 2048
```

`-ot` disables llama.cpp's `--fit` on this build
(`common_fit_params: ... tensor_buft_overrides already set by user, abort`), so the fit had to
be proved by the full S3 workload, not by a successful start alone.

## Attempts

The card starts at the tuned 9,472 MiB expert cache and lowers it in 1,024 MiB steps on a VRAM
failure. Each attempt below started through `STEP2_LAUNCH_CMD`
(`scripts/launch-server-step2.sh --run-id $RUN_ID --health-timeout 900 $CONFIG`), under the GPU
lock and with the E-019 and E-022 checks re-run. A first harness run (job
`first-light-20261209T100047Z`) was aborted after two starts; its two starts are included in
the lifetime sum. The job that completed S3 is `first-light-20261209T100218Z`.

```text
attempt  job                       cache MiB  stage     outcome  server s  failure
1        first-light-20261209T100047Z     9472  start     fail         17  MTP draft context: cudaMalloc 1316.83 MiB failed
2        first-light-20261209T100047Z     8448  workload  fail         14  CUDA OOM during the 32K prompt (ggml_cuda_pool_vmm::alloc)
3        first-light-20261209T100218Z     9472  start     fail          8  MTP draft context: cudaMalloc 1316.83 MiB failed
4        first-light-20261209T100218Z     8448  workload  fail         17  CUDA OOM during the 32K prompt (ggml_cuda_pool_vmm::alloc)
5        first-light-20261209T100218Z     7424  workload  ok           91  -
```

Attempt 1 and attempt 3 fail while the MTP draft context is created: the server needs
1,316.83 MiB more and the card is full. At 8,448 MiB the server loads and reports healthy, then
dies in the first 32K request (the GPU reaches 15,850 MiB used, 61 MiB free). At 7,424 MiB the
server loads, the MTP draft context is created, and all three S3 requests complete.

## Server readings (`/props`, load log)

```text
build_info                       b13085-aa16847d7
model_path                       .../Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf
total_slots                      1
default_generation_settings.n_ctx 65536
chat_template_caps.supports_reasoning_effort        true
chat_template_caps.reasoning_effort_levels          ["low", "high", "xhigh"]
chat_template_caps.reasoning_effort_rejected        ["minimal", "medium", "max"]
chat_template_caps.supports_preserve_reasoning      true
chat_template_caps.supports_tools                   true
chat_template_caps.supports_tool_calls              true
chat_template_caps.supports_parallel_tool_calls     true
```

The successful start took 3 s from launch to a healthy `/health` (the model was warm in the
page cache). The load log:

```text
0.01.347.542 I srv    load_model: initializing, n_slots = 1, n_ctx_slot = 65536, kv_unified = 'false'
0.01.407.757 W srv          init: chat template supports preserving reasoning, it is enabled by default (may use more tokens, disable via --no-reasoning-preserve)
0.01.407.794 I srv  server_run_i: model loaded
0.01.408.009 I srv  server_on_li: listening on http://127.0.0.1:8080
```

MTP is real in the load log and in the draft counters:

```text
common_speculative_init_result: creating MTP draft context against the target model ...
draft acceptance = 0.73519 (211 accepted / 287 generated), mean len = 1.74
draft acceptance = 0.77419 (216 accepted / 279 generated), mean len = 1.77
draft acceptance = 0.74013 (225 accepted / 304 generated), mean len = 1.74
```

## VRAM, memory and the three requests

A 2 Hz `nvidia-smi` sampler ran for the whole job (226 samples). The observed peak was
15,850 MiB used / 61 MiB free, during the failed 8,448 MiB attempt. The successful 7,424 MiB
attempt held 15,250 MiB used / 661 MiB free. The server's resident memory (RSS) was
25,119,300 kB before the requests and 26,106,616 kB after them; swap growth was 0 kB.

The prompt was built from the scout tree's tracked source files in sorted path order
(`git ls-files`), 299,994 bytes and 89,412 tokens, cut to 32,768 tokens by `/tokenize` and
returned by `/detokenize` (113,156 bytes), followed by the fixed instruction. Each request
used `reasoning_effort: "high"`, `max_tokens: 1024`, `cache_prompt: false`, and the server
defaults from the environment above.

```text
request  prompt_n  predicted_n  prompt_ms  predicted_ms  t/s       majflt delta  swap delta kB  finish
1        32836     499          24194.966  6828.994      72.924    288           0             stop
2        32836     496          21160.766  6283.478      78.778    0             0             stop
3        32836     530          21553.072  6949.630      76.119    63            0             stop
```

The server's major page faults went from 6 before the requests to 357 after them (the three
deltas above; the model is mmap'd and lazy-mode rows are read on demand). No request hit the
1,024-token output cap; each stopped on its own end-of-answer token.

## Forecast

```text
FIRST-LIGHT median_tps=76.1 band=CONTINUE
D33 forecast band: >=60.0 CONTINUE | >=40.0 .. <60.0 PAUSE | <40.0 FALLBACK (forecast only, not a gate result)
```

The median is the middle of the three `timings.predicted_per_second` values. It is a forecast
from an unpinned build at a reduced expert cache (7,424 MiB, because 9,472 and 8,448 MiB did not
survive the 32K workload with `-ot` disabling `--fit`); T-216 selects the real configuration.

## GPU time

```text
first_light_seconds=147
```

The sum of every server start in S2 and S3: 17 + 14 + 8 + 17 + 91. The five starts are listed
in the attempts table; lifetimes are whole seconds from the run directory's creation to the
server's exit or the clean stop. The Step 2 ledger does not exist yet; T-209 backfills this as
kind scouting.
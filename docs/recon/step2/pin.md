# T-214 — Pin day: the pinned build, model re-check and canary

Date: 2026-12-11. S1 is read-only over the network (GitHub and Hugging Face APIs) and
writes only this document. Under decision E-053 the pin-day date check and the b-tag list
are skipped; the tag is b13085.

<!-- sources: docs/recon/T-202.md, configs/bench/step2/model.toml, docs/recon/step2/model.md, docs/recon/step2/head-check.md, data/env/step2/build-info-scout-b13085.json, data/env/step2/build-info-b13085.json, data/bench/cache/tierb-job/status.txt, data/bench/cache/tierb-job/heartbeat.txt, data/bench/gpu-ledger-step2.jsonl -->

## 1. The pinned build

Tag chosen under decision E-053.

Read from `https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/b13085` and
`https://api.github.com/repos/ggml-org/llama.cpp/git/ref/tags/b13085` at
2026-12-11T02:27Z:

```text
tag                  b13085
commit               aa16847d7c49c1094d076dc8e1cdd2413b485a98
GitHub publish time  2026-12-09T02:17:28Z
release created      2026-12-07T22:27:27Z
prerelease           true
release URL          https://github.com/ggml-org/llama.cpp/releases/tag/b13085
```

The tag ref is an annotated tag object; its target commit is
`aa16847d7c49c1094d076dc8e1cdd2413b485a98`, the commit the scout build recorded
(`data/env/step2/build-info-scout-b13085.json`, built 2026-12-08T22:58:17Z to
2026-12-08T23:04:36Z).

## 2. Issue tracker

Read from the GitHub API at 2026-12-11T02:27Z. The two issues named by the card:

```text
#33673  open    created 2026-12-04T07:42:22Z  "Misc. bug: CUDA illegal memory access with draft-mtp depth >= 2 on Qwen4-35B-A3B (qwen4exp), MTP replay path"
#33682  closed  created 2026-12-04T10:06:44Z  "CUDA: sparse flash attention decode for a q8_0 K/V cache" (closed 2026-12-07T17:48:38Z)
```

#33673 is draft depth 2 or more; it is recorded here and left to R33's checks in T-216.

Searches over `ggml-org/llama.cpp` issues, open and closed, on 2026-12-11:
`qwen4`, `qwen4 (MTP OR mtp OR draft-mtp)`, `qwen4 (crash OR "illegal memory access") CUDA`,
`qwen4 ("wrong output" OR garbage OR stutter OR corrupt OR diverge)`, `qwen4 ("spec-draft-n-max 1"
OR "draft-n-max 1" OR "depth 1")` and `qwen4 ("-cmoe" OR "cpu-moe" OR "n-cpu-moe" OR "moe-cache")`.
The open issues that report a crash or wrong output with Qwen4, and why each is not the
configuration T-214 to T-217 run (Linux, CUDA, Qwen4 C2 in `configs/bench/step2/model.toml`,
MTP at depth 1, f16 K/V, flash attention on, experts on the CPU):

```text
issue   state  reported problem                                                        reported configuration / why it is not ours
33673   open   CUDA illegal memory access, draft-mtp depth >= 2                         depth 2 or more; recorded above, R33/T-216
33871   open   CUDA illegal memory access on ~20K prefill when -fa on                   Windows x64 and a Windows-only crash (a Linux sm_89 test was clean in a comment); MTP off
34210   open   draft-mtp output depends on server history (pending_h not reset)         Metal; draft depth 3; output quality unchanged (target verifies drafts)
34331   open   doubled/repeated token fragments on a prompt processed on top of context   Vulkan; f16 K/V variant; MTP off; suspected qwen4exp state restore
34012   open   tool-call grammar renames a call to an unlisted tool                      MTP depth 2; tool-grammar path, not one of these settings
33751   open   greedy output depends on prompt batch split (chat vs completion)          no MTP, f16 K/V, flash attention or CPU-expert setting; known since T-232
33681   open   CUDA VMM pool aborts on a transient CUDA_ERROR_NOT_READY                 Windows; q8_0 K/V cache
34308   open   CUDA compute buffer grows with a q8_0 KV cache                            q8_0 K/V cache, not f16
34355   open   stack overflow with --split-mode tensor (qwen4exp)                        split-mode tensor, not this single-GPU configuration
33941   open   SYCL oneDNN BF16 GEMM not run-to-run deterministic                        SYCL backend
33882   open   garbled output on gfx1152                                                   HIP backend
33862   open   slash spam on multi-GPU Polaris10 with split-mode layer                   Vulkan backend, split-mode layer
34086   open   llama-server crashes loading Qwen4 with Vulkan                             Vulkan backend
34093   open   unable to allocate ROCm0 buffer                                            ROCm backend
34299   open   segfault in rocBLAS on gfx906                                               ROCm backend
34225   open   HSA_STATUS_ERROR_MEMORY_APERTURE_VIOLATION                                 ROCm backend
34314   open   SYCL heap corruption at grouped-MoE XMX GEMM                               SYCL backend
34322   open   SYCL misses the F16-only GEMV fast path                                     SYCL backend, speed not output
34326   open   SYCL mid-prefill abort at 260096 tokens                                    SYCL backend
34186   open   HIP flash attention gives NaN/wrong values                                 HIP backend
34142   open   Vulkan integer dot product halves IQ4_XS output                            Vulkan backend, IQ4_XS
34069   open   Vulkan decode GPU-bound on Intel Iris Xe                                    Vulkan/Intel, speed not output
34341   open   models cannot run on b580                                                   Intel GPU
33942   open   Qwen4 uses 3 of 6 Tesla V100 GPUs                                           multi-GPU V100
33789   open   silent crash on Windows with long Chinese prompts                           Windows
34157   open   CUDA illegal memory access with -fa on across models on Windows             Windows, other models, mmproj
33943   open   images take 20+ minutes                                                     image path, not used
28581   open   IQ3_S produces garbage on RTX 5060 Ti                                      IQ3_S; the issue reports IQ3_XXS passes, and the pin is IQ3_XXS
25618   open   speculative greedy output diverges from vanilla on quantized targets        not Qwen4-named; R33's output check covers MTP losslessness
31392   open   draft-mtp host RSS grows per request                                       resource growth, no crash or wrong output
34117   open   MTP drafter silently discarded before b13077                               informational; b13085 includes the MTP support
33908   open   -ot per_layer_token_embd=CPU is overridden when fit=on                     placement, no wrong output
34230   open   temperature and top_k appear to have no effect                             build 13119 (after b13085), Q8/Q6; no crash or wrong-output report on b13085
33743   open   reasoning_effort="off" returns HTTP 500                                     effort "off" only; T-214 to T-217 use "high"
```

No open issue reports a crash or wrong output with Qwen4 under the settings T-214 to T-217
use: MTP at depth 1, f16 K/V, flash attention on and experts on the CPU, on this machine
(Linux, CUDA, b13085). The nearest reports are #33871 (Windows-only crash; a Linux sm_89
tester was clean in a comment) and #34331 (Vulkan, MTP off); both are recorded above and
neither escalates. The open feature requests, conversion issues and image issues in the
same searches are not problems with the pinned text configuration and are not listed.

## 3. Model re-check (E-050 rule 4)

Read from the Hugging Face API at 2026-12-11T02:28Z. Each pinned file's size and LFS object
id were read at the pinned revision and at the repository's main revision.

C2 main file, `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF`, revision
`5ad37d0645bfce69cab202c1077fad1243e25bed`:

```text
repository main sha  5ad37d0645bfce69cab202c1077fad1243e25bed  (lastModified 2026-12-08T09:39:40Z; equals the pin)
file                 Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf
bytes                15537914144
LFS oid              6c9edd5ee7913f23bb57160408b0f9c7acf9d92354b84dcaba7bdbc0a0e5b033
```

Both the pinned revision and main return that size and LFS oid, equal to
`configs/bench/step2/model.toml` (`bytes` 15537914144, `sha256` 6c9edd5e...).

IQ4_NL table file, `unsloth/Qwen4-35B-A3B-GGUF`, revision
`252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c`:

```text
repository main sha  3260a77d6f04ad2a5b227b1915b6a1d148140fad  (lastModified 2026-12-09T11:43:14Z)
newest commit        3260a77d6f04ad2a5b227b1915b6a1d148140fad  2026-12-09T11:43:14Z  "Add DFlash2 drafter GGUFs (Q8_0, Q4_K_M) under MTP/"
file                 UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf
bytes                11520258240
LFS oid              419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4
```

Both revisions return that size and LFS oid, equal to `configs/bench/step2/model.toml`
(`bytes` 11520258240, `sha256` 419b9385...). The repository's main moved past the pinned
revision on 2026-12-09 with a commit that adds draft-model files under `MTP/`; it does not
change either pinned file. No pinned file changed upstream, so nothing was re-downloaded and
the D21 head rule was not applied again. The ISTA repository's main is still the pinned
revision.

## 4. System versions (D30's freeze)

Read on 2026-12-11 and compared with `docs/recon/T-202.md` section A44:

```text
kernel   7.3.8-1-cachyos                          (uname -r, 2026-12-11)
driver   620.85.02                                (nvidia-smi --query-gpu=driver_version, 2026-12-11)
nvcc     Cuda compilation tools, release 13.5, V13.5.79  (build-info-b13085.json, 2026-12-11; see below)
Docker   29.10.1, build c48360f51c                (docker --version, 2026-12-11)
```

All four equal T-202's record. nvcc's version is the one recorded by the pinned build of
b13085 on 2026-12-11T02:42:30Z (`data/env/step2/build-info-b13085.json`), which ran
`/opt/cuda/bin/nvcc` and also reported CUDA Toolkit 13.5.79 at configure time; it is the
same value T-202 recorded, and D30 forbids updating the toolkit before T-227.

## 5. Tier B job

Read from `/mnt/data/local-ai-research/data/bench/cache/tierb-job/status.txt` at
2026-12-11T02:32:56Z:

```text
TIERB COMPLETE processed=81 validated=20 rejected=61 reason=target
```

The heartbeat beside it (`heartbeat.txt`) was last written at 2026-12-09T22:55:38Z, 1657
minutes before the reading. The status is COMPLETE, so S4's STOPPED/stale-RUNNING check
does not apply.

## 6. Canary (S3)

Pre-flight before the GPU use, 2026-12-11T02:43Z: the E-019 idle link check read `4, 8`
(`nvidia-smi --query-gpu=pcie.link.gen.max,pcie.link.width.max --format=csv,noheader`);
the E-022 storage gate returned no problems (`smallbench.run.env.storage_gate`); no Tier B
container was running (`docker ps -q --filter label=smallbench.tierb-job` was empty); the
run held the GPU lock through the shared Step 2 pre-flight, which also refreshed the
`data/bench/cache/gpu-busy` flag. The gate ledger pair is kind `gate`, reserve 15 minutes,
measured 64.252271 s (id `f97ee7c45fe5458da376004276939d1e`), in
`data/bench/gpu-ledger-step2.jsonl`.

The server started from `configs/bench/step2/server/qwen4-64k.toml` through
`src/smallbench/step2/server.py` (its renderable copy plus the `LLAMA_ARG_*` environment)
and `scripts/launch-server-step2.sh`, which returned only after `/health` returned 200. Run
directory `data/logs/t214-canary-20261211T0250Z`. The rendered argv:

```text
.../third_party/llama.cpp-b13085/build/bin/llama-server
  -m .../models/qwen4/quant-study/C2/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf
  --host 127.0.0.1 --port 8080 -c 65536 -cmoe --moe-cache-mib 7424 -b 4096 -ub 4096
  -ctk f16 -ctv f16 -fa on -np 1 --spec-type draft-mtp --spec-draft-n-max 1 --cache-ram 2048
```

`/props`:

```text
build_info                       b13085-aa16847d7
model_path                       .../Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf
model_ftype                      IQ3_XXS - 3.0625 bpw
total_slots                      1
default_generation_settings.n_ctx 65536
```

The completion (`/v1/chat/completions`, `reasoning_effort: "high"`, `max_tokens: 256`):

```text
HTTP status          200
finish_reason        stop
prompt_tokens        29
completion_tokens    119
reasoning_content    present
predicted_n          119
predicted_per_second 86.76
draft_n              70
draft_n_accepted     48
```

MTP drafts at depth 1: the argv has `--spec-type draft-mtp --spec-draft-n-max 1`, and the
server log has:

```text
common_speculative_init_result: creating MTP draft context against the target model ...
draft acceptance = 0.68571 (   48 accepted /    70 generated), mean len =  1.69
```

The server stopped through `scripts/stop-server.sh --timeout 60` with exit 0; no
llama-server process remained and port 8080 was free.

Result: canary PASS

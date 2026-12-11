<!-- DRAFT — NOT FILED. Prepared 2026-12-11 by task T-240 for review before anything is posted upstream. -->
<!-- sources: data/bench/probe/step2/mtp-diag-20261211T141149Z/R0.json, data/bench/probe/step2/mtp-diag-20261211T141149Z/R1.json, data/bench/probe/step2/mtp-diag-20261211T141149Z/R2.json, data/bench/probe/step2/mtp-diag-20261211T141149Z/R3.json, data/bench/probe/step2/mtp-diag-20261211T141149Z/MTP-DIAG.txt, data/bench/probe/step2/mtp-s1-analysis.json, docs/recon/step2/mtp-prompts.jsonl, configs/bench/step2/server/qwen4-64k.toml, data/bench/probe/step2/mtp-depth-1.toml, data/bench/probe/step2/mtp-off-config.toml, data/env/step2/build-info-b13085.json, docs/recon/step2/mtp-diagnosis.md -->

# Issue draft for ggml-org/llama.cpp — draft-mtp changes greedy output on Qwen4-35B-A3B

**Suggested title:** Eval bug: draft-mtp depth 1 changes deterministic output on Qwen4-35B-A3B (IQ3_XXS, CUDA) — near-tie flips, one 1.75-nat flip and one outside-top-2 flip

**Status:** draft, not filed. Filing is a later, gated step; this file only collects the evidence and a proposed text.

## Summary

With `--spec-type draft-mtp --spec-draft-n-max 1` (the built-in MTP head), greedy output on
Qwen4-35B-A3B (GGUF IQ3_XXS main weights) differs from the same configuration without MTP in
19 of 20 fixed prompts. 17 of the 19 first divergences are the MTP-off run's second choice with
a top-2 log-probability gap below 0.5 nats. Two are not: one first divergence is the MTP-off
run's second choice with a gap of 1.7485 nats (prompt 20, token index 164), and one is outside
the MTP-off run's top 2 (prompt 14, token index 227, gap 0.0726 nats at that position). MTP off
is bit-identical across two fresh servers (20/20), and MTP depth 1 is also bit-identical across
two fresh servers (20/20), so the difference is deterministic per configuration rather than
run-to-run noise.

This may be the same defect as open issue #34210 (`pending_h` in
`common_speculative_impl_draft_mtp` survives across requests on the same server), which was
reported on the same model repository (ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF, IQ3_XXS) with
build b13077. The fix PR #34213 is open and not merged. It may also be the batch-size kernel
effect discussed in closed issue #23335: different batch shapes select different kernels, so
greedy output can change between speculative and non-speculative decoding at low-bit
quantizations, while Q8_0 agreed in that report. The two explanations are not separated by the
data below; the request-order control (R2 below) is consistent with either.

## Environment

- Build: llama.cpp tag b13085, commit `aa16847d7c49c1094d076dc8e1cdd2413b485a98`, CUDA,
  built with the project's pinned Step 2 flags (`data/env/step2/build-info-b13085.json`).
- GPU: NVIDIA RTX 5060 Ti, 16 GB (sm_120).
- Model: ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF, IQ3_XXS main weights with a separate IQ4_NL
  per-layer-embedding table (the project's C2). The built-in MTP head is from the same GGUF.
- Server: one slot, 65,536-token context, `--cpu-moe`, VRAM expert cache 8448 MiB (R0/R2) or
  10240 MiB (R1/R3), batch and ubatch 4096, f16 K/V, flash attention on, cache-ram 4096, lazy
  mode on, the PLE tensor override on the CPU. MTP depth 1 or `--spec-type none`.
- Requests: the 20 fixed prompts in the project's `mtp-prompts.jsonl` (10 bug-report
  paraphrases, 10 code continuations), one request per prompt, `max_tokens` 256,
  `temperature` 0, `top_k` 1, `top_p` 0.95, `min_p` 0, `presence_penalty` 0,
  `repetition_penalty` 1.0, `reasoning_effort` high, `cache_prompt` false, `stream` false,
  `logprobs` true with `top_logprobs` 2. The request body is identical in both modes; only the
  server's `--spec-type`/`--spec-draft-n-max` differ.
- Each configuration ran on its own fresh server; each of the 20 requests used
  `cache_prompt: false`.

Example request body (one line per prompt; the placeholder is the prompt text):

```json
{
  "temperature": 0,
  "top_p": 0.95,
  "top_k": 1,
  "min_p": 0.0,
  "presence_penalty": 0.0,
  "repetition_penalty": 1.0,
  "messages": [{"role": "user", "content": "<prompt>"}],
  "max_tokens": 256,
  "stream": false,
  "cache_prompt": false,
  "reasoning_effort": "high",
  "logprobs": true,
  "top_logprobs": 2
}
```

## Observed behaviour

R0: MTP depth 1 against MTP off, both at expert cache 8448 and otherwise identical. Identity is
the generated token stream (`logprobs.content`), not the final content text. 1 of 20 streams was
identical. In the 19 differing streams, the first divergence and the MTP-off top-2 gap at that
position are:

| prompt | first divergence index | MTP-off top-2 gap (nats) | MTP-on token rank under MTP off | MTP-off token | MTP-on token |
|---|---|---|---|---|---|
| 1 | 40 | 0.009304 | second choice | respond | be |
| 2 | 30 | 0.121853 | second choice | of | . |
| 3 | 8 | 0.084019 | second choice | / | for |
| 4 | 38 | 0.045612 | second choice | a | description |
| 5 | 8 | 0.072573 | second choice | : | regarding |
| 6 | 2 | 0.078562 | second choice | is | wants |
| 7 | 2 | 0.036531 | second choice | asks | wants |
| 8 | 2 | 0.000700 | second choice | is | wants |
| 9 | 40 | 0.007488 | second choice | I | This |
| 10 | 15 | 0.090738 | second choice | an | on |
| 11 | 164 | 0.135780 | second choice | So | Output |
| 12 | 26 | 0.186020 | second choice | . | code |
| 13 | identical | - | - | - | - |
| 14 | 227 | 0.072643 | outside top 2 | Actually | So |
| 15 | 89 | 0.136814 | second choice | Hmm | Let |
| 16 | 18 | 0.168209 | second choice | smallest | Compute |
| 17 | 21 | 0.107332 | second choice | / | ? |
| 18 | 8 | 0.104048 | second choice | Let | The |
| 19 | 12 | 0.199207 | second choice | ` | ' |
| 20 | 164 | 1.748535 | second choice | seven spaces | three spaces |

12 of the 19 first divergences are before token index 32. Draft acceptance at depth 1 was
0.8154 over the 20 requests (2,235 accepted of 2,741 generated); the per-request rate ranged
from 0.69333 to 0.97674. <!-- derived: sums of the draft-acceptance lines in the depth-1 MTP-on server log, recorded in data/bench/probe/step2/mtp-s1-analysis.json -->

Controls, each on its own fresh servers:

| comparison | configurations | identical streams |
|---|---|---|
| R1 | MTP off, final 10240 MiB expert cache, against the same configuration | 20/20 |
| R2 | MTP depth 1 at 8448 MiB, against the same configuration | 20/20 |
| R3 | MTP off at 10240 MiB against MTP off at 8448 MiB | 20/20 |

R1 and R2 show that greedy decoding is deterministic for each mode across fresh servers at this
quantization and build. R3 shows that changing the expert cache alone does not change the
output, so the R0 differences are not an expert-cache effect. R0 ran both modes at the same
8448 MiB cache.

## Steps to reproduce

1. Build b13085, load the Qwen4-35B-A3B IQ3_XXS GGUF with the server options above, first with
   `--spec-type none`, then with `--spec-type draft-mtp --spec-draft-n-max 1`.
2. For each of the 20 prompts, send the request body above with `cache_prompt: false`.
3. Compare the returned `choices[0].logprobs.content[].token` sequences position by position.
4. For each first divergence, read the MTP-off run's `top_logprobs` at that position to get the
   top-2 gap and the MTP-on token's rank.

## Related upstream reports (all read-only, checked 2026-12-11)

| report | state | relevance |
|---|---|---|
| ggml-org/llama.cpp#34210 | open issue | draft-mtp output depends on whether the server already served a request (`pending_h` not reset); same model repository, IQ3_XXS, b13077 |
| ggml-org/llama.cpp#34213 | open PR, not merged | resets the MTP pending hidden row for a new sequence; the candidate fix for #34210. No merged fix exists. |
| ggml-org/llama.cpp#23335 | closed, completed | draft-mtp changed deterministic output on a Qwen3.6 MTP model; closed as expected because different batch sizes use different kernels. The reporter found Q8_0 agreed while Q4_K_M diverged, i.e. quantization-sensitive. |
| ggml-org/llama.cpp#34117 | open issue | embedded MTP drafter was silently discarded on builds before b13077; informational only, b13085 is after it |
| ggml-org/llama.cpp#33673 | open issue | CUDA illegal memory access with draft-mtp depth at least 2 on Qwen4-35B-A3B; depth 1 is unaffected, and depths 2 and 3 were not tried here |
| ggml-org/llama.cpp#34216 | open PR | moe-cache skips MTP/NextN layers in the default context; relevant to an expert cache combined with MTP, not an output fix |

Searches used: `gh search issues` and `gh search prs` in ggml-org/llama.cpp for "MTP",
"Qwen4 speculative", "speculative decoding output", "pending hidden", "draft-mtp", and the
merged-PR search for "draft-mtp". Recorded here with each result's state.

## What we did with the result

MTP stays off in the project's measured configuration (`spec_type = "none"` in
`configs/bench/step2/server/qwen4-64k.toml`); no configuration value changed. Depths 2 and 3
were not tried. This draft is not filed.

## Open question for the maintainers

Does #34210's `pending_h` reset change the R0 result on a fresh server, and does the answer
differ between a full-precision model and this 3-bit quantization? A same-server repeated-request
control at Q8_0 and at IQ3_XXS would separate the request-state explanation from the batch-size
kernel explanation. The project's records deliberately store token streams, log-probabilities
and first-divergence indices, not generated text.

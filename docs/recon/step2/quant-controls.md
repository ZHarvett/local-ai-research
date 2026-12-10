# Quant study controls; not evidence

T-232, 10 December 2026. Controls for the two-layer quant study under E-044: does the study
path compute every configuration the way the CPU-only path does? The layers themselves are in
`docs/recon/step2/quant-study.md`; nothing in either document is evidence (D22).

<!-- sources: data/bench/probe/step2/quant/controls/code.json, data/bench/probe/step2/quant/controls/summary.json, data/bench/probe/step2/quant/pins.json, data/bench/probe/step2/quant/C1.json, data/bench/probe/step2/quant/layer2.json, docs/recon/step2/quant-study.md -->

## S1: chat templates in the GGUF metadata

The `tokenizer.chat_template` string was read from the GGUF metadata of the D21 UD-Q4_K_XL
trunk and of ISTA's IQ3_XXS trunk (the C2 file), with `tools/quant_study/controls.py`. For
ISTA the read used a range request for the first 33,554,432 bytes of the file, so no model
weight was downloaded. The strings without their trailing newline hash to:

```text
file          sha256                                                            lines
UD-Q4_K_XL    529011739d28ea415eb66acad3f93e30e7b62c1b6706b90958ed8519efeb53c3    220
ISTA IQ3_XXS  32f281fe8dda4d01939d4e09d77804c507b5217f341525ec1b1e495638e9c64b    227
```

Those are the same values the T-231 run records carry for C1 and C6 (`529011...`) and for C2
(`32f281...`), so a record's `chat_template_sha256` is the embedded template of its model file.

The two templates differ in one hunk only, the assistant branch of the message loop:

```diff
--- UD-Q4_K_XL
+++ ISTA-IQ3_XXS
@@ -197,7 +197,14 @@
         {%- endif -%}
         {%- set content = render_content(message.get('content')) | trim -%}
-        {{- '<|im_start|>assistant\n' -}}
+        {{- '<|im_start|>assistant\n<think>' -}}
+        {#- Keep prefilled tags outside the assistant loss mask. -#}
+        {%- if effort == 'off' and not reasoning -%}
+            {{- '</think>' -}}
+            {%- set think_completion = '' -%}
+        {%- else -%}
+            {%- set think_completion = reasoning + '</think>' -%}
+        {%- endif -%}
         {%- generation -%}
-        {{- '<think>' + reasoning + '</think>' + content -}}
+        {{- think_completion + content -}}
         {%- if message.get('tool_calls') -%}
             {{- render_tool_calls(message['tool_calls']) -}}
```

Which template each stage's servers used:

```text
stage  configuration  model file                     template
T-230  C1             UD-Q4_K_XL                     embedded, 529011
T-230  C2             ISTA IQ3_XXS                   embedded, 32f281
T-230  C3             ISTA IQ3_XXS + ISTA ngram      embedded, 32f281
T-230  C4             ISTA IQ3_S                    embedded, 32f281
T-230  C5             ISTA Q2_K_XL                   embedded, 32f281
T-230  C6             UD-IQ3_XXS                     embedded, 529011
T-230  C7             UD-Q3_K_XL                     embedded, 529011
T-231  C1             UD-Q4_K_XL                     embedded, 529011
T-231  C2             ISTA IQ3_XXS                   embedded, 32f281
T-231  C6             UD-IQ3_XXS                     embedded, 529011
```

No configuration used a template file. T-230's `tools/quant_study/run.py` writes no
chat-template key into its server TOML (`server_toml()`) and sets only `LLAMA_ARG_JINJA=1`
(`server_env()`); T-231's scratch server configs `data/bench/cache/scratch/quant-<C>-server.toml`
are T-213's copy of `configs/bench/step2/server/qwen4-64k.toml`, which also has no
chat-template key. The C4, C5 and C7 files were read the same way with a 33,554,432-byte range request; their
templates are 32f281, 32f281 and 529011.

## S1: llama.cpp issues and pull requests

Searched on 10 December 2026 through the GitHub search API over `ggml-org/llama.cpp` issues
and pull requests, open and closed, for Qwen4 together with each of `--cpu-moe`/`-cmoe`,
`--n-cpu-moe`, `--moe-cache-mib`, `--lazy-mode`, `per_layer_token_embd` (the per-layer
embeddings, also called PLE) and `ubatch`, and for Qwen4 with garbage/wrong/degraded output.

Reports of wrong or degraded output with Qwen4-35B-A3B and one of those options:

```text
link                                          state   date        what
https://github.com/ggml-org/llama.cpp/issues/33751   open    2026-12-04  -ub split changes greedy output; not the chat parser
https://github.com/ggml-org/llama.cpp/issues/33763   closed  2026-12-05  --lazy-mode on, -ot per_layer_token_embd=CPU, --ubatch-size 1024: empty then garbage output
https://github.com/ggml-org/llama.cpp/issues/33862   open    2026-12-06  --lazy-mode off in the command; split-mode layer on Polaris10 gives slash spam (cause is the split)
https://github.com/ggml-org/llama.cpp/issues/33882   open    2026-12-06  -lzm on; garbled output on gfx1152 (HIP)
```

Related reports with one of those options but no wrong output (placement, speed or memory):

```text
link                                          state   date        what
https://github.com/ggml-org/llama.cpp/issues/33908   open    2026-12-06  -ot per_layer_token_embd=CPU is overridden when fit=on
https://github.com/ggml-org/llama.cpp/issues/33970   closed  2026-12-07  --n-cpu-moe 18 with --lazy-mode on, -ot and -ub 2048: requests slow to minutes
https://github.com/ggml-org/llama.cpp/issues/27792   closed  2026-08-27  --cpu-moe with a Qwen4-exp checkpoint and ubatch 508/1016: illegal memory access
https://github.com/ggml-org/llama.cpp/issues/34230   open    2026-12-09  --lazy-mode on and -ot in the command; sampling parameters appear ineffective
https://github.com/ggml-org/llama.cpp/issues/33662   open    2026-12-04  --lazy-mode off: fit-params overallocates PLE and KV on UMA
```

Pull requests surfaced by the same searches, all feature or performance work with no
wrong-output report:

```text
link                                          state   date        what
https://github.com/ggml-org/llama.cpp/pull/33946    open    2026-12-07  layer-wise prefill for host MoE experts; -cmoe/-ncmoe and large ubatch; PPL unchanged
https://github.com/ggml-org/llama.cpp/pull/33963    closed  2026-12-07  moe-cache lookup and fill inside the graph
https://github.com/ggml-org/llama.cpp/pull/34216    open    2026-12-09  moe-cache skips MTP/NextN layers (memory and speed)
https://github.com/ggml-org/llama.cpp/pull/34015    open    2026-12-07  lazy PLE gather deferred; greedy output byte-identical to master
https://github.com/ggml-org/llama.cpp/pull/33473    open    2026-12-01  large prefill scratch space reused as the MoE cache
https://github.com/ggml-org/llama.cpp/pull/34056    open    2026-12-08  --moe-cache-mib auto
https://github.com/ggml-org/llama.cpp/pull/27861    open    2026-08-28  GPU-resident LRU cache for host-offloaded MoE experts
https://github.com/ggml-org/llama.cpp/pull/29887    closed  2026-10-03  GPU cache for MoE experts kept in host memory
```

```text
Hits that are not Qwen4-35B-A3B, or not one of the named options, are left out; the closest
are #28581 (IQ3_S garbage on the same RTX 5060 Ti, but the model is Qwen3.8-27B, open,
2026-09-07) and #28160 (--lazy-mode auto halves prompt processing for Qwen3.8-Flash-Next,
qwen4exp architecture, closed, 2026-09-01).
```

## S1: code.txt

`data/bench/cache/quant/code.txt` is the scout tree's tracked C and C++ source files, in
sorted path order, concatenated as plain text with no markers, cut to 16,384 tokens with the
scout build's own tokenizer. The llama-tokenize CLI target was not built in the scout tree, so
the cut used the same build's `libllama` tokenizer through `llama_tokenize` and was
re-tokenized to confirm the count. The source tree has 13,675,313 tokens; the cut text is
63,999 characters and hashes to:

```text
sha256  071d81b98fd58567daa6da4d26c803ef1f9e8056f6930e2dd7d2b4a686ccc884
tokens  16,384
chars   63,999
```

## S2: controls

Every run used the scout build's `llama-perplexity` at context 4,096 and `--chunks 4`, with one quant ledger pair and the pre-flight checks. The study path is T-230's: `-ngl 99 -cmoe --moe-cache-mib <cache> -ot per_layer_token_embd.weight=CPU --lazy-mode on -fa on -ctk f16 -ctv f16 -b 4096 -ub 4096`. Only the named setting changes in each variant. C5 and C7 were downloaded again, checked against T-230's pins, and deleted after their runs. Raw logs and one JSON record per run are in `data/bench/probe/step2/quant/controls/`.

One row per run (the positive control's PPL is the KLD mode's Mean PPL(Q)):

```text
run                      model text   chunks        PPL        +-  time s warn err  outcome
positive-control         C1    corpus      4   6.827335  0.269109    41.8   31   0  ok
C1-corpus-study          C1    corpus      4   6.827300  0.269110    25.2   31   0  ok
C1-corpus-b512           C1    corpus      4   6.676600  0.260610    57.4   31   0  ok
C1-corpus-cache0         C1    corpus      4   6.827300  0.269110    23.8   31   0  ok
C1-corpus-lazyoff        C1    corpus      4   6.827300  0.269110   178.6   31   0  ok
C1-corpus-faoff          C1    corpus      4   6.740500  0.265040    25.8   31   0  ok
C1-corpus-cpu            C1    corpus      4   6.717500  0.262650    71.0   30   0  ok
C1-code-study            C1    code        4   1.966300  0.039710    19.1   31   0  ok
C1-code-cpu              C1    code        4   1.965200  0.039730    67.9   30   0  ok
C5-corpus-study          C5    corpus      4   5.604400  0.205690    19.3   31   0  ok
C5-corpus-gpu            C5    corpus      4   5.675700  0.209490     9.6   30   0  ok
C5-corpus-cpu            C5    corpus      4   5.603300  0.205170    37.5   30   0  ok
C5-code-study            C5    code        4   2.041100  0.041310    10.9   31   0  ok
C5-code-gpu              C5    code        4   2.042800  0.041440     9.9   30   0  ok
C5-code-cpu              C5    code        4   2.043300  0.041500    35.1   30   0  ok
C7-corpus-study          C7    corpus      4   5.708300  0.209630    34.7   31   0  ok
C7-corpus-cpu            C7    corpus      4   5.558500  0.200950    47.1   30   0  ok
C7-code-study            C7    code        4   1.899000  0.035610    12.0   31   0  ok
C7-code-cpu              C7    code        4   1.905500  0.035910    45.3   30   0  ok
```

## What the controls show

(i) Positive control:

```text
mean KLD          0.000000
99.0% KLD         0.000034
same top-token %  99.988
PPL ratio         1.006554
pass rule (card)  mean KLD below 0.001 and PPL ratio 0.995 to 1.005
passed            no
```

(ii) Each path's PPL as a percentage difference from the same model's CPU-only PPL on the same text:

```text
model text   path                    PPL   change %
C1    corpus study              6.827300       1.63
C1    corpus b512               6.676600      -0.61
C1    corpus cache0             6.827300       1.63
C1    corpus lazyoff            6.827300       1.63
C1    corpus faoff              6.740500       0.34
C1    corpus cpu                6.717500       0.00
C1    corpus positive-control   6.827335       1.64
C1    code   study              1.966300       0.06
C1    code   cpu                1.965200       0.00
C5    corpus study              5.604400       0.02
C5    corpus gpu                5.675700       1.29
C5    corpus cpu                5.603300       0.00
C5    code   study              2.041100      -0.11
C5    code   gpu                2.042800      -0.02
C5    code   cpu                2.043300       0.00
C7    corpus study              5.708300       2.69
C7    corpus cpu                5.558500       0.00
C7    code   study              1.899000      -0.34
C7    code   cpu                1.905500       0.00
```

(iii) CPU-only PPL order:

```text
corpus: C7 (5.5585) < C5 (5.6033) < C1 (6.7175)
code: C7 (1.9055) < C1 (1.9652) < C5 (2.0433)
```

Result: path DIFFERS C7:corpus:study

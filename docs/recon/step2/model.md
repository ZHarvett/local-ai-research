# T-206 — Qwen4-35B-A3B: pin, MTP heads and evidence

Date: 2026-12-08. Read-only over the network except the downloads of S2 (into the
gitignored `models/qwen4/`, main checkout). This document records S1 to S4; S5 writes
`configs/bench/step2/model.toml` from it.

<!-- sources: configs/bench/step2/model.toml, docs/recon/step2/model-download.txt, docs/recon/step2/head-check.md -->

## 1. Repository and newest revision

Queried `https://huggingface.co/api/models/unsloth/Qwen4-35B-A3B-GGUF` and its
`/tree/main` and `/commits/main` endpoints on 2026-12-08.

```text
id              unsloth/Qwen4-35B-A3B-GGUF
sha             252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c
lastModified    2026-12-07T21:12:51.000Z
createdAt       2026-12-03T04:11:31.000Z
private         false
gated           false
pipeline_tag    image-text-to-text
license         apache-2.0
base_model      Qwen/Qwen4-35B-A3B
```

Newest revision: commit `252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c`, dated
2026-12-07 21:12:51 UTC, message `Fix script` (it changes `MTP/graft_mtp.py` only).

## 2. Files pinned by D21 and their LFS identities

Sizes are bytes; `sha256` is the LFS object id published by the Hugging Face tree API
(`?blobs=true`, field `lfs.oid`).

```text
UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf
  bytes   24719106144
  sha256  df7f699db92f4950ec820c89925eb40d912ea6a4c3f0388610b37ffe8a9421e6

UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf
  bytes   11520258240
  sha256  419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4

MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf
  bytes   2006805984
  sha256  09ee7bbed8eb6e8108c4d5eadbfb34f24e899a74ebae65a6675e7b0d660d7cf6
```

Sum: 38,246,170,368 bytes (35.6 GiB), below the 45 GB ceiling of the card. <!-- derived: sum of the three byte counts above; GiB = bytes / 2^30 --> No other file
of the repository is downloaded in this task.

## 3. Every commit that changed those files

From the repository's own history (`git log --name-only`, clone with
`--filter=blob:none --no-checkout`, 2026-12-08):

```text
UD-Q4_K_XL/...-00001-of-00002.gguf
  93903a4ac761af2b3f55e5f42e42a5264031f542  2026-12-04T04:33:56Z  Qwen4-35B-A3B GGUF (created)
  9bf175881f7277a5721b020e78d42b0983b07cb1  2026-12-07T14:04:57Z  Official Qwen4 MTP update

UD-Q4_K_XL/...-00002-of-00002.gguf
  93903a4ac761af2b3f55e5f42e42a5264031f542  2026-12-04T04:33:56Z  Qwen4-35B-A3B GGUF (created)

MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf
  93903a4ac761af2b3f55e5f42e42a5264031f542  2026-12-04T04:33:56Z  Qwen4-35B-A3B GGUF (created)
  00b08184c5b2e4e98cb4c306ac95f86375950aa4  2026-12-07T13:35:44Z  Official Qwen4 MTP update
```

All twelve commits of the repository, newest first (the intermediate commits changed
README, MTP documentation, the graft script or other quants):

```text
252c8a4  2026-12-07T21:12:51Z  Fix script
400b911  2026-12-07T14:07:33Z  Official Qwen4 MTP update
9bf1758  2026-12-07T14:04:57Z  Official Qwen4 MTP update
d49b0dd  2026-12-07T13:55:25Z  Official Qwen4 MTP update
36b23ce  2026-12-07T13:51:32Z  Add MTP benchmarks to README
c830965  2026-12-07T13:50:42Z  Add MTP README
9faeff2  2026-12-07T13:49:18Z  Add MTP graft script
8694fde  2026-12-07T13:37:31Z  Rename MTP files to the mtp-* convention
00b0818  2026-12-07T13:35:44Z  Official Qwen4 MTP update
85a5118  2026-12-04T05:25:36Z  Update README.md
3ef6430  2026-12-04T04:42:33Z  Add LICENSE
93903a4  2026-12-04T04:33:56Z  Qwen4-35B-A3B GGUF
```

## 4. Model card: MTP, sampling and effort

Quoted from `README.md` at revision 252c8a4 (Unsloth GGUF card):

```text
MTP (optional) is built into every quant for faster inference.
Number of Parameters: 35B with 3B activated, plus 20B n-gram embedding and 2B MTP
MTP: 1 layer, trained with multi-steps

We recommend using the following sets of sampling parameters for generation:
- Thinking Mode: temperature=1.0, top_p=0.95, top_k=20, min_p=0.0, presence_penalty=0.0, repetition_penalty=1.0
- Non-thinking Mode: temperature=0.7, top_p=0.80, top_k=20, min_p=0.0, presence_penalty=1.5, repetition_penalty=1.0

Qwen4 supports controlling thinking behavior via reasoning_effort and preserve_thinking.
By default, Qwen4 operates in thinking mode reasoning_effort=high and preserve_thinking enabled.
The supported reasoning effort levels are:
- xhigh: for complex tasks where quality matters most
- high: for common tasks (default)
- low: for fast responses with minimal thinking
- off: disables thinking entirely
```

The card's only statement about agentic coding and effort is a warning, not a
recommendation of a level:

```text
In multi-turn agentic tasks, lower reasoning effort does not always reduce overall task
completion time. Although it may produce faster per-turn responses, it can also lead to
insufficient analysis, more failures, and repeated retries, which may increase total
latency and token consumption.
```

Presence/repetition penalty advice:

```text
For supported frameworks, you can adjust the presence_penalty parameter between 0 and 2
to reduce endless repetition. However, using a higher value may occasionally result in
language mixing and a slight decrease in model performance.
```

So the thinking-mode sampling recorded in `model.toml` is temperature 1.0, top_p 0.95, <!-- derived: quoted from the card in the fenced block above -->
top_k 20, min_p 0.0, presence_penalty 0.0, repetition_penalty 1.0. <!-- derived: quoted from the card in the fenced block above --> The card gives no
separate recommended `reasoning_effort` for agentic coding; its default is `high`, which
is also the D23 baseline effort level.

The official card (`Qwen/Qwen4-35B-A3B`, revision c93e56b, line 14) states the update and
its scope:

```text
Update (2026/12/07): The Multi-Token Prediction (MTP) module has been updated to improve
generation speed; the main model weights remain unchanged, so output quality should be
unaffected.
```

## 5. D21 head evidence that needs no download

### (a) Unsloth's public notes on the 7 December 2026 update

Discussion #66, `unsloth/Qwen4-35B-A3B-GGUF`, author danielhanchen (Unsloth),
created 2026-12-07 14:09:44 UTC, title "Official Qwen4 MTP Update +15-20% faster":

```text
Qwen4 updated MTP weights per https://huggingface.co/Qwen/Qwen4-35B-A3B/commit/e45bb9529f2e6c3f4c2c91984926a3e1619f296d

We updated the MTP of shard 1 for all files - you don't need to download - see
https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/blob/main/MTP/README.md for grafting
your download - it also includes a SHA check to confirm ONLY the MTP got updated
```

`MTP/README.md` (last changed 36b23ce, 2026-12-07 13:51:32 UTC):

```text
Standalone GGUFs of the official Qwen4-35B-A3B MTP (multi-token prediction) layer, for
speculative decoding in llama.cpp.
Every quant in this repo already has an MTP layer built in, so these files are optional.
## Benchmarks: updated MTP (Dec 7) vs previous
```

Unsloth's model page `https://unsloth.ai/docs/models/qwen4`, read 2026-12-08 (the page
states it was last updated 10 hours before the read):

```text
Dec 8 Update: New official Qwen MTP for 15-20% faster inference
We embed the MTP (optional) in all quants.
```

The same page's MTP table gives the head precision embedded per quant, including:

```text
UD-IQ4 and UD-Q4 quants   Q5_K   0.59 GB
UD-Q5 quants              Q6_K   0.71 GB
```

### (b) Official repository commit history and the MTP weights

`https://huggingface.co/api/models/Qwen/Qwen4-35B-A3B/commits/main`, read 2026-12-08:

```text
c93e56b88723044caa5fb44d752795e41f7a0cc8  2026-12-08T06:25:25Z  Update MTP weights (1207)
e45bb9529f2e6c3f4c2c91984926a3e1619f296d  2026-12-07T12:22:50Z  Update MTP weights (1207)
849378c8db0d4537b7c6731738147378729d8920  2026-12-04T04:11:15Z  update README.md
c06f0c19d9411aba77f8d5948f69ae825c7161cb  2026-12-04T01:54:41Z  add LICENSE
...
42b50dc5d504e7678b5345558b45b2dad56ebeee  2026-12-03T15:29:25Z  init commit
```

Changed paths per commit (metadata clone, `git log --name-only`):

```text
e45bb95  Update MTP weights (1207)
  README.md
  model-00031-of-00033.safetensors
  model-00032-of-00033.safetensors
  model-00033-of-00033.safetensors

c93e56b  Update MTP weights (1207)
  README.md        (wording only: adds "Update (2026/12/07):")
```

So the official MTP weights changed once, on 2026-12-07, in the three safetensors shards
that hold the 31 MTP tensors; the main weights did not change (the official card says so
and the other thirty shards are untouched).

### (c) Discussions of the two repositories

Unsloth repo: discussion #66 (quoted above). Qwen official repo, read 2026-12-08:

```text
#114 (TomHF2026, 2026-12-07 21:07 UTC), "Qwen4-35B-A3B NVFP4A16 + LoRA + MTP-1207 on a single GX10":
  "MTP: Transplanted 31 BF16 MTP tensors from the official Qwen checkpoint
   (https://huggingface.co/Qwen/Qwen4-35B-A3B), revision e45bb952. All non-MTP bytes
   verified unchanged."

#126 (Mightysweet, 2026-12-08 17:38 UTC), "Qwen4-35B-A3B GGUF - Update Now Available!":
  "Latest upstream revision: c93e56b. Includes the upstream MTP weight update."
```

Both comments treat the 7 December MTP update as Qwen's own. No discussion in either
repository claims the update came from a third party or a separately trained head.

### (d) Official safetensors index: the MTP layer's tensors

`model.safetensors.index.json` at revision c93e56b: 1466 tensors, of which 31 are in the
`mtp` namespace. Their names (all 31, with the shard that holds each):

```text
mtp.fc_embedding.weight -> model-00032-of-00033.safetensors
mtp.fc_hidden.weight -> model-00032-of-00033.safetensors
mtp.hyper_connection_mixer.hc_norm.weight -> model-00033-of-00033.safetensors
mtp.hyper_connection_mixer.input_mix_weight_down.weight -> model-00033-of-00033.safetensors
mtp.hyper_connection_mixer.input_mix_weight_up.weight -> model-00031-of-00033.safetensors
mtp.layers.0.attn_hyper_connection.block_inject_weight.weight -> model-00032-of-00033.safetensors
mtp.layers.0.attn_hyper_connection.hc_norm.weight -> model-00033-of-00033.safetensors
mtp.layers.0.attn_hyper_connection.input_mix_weight_down.weight -> model-00031-of-00033.safetensors
mtp.layers.0.attn_hyper_connection.input_mix_weight_up.weight -> model-00031-of-00033.safetensors
mtp.layers.0.mlp.experts.down_proj -> model-00031-of-00033.safetensors
mtp.layers.0.mlp.experts.gate_up_proj -> model-00031-of-00033.safetensors
mtp.layers.0.mlp.gate.weight -> model-00031-of-00033.safetensors
mtp.layers.0.mlp.shared_expert.down_proj.weight -> model-00033-of-00033.safetensors
mtp.layers.0.mlp.shared_expert.gate_proj.weight -> model-00033-of-00033.safetensors
mtp.layers.0.mlp.shared_expert.up_proj.weight -> model-00033-of-00033.safetensors
mtp.layers.0.mlp.shared_expert_gate.weight -> model-00033-of-00033.safetensors
mtp.layers.0.mlp_hyper_connection.block_inject_weight.weight -> model-00032-of-00033.safetensors
mtp.layers.0.mlp_hyper_connection.hc_norm.weight -> model-00033-of-00033.safetensors
mtp.layers.0.mlp_hyper_connection.input_mix_weight_down.weight -> model-00031-of-00033.safetensors
mtp.layers.0.mlp_hyper_connection.input_mix_weight_up.weight -> model-00031-of-00033.safetensors
mtp.layers.0.self_attn.indexer.index_qk_proj.weight -> model-00032-of-00033.safetensors
mtp.layers.0.self_attn.indexer.k_layernorm.weight -> model-00033-of-00033.safetensors
mtp.layers.0.self_attn.indexer.q_layernorm.weight -> model-00033-of-00033.safetensors
mtp.layers.0.self_attn.k_norm.weight -> model-00033-of-00033.safetensors
mtp.layers.0.self_attn.k_proj.weight -> model-00032-of-00033.safetensors
mtp.layers.0.self_attn.o_proj.weight -> model-00033-of-00033.safetensors
mtp.layers.0.self_attn.q_norm.weight -> model-00033-of-00033.safetensors
mtp.layers.0.self_attn.q_proj.weight -> model-00032-of-00033.safetensors
mtp.layers.0.self_attn.v_proj.weight -> model-00032-of-00033.safetensors
mtp.pre_fc_norm_embedding.weight -> model-00032-of-00033.safetensors
mtp.pre_fc_norm_hidden.weight -> model-00033-of-00033.safetensors
```

The non-expert tensors used by the S4 comparison are the norms, the attention
projections and the two `fc` projections; the expert tensors are stored fused and are not
range-read.

## 6. Published mean-KLD figures

Unsloth's model page (same URL as above, read 2026-12-08), mean KLD across its 11
evaluation sets:

```text
UD-Q4_K_XL   0.0375
UD-IQ4_XS    0.0532
UD-Q5_K_M    0.0292
```

bartowski's `Qwen4-35B-A3B-Q4_K_M.gguf`, page
`https://huggingface.co/bartowski/Qwen4-35B-A3B-GGUF` (repository last modified
2026-12-04 16:32:28 UTC), measured against bf16 on `wiki.test.raw` over 100 chunks:

```text
Q4_K_M   Mean KLD 0.058592 +/- 0.001023   PPL 7.5188   Same top-p 90.435%
```

The quant was chosen by Zack on 8 December 2026 (UD-Q4_K_XL); these figures are recorded
for context and are not used in any measurement.

## 7. Download and tensor inventory

S2 downloaded revision 252c8a4 into `models/qwen4/252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c/`
(job `qwen4-download-20261208T203947Z`, exit 0; details in
`docs/recon/step2/model-download.txt`). All three files match their LFS SHA-256. The three
total 38,246,170,368 bytes. The download was local-directory mode: `find -type l` prints
nothing, the HF cache is 124 MB, and the destination's own cache is 44 KB (no second copy).

S3 read all three files with the b12208 tree's gguf-py
(`third_party/llama.cpp/gguf-py`; it read them without error):

```text
main 00001-of-00002   911 tensors   split.no 0 of 2   architecture qwen4exp
main 00002-of-00002     1 tensor    split.no 1 of 2
separate head          32 tensors   architecture qwen4exp
```

The second main shard holds only the PLE table:

```text
per_layer_token_embd.weight   IQ4_NL   (128, 160003584)
```

That is the only PLE tensor in the files, and the name `-ot` uses. There are no
`blk.1.ple.*` tensors in this checkpoint.

The MTP head tensors in the main file are the 30 `blk.40.*` tensors that the separate head's
name set contains:

```text
blk.40.attn_q.weight              Q5_K   (2048, 8192)
blk.40.attn_k.weight              Q5_K   (2048, 512)
blk.40.attn_v.weight              Q5_K   (2048, 512)
blk.40.attn_output.weight         Q5_K   (4096, 2048)
blk.40.attn_q_norm.weight         F32    (256,)
blk.40.attn_k_norm.weight         F32    (256,)
blk.40.indexer.q_proj.weight      BF16   (2048, 512)
blk.40.indexer.k_proj.weight      BF16   (2048, 128)
blk.40.indexer.q_norm.weight      F32    (128,)
blk.40.indexer.k_norm.weight      F32    (128,)
blk.40.nextn.eh_proj.weight       Q5_K   (4096, 2048)
blk.40.nextn.enorm.weight         F32    (2048,)
blk.40.nextn.hnorm.weight         F32    (8192,)
blk.40.nextn.hc_head_norm.weight  F32    (8192,)
blk.40.nextn.hc_head_down.weight  Q5_K   (8192, 256)
blk.40.nextn.hc_head_up.weight    Q5_K   (256, 8192)
blk.40.hc_attn_norm.weight        F32    (8192,)
blk.40.hc_attn_down_inject.weight Q5_K   (8192, 260)
blk.40.hc_attn_up.weight          Q5_K   (256, 8192)
blk.40.hc_ffn_norm.weight         F32    (8192,)
blk.40.hc_ffn_down_inject.weight  Q5_K   (8192, 260)
blk.40.hc_ffn_up.weight           Q5_K   (256, 8192)
blk.40.ffn_gate_inp.weight        F32    (2048, 256)
blk.40.ffn_gate_shexp.weight      Q5_K   (2048, 512)
blk.40.ffn_up_shexp.weight        Q5_K   (2048, 512)
blk.40.ffn_down_shexp.weight      Q5_K   (512, 2048)
blk.40.ffn_gate_inp_shexp.weight  F32    (2048,)
blk.40.ffn_gate_exps.weight       Q5_K   (2048, 512, 256)
blk.40.ffn_up_exps.weight         Q5_K   (2048, 512, 256)
blk.40.ffn_down_exps.weight       Q5_K   (512, 2048, 256)
```

The name intersection with the separate head has 32 entries because that standalone file also
carries `token_embd.weight` and `output.weight` (the trunk's shared embeddings, not MTP-head
tensors). The built-in head therefore exists in the main file; no escalation for a missing
head.

## 8. Head check

The method and match criterion were committed before the comparison (`e5ed83e`, corrected for
the `enorm`/`hnorm` transform in `58f0edf` before any verdict). The control and the per-tensor
results are in `docs/recon/step2/head-check.md`. Outcome:

```text
CONTROL PASS cos=1.0000 relerr=0.0063
HEAD builtin OFFICIAL
HEAD q8 OFFICIAL
```

For each head, all 27 compared non-expert tensors passed. The built-in Q5_K tensor relative
errors were between 0.0375 and 0.0505; Q8_0 between 0.0063 and 0.0109; BF16 and F32 matched
exactly. The three routed-expert tensors were not compared. Range reads totalled 123,577,656
bytes, below the 1,000,000,000-byte limit.

The head rule's outcome: both heads are official, so the newest revision stays pinned and the
separate Q8_0 head may enter the tuning probe (R33).

## Switch to C2 (decision E-050, 11 December 2026)

<!-- sources: configs/bench/step2/model.toml, data/bench/probe/step2/quant/pins.json, docs/recon/step2/h2h-prep.md, docs/recon/step2/head-check.md -->

Zack switched the model under test to C2 on 11 December 2026: T-237 could not tell the two
models apart on BigCodeBench-Hard, and C2 was faster in every run and uses less memory.

Both pins, now in `configs/bench/step2/model.toml`:

```text
C2 main file
  repo     ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF
  revision 5ad37d0645bfce69cab202c1077fad1243e25bed
  name     Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf
  bytes    15537914144
  sha256   6c9edd5ee7913f23bb57160408b0f9c7acf9d92354b84dcaba7bdbc0a0e5b033
  path     models/qwen4/quant-study/C2/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf
IQ4_NL per-layer embedding table (D21's second shard)
  repo     unsloth/Qwen4-35B-A3B-GGUF
  revision 252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c
  name     UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf
  bytes    11520258240
  sha256   419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4
  path     models/qwen4/252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf
```

The pairing is a symlink named as C2's second shard
(`models/qwen4/quant-study/C2/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00002-of-00002.gguf`) pointing at
the absolute path of the IQ4_NL table, so llama.cpp loads the pair as one two-shard model.

The built-in MTP head remains Qwen's: C2's own file passed T-206 S4's control and all 27
compared tensors as T-236 S3 ran them; the numbers are in `docs/recon/step2/head-check.md`
section 9 and the outcome is `HEAD c2-builtin OFFICIAL`. The separate Q8_0 head is out: it
belongs to Unsloth's Q4 release, failed to start at 7,424 MiB of expert cache in T-213, and
was deleted under E-047. R33's candidates and T-216's MTP knob therefore use the built-in
head at depths 1, 2 and 3 only.

Cleanup under E-050 (one file at a time, no `rm -rf`):

```text
deleted                                                        bytes
models/qwen4/quant-study/C6/UD-IQ3_XXS/
  Qwen4-35B-A3B-UD-IQ3_XXS-00001-of-00002.gguf          17214963808
models/qwen4/quant-study/C6/UD-IQ3_XXS/
  Qwen4-35B-A3B-UD-IQ3_XXS-00002-of-00002.gguf          symlink to the kept IQ4_NL table
free on /mnt/data before                                53289500672
free on /mnt/data after                                 70445670400
```

No other `.gguf` file remains under `models/qwen4/` except the two pinned files and the C2
pairing link. Ornith's files and everything outside `models/qwen4/` are untouched.

E-050 rule 4, for pin day (T-214):

```text
4. Pin day (T-214) under the switch: S1 re-reads the repo and revision of each file in
model.toml. If either pinned file changed upstream, T-214 records the change (commit id,
date, message) in docs/recon/step2/pin.md, keeps the pinned files, downloads nothing and
escalates (judgement: "pinned model file changed upstream"); Zack chose C2 on measurements
of the pinned file, so a different file needs a decision. S2 fills the server config's
model key with model.toml's main file. S3's canary is the switched model's first check on
the pinned build; no separate first-light run is made on the scout build, since T-237
already ran C2 for 143 tasks there with MTP at depth 1.
```
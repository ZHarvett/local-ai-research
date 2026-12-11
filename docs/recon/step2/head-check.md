# T-206 S4 — MTP head check: method and match criterion

Written and committed before any official safetensors bytes are read, as the card requires.
Date: 2026-12-08.

<!-- sources: docs/recon/step2/model.md, docs/recon/step2/model-download.txt, configs/bench/step2/model.toml -->

## 1. Inputs

- Built-in head: the MTP tensors inside the downloaded main GGUF
  `models/qwen4/252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c/UD-Q4_K_XL/` (two shards).
- Separate head: `models/qwen4/252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c/MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf`.
- Official weights: `Qwen/Qwen4-35B-A3B` at revision
  `c93e56b88723044caa5fb44d752795e41f7a0cc8`, read by HTTP range requests from
  `model-00031-of-00033.safetensors`, `model-00032-of-00033.safetensors` and
  `model-00033-of-00033.safetensors` (the shards the index assigns to the MTP tensors).

## 2. Converter reference

The mapping and transformations are taken from the newest llama.cpp tag at the time of the
check (read 2026-12-08), checked out under the main checkout:

```text
data/bench/cache/llama.cpp-b13081
tag b13081
commit 553923ee5c23e89fcb91efe21be851d75e4bb08f
files: conversion/qwen4exp.py, conversion/qwen.py, conversion/base.py,
       gguf-py/gguf/constants.py, gguf-py/gguf/tensor_mapping.py
```

The converter's MTP behaviour that the check follows:

```text
_QwenMtpMixin.filter_tensors:
  mtp.layers.0.<rest>              -> model.layers.<num_hidden_layers=40>.<rest>
  mtp.fc_embedding|fc_hidden       -> model.layers.40.nextn_fc_embedding|fc_hidden (via _MTP_EXTRA)
  mtp.hyper_connection_mixer.*     -> model.layers.40.nextn_hc_head.*          (via _MTP_EXTRA)
  mtp.fc.*                         -> model.layers.40.eh_proj.*
  mtp.pre_fc_norm_embedding        -> model.layers.40.enorm
  mtp.pre_fc_norm_hidden           -> model.layers.40.hnorm
  mtp.norm                          -> model.layers.40.shared_head.norm

Qwen4ExpTextModel.modify_tensors:
  nextn_fc_embedding + nextn_fc_hidden -> cat(dim=1) -> blk.40.nextn.eh_proj.weight
  indexer.index_qk_proj                -> split(dim=0, n_q = 4*128) ->
                                          blk.40.indexer.q_proj.weight, blk.40.indexer.k_proj.weight
  indexer.q_layernorm / k_layernorm    -> +1 -> blk.40.indexer.q_norm / k_norm
  all other *.norm.weight              -> +1 (Qwen3NextModel.modify_tensors inherited rule)
  nextn.enorm / nextn.hnorm            -> +1 (the renamed names end with norm.weight)

_LinearAttentionVReorderBase:
  applies only to names containing "linear_attn." and when
  linear_num_key_heads != linear_num_value_heads; MTP names contain neither, so no reorder.

_LinearAttentionVReorderBase._merge_shared_input (applies to the MTP block too):
  hc_attn_down + hc_attn_inject -> cat(dim=0) -> blk.40.hc_attn_down_inject.weight
  hc_ffn_down  + hc_ffn_inject  -> cat(dim=0) -> blk.40.hc_ffn_down_inject.weight
  hc_*_up and hc_*_norm stay separate.
```

The resulting tensor pairs compared (HF name -> GGUF name, transformation applied to the HF
array before comparison):

```text
mtp.layers.0.self_attn.q_proj.weight            -> blk.40.attn_q.weight              identity
mtp.layers.0.self_attn.k_proj.weight            -> blk.40.attn_k.weight              identity
mtp.layers.0.self_attn.v_proj.weight            -> blk.40.attn_v.weight              identity
mtp.layers.0.self_attn.o_proj.weight            -> blk.40.attn_output.weight         identity
mtp.layers.0.self_attn.q_norm.weight            -> blk.40.attn_q_norm.weight         +1
mtp.layers.0.self_attn.k_norm.weight            -> blk.40.attn_k_norm.weight         +1
mtp.layers.0.self_attn.indexer.index_qk_proj    -> blk.40.indexer.q_proj.weight      rows [0:n_q]
                                                -> blk.40.indexer.k_proj.weight      rows [n_q:]
mtp.layers.0.self_attn.indexer.q_layernorm      -> blk.40.indexer.q_norm.weight      +1
mtp.layers.0.self_attn.indexer.k_layernorm      -> blk.40.indexer.k_norm.weight      +1
mtp.fc_embedding.weight + mtp.fc_hidden.weight  -> blk.40.nextn.eh_proj.weight        cat(dim=1)
mtp.pre_fc_norm_embedding.weight                -> blk.40.nextn.enorm.weight         +1
mtp.pre_fc_norm_hidden.weight                   -> blk.40.nextn.hnorm.weight         +1
mtp.hyper_connection_mixer.hc_norm.weight       -> blk.40.nextn.hc_head_norm.weight  +1
mtp.hyper_connection_mixer.input_mix_weight_down-> blk.40.nextn.hc_head_down.weight  identity
mtp.hyper_connection_mixer.input_mix_weight_up  -> blk.40.nextn.hc_head_up.weight    identity
mtp.layers.0.attn_hyper_connection.hc_norm      -> blk.40.hc_attn_norm.weight        +1
mtp.layers.0.attn_hyper_connection.block_inject -> blk.40.hc_attn_down_inject.weight  cat(dim=0) with down
mtp.layers.0.attn_hyper_connection.input_mix_weight_down -> (same target, first half) identity
mtp.layers.0.attn_hyper_connection.input_mix_weight_up   -> blk.40.hc_attn_up.weight identity
mtp.layers.0.mlp_hyper_connection.hc_norm       -> blk.40.hc_ffn_norm.weight         +1
mtp.layers.0.mlp_hyper_connection.block_inject  -> blk.40.hc_ffn_down_inject.weight  cat(dim=0) with down
mtp.layers.0.mlp_hyper_connection.input_mix_weight_down -> (same target, first half) identity
mtp.layers.0.mlp_hyper_connection.input_mix_weight_up   -> blk.40.hc_ffn_up.weight   identity
mtp.layers.0.mlp.gate.weight                    -> blk.40.ffn_gate_inp.weight         identity
mtp.layers.0.mlp.shared_expert.gate_proj        -> blk.40.ffn_gate_shexp.weight       identity
mtp.layers.0.mlp.shared_expert.up_proj          -> blk.40.ffn_up_shexp.weight         identity
mtp.layers.0.mlp.shared_expert.down_proj        -> blk.40.ffn_down_shexp.weight       identity
mtp.layers.0.mlp.shared_expert_gate.weight      -> blk.40.ffn_gate_inp_shexp.weight   identity
```

Not compared: the two routed-expert tensors (`mtp.layers.0.mlp.experts.down_proj` and
`.gate_up_proj`), which are stored fused and would add gigabytes of range reads for no
information about the head's origin; every other MTP tensor is compared.

n_q = indexer_n_heads x indexer_head_dim = 4 x 128 = 512, from the official `config.json`.

## 2a. Amendment before the final comparison

After the method commit `e5ed83e` and before any head verdict, the first read of the separate
Q8_0 head showed the two `nextn` norms did not match under the identity transform. Re-reading
the converter explains why: after the remapper the names are `enorm.weight` and `hnorm.weight`,
and both end in `norm.weight`, so the inherited rule adds 1. The mapping above is corrected to
`+1` for those two tensors; the preview showed that `+1` gives an exact match. No threshold and
no decision rule changed. The comparison also treats tensors with the same number of elements
but a different GGUF rank (for example an official `[1, 2048]` stored as `[2048]`) as equal in
content and compares their flattened values.

## 3. Range-read protocol and budget

For each of shards 31, 32 and 33: read bytes 0 to 7 (little-endian header length), then the
header JSON, then only the byte range of each needed tensor from `data_offsets`. The
safetensors data section starts at 8 + header length. All fetched bytes are cached under
`data/bench/cache/hf/t206-ranges/` (gitignored) with a running byte counter; the check refuses
to exceed 1,000,000,000 bytes. Expected need is well below that.

## 4. Metrics

For each compared tensor, with `a` the dequantized GGUF values and `b` the official values
after the transformation, both flattened to float64:

```text
cos    = <a,b> / (||a|| ||b||)
relerr = ||a - b|| / ||b||
```

## 5. Per-type thresholds

The GGUF type of each tensor is read from its tensor info. A tensor passes when both its
cosine and its relative-error limits are met.

```text
GGUF type   cos >=      relerr <=   expected source of the error
F32         0.999999    0.000001    exact conversion of the BF16 official value
F16         0.99999     0.002       half-precision rounding
BF16        0.9999      0.01        bfloat16 rounding
Q8_0        0.9998      0.02        8-bit block quantization
Q6_K        0.999       0.04        6-bit K-quant
Q5_K        0.998       0.06        5-bit K-quant
Q5_1/Q5_0   0.998       0.06        5-bit legacy quantization
Q4_K        0.995       0.10        4-bit K-quant
Q4_1/Q4_0   0.995       0.10        4-bit legacy quantization
```

These limits are roughly twice the root-mean-square error implied by each bit width, and the
cosine limits are the values those relative errors give if the error is orthogonal to the
weight. A tensor outside them is not explained by quantization.

## 6. Positive control

The control is `model.language_model.layers.3.self_attn.o_proj.weight` (a full-attention output
projection of the main file) against `blk.3.attn_output.weight`. Layer 3 is the first
full-attention layer, so its projection has the identity transformation; layer 0 is a
linear-attention layer whose projections are reordered and merged by the converter, which
makes them unsuitable as a control. The control is run first, with the same method and the
same thresholds. Its line is recorded as:

```text
CONTROL <PASS|FAIL> cos=<x.xxxx> relerr=<x.xxxx>
```

If the control fails, both heads are INCONCLUSIVE and the session escalates.

## 7. Decision rule

- CONTROL FAIL -> `HEAD builtin INCONCLUSIVE` and `HEAD q8 INCONCLUSIVE`; escalate.
- CONTROL PASS and every compared tensor passes -> the tensor evidence is consistent with the
  head being derived from the official checkpoint. Together with the S1 evidence (the official
  card, the official commit that changed the MTP shards, Unsloth's note that it applied that
  update, and no contrary statement in either repository's discussions) the head is OFFICIAL.
- CONTROL PASS and a tensor shows a clear mismatch (cosine below the quantization limit by more
  than the table allows, or relative error above four times the limit) while the written
  evidence says official -> contradiction, so the head is INCONCLUSIVE and the session
  escalates rather than removing it.
- A clear mismatch with written evidence that the head was trained separately -> NOT-OFFICIAL.
  No such evidence exists at the time of writing.
## 8. Result

The positive control was run first, on the main file:

```text
CONTROL PASS cos=1.0000 relerr=0.0063
```

Range reads totalled 123,577,656 bytes (well under the 1,000,000,000-byte limit), cached under
`data/bench/cache/hf/t206-ranges/`. The official tensors are BF16; the built-in head stores the
projections at Q5_K, the indexer projections at BF16 and the norms at F32; the separate head
uses Q8_0, BF16 and F32 in the same pattern.

### (a) Built-in head (main file, `blk.40.*`)

```text
TENSOR blk.40.indexer.q_proj.weight BF16 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.indexer.k_proj.weight BF16 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.attn_q.weight Q5_K cos=0.9990 relerr=0.0444 PASS
TENSOR blk.40.attn_k.weight Q5_K cos=0.9987 relerr=0.0501 PASS
TENSOR blk.40.attn_v.weight Q5_K cos=0.9987 relerr=0.0505 PASS
TENSOR blk.40.attn_output.weight Q5_K cos=0.9992 relerr=0.0408 PASS
TENSOR blk.40.attn_q_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.attn_k_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.indexer.q_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.indexer.k_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.nextn.eh_proj.weight Q5_K cos=0.9993 relerr=0.0375 PASS
TENSOR blk.40.nextn.enorm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.nextn.hnorm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.nextn.hc_head_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.nextn.hc_head_down.weight Q5_K cos=0.9991 relerr=0.0429 PASS
TENSOR blk.40.nextn.hc_head_up.weight Q5_K cos=0.9990 relerr=0.0457 PASS
TENSOR blk.40.hc_attn_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.hc_attn_down_inject.weight Q5_K cos=0.9991 relerr=0.0430 PASS
TENSOR blk.40.hc_attn_up.weight Q5_K cos=0.9992 relerr=0.0397 PASS
TENSOR blk.40.hc_ffn_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.hc_ffn_down_inject.weight Q5_K cos=0.9990 relerr=0.0455 PASS
TENSOR blk.40.hc_ffn_up.weight Q5_K cos=0.9990 relerr=0.0455 PASS
TENSOR blk.40.ffn_gate_inp.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.ffn_gate_shexp.weight Q5_K cos=0.9988 relerr=0.0484 PASS
TENSOR blk.40.ffn_up_shexp.weight Q5_K cos=0.9988 relerr=0.0480 PASS
TENSOR blk.40.ffn_down_shexp.weight Q5_K cos=0.9991 relerr=0.0428 PASS
TENSOR blk.40.ffn_gate_inp_shexp.weight F32 cos=1.0000 relerr=0.0000 PASS
```

All 27 compared tensors pass. The three routed-expert tensors were not compared
(`ffn_gate_exps`, `ffn_up_exps`, `ffn_down_exps`); they are stored fused and would add
gigabytes of range reads with no information about the head's origin. No compared tensor is
outside its type's limit.

### (b) Separate head (`MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf`)

```text
TENSOR blk.40.indexer.q_proj.weight BF16 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.indexer.k_proj.weight BF16 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.attn_q.weight Q8_0 cos=1.0000 relerr=0.0073 PASS
TENSOR blk.40.attn_k.weight Q8_0 cos=1.0000 relerr=0.0087 PASS
TENSOR blk.40.attn_v.weight Q8_0 cos=1.0000 relerr=0.0089 PASS
TENSOR blk.40.attn_output.weight Q8_0 cos=1.0000 relerr=0.0064 PASS
TENSOR blk.40.attn_q_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.attn_k_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.indexer.q_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.indexer.k_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.nextn.eh_proj.weight Q8_0 cos=0.9999 relerr=0.0109 PASS
TENSOR blk.40.nextn.enorm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.nextn.hnorm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.nextn.hc_head_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.nextn.hc_head_down.weight Q8_0 cos=1.0000 relerr=0.0069 PASS
TENSOR blk.40.nextn.hc_head_up.weight Q8_0 cos=1.0000 relerr=0.0081 PASS
TENSOR blk.40.hc_attn_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.hc_attn_down_inject.weight Q8_0 cos=1.0000 relerr=0.0068 PASS
TENSOR blk.40.hc_attn_up.weight Q8_0 cos=1.0000 relerr=0.0063 PASS
TENSOR blk.40.hc_ffn_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.hc_ffn_down_inject.weight Q8_0 cos=1.0000 relerr=0.0074 PASS
TENSOR blk.40.hc_ffn_up.weight Q8_0 cos=1.0000 relerr=0.0080 PASS
TENSOR blk.40.ffn_gate_inp.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.ffn_gate_shexp.weight Q8_0 cos=1.0000 relerr=0.0085 PASS
TENSOR blk.40.ffn_up_shexp.weight Q8_0 cos=1.0000 relerr=0.0084 PASS
TENSOR blk.40.ffn_down_shexp.weight Q8_0 cos=1.0000 relerr=0.0069 PASS
TENSOR blk.40.ffn_gate_inp_shexp.weight F32 cos=1.0000 relerr=0.0000 PASS
```

All 27 compared tensors pass, with errors inside the Q8_0 and BF16 limits of section 5.

### (c) Judgement

```text
HEAD builtin OFFICIAL
HEAD q8 OFFICIAL
```

Reasons for the built-in head: the positive control passes; every compared non-expert MTP
tensor matches the official BF16 values within its GGUF type's error; the official card's
7 December update note, the official commit `e45bb952` that changed exactly the three
safetensors shards holding these tensors, Unsloth's note that it applied that official update,
and both repositories' discussions all say the head is Qwen's. Nothing in the written evidence
says otherwise.

Reasons for the separate head: the same control and the same per-tensor result, against the
standalone file that `MTP/README.md` calls "the official Qwen4-35B-A3B MTP ... layer".

The Q8_0 file also carries `token_embd.weight` and `output.weight`; those are the trunk's
shared embeddings, not MTP-head tensors, and are not part of this judgement. They were in the
32-name intersection only because the standalone file includes them.

## 9. C2 as pinned (decision E-050)

T-238 S3, 11 December 2026. C2's main file as pinned in `configs/bench/step2/model.toml`,
`models/qwen4/quant-study/C2/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf`, has
SHA-256 `6c9edd5ee7913f23bb57160408b0f9c7acf9d92354b84dcaba7bdbc0a0e5b033`, the value
T-236 S3 checked (`docs/recon/step2/h2h-prep.md` section 3; per-tensor lines in
`data/bench/probe/step2/quant/h2h/head-c2.txt`).

T-236 S3 applied T-206 S4's tool, method and match criterion (sections 2 to 7 above) to the
built-in head (`blk.40.*`) of that file: the same 27 non-expert tensors, the same per-type
thresholds, and the same positive control (`blk.3.attn_output.weight` of the file under
test against the official layer 3 output projection), reusing T-206's cached official
tensors. No new range bytes were fetched. The positive control:

<!-- sources: docs/recon/step2/h2h-prep.md, data/bench/probe/step2/quant/h2h/head-c2.txt, configs/bench/step2/model.toml -->

```text
CONTROL PASS cos=0.9989 relerr=0.0462 type=Q5_K
```

All 27 compared tensors pass:

```text
TENSOR blk.40.indexer.q_proj.weight BF16 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.indexer.k_proj.weight BF16 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.attn_q.weight Q4_K cos=0.9962 relerr=0.0878 PASS
TENSOR blk.40.attn_k.weight Q4_K cos=0.9951 relerr=0.0993 PASS
TENSOR blk.40.attn_v.weight Q4_K cos=0.9951 relerr=0.0992 PASS
TENSOR blk.40.attn_output.weight Q4_K cos=0.9968 relerr=0.0806 PASS
TENSOR blk.40.attn_q_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.attn_k_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.indexer.q_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.indexer.k_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.nextn.eh_proj.weight Q4_K cos=0.9985 relerr=0.0550 PASS
TENSOR blk.40.nextn.enorm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.nextn.hnorm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.nextn.hc_head_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.nextn.hc_head_down.weight Q4_K cos=0.9964 relerr=0.0847 PASS
TENSOR blk.40.nextn.hc_head_up.weight Q4_K cos=0.9959 relerr=0.0903 PASS
TENSOR blk.40.hc_attn_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.hc_attn_down_inject.weight Q4_K cos=0.9964 relerr=0.0851 PASS
TENSOR blk.40.hc_attn_up.weight Q4_K cos=0.9969 relerr=0.0784 PASS
TENSOR blk.40.hc_ffn_norm.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.hc_ffn_down_inject.weight Q4_K cos=0.9960 relerr=0.0900 PASS
TENSOR blk.40.hc_ffn_up.weight Q4_K cos=0.9960 relerr=0.0896 PASS
TENSOR blk.40.ffn_gate_inp.weight F32 cos=1.0000 relerr=0.0000 PASS
TENSOR blk.40.ffn_gate_shexp.weight Q4_K cos=0.9954 relerr=0.0960 PASS
TENSOR blk.40.ffn_up_shexp.weight Q4_K cos=0.9955 relerr=0.0951 PASS
TENSOR blk.40.ffn_down_shexp.weight Q4_K cos=0.9964 relerr=0.0847 PASS
TENSOR blk.40.ffn_gate_inp_shexp.weight F32 cos=1.0000 relerr=0.0000 PASS
```

The three routed-expert tensors were not compared, as in section 8. The judgement is carried
over from T-236 S3: the control passes, every compared tensor matches the official BF16
values within its GGUF type's error, and T-236 recorded the check as PASS, so the built-in
head is Qwen's.

```text
CONTROL c2 PASS cos=0.9989 relerr=0.0462
HEAD c2-builtin OFFICIAL
```

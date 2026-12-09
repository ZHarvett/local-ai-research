# Quant study on the scout build; not evidence

T-230, 9 December 2026. Layer 1 of the two-layer quant study under E-043: speed, memory,
closeness to UD-Q4_K_XL and CRUXEval-O on the b13085 scout build. Nothing here is evidence
(D22): the build is not the pin, every comparison is against the D21 baseline itself, and no
figure is compared with a Step 2 measurement.

<!-- sources: configs/bench/step2/model.toml, data/bench/probe/step2/quant/pins.json, data/bench/probe/step2/quant/published.json, data/bench/probe/step2/quant/C1.json, data/bench/probe/step2/quant/C2.json, data/bench/probe/step2/quant/C3.json, data/bench/probe/step2/quant/C4.json, data/bench/probe/step2/quant/C5.json, data/bench/probe/step2/quant/C6.json, data/bench/probe/step2/quant/C7.json, data/bench/cache/quant/corpus.json, data/bench/cache/quant/cruxeval-pin.json, data/bench/gpu-ledger-step2.jsonl -->

## Pins read from the Hugging Face API

Read on 2026-12-09 at 17:13:34 UTC with the model API and the tree API (`?expand=true`, LFS
`oid`), no file downloaded. Repo revisions are the revisions current at the read.

```text
repo                                            revision                                    lastModified
ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF          5ad37d0645bfce69cab202c1077fad1243e25bed    2026-12-08T09:39:40Z
unsloth/Qwen4-35B-A3B-GGUF                      3260a77d6f04ad2a5b227b1915b6a1d148140fad    2026-12-09T11:43:14Z
```

Both are Apache-2.0. The D21 pin stays revision 252c8a4 (configs/bench/step2/model.toml); the
unsloth revision above is newer and is only the revision the pins below were read at.

```text
ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF
  Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf   15537914144 6c9edd5ee7913f23bb57160408b0f9c7acf9d92354b84dcaba7bdbc0a0e5b033
  Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf     16613949728 4177fa7433d4f4d98a079d2520ae85316151ed883b2a2f2fd1ab05d18c2d73c6
  Qwen4-35B-A3B-GSQ-RCO-Q2_K_XL-00001-of-00002.gguf   14462927136 a8b4b6a39d44fb17547b1fecf2882d59cd9b49de3c2c67ac666c2cbccfc28de8
  ngram/Qwen4-35B-A3B-ngram-Q8_0.gguf                 21760487616 537fac733dd303202d4d13e517fd27eb0726b4e6452a45ae6540fa5db067ba0e

unsloth/Qwen4-35B-A3B-GGUF
  UD-IQ3_XXS/Qwen4-35B-A3B-UD-IQ3_XXS-00001-of-00002.gguf  17214963808 baf836c679dd4613b4a91948a70e9aa7ca7ce4f5195083f9e46b60b6c0cd9f30
  UD-IQ3_XXS/Qwen4-35B-A3B-UD-IQ3_XXS-00002-of-00002.gguf  11520258240 419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4
  UD-Q3_K_XL/Qwen4-35B-A3B-UD-Q3_K_XL-00001-of-00002.gguf  19360743520 8f74f0d5a9dda914c5dc2046249002d529cdbb84155559514921779d68b61810
  UD-Q3_K_XL/Qwen4-35B-A3B-UD-Q3_K_XL-00002-of-00002.gguf  11520258240 419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4
```

## UD engram shards against the D21 engram

The D21 files on disk hold the IQ4_NL engram as their second shard,
`UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf`, 11,520,258,240 bytes. Its SHA-256
read off the disk with `sha256sum` is `419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4`.

Both UD engram shards above have that same SHA-256 (and the same byte size), so the engram
file of UD-IQ3_XXS and of UD-Q3_K_XL is byte-identical to the D21 IQ4_NL engram already on
disk: for C6 and C7 it can be reused, no engram download is needed.

The ISTA ngram Q8_0 file does not match that value: it is the Q8_0 n-gram table, not the
IQ4_NL engram, and it is the file C3 pairs with GSQ-RCO IQ3_XXS.

## ISTA model card: MTP layer and the 7 December 2026 update

Quoted from `README.md` of ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF at revision 5ad37d06,
read 2026-12-09 (sections "Speculative decoding" and "Available files"):

```text
Every build includes the base model's multi-token-prediction (MTP) layer, from the updated
MTP weights Qwen released on December 7, 2026, quantized with llama.cpp to Q4_K (its indexer
projections stay BF16), 0.49 GB in the model file; it is not part of the GSQ-RCO search.

Model files downloaded before December 7, 2026 have the earlier MTP layer. Only that layer
changed (0.49 GB), so you can update a file in place instead of downloading it again:
  python mtp-patch/patch_mtp.py Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf
The script checks the file's SHA-256 before and after; the result is identical to the current
file on the Hub.
```

The card also states that the MTP layer is loaded only with `--spec-type draft-mtp`, that its
drafts accepted 42% to 76% of drafted tokens in a short H200 test, and that the token
embedding and the n-gram table are placed on the CPU/SSD and never in VRAM.

## S2: Corpus, KLD base and CRUXEval-O

The corpus is the last main request of each of T-213's two s2-scout B runs
(`pandas-dev__pandas-64104` and `oemof__tespy-921`), rendered by the running baseline
server's `/apply-template` and cut by `/tokenize` to the first 16,384 tokens each. The two
pieces make 32,768 tokens and 124,014 characters with SHA-256
`aa505e2dae8ac7e1cbf8318d5a88a4cfa80fc89d50b8058f69f03f2222f56fe2`
(`data/bench/cache/quant/corpus.txt`, `data/bench/cache/quant/corpus.json`). C1 wrote
`base.kld` with the scout `llama-perplexity` at context 4,096; the size estimate
(vocabulary times scored tokens times 2 bytes) left more than the 30 GB floor free, so the
corpus was not shortened (`shortened: false` in `C1.json`).

CRUXEval-O is the 800 output-prediction items of `data/cruxeval.jsonl` from
`facebookresearch/cruxeval` at commit `190faf16d175b5847b0af05d937872b1fb395942`
(SHA-256 `8368b81047dc5014e4caf5a2f97604eff7644e0ecd7415e3ceeb184bbc2e0c96`, 186,873
bytes, MIT; `data/bench/cache/quant/cruxeval-pin.json`). The prompt is the repository's
`make_direct_output_prompt` in `prompts.py` lines 48-75, copied into
`tools/quant_study/cruxeval.py`. Each item is one chat request with reasoning effort off,
temperature 0 and max_tokens 512; no configuration needed the pre-decided non-thinking
sampling fallback (`non_thinking_sampling: false`).

## S3: Measurement conditions and expert-cache attempts

All seven configurations ran on the scout build (b13085) with the first-light scratch
settings: context 65,536, one slot, all experts on the CPU with the expert cache, batch and
ubatch 4,096, f16 KV, the same engram placement, MTP at depth 1 with the configuration's
own built-in head, and the D21 sampling. Only the model files, the engram file and the
expert cache differ. The expert-cache rule was applied identically: start at 12,288 MiB,
lower in 1,024 MiB steps until the server starts and at least 512 MiB of VRAM stays free
after the warm-up; the first such cache is the one measured. Every attempt is recorded in
the configuration's own JSON; the outcomes were:

```text
C1  12,288 start-fail; 11,264 start-fail; 10,240 start-fail; 9,216 start-fail; 8,192 workload-fail; 7,168 ok (measured)
C2  12,288 start-fail; 11,264 start-fail; 10,240 start-fail; 9,216 workload-fail; 8,192 ok; 7,168 ok (measured)
C3  12,288 start-fail; 11,264 start-fail; 10,240 start-fail; 9,216 workload-fail; 8,192 ok; 7,168 ok (measured)
C4  12,288 start-fail; 11,264 start-fail; 10,240 start-fail; 9,216 workload-fail; 8,192 ok; 7,168 ok (measured)
C5  12,288 start-fail; 11,264 start-fail; 10,240 start-fail; 9,216 workload-fail; 8,192 ok (measured)
C6  12,288 start-fail; 11,264 start-fail; 10,240 start-fail; 9,216 start-fail; 8,192 ok; 7,168 ok (measured)
C7  12,288 start-fail; 11,264 start-fail; 10,240 start-fail; 9,216 start-fail; 8,192 workload-fail; 7,168 ok (measured)
```

`ok` at 8,192 in C2, C3, C4 and C6 means the server started but the sampled minimum free
VRAM after the warm-up was below 512 MiB, so the rule moved on. C5 is the only
configuration that met the floor at 8,192 MiB.

## S4: Results

One row per configuration. `files GB` is the sum of the trunk and engram byte sizes in
S1's pins (GB, decimal); `min free VRAM` is the minimum sampled at 2 Hz over the measured
configuration's window; `RSS` is after the speed requests; `page faults` and `swap` are the
sums over the five speed requests; `mean KLD`, `99 per cent KLD`, `top-token` and `PPL ratio` are
against C1's `base.kld`; `only this right` and `only C1 right` are CRUXEval-O item counts
against C1. The minutes-per-100,000-tokens column is 100,000 / decode median / 60. <!-- derived: 100000 / decode median (tok/s) / 60 -->

```text
| config | files GB | cache MiB | decode MTP on tok/s | decode MTP off tok/s | prefill tok/s | draft acc | min free VRAM MiB | RSS GB | page faults | swap kB | load s | mean KLD | 99.0% KLD | top-token % | PPL ratio | CRUXEval-O % | only this right | only C1 right | min/100k tokens |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C1 | 36.24 | 7168 | 72.77 | 65.69 | 1558.53 | 0.73 | 919 | 22.30 | 37596 | 692120 | 2.31 | 0.00 | 0.00 | 100.00 | 1.00 | 43.38 | 0 | 0 | 22.90 |
| C2 | 27.06 | 7168 | 106.01 | 84.28 | 2109.64 | 0.72 | 1463 | 16.33 | 219 | -876 | 2.34 | 0.71 | 13.45 | 82.05 | 0.68 | 62.12 | 220 | 70 | 15.72 |
| C3 | 37.30 | 7168 | 104.83 | 84.59 | 2120.23 | 0.69 | 1463 | 18.16 | 0 | 0 | 2.28 | 0.66 | 12.35 | 82.39 | 0.71 | 61.88 | 226 | 78 | 15.90 |
| C4 | 28.13 | 7168 | 100.91 | 80.86 | 1970.58 | 0.72 | 1393 | 17.90 | 1 | 0 | 2.28 | 0.58 | 11.52 | 83.53 | 0.73 | 37.12 | 118 | 168 | 16.52 |
| C5 | 25.98 | 8192 | 109.64 | 88.39 | 2221.69 | 0.71 | 577 | 15.80 | 0 | 0 | 2.31 | 1.03 | 17.69 | 80.70 | 0.57 | 77.12 | 300 | 30 | 15.20 |
| C6 | 28.74 | 7168 | 95.72 | 78.89 | 1892.67 | 0.70 | 1115 | 17.79 | 10020 | 0 | 2.32 | 0.44 | 8.88 | 84.82 | 0.71 | 48.50 | 158 | 117 | 17.41 |
| C7 | 30.88 | 7168 | 89.61 | 79.14 | 1859.43 | 0.70 | 923 | 20.53 | 0 | 0 | 2.34 | 0.38 | 7.58 | 86.10 | 0.74 | 27.75 | 85 | 210 | 18.60 |
```

## Published figures

Unsloth's Qwen4 GGUF page, `https://unsloth.ai/docs/models/qwen4`, read 2026-12-09
(`data/bench/probe/step2/quant/published.json`):

```text
quant         accuracy %  top-1 %  mean KLD  prefill tok/s  decode tok/s
UD-Q4_K_XL    95.0        93.2     0.0375    7533           167.3
UD-IQ3_XXS    89.96       94.8     0.076     6881           163.1
UD-Q3_K_XL    91.39       94.0     0.0569    6606           170.6
```

ISTA-DASLab's model card, `https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF`,
read 2026-12-09 (`data/bench/probe/step2/quant/published.json`):

```text
quant             bpw   on-GPU GB  AIME25  GPQA-Diamond  LCB v6  TB21  DeepSWE11  task avg  recovery %
Base (BF16)       16    69.06      95.33   88.72         70.86   61.8  62.8       75.91     100.0
GSQ-RCO Q2_K_XL   3.0   12.96      92.67   87.54         68.95   55.1  60.2       72.88     96.0
GSQ-RCO IQ3_XXS   3.25  14.03      95.0    87.54         71.24   62.9  63.7       76.08     100.2
GSQ-RCO IQ3_S     3.5   15.11      94.33   86.2          72.19   59.6  61.1       74.67     98.4
```

Published by the quantizer; not comparable across publishers. The Unsloth rows are its
Qwen4 GGUF table; the ISTA rows are its model-card table.

## Notes for the choice

Decode median as a ratio to C1:

```text
C1 1.000
C2 1.457
C3 1.441
C4 1.387
C5 1.507
C6 1.316
C7 1.231
```

Facts, no recommendation:

- C1 needed 7,168 MiB; at 8,192 MiB the first request ended with a dropped connection and
  71 MiB free.
- C5 is the only configuration measured at 8,192 MiB (577 MiB free after the warm-up); C6
  and C7 needed 7,168 MiB after 9,216 MiB failed (C6 also failed at 8,192 MiB).
- C3 pairs ISTA's Q8_0 ngram file with the same trunk as C2; its on-disk total is the
  largest in the table, and its decode ratio is slightly below C2's.
- C4 and C7 are the only configurations whose CRUXEval-O accuracy is below C1's; C5's is
  the highest and its mean KLD is also the highest. The table gives the values.
- C6 recorded 10,020 major page faults over the speed requests (C1: 37,596; the others:
  0 to 219) and the same swap growth as the other non-C1 configurations (0 kB).
- MTP off was slower than MTP on in every configuration; draft acceptance is in the table.
- All seven servers loaded in about 2 seconds.

## GPU hours by kind

```text
KIND quant hours=2.19 cap=24.00
KIND recon hours=0.00 cap=4.00
KIND scouting hours=0.66 cap=4.00
```

## Status

T-230 complete: S1 read the pins, S2 built and tested the tools, S3 measured C1 to C7 and
deleted every non-baseline model file, and S4 wrote this record. Nothing here is evidence.

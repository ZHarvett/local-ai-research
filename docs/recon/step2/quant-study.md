# Quant study on the scout build; not evidence

T-230, 9 December 2026. Layer 1 of the two-layer quant study under E-043: speed, memory,
closeness to UD-Q4_K_XL and CRUXEval-O on the b13085 scout build. Nothing here is evidence
(D22): the build is not the pin, every comparison is against the D21 baseline itself, and no
figure is compared with a Step 2 measurement.

<!-- sources: configs/bench/step2/model.toml, data/bench/probe/step2/quant/pins.json -->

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

## Status

S1 complete: the `quant` cap is registered and the pins are read. S2 builds the tools; S3
measures C1 to C7; S4 writes the results tables.

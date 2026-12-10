# Quant study, clean closeness to UD-Q4_K_XL; not evidence

T-235, 10 December 2026. Clean-closeness measurement of C2 and C6 against the D21 baseline
C1 under E-046, on the b13085 scout build. Not evidence (D22): the build is not the pin and
no figure is compared with a Step 2 measurement. The two-layer study is in
`docs/recon/step2/quant-study.md`; its controls are in `docs/recon/step2/quant-controls.md`.

<!-- sources: data/bench/probe/step2/quant/clean/texts.json, data/bench/probe/step2/quant/clean/C1-code32.json, data/bench/probe/step2/quant/clean/C2-code32.json, data/bench/probe/step2/quant/clean/C6-code32.json, data/bench/probe/step2/quant/clean/C1-agent.json, data/bench/probe/step2/quant/clean/C2-agent.json, data/bench/probe/step2/quant/clean/C6-agent.json, data/bench/probe/step2/quant/C1.json, data/bench/probe/step2/quant/C2.json, data/bench/probe/step2/quant/C6.json, data/bench/probe/step2/quant/layer2.json, data/bench/probe/step2/quant/published.json -->

## S1: Texts

Both texts are 32,768 tokens by the scout build's libllama tokenizer. `code32.txt` is the
same scout source collection as T-232's `code.txt` (tracked C and C++ sources, sorted path
order, plain text with no markers), cut to 32,768 tokens; its first 16,384 tokens are
`code.txt` byte for byte. `agent.txt` is T-230's `corpus.txt` with every literal
special-token marker matching `<\|[A-Za-z0-9_]+\|>` removed and nothing else changed, then
cut to 32,768 tokens. The whole `corpus.txt` tokenizes to 33,611 tokens with the scout
tokenizer; after the markers are removed it tokenizes to 32,850 tokens (1,410 characters of
markers in 128 places), so `agent.txt` is a cut to 32,768, not the whole text.

```text
text        tokens  chars    sha256
code32.txt   32768  127106   3143b28101c63eba8ada7807824c1acb8bd95a0842ff41bfcb99f7892f895aaa
agent.txt    32768  122314   75e6951b36430843c4471618e8312a0cf77c517e878f9612c596dbba35e27271
```

Both files contain no literal special-token marker (a search for the pattern returns
nothing). `data/bench/cache/quant/base.kld` (T-230's corpus base logits) was deleted in S1,
as the card directs.

## S2: Runs

Every run used the scout build's `llama-perplexity` on T-230's study path (`-ngl 99 -cmoe
--moe-cache-mib 7168 -ot per_layer_token_embd.weight=CPU --lazy-mode on -fa on -ctk f16
-ctv f16 -b 4096 -ub 4096`) with `-c 4096` and `--chunks 8`, one quant ledger pair and the
pre-flight checks. C1 ran first on each text with `--save-all-logits`, writing
`data/bench/cache/quant/base-code32.kld` and `base-agent.kld` (8,133,238,740 bytes each, 8
chunks). C2 and C6 were then downloaded one at a time (first shard, SHA-256 checked against
T-230's pins) with the D21 IQ4_NL engram as their second shard, run with `--kl-divergence`
against both base files, and deleted. All six runs exited 0; every log carries the same 31
model-loader warnings and no error line. Free space on /mnt/data stayed above 30 GB and was
59 GB at the end. Raw logs and one JSON record per run are in
`data/bench/probe/step2/quant/clean/`.

## Results: code32.txt (32,768 source-code tokens)

PPL ratio is the run's PPL divided by C1's own PPL from its `--save-all-logits` run, not the
KLD mode's recomputed base PPL. C1's KLD and top-token values are the reference by
construction. Decode medians are T-230's (MTP on) and T-231's decode tokens per second, each
as a ratio to C1.

```text
config  PPL        +-        PPL ratio  mean KLD  99.0% KLD  top-token %  T-230 decode tok/s  ratio  T-231 decode tok/s  ratio
C1      1.6811     0.02191   1.0000     0.00      0.00       100.00       72.77               1.000  67.52               1.000
C2      1.716423   0.022500  1.0210     0.121957  2.435628   93.729       106.01              1.457  108.09              1.601
C6      1.623892   0.019073  0.9660     0.062876  1.157993   95.231       95.72               1.316  97.37               1.442
```

## Results: agent.txt (32,768 agent-transcript tokens)

Same definitions as the code32 table.

```text
config  PPL        +-        PPL ratio  mean KLD  99.0% KLD  top-token %  T-230 decode tok/s  ratio  T-231 decode tok/s  ratio
C1      9.8206     0.28737   1.0000     0.00      0.00       100.00       72.77               1.000  67.52               1.000
C2      7.239561   0.192176  0.7372     0.593387  9.612208   80.569       106.01              1.457  108.09              1.601
C6      8.069194   0.218646  0.8217     0.331326  4.462949   84.001       95.72               1.316  97.37               1.442
```

## Unsloth's published figures

Published by the quantizer. Unsloth's Qwen4 GGUF page, `https://unsloth.ai/docs/models/qwen4`,
read 2026-12-09 (`data/bench/probe/step2/quant/published.json`):

| quant | mean KLD | top-1 % |
|---|---|---|
| UD-Q4_K_XL | 0.0375 | 93.2 |
| UD-IQ3_XXS | 0.076 | 94.8 |

Published by the quantizer; not comparable with the measurements above.
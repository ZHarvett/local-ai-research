# Quant study, clean closeness to UD-Q4_K_XL; not evidence

T-235, 10 December 2026. Clean-closeness measurement of C2 and C6 against the D21 baseline
C1 under E-046, on the b13085 scout build. Not evidence (D22): the build is not the pin and
no figure is compared with a Step 2 measurement. The two-layer study is in
`docs/recon/step2/quant-study.md`; its controls are in `docs/recon/step2/quant-controls.md`.

<!-- sources: data/bench/probe/step2/quant/clean/texts.json -->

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
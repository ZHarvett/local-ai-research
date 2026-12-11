# Official recon on the pinned build

T-215. Checks run on the pinned llama.cpp b13085 and the C2 model
(`configs/bench/step2/model.toml`), with the server configuration
`configs/bench/step2/server/qwen4-64k.toml`.

<!-- sources: docs/recon/step2/speed-prompt.json, docs/recon/step2/mtp-prompts.jsonl, data/bench/sets/dev.json, data/bench/probe/step2/recon-speed-prompt-20261211T025512Z/speed-prompt-build.json, data/bench/gpu-ledger-step2.jsonl, configs/bench/step2/model.toml -->

## S1: the fixed prompts

`speed-prompt.json` is R32's prompt: the first 32,768 tokens of the source files of the first
dev task's repository (`pandas-dev__pandas-64104`, `pandas-dev/pandas`), in sorted path order,
tokenized by the pinned server's `/tokenize`, followed by this fixed instruction: "The text
above is source code from a Python project, in sorted path order. Make one small code change:
in the last file shown, add an input check that raises a ValueError when a required argument is
empty. Reply with a unified diff and one sentence saying why."

The source files are the image's `git ls-files` filtered to `py`, `pyi`, `pyx`, `pxd`, `c`,
`h`, `cc`, `cpp` and `hpp`, sorted with `LC_ALL=C` (1,639 files); their contents are concatenated
with a newline between files. The concatenated text holds 6,795,994 tokens, of which the prompt
keeps 32,768. The detokenized text plus the instruction re-tokenizes to 32,823 tokens. The build
ran as ledger kind recon (`probe recon-speed-prompt`, 4.518072 s of server lifetime) and its
record is `data/bench/probe/step2/recon-speed-prompt-20261211T025512Z/speed-prompt-build.json`.

`mtp-prompts.jsonl` is R33's 20 fixed prompts: 10 paraphrases of the ten dev tasks' problem
statements (`statement-paraphrase`, n 1 to 10) and 10 Python code-continuation snippets from the
first dev task's source (`code-continuation`, n 1 to 10).

File SHA-256:

```text
deb6d0999a6bd25927587316e42787ae30b4610b1ea5bb8fe2b6451f40b8348f  docs/recon/step2/speed-prompt.json
6b0e9dcf3c974156cd1e3b5add6b0e5acf46503b44f88cc7093e72a314ac4fdb  docs/recon/step2/mtp-prompts.jsonl
```
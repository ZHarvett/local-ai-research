# Official recon on the pinned build

T-215. Checks run on the pinned llama.cpp b13085 and the C2 model
(`configs/bench/step2/model.toml`), with the server configuration
`configs/bench/step2/server/qwen4-64k.toml`.

<!-- sources: docs/recon/step2/speed-prompt.json, docs/recon/step2/mtp-prompts.jsonl, data/bench/sets/dev.json, data/bench/probe/step2/recon-speed-prompt-20261211T025512Z/speed-prompt-build.json, data/bench/probe/step2/recon-checks-20261211T025747Z/checks.json, data/bench/probe/step2/switch-20261211T025821Z/switch.json, data/bench/probe/step2/leak-20261211T025835Z/leak.json, data/bench/probe/step2/overhead-20261211T025846Z/overhead.json, data/bench/gpu-ledger-step2.jsonl, configs/bench/step2/model.toml -->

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

## S2: the checks on the pinned build

`/props` reports build `b13085-aa16847d7`, one slot of 65,536 tokens, and
`modalities: {vision: false, video: false, audio: false}`. The rendered argv has no `--mmproj`
and the server log has no mmproj line, so the server loads no multimodal projector. Server
start to healthy: 1.203 s (first and `listening` lines of the server log).

Effort levels, hand-built requests: high, low and xhigh returned 200 with reasoning content;
off returned 200 without it; medium returned 400 naming the template's levels. Requests copied
from both s2-scout proxy logs (title at low, main and compaction at high; none carried
`chat_template_kwargs`) all returned 200 with `text/event-stream`.

The per-request budget field: the control reply held 30 reasoning tokens; `reasoning_budget_tokens`
and `thinking_budget_tokens` at 1 gave 1 reasoning token each; `reasoning_budget` gave 30, so the
server ignores it. The pinned source reads `reasoning_budget_tokens` with
`thinking_budget_tokens` as its fallback. `arms.toml` therefore sets `effort_field =
"reasoning_effort"` and `budget_field = "reasoning_budget_tokens"`.

`/apply-template` with no effort field renders the same prompt as an explicit high and a
different one from off: the template's default level is high.

A crafted request asking for two parallel tool calls returned two parsed `get_weather` calls
(Paris and London) with `finish_reason: tool_calls` and no text.

The tool results, verbatim:

```text
SWITCH verdict=UNSAFE turn2=0.00 turn3=1.31
BUDGET-FIELD name=reasoning_budget_tokens prompt_identical=yes cache_ratio=1.31 verdict=OK
LEAK alternations=5 leaks=0 restores_reused=8/8 verdict=PASS
OVERHEAD median_ms=0.6 p95_ms=15.8 n=20
```

R29: switching inside a conversation is UNSAFE (turn two's ratio is 0.0), which is the
pre-decided one-level outcome; the budget field changes neither the rendered prompt nor the
cache (ratio well above R29's threshold), so the policy may control reasoning through
`reasoning_budget_tokens`. The leak check PASSes. The proxy's added latency is reported above
(B15's recorded overhead).

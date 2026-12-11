# Official recon on the pinned build

T-215. Checks run on the pinned llama.cpp b13085 and the C2 model
(`configs/bench/step2/model.toml`), with the server configuration
`configs/bench/step2/server/qwen4-64k.toml`.

<!-- sources: docs/recon/step2/speed-prompt.json, docs/recon/step2/mtp-prompts.jsonl, data/bench/sets/dev.json, data/bench/probe/step2/recon-speed-prompt-20261211T025512Z/speed-prompt-build.json, data/bench/probe/step2/recon-checks-20261211T025747Z/checks.json, data/bench/probe/step2/switch-20261211T025821Z/switch.json, data/bench/probe/step2/leak-20261211T025835Z/leak.json, data/bench/probe/step2/overhead-20261211T025846Z/overhead.json, data/bench/probe/step2/recon-devcheck-20261211T033757Z.json, data/bench/runs/s2-recon/pandas-dev__pandas-64104__B__0__a1.json, data/bench/runs/s2-recon/oemof__tespy-921__B__0__a1.json, data/bench/gpu-ledger-step2.jsonl, configs/bench/step2/model.toml, docs/recon/dsh-compaction.md, third_party/node/node_modules/@deepseek-ai/dsh-agent-loop/lib/index.js -->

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

## S3: the two dev runs in arm B

The two runs used the pinned build, C2, the shared server config, the pass-through proxy and a
20-minute agent cap; both are unresolved (pandas ended its turn with no limit after 1,042 s;
oemof hit the time cap at 1,200 s). Requests by content, after decompressing the proxy logs:

```text
task     title  main  compaction  high on main+compaction  sampling fields  chat_template_kwargs
pandas   1      95    4           99 of 99                0                0
oemof    1      111   8           119 of 119              0                0
```

The only title request per run is `low`; every main and compaction request carries
`reasoning_effort: high`, so `enforce_effort` is not needed. No request carried any sampling
field (temperature, top_p, top_k, min_p, either penalty, seed, stop) or
`chat_template_kwargs`, so `strip_sampling` is not needed and D21's sampling stays the server
default.

Reasoning resend: pandas has 1,393 assistant messages in the requests, 1,285 of them carrying
`reasoning_content`; the 108 exceptions are 4 distinct messages. oemof has 1,634, 1,494 with
it; the 140 exceptions are 6 distinct messages. Those distinct messages are exactly replies
that produced no reasoning at all (no first reasoning delta, `reasoning_tokens` null): pandas
has 4 such main replies and oemof 7 (6 of which were later resent). A reply with reasoning is
always resent, so R30's pre-attachment check is answered: dsh does resend.

Usage and timings, paired by request id: `prompt_tokens = prompt_n + cache_n` on 100 of 100
paired requests (pandas) and 119 of 119 (oemof); `completion_tokens = predicted_n` on the same
counts. Main replies at the 16,384-token cap: 0 of the 95 pandas main replies and 0 of the 111
oemof main replies (0.0%), so the more-than-5% escalation does not arise. One oemof reply is
at its 8,192-token compaction cap (the truncated summary below). Tool calls: 97 (pandas) and
118 (oemof); the events logs and debug logs hold no parse-error string.

Compaction: pandas 4 starts, 4 summaries, 4 ends. oemof 8 starts, 8 ends, 7 summaries and one
`summarization truncated at the token cap (incomplete checkpoint)`. The trigger arithmetic from
its compaction config and the 64K window:

```text
floor(min(W * 0.8, W - O - B)) = floor(min(52,428.8, 65,536 - 16,384 - 8,192)) = 40,960
```

The largest prompt contexts seen were 42,432 (pandas) and 42,740 (oemof), above the trigger
because it is checked between turns. Title requests are recognised by their first developer
message beginning "Create a concise title for an AI coding-assistant session" and their `low`
effort and 4,096-token allowance; compaction requests by their last user message beginning
"You are now acting as a compaction engine for this AI coding assistant" and their
8,192-token allowance. dsh sends no `purpose` field on any request, so the proxy's
purpose-based classifier labels both as `main`; the content markers above are recorded for
T-218 in `effortctl/policies/passthrough.toml`.

Server health was 2 s (pandas) and 3 s (oemof). The non-agent server time was 4 s and 6 s.

## S4: R30 re-attachment

No re-attachment runs: S3 shows dsh resends reasoning (`reasoning_content`) whenever a reply
produced reasoning, so R30's condition for the 2-task A/B run does not arise.
`configs/bench/step2/arms.toml` keeps `reattach_reasoning = false`.

## S5: limits and policy headers

D14's O: the longest non-agent server time in S3 is 6 s; 1.5 times it is 9 s, which rounds up to 1 minute, and the larger of 5 minutes and that is 5. `overhead_minutes` is 5. <!-- derived: D14's O rule, 1.5 x the longest non-agent server time; 9 s rounds up to 1 minute, floor 5 -->
W: the longest gap without progress outside agent time is the 2 s server start to healthy; twice it is far
below the floor, so `watchdog_no_progress_minutes` stays 10 (the floor). G stays 2.

`effortctl/policies/passthrough.toml` now records the template-valid levels (low, high,
xhigh), `switching = "cache-unsafe"` (R29's one-level outcome), the accepted budget field
`reasoning_budget_tokens`, and the compaction classifier markers. `example.toml` is the tests'
fixture; its header records the same findings while its values stay the illustrative ones its
tests read, including `budget_field = "reasoning_budget"`.

## E-054: the turn_end reason

E-054: dsh 0.2.1-rc.5's `turn_end` reason is one of `completed`, `aborted`, `blocked`, `error`, `max-tokens`, `interrupted` or `forked`, and the kind for a reply that hit the token limit is `max-tokens` — the kind the four pilot-v2 runs Step 1 counted carry, while the s2-scout and s2-recon records store the same reason object (Step 1's parser stored it unchanged), so the Step 2 readers now normalize the dict, string and None shapes through one helper.

## S6: result table

| check | PASS or FAIL or INFO | evidence |
|---|---|---|
| R32 fixed speed prompt built and hashed | PASS | docs/recon/step2/speed-prompt.json |
| R33 MTP prompts built and hashed | PASS | docs/recon/step2/mtp-prompts.jsonl |
| Build, slots, modalities and no multimodal projector | PASS | data/bench/probe/step2/recon-checks-20261211T025747Z/checks.json |
| Hand-built effort levels | PASS | data/bench/probe/step2/recon-checks-20261211T025747Z/checks.json |
| Requests copied from the s2-scout proxy logs | PASS | data/bench/probe/step2/recon-checks-20261211T025747Z/checks.json |
| Accepted budget field and template default | PASS | data/bench/probe/step2/recon-checks-20261211T025747Z/checks.json |
| Parallel tool calls parsed | PASS | data/bench/probe/step2/recon-checks-20261211T025747Z/checks.json |
| Server start time | PASS | data/bench/probe/step2/recon-checks-20261211T025747Z/checks.json |
| R29 switching | INFO | data/bench/probe/step2/switch-20261211T025821Z/switch.json |
| R29 budget field changes neither prompt nor cache | PASS | data/bench/probe/step2/switch-20261211T025821Z/switch.json |
| Leak check | PASS | data/bench/probe/step2/leak-20261211T025835Z/leak.json |
| Proxy overhead | INFO | data/bench/probe/step2/overhead-20261211T025846Z/overhead.json |
| Effort level on every main and compaction request | PASS | data/bench/probe/step2/recon-devcheck-20261211T033757Z.json |
| D21 sampling unchanged | PASS | data/bench/probe/step2/recon-devcheck-20261211T033757Z.json |
| Reasoning resent on assistant messages | INFO | data/bench/probe/step2/recon-devcheck-20261211T033757Z.json |
| Usage and timings identity | PASS | data/bench/probe/step2/recon-devcheck-20261211T033757Z.json |
| Replies at the 16,384-token limit below 5% | PASS | data/bench/probe/step2/recon-devcheck-20261211T033757Z.json |
| Tool-call parse errors | PASS | data/bench/probe/step2/recon-devcheck-20261211T033757Z.json |
| Compaction events and trigger arithmetic | INFO | data/bench/probe/step2/recon-devcheck-20261211T033757Z.json |
| Compaction and title request recognition | PASS | effortctl/policies/passthrough.toml |
| R30 re-attachment | INFO | data/bench/probe/step2/recon-devcheck-20261211T033757Z.json |
| D14 O and W derivations | PASS | configs/bench/step2/limits.toml |
| Policy headers | PASS | effortctl/policies/passthrough.toml |
| E-054 turn_end reason reading | PASS | data/bench/runs/s2-recon/pandas-dev__pandas-64104__B__0__a1.json |
| check-record on s2-scout and s2-recon | PASS | data/bench/runs/s2-scout/pandas-dev__pandas-64104__B__0__a1.json |

Result: recon PASS

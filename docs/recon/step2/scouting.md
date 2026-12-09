# Scouting on an unpinned build; not evidence

T-213, 9 December 2026. S1 to S3 on the b13085 scout build: the hand-run checks, then two dev
tasks once each in the B configuration at a 20-minute cap. Nothing measured here is evidence
(D22): the build is not the pin, no run is compared with another, and no number below is a
result. Zack released the scouting gate, so the GPU work below ran on his "go". The E-019 idle
link check read `4, 8` before both runs and every link sample during them was `4, 8`.

<!-- sources: data/bench/runs/s2-scout/s1-results.json, data/bench/runs/s2-scout/s2-results.json, data/bench/runs/s2-scout/pandas-dev__pandas-64104__B__0__a1.json, data/bench/runs/s2-scout/oemof__tespy-921__B__0__a1.json, data/bench/gpu-ledger-step2.jsonl, configs/bench/step2/budget.toml -->

## Build and effective configuration

Build b13085 (`b13085-aa16847d7`), binary
`609d273f76ee06f77aec33107b12464dacad26cea261684e2578e710f72e817b`, on the D21 model pin
(revision `252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c`, UD-Q4_K_XL, built-in MTP head). The
scratch server copy and arms file are `data/bench/cache/scratch/scout-server.toml` and
`scout-arms.toml` (gitignored). Both include the T-228 deviation: the Step 0 renderer has no
fields for `-ot`, `--lazy-mode`, `--jinja` or sampling flags, so those go through llama-server's
`LLAMA_ARG_*` environment. The rendered argv of every start:

```text
llama-server -m .../Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf --host 127.0.0.1 --port 8080
  -c 65536 -cmoe --moe-cache-mib 7424 -b 4096 -ub 4096 -ctk f16 -ctv f16 -fa on -np 1
  --spec-type draft-mtp --spec-draft-n-max 1 --cache-ram 2048
```

`/props` reported one slot with 65,536 tokens and the D21 sampling as the server defaults
(temperature 1.0, top_p 0.95, top_k 20, min_p 0). <!-- derived: D21's sampling values, as set in the scout server config --> The chat-template caps from S1:

```text
supports_reasoning_effort              true
reasoning_effort_levels                ["low", "high", "xhigh"]
reasoning_effort_rejected              ["minimal", "medium", "max"]
supports_preserve_reasoning            true
supports_tools / supports_tool_calls   true / true
```

## S1: the effort levels the template accepts

`reasoning_effort` at `high`, `low` and `xhigh` returned 200 with reasoning content; `off`
returned 200 with no reasoning content. `medium` returned 400 and named the template:

```text
HTTP 400 {"error":{"code":400,"message":"reasoning_effort \"medium\" is not supported by the
chat template, supported levels: low, high, xhigh","type":"invalid_request_error"}}
```

So the accepted levels are `low`, `high` and `xhigh`, plus `off`; `medium` is not a level dsh
can use. The Step 2 dsh template offers exactly `low`, `high` and `xhigh`.

## S1: the per-request reasoning-budget field

Three candidate field names were sent with value 1 beside a control request. Two names changed
the reply; one did not:

```text
request                              status  predicted_n  reasoning_tokens
control                              200     388          121
reasoning_budget_tokens = 1          200     357          1
thinking_budget_tokens = 1           200     357          1
reasoning_budget = 1                 200     388          121
```

`reasoning_budget_tokens` and `thinking_budget_tokens` both reduced the reasoning length to 1
token; `reasoning_budget` did not (same lengths as the control, so the server ignored it). The
S2 cache check below used `reasoning_budget_tokens`.

## S2: where the template places the effort, and the R29 switching test

The template lines that read and place the level:

```text
line  98  {%- set reasoning_effort = reasoning_effort | default(none) -%}
line  99  {%- if reasoning_effort is not none and reasoning_effort not in ('xhigh', 'high', 'low', 'off') -%}
line 103      {%- set effort = reasoning_effort if reasoning_effort is not none else 'high' -%}
line 216      {{- ' thinking' -}}
line 218      {{- ' response' -}}
```

Conversation X was sent at `high`, `low`, `high`; conversation Y at `high`, `high`, `high`, with
the same messages. Per turn:

```text
turn  Y level  prompt_n  cache_n    X level  prompt_n  cache_n   X/Y
1     high      51        0          high      4         47        n/a (different prefix)
2     high      32        47         low       79        0         0.0
3     high      27        75         high      4         98        1.3067
```

R29 requires X's `cache_n` to be at least 0.95 times Y's on turns 2 and 3. <!-- derived: R29's threshold --> Turn 2 fails (0.0),
so switching the level inside a conversation is not cache-safe on this build.

The budget-field check used the same three turns at `high` throughout with
`reasoning_budget_tokens = 2048` against the control: the rendered prompt was identical, the
turn-2 and turn-3 cache ratios were 1.5957 and 1.3067, and the verdict was OK. <!-- derived: s2-results.json turn2_ratio and turn3_ratio, rounded --> So the budget
field changes neither the prompt nor the cache.

## S1: the MTP heads

The built-in head drafted at depth 1 and depth 2 at the 7,424 MiB expert cache. The separate
Q8_0 head is loaded with `LLAMA_ARG_SPEC_DRAFT_MODEL` (`--spec-draft-model`); at 7,424 MiB it
failed while creating its draft context, and at 6,400 MiB it loaded and drafted at both depths.

```text
head       depth  cache MiB  status  acceptance  predicted_n  tok/s
built-in   1      7424       ok      0.8750      196          65.4675
built-in   2      7424       ok      0.8051      256          74.9767
Q8_0       1      7424       error    -           -            load failed creating the draft context
Q8_0       1      6400       ok      0.8835      195          60.8218
Q8_0       2      7424       error    -           -            load failed creating the draft context
Q8_0       2      6400       ok      0.8466      256          68.1427
```

The 7,424 MiB failure is recorded for T-216: the chosen expert cache and the separate head
compete for the same VRAM. The built-in head is what both S3 runs used.

## S3: what dsh sent on the two dev runs

Both runs used the B configuration (pass-through proxy), the first two dev tasks in order:
`pandas-dev__pandas-64104` (run 1, outcome unresolved, no limit, 802 s agent time) and
`oemof__tespy-921` (run 2, outcome unresolved, time cap, 1,200 s agent time, empty patch).
Request classes below are by content: a title request, a compaction request, or a main
conversation request.

```text
                          run 1                          run 2
chat requests             76                             71
  main                    73                             64
  compaction              2                              6
  title                   1                              1
HTTP status               76 x 200                       70 x 200, 1 x 502
agent seconds             802                            1200
server seconds            814                            1208
```

### Reasoning and sampling fields

Every chat request carried `reasoning_effort`, `max_completion_tokens`, `store: false`,
`stream: true` and `stream_options: {"include_usage": true}`; every main and compaction request
also carried the 23 tool definitions. No request carried `temperature`, `top_p`, `top_k`,
`min_p`, a penalty, `seed`, `stop`, or `chat_template_kwargs`.

```text
class        reasoning_effort  max_completion_tokens  tools
main         high              16384 (run 1); 16384, with 16227 and 12666 on the last two
                                requests of run 2 near the context limit   23
compaction   high              8192                    23
title        low               4096                     0
```

dsh therefore asks for the D23 level (`high`) on every main and compaction request, so
`enforce_effort` is not needed. The title request is auxiliary and gets `low`. The 16,227 and
12,666 values on run 2's last main requests are dsh reducing the output allowance as the prompt
approaches the 64K window; no main reply reached either.

### Assistant messages and reasoning

dsh resends earlier reasoning as `reasoning_content` on assistant messages. Run 1: all 1,461
assistant messages in the 74 requests that had assistant history carried it. Run 2: 1,407 of
1,446 carried it; the 39 exceptions are the same assistant message repeated across 39 requests,
and its reply was one that produced no reasoning at all (no first reasoning delta and no
reasoning token count). A reply with reasoning is always resent; a reply without it cannot be.
So R30's pre-attachment check is answered: dsh does resend.

### Cache reuse per request

The reuse is `cache_n / (prompt_n + cache_n)` from the server `timings`; `-` means the request
produced no timings (run 2's 502). Values in request order:

```text
run 1: 0.0000 0.0000 0.9794 0.7546 0.9147 0.8982 0.8925 0.9933 0.9862 0.9977 0.9938 0.9823
       0.9836 0.9902 0.9879 0.7248 0.9962 0.9565 0.9899 0.9736 0.9867 0.9996 0.9995 0.9978
       0.9890 0.9928 0.9975 0.9983 0.9981 0.9982 0.9600 0.3491 0.9992 0.9991 0.9838 0.9084
       0.1822 0.8982 0.9971 0.9961 0.9880 0.9995 0.9891 0.9618 0.9980 0.9819 0.9991 0.9977
       0.9919 0.9981 0.9981 0.9982 0.9941 0.9918 0.9991 0.9991 0.9906 0.9991 0.9923 0.9983
       0.9990 0.9903 0.9948 0.9988 0.9939 0.9991 0.9983 0.9884 0.9982 0.7427 0.1713 0.9961
       0.9975 0.9972 0.9425 0.9965
run 2: 0.0000 0.0000 0.9748 0.9814 0.9212 0.9856 0.7665 0.9736 0.9976 0.8561 0.7999 0.9830
       0.9365 0.9354 0.9790 0.8964 0.9949 0.8859 0.9984 0.9643 0.9817 0.9834 0.9348 0.9971
       0.9987 0.9829 0.9979 0.9994 0.9987 0.9703 0.9794 0.9908 0.9970 0.9840 0.9758 0.9924
       0.9800 0.0478 0.9881 0.9884 0.9952 0.9871 0.1829 0.7534 0.9575 0.0972 0.9567 0.9460
       0.9990 0.9299 0.9866 0.9762 0.9901 0.9296 0.9613 0.9530 0.9988 0.9844 0.9996 0.9996
       0.9981 0.9656 0.9990 0.9911 0.9876 0.7390 0.9021 0.7917 0.9142 0.7944
summary run 1: median 0.9938, minimum nonzero 0.1713, maximum 0.9996
summary run 2: median 0.9800, minimum nonzero 0.0478, maximum 0.9996
dips after a compaction prune: run 1 0.3491 and 0.1822; run 2 0.0478, 0.1829 and 0.0972
```

Both runs start at zero twice (the title request and the first main request with an empty
cache). Each dip in the list follows a compaction prune, which removes the prefix.

### Reply length and the two output caps

Lengths are `timings.predicted_n`, in request order:

```text
run 1: 31 187 81 136 102 83 175 431 196 288 649 824 380 97 50 1464 375 182 130 87 1422 55 61
       73 78 1274 567 368 2203 501 1213 2051 1592 73 3103 2125 752 3798 500 1457 2268 100 151
       1264 125 994 169 536 230 94 91 121 82 758 535 143 575 139 98 92 347 100 165 86 131 102
       90 109 88 2011 179 137 196 67 331 779
run 2: 63 151 138 78 128 67 107 147 112 112 125 127 219 665 112 91 122 72 75 182 142 108 946
       86 72 187 217 511 73 764 1346 82 96 75 565 92 3372 87 941 828 84 432 8192 766 8009 79
       979 86 77 369 152 141 97 1563 110 2333 104 1215 61 85 96 1714 89 2437 8192 262 8192
       2137 8192 119
```

Run 1: minimum 31, median 182, maximum 3,798, total 42,697. Run 2: minimum 61, median 138,
maximum 8,192, total 69,847. No reply reached 16,384 tokens. Run 2 has four replies at exactly
8,192 and one at 8,009: these are compaction requests, whose own cap is 8,192, not the main
cap. The 8,192 replies are the truncated checkpoints described next.

### Compaction and title requests

The runner counts compaction from the dsh session log (E-024). Run 1: 2 compaction starts and 2
summaries, both completed. Run 2: 6 starts and 1 summary; four compactions ended with dsh's
error `summarization truncated at the token cap (incomplete checkpoint)`, and the sixth was in
flight when the 20-minute cap stopped the agent.

Every compaction request has `max_completion_tokens: 8192`, `reasoning_effort: high`, the 23
tools, and a last user message that begins `You are now acting as a compaction engine for this
AI coding assistant. Condense the conversation ABOVE ...`. The checkpoint is generated with
reasoning at `high` inside the same 8,192-token allowance, so the reasoning competes with the
summary; on this model the summaries reached the cap four times out of six. In arm B there is
no policy to lower that effort, so this is baseline behaviour, recorded here for T-215's
compaction classifier and T-218's policy design.

The title request is sent once per run before the first main request. It has the developer
message `Create a concise title for an AI coding-assistant session ...`,
`reasoning_effort: low`, `max_completion_tokens: 4096`, and no tools.

None of the 147 chat requests carried dsh's `purpose` field (`None` on every request), so the
proxy's purpose-based classifier labels title and compaction requests as `main`. They are
recognisable by content: the title by its developer message and `low` effort, the compaction by
its last user message and `max_completion_tokens: 8192`. That is the finding T-215 needs for
the classifier D31 asks it to record.

### Errors, timeouts and tool calls

Run 1 had no HTTP status other than 200. Run 2 had one 502 on its last request (a compaction
request at 14:21:07, 20 seconds before the cap), with this body:

```text
upstream error: Cannot write to closing transport
```

That is the request in flight when the cap stopped the agent; the run itself ended as
`unresolved`, `limit_hit: time-cap`, with no infrastructure kind. No read timeout occurred, the
proxy's stderr was empty in both runs, and no request was retried by the proxy. Every streamed
tool-call argument was valid JSON: 83 tool calls in run 1 and 68 in run 2, with no parse error,
and the finish reasons were 72 `tool_calls` plus 4 `stop` (run 1) and 64 `tool_calls`, 2 `stop`,
4 `length` (run 2; the `length` ones are the compaction replies).

## D23's fallbacks

- `enforce_effort`: not needed. dsh sends `reasoning_effort: high` on every main and compaction
  request in both runs; the only `low` request is the auxiliary title request.
- `strip_sampling`: not needed. dsh sends no sampling fields at all, so the D21 values in the
  server config remain the defaults.
- R29 switching: not cache-safe (turn 2 ratio 0.0). The pre-decided outcome applies: one level
  for the whole conversation, with the per-request `reasoning_budget_tokens` field for the
  policy. The budget field passed the prompt and cache checks.

## GPU time

```text
run 1  server 814 s
run 2  server 1208 s
ledger KIND scouting hours=0.66 cap=4.00
```

The two runs are the scouting ledger's two `run s2-scout/...` start/end pairs; the S1 and S2
hand runs are the earlier pairs. The uncounted scouting total stays within the D26 cap.

## Needs a planning-chat decision before pin day

none.

Nothing found here changes D21 to D35. The R29 one-level outcome is pre-decided by D23/R29; the
separate Q8_0 head failing at the 7,424 MiB expert cache is a finding for T-216; the truncated
compaction checkpoints are a finding for T-215's classifier and T-218's policy (the policy may
lower the compaction effort or budget; arm B keeps its baseline behaviour). The `medium` 400 is
a template limit, not a request dsh sends.
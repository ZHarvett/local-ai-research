# Policy options from the dev smoke runs (T-244, D31, R28)

<!-- sources: data/bench/runs/s2-devsmoke/beever-ai__beever-atlas-102__B__0__a1.json, data/bench/runs/s2-devsmoke/conan-io__conan-19735_interface__B__0__a1.json, data/bench/runs/s2-devsmoke/koxudaxi__datamodel-code-generator-2993__B__0__a1.json, data/bench/runs/s2-devsmoke/koxudaxi__datamodel-code-generator-3071__B__0__a1.json, data/bench/runs/s2-devsmoke/line__line-bot-sdk-python-981_interface__B__0__a1.json, data/bench/runs/s2-devsmoke/oemof__tespy-921__B__0__a1.json, data/bench/runs/s2-devsmoke/pandas-dev__pandas-64104__B__0__a1.json, data/bench/runs/s2-devsmoke/python-wheel-build__fromager-1106__B__0__a1.json, data/bench/runs/s2-devsmoke/sissbruecker__linkding-1291__B__0__a1.json, data/bench/runs/s2-devsmoke/sunpy__sunpy-8548_interface__B__0__a1.json, data/bench/analysis/s2-devsmoke-shares-v2.json, docs/recon/step2/recon.md, effortctl/policies/passthrough.toml, effortctl/policies/v1.toml -->

Built only from the 10 `s2-devsmoke` run records and their proxy logs: dev tasks, arm B,
one attempt each (R28). No milestone or Tier B task and no Step 1 milestone transcript was
read. Pooled agent time is 12,267.0 s. <!-- derived: data/bench/analysis/s2-devsmoke-shares-v2.json -->

T-244's shared classifier implements D31's compaction class from the request body alone: a
request is compaction when its `purpose` field says so or its last message begins "You are
now acting as a compaction engine for this AI coding assistant", and a title request when
its first developer message begins "Create a concise title for an AI coding-assistant
session" (the markers T-215 recorded). dsh 0.2.1-rc.5 sent no `purpose` field, so the
corrected classes are 46 compaction requests and 10 title requests among 859 chat requests;
nothing else matches either marker. Title requests have R22 request kind `other`, and D32
puts them in the compaction share. <!-- derived: the 10 s2-devsmoke proxy logs -->

## Corrected D32 shares

The `s2-devsmoke` shares recomputed with the shared classifier (the tool's exact line):

```text
SHARES reasoning=40.0 output=13.5 cache_miss_prefill=3.4 other_prefill=3.2 compaction=24.2 non_server=15.7 verdict=KEEP
```

<!-- derived: data/bench/analysis/s2-devsmoke-shares-v2.json -->

The v1 shares (`s2-devsmoke-shares.json`) had reasoning 53.9 and compaction 0.0; with the <!-- derived: data/bench/analysis/s2-devsmoke-shares.json -->
corrected classes reasoning is still the largest share and the KEEP verdict does not change.
`docs/bench/step2/decision-point.md` is unchanged; its sensitivity paragraph already states
the corrected figures. <!-- derived: data/bench/analysis/s2-devsmoke-shares.json, data/bench/analysis/s2-devsmoke-shares-v2.json, docs/bench/step2/decision-point.md -->

## What the dev data show per corrected turn class

The turn class the proxy computes in both arms (D31), corrected by T-244's classifier. Twelve
success-class replies carried no reasoning tokens (null); they are excluded from the median,
percentiles and maximum and count as zero in the sum. Percentiles are nearest-rank. Reasoning
time is the first-reasoning-delta to first-non-reasoning-delta span (or to the last delta);
predicted time is the server's `predicted_ms`.

| class | requests | reasoning tokens | median | p75 | p90 | p95 | max | reasoning time (s) | predicted time (s) |
|---|---|---|---|---|---|---|---|---|---|
| first | 20 | 540 | 18.0 | 28 | 36 | 86 | 96 | 9.7 | 21.6 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| success | 701 | 375462 | 158 | 604 | 1395 | 2196 | 16384 | 4368.6 | 5861.4 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| error | 57 | 30948 | 200 | 699 | 1582 | 2164 | 3573 | 359.1 | 450.5 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| other | 35 | 15235 | 202 | 622 | 1042 | 1261 | 3515 | 173.7 | 230.9 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| repeat | 0 | 0 | — | — | — | — | — | 0.0 | 0.0 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| compaction | 46 | 145680 | 2069.5 | 4898 | 8192 | 8192 | 8192 | 1696.7 | 2846.2 | <!-- derived: 10 s2-devsmoke records + proxy logs -->

The 46 compaction requests are 5.4% of the requests and hold 25.7% of the reasoning tokens; <!-- derived: 10 s2-devsmoke records + proxy logs -->
their 2,846.2 s of predicted time is the compaction share above them. <!-- derived: 10 s2-devsmoke records + proxy logs, data/bench/analysis/s2-devsmoke-shares-v2.json -->

## What each D31 budget would cut

For each class and each D31 budget: the replies whose reasoning tokens exceed it, the excess
tokens, and the seconds above it as an upper bound of the direct saving (each reply's excess
tokens divided by its own decode rate, `predicted_n` over predicted seconds). The last column
is that upper bound as a share of pooled agent time (12,267.0 s).

| class | budget | replies above | excess tokens | excess seconds | share of agent time (%) |
|---|---|---|---|---|---|
| first | 1024 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| first | 2048 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| first | 4096 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| first | 8192 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| first | 12288 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| success | 1024 | 105 | 130640 | 1516.2 | 12.36 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| success | 2048 | 43 | 62501 | 727.7 | 5.93 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| success | 4096 | 12 | 19491 | 228.1 | 1.86 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| success | 8192 | 1 | 8192 | 95.8 | 0.78 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| success | 12288 | 1 | 4096 | 47.9 | 0.39 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| error | 1024 | 11 | 8257 | 95.4 | 0.78 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| error | 2048 | 4 | 2185 | 25.1 | 0.20 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| error | 4096 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| error | 8192 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| error | 12288 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| other | 1024 | 4 | 2828 | 32.1 | 0.26 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| other | 2048 | 1 | 1467 | 16.7 | 0.14 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| other | 4096 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| other | 8192 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| other | 12288 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| repeat | 1024 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| repeat | 2048 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| repeat | 4096 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| repeat | 8192 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| repeat | 12288 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| compaction | 1024 | 31 | 105604 | 1230.8 | 10.03 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| compaction | 2048 | 24 | 78478 | 914.9 | 7.46 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| compaction | 4096 | 15 | 44153 | 515.0 | 4.20 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| compaction | 8192 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| compaction | 12288 | 0 | 0 | 0.0 | 0.00 | <!-- derived: 10 s2-devsmoke records + proxy logs -->

## Policy v1's budgets on the corrected classes

Budget `none` caps nothing and is not a D31 budget, so its row is marked "—".

| class | v1 budget | replies above | excess tokens | excess seconds | share of agent time (%) |
|---|---|---|---|---|---|
| first | 1024 | 0 | 0 | 0.0 | 0.00 | <!-- derived: effortctl/policies/v1.toml, 10 s2-devsmoke records + proxy logs -->
| success | 2048 | 43 | 62501 | 727.7 | 5.93 | <!-- derived: effortctl/policies/v1.toml, 10 s2-devsmoke records + proxy logs -->
| error | 2048 | 4 | 2185 | 25.1 | 0.20 | <!-- derived: effortctl/policies/v1.toml, 10 s2-devsmoke records + proxy logs -->
| other | 8192 | 0 | 0 | 0.0 | 0.00 | <!-- derived: effortctl/policies/v1.toml, 10 s2-devsmoke records + proxy logs -->
| repeat | none | — | — | — | — | <!-- derived: effortctl/policies/v1.toml -->
| compaction | none | — | — | — | — | <!-- derived: effortctl/policies/v1.toml -->

The total is 752.8 s, 6.14% of pooled agent time, computed before rounding. <!-- derived: 10 s2-devsmoke records + proxy logs -->

## Compaction replies at 8,192 reasoning tokens

E-063 rule 2. Every compaction reply in the 10 `s2-devsmoke` records whose reasoning reached
exactly 8,192 tokens: the request's `max_completion_tokens`, the server's finish reason, the
content tokens (`predicted_n` minus the reasoning tokens), whether the content is a non-empty
summary in the format dsh's compaction prompt asks for (all eight section headings), and
whether the run's next main request carries that summary in its messages.

| run | request id | max_tokens | finish reason | content tokens | non-empty summary in the requested format | carried into the next main request |
|---|---|---|---|---|---|---|
| line\_\_line-bot-sdk-python-981_interface\_\_B\_\_0\_\_a1 | ac98c21f88bb4bdaac91df1fa68f7292 | 8,192 | length | 0 | no | no | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| oemof\_\_tespy-921\_\_B\_\_0\_\_a1 | b8a47c63f3124d5bab8cc107a020b3ae | 8,192 | length | 0 | no | no | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| oemof\_\_tespy-921\_\_B\_\_0\_\_a1 | 1a292e2604c3414ba95ff212225f63b4 | 8,192 | length | 0 | no | no | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| oemof\_\_tespy-921\_\_B\_\_0\_\_a1 | eff34578fd9f4544bf5a28d35b04ae6a | 8,192 | length | 0 | no | no | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| oemof\_\_tespy-921\_\_B\_\_0\_\_a1 | 237ec9760cf340eab97c84cad25678ba | 8,192 | length | 0 | no | no | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| oemof\_\_tespy-921\_\_B\_\_0\_\_a1 | 02ab3274ea54488b8337e06b95473e35 | 8,192 | length | 0 | no | no | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| oemof\_\_tespy-921\_\_B\_\_0\_\_a1 | ed93ea3547904584a3ae9fe784f7231e | 8,192 | length | 0 | no | no | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| oemof\_\_tespy-921\_\_B\_\_0\_\_a1 | 98a0d74f8f9e4ad68721b249a4da1969 | 8,192 | length | 0 | no | no | <!-- derived: 10 s2-devsmoke records + proxy logs -->
| oemof\_\_tespy-921\_\_B\_\_0\_\_a1 | 64dfebfbd27b49d1948983ac76bd9a14 | 8,192 | length | 0 | no | no | <!-- derived: 10 s2-devsmoke records + proxy logs -->

**Verdict, 9 replies at 8,192 reasoning tokens:** 0 produced a usable summary (0 non-empty,
0 in the requested format, 0 carried into the next main request).

**Verdict, all 46 compaction replies:** 34 produced a usable summary (37 non-empty, 34 in the
requested format, 37 carried into the next main request).

## What the options say

- Policy v1 caps only success (2,048) and error (2,048) tokens: 47 replies hold 64,686 excess
  tokens, an upper bound of 752.8 s (6.14% of agent time). <!-- derived: 10 s2-devsmoke records + proxy logs -->
- The compaction class is the largest single option: 24 of its 46 replies exceed 2,048 tokens
  (78,478 excess tokens, up to 914.9 s, 7.46% of agent time); 15 exceed 4,096 (515.0 s, 4.20%). <!-- derived: 10 s2-devsmoke records + proxy logs -->
- The success class falls from 43 replies above 2,048 to 12 above 4,096 (727.7 s to 228.1 s); <!-- derived: 10 s2-devsmoke records + proxy logs -->
  the smallest budget, 1,024, would cut 1,516.2 s (12.36%) but caps 105 of 689 replies. <!-- derived: 10 s2-devsmoke records + proxy logs -->
- Levels stay `high` everywhere: R29 found switching cache-unsafe, so the policy sets only
  the per-request budget (T-215's `reasoning_budget_tokens`).
- The budget table for each class is what the S3 decision chooses from; this document makes
  no choice.
# Step 1 agent-time analysis — exploratory input for Step 2 planning

Date: 2026-12-02. Human-directed follow-up analysis, not a kit task and not a Step 1 result.
It uses the 172 effective milestone run records (43 tasks × 2 arms × 2 runs), their
per-request server records, their dsh usage fields, and the transcripts and session logs.
Every figure here is exploratory; none is a published result. The Step 1 close-out accounting
by GPU hours is in `docs/recon/step1-time-breakdown.md`, which this analysis does not change.

<!-- sources: data/bench/analysis/milestone.json, reports/bench-report.md, docs/recon/step1-time-breakdown.md, data/bench/sets/milestone.json, data/bench/sources/pool-2026.json, configs/harness.toml, docs/decisions.md -->

## Method and definitions

- **Effective records.** 172 units: one per (task, arm, index), the newest
  non-infrastructure-error attempt. The 32 infrastructure-error attempts are excluded. Of the
  172, 32 ran under the 45-minute pilot cap and are included with their observed agent time;
  this analysis does **not** apply R18 re-scoring, so a pilot run contributes its full observed
  agent time, not the 20-minute capped value.
- **Agent time.** `agent_seconds`, from `agent_start` to `agent_end`.
- **Server busy time.** The sum of `prompt_ms` (prefill) and `predicted_ms` (generation) over
  the run's `requests`, including the title and compaction requests. All 14,384 requests lie
  in the agent window: 14,381 fully, and 3 finish 0.52–0.60 s after `agent_end` (36,586.98 ms <!-- derived: server-log interval check; 3 requests end 0.6 s or less after agent_end -->
  in total, 0.026% of server busy). Including or excluding those 3 changes nothing at the <!-- derived: 36,586.98 ms / 141,975,787.83 ms -->
  precision reported here.
- **Everything else.** Agent time minus server busy time. This is the residual for tool
  execution inside the agent loop (including tests the agent runs as tools) and harness overhead. The final evaluation runs after
  `agent_end` and is not inside agent time. The residual is not decomposed into tool time and
  harness time; the records do not carry that split.
- **Requests and steps.** A request is one finished llama-server request. `prompt_n` is the
  server's **new** (uncached) prompt tokens; the full context is larger. `prompt_total` and
  `cache_n` are `null` for all 14,384 requests, so server-side cache reuse cannot be computed.
  A step is one dsh `step_end` usage in the JSON event stream (13,786); 7 session logs carry one
  extra assistant message without a `step_end` (13,793 session usages in total).
- **Per-request `usage` is not used positionally.** In 166 of 172 runs at least one attached
  `usage` does not match its request (12,623 of 13,786 attached usages). The cause is the
  classifier: with `prompt_total` null, "the N largest prompts" degenerates to arrival order,
  so title and compaction requests displace step usages. Step usages were matched to requests
  by exact `(inputTokens, outputTokens) = (prompt_n, predicted_n)`; all 13,793 session step
  usages matched exactly one request. The aggregate `usage_totals` is unaffected because it is
  summed from the event stream, not from the request attachments.
- **Compactions.** The record fields `compaction_events` (`compaction/start`) and
  `compaction_completed` (`compaction/summary`) are used. dsh also emits `compaction/prune`
  rows; those are reported separately in §3 because they also shrink the cached context. A
  compaction request was identified by matching the `start`→`summary` interval to a server
  request's start and end from the server log (tolerance under 10 s); all 440 completed
  compactions matched exactly one request.
- **Reasoning.** dsh usage has no reasoning-token field. The session transcript streams
  separate `reasoning`, `text` and `tool-call` blocks and carry per-chunk `dt` in ms. Chunk
  counts are used as a token proxy (91.5% of usage output tokens); time shares use the `dt` <!-- derived: stream chunk counts / usage outputTokens -->
  sums (97.5% of the matched main-step `predicted_ms`). Title, compaction and the 10 final <!-- derived: stream dt sums / matched main-step predicted_ms -->
  replies at the 16,384 cap have no step stream and are excluded from the reasoning share.
- **Scope.** All figures are descriptive and unpaired. No test, interval or significance claim
  is made.

## 1. Agent-time split

| Quantity | S | T | Pooled |
|---|---|---|---|
| Agent time, total seconds | 76,172 | 75,767 | 151,939 | <!-- derived: sum of agent_seconds over the 86/86/172 effective records -->
| Agent time, total hours | 21.16 | 21.05 | 42.21 | <!-- derived: agent seconds / 3600 -->
| Server busy, total seconds | 70,997.73 | 70,978.06 | 141,975.79 | <!-- derived: sum of prompt_ms + predicted_ms over all requests / 1000 -->
| Server busy, share of agent time | 93.2% | 93.7% | 93.4% | <!-- derived: busy seconds / agent seconds -->
| Everything else, total seconds | 5,174.27 | 4,788.94 | 9,963.21 | <!-- derived: agent seconds - busy seconds -->
| Everything else, share of agent time | 6.8% | 6.3% | 6.6% | <!-- derived: non-server seconds / agent seconds -->
| Per-run median agent time, seconds | 864.5 | 981.0 | 904.0 | <!-- derived: median of agent_seconds per run -->
| Per-run median server busy, seconds | 752.54 | 814.79 | 771.76 | <!-- derived: median of per-run prompt_ms + predicted_ms / 1000 -->
| Per-run median everything else, seconds | 24.05 | 34.66 | 28.44 | <!-- derived: median of per-run agent_seconds - busy seconds -->
| Per-run median server-busy share | 97.4% | 95.8% | 96.5% | <!-- derived: median of per-run busy/agent -->
| Per-run median non-server share | 2.6% | 4.2% | 3.5% | <!-- derived: median of per-run 1 - busy/agent -->
| Prefill, total seconds | 14,932.92 | 10,573.37 | 25,506.29 | <!-- derived: sum of prompt_ms / 1000 -->
| Prefill, share of agent time | 19.6% | 14.0% | 16.8% | <!-- derived: prefill seconds / agent seconds -->
| Generation, total seconds | 56,064.80 | 60,404.69 | 116,469.49 | <!-- derived: sum of predicted_ms / 1000 -->
| Generation, share of agent time | 73.6% | 79.7% | 76.7% | <!-- derived: generation seconds / agent seconds -->

Agent time is the denominator, so its share is 100%. Server processing is 93.4% of pooled <!-- derived: §1 totals; shares = seconds / agent seconds -->
agent time; generation is 76.7% and prefill 16.8%. The <!-- derived: §1 totals; shares = seconds / agent seconds -->
total share and the per-run median differ because a few runs have much lower server share
than the median. Ten S runs have slightly negative non-server time (10 runs, −44.70 s in <!-- derived: 10 S runs, sum of negative residuals -44.70 s -->
total) because requests overlapped in the four-slot stock arm; the pooled residual remains
positive. <!-- derived: per-run residual; 10 negative runs, -44.70 s; median-based median. -->

## 2. Prefill

`prompt_n` is new prompt tokens per request, so this is the distribution of the uncached
prefill size, not of total context length. Above 8,192 and above 32,768 are strict.

| Quantity | S | T | Pooled |
|---|---|---|---|
| Requests | 7,147 | 7,237 | 14,384 | <!-- derived: requests in the effective records -->
| Total prefill, ms | 14,932,921.42 | 10,573,371.84 | 25,506,293.26 | <!-- derived: sum of prompt_ms -->
| `prompt_n` p50 | 336 | 354 | 345.5 | <!-- derived: percentile over all requests -->
| `prompt_n` p90 | 2,850.40 | 3,342.60 | 3,116.00 | <!-- derived: percentile over all requests -->
| `prompt_n` p99 | 18,337.74 | 20,599.48 | 19,249.86 | <!-- derived: percentile over all requests -->
| `prompt_n` max | 34,947 | 37,754 | 37,754 | <!-- derived: maximum over all requests -->
| Requests with `prompt_n` > 8,192 | 402 | 450 | 852 | <!-- derived: count over all requests -->
| Prefill ms with `prompt_n` > 8,192 | 7,260,865.24 | 3,926,584.16 | 11,187,449.40 | <!-- derived: sum of prompt_ms where prompt_n > 8192 -->
| Share of all prefill, > 8,192 | 48.6% | 37.1% | 43.9% | <!-- derived: ms > 8192 / total prefill ms -->
| Share of agent time, > 8,192 | 9.5% | 5.2% | 7.4% | <!-- derived: ms > 8192 / agent ms -->
| Requests with `prompt_n` > 32,768 | 5 | 4 | 9 | <!-- derived: count over all requests -->
| Prefill ms with `prompt_n` > 32,768 | 213,815.97 | 76,673.99 | 290,489.96 | <!-- derived: sum of prompt_ms where prompt_n > 32768 -->
| Share of all prefill, > 32,768 | 1.4% | 0.7% | 1.1% | <!-- derived: ms > 32768 / total prefill ms -->
| Share of agent time, > 32,768 | 0.3% | 0.1% | 0.2% | <!-- derived: ms > 32768 / agent ms -->

The distribution is heavily skewed: the median request is a few hundred new tokens, while a
small tail above 8,192 carries 43.9% of all prefill time. The tail above 32,768 is nine <!-- derived: 43.9% from the §2 table; 852 / 14,384 = 5.9% -->
requests and 1.1% of prefill. <!-- derived: §2 table; 852 requests = 5.9% of 14,384. -->

## 3. Cache reuse from dsh usage

Cache reuse is `cache_read / (input + cache_read)` over the dsh step usages: `input` is new
prompt tokens and `cache_read` is the dsh `cacheReadTokens`. The server records cannot supply
this because `cache_n` is absent.

| Quantity | S | T | Pooled |
|---|---|---|---|
| Steps | 6,860 | 6,926 | 13,786 | <!-- derived: dsh step_end usages -->
| Input tokens (new) | 9,365,962 | 10,708,546 | 20,074,508 | <!-- derived: sum inputTokens -->
| Cache-read tokens | 177,275,896 | 178,563,366 | 355,839,262 | <!-- derived: sum cacheReadTokens -->
| Cache reuse | 94.98% | 94.34% | 94.66% | <!-- derived: cache_read / (input + cache_read) -->
| Steps where cache_read fell vs the previous step | 313 | 346 | 659 | <!-- derived: consecutive-step comparison within each run -->
| of those, followed a completed compaction (`summary`) | 208 | 224 | 432 | <!-- derived: compaction/summary between the two steps in the session log -->
| of those, followed any compaction `start`/`summary` | 214 | 231 | 445 | <!-- derived: start or summary between steps -->
| of those, followed a `compaction/prune` event | 110 | 129 | 239 | <!-- derived: prune event between steps; 25 also had a summary -->
| of those, followed no compaction/prune event | 0 | 0 | 0 | <!-- derived: no context event between steps -->
| Prefill ms of the falling steps | 5,618,479.93 | 3,040,204.29 | 8,658,684.22 | <!-- derived: prompt_ms of the matched requests -->
| Falling steps matched to a request | 313 | 346 | 659 | <!-- derived: exact (inputTokens,outputTokens) match -->
| Falling-step prefill, share of all prefill | 37.6% | 28.8% | 33.9% | <!-- derived: falling-step prompt_ms / total prompt_ms -->
| Falling-step prefill, share of agent time | 7.4% | 4.0% | 5.7% | <!-- derived: falling-step prompt_ms / agent ms -->

**Matching.** Step usages were matched to requests by exact
`(inputTokens, outputTokens) = (prompt_n, predicted_n)`. All 659 falling steps matched exactly
one request, so the prefill ms are the server's own `prompt_ms` for those requests. The
record's positional `usage` attachment was not used (see Method).

**What the drop count means.** The 659 falls are not independent cache evictions: every one
has a `compaction/*` event between the previous step and the step with the fall. The
decomposition is 407 followed a summary only, 25 followed a summary and a prune, 13 followed
a `start` without a `summary`, and 214 followed a prune only. If "compaction" means the
record's `compaction_events`/`compaction_completed` pair, 432 of 659 falls followed a
completed compaction; if it includes `compaction/prune`, all 659 did. <!-- derived: 407+25+13+214 = 659; 432 = 407+25; 445 = 432+13; 239 = 25+214. -->

Seven session logs carry one more assistant message than the event stream (the run's final
step). Using those 13,793 session steps gives 660 falling steps and 8,666,736.26 ms of <!-- derived: 8,666,736.26 ms = 8,658,684.22 + 8,052.04 from the one extra step -->
falling-step prefill; the difference is one step in virtualizarr T0, where cache_read fell
from 40,587 to 1,914. The table uses the 13,786 event steps so that its step count matches the
run record's `usage_totals`. <!-- derived: §3 session-step check; 660 = 659 + 1; 8,666,736.26 ms. -->

## 4. Generation

A reply here is one finished llama-server request, including the title and final-answer
requests. The record's `kind` classifier is not used for this table because it mislabels the
last requests when `prompt_total` is null; the 16,384-token count below includes 10 requests
the record marks auxiliary. <!-- derived: 12 hits, 10 auxiliary, 2 main. -->

| Quantity | S | T | Pooled |
|---|---|---|---|
| Replies | 7,147 | 7,237 | 14,384 | <!-- derived: all requests -->
| Generated tokens per reply, p50 | 207 | 211 | 209 | <!-- derived: percentile of predicted_n -->
| p90 | 1,579 | 1,619.20 | 1,601 | <!-- derived: percentile of predicted_n -->
| p99 | 5,386.24 | 6,736.84 | 6,066.17 | <!-- derived: percentile of predicted_n -->
| max | 16,384 | 16,384 | 16,384 | <!-- derived: maximum predicted_n; output_cap in configs/harness.toml -->
| Replies at the 16,384-token limit | 4 | 8 | 12 | <!-- derived: count predicted_n == 16384 -->
| Runs affected | 4 | 8 | 12 | <!-- derived: distinct (task, arm, index) with a 16,384 reply -->

The 12 limit replies are one each in 12 runs. Ten are the final answer request (small prompt,
no step usage, classified auxiliary); two are main-step replies with a step usage. All 12
runs have `turn_end_reason` `max-tokens`; 2 of the 12 still resolved after evaluation.
<!-- derived: hit list; 10 auxiliary + 2 main; 2 resolved. -->

**Reasoning versus answer and tool calls.** dsh usage does not separate reasoning tokens: the
only per-step usage fields are input, output, total and cache-read. The session transcript
stream does separate the three block types, and its `dt` arrays time each chunk. The table is
therefore a transcript measure, not a dsh usage field. Chunk counts are 91.3% (S) and 91.7% (T) <!-- derived: chunk coverage of usage outputTokens, by arm -->
of usage output tokens; the `dt` sums cover 97.5% of the matched main-step `predicted_ms`. <!-- derived: dt coverage of matched main-step predicted_ms -->
<!-- derived: coverage = chunks / usage outputTokens; dt / matched predicted_ms. -->

| Quantity | S | T | Pooled |
|---|---|---|---|
| Streamed chunks: reasoning / text / tool-call | 2,640,387 / 202,682 / 646,116 | 2,918,860 / 208,653 / 642,622 | 5,559,247 / 411,335 / 1,288,738 | <!-- derived: session stream block chunk counts -->
| Reasoning share of streamed tokens | 75.7% | 77.4% | 76.6% | <!-- derived: reasoning chunks / all chunks -->
| Reasoning share of streamed generation time | 72.2% | 72.5% | 72.3% | <!-- derived: reasoning dt / all dt -->
| Text share of streamed generation time | 5.5% | 5.0% | 5.2% | <!-- derived: text dt / all dt -->
| Tool-call share of streamed generation time | 22.4% | 22.6% | 22.5% | <!-- derived: tool dt / all dt -->
| Reasoning time / matched main-step `predicted_ms` | 70.4% | 70.6% | 70.5% | <!-- derived: reasoning dt / matched predicted_ms -->
| Reasoning time / agent time | 45.5% | 48.7% | 47.1% | <!-- derived: reasoning dt / agent ms -->
| Text+tool time / matched main-step `predicted_ms` | 27.1% | 26.8% | 27.0% | <!-- derived: (text + tool) dt / matched predicted_ms -->
| Text+tool time / agent time | 17.6% | 18.5% | 18.0% | <!-- derived: (text + tool) dt / agent ms -->

The matched main-step generation time is 101,525,835.50 ms; measured reasoning time is <!-- derived: sum of matched predicted_ms over 13,793 step usages -->
71,569,343 ms, or 61.4% of all generation time (116,469,494.57 ms) when the title, compaction <!-- derived: 71,569,343 / 116,469,494.57 -->
and 10 unstreamed final replies are treated as non-reasoning. That 61.4% is a lower bound on <!-- derived: lower bound: excluded replies have no per-block stream -->
the reasoning share of all generation, not an upper bound, because those excluded replies
have no per-block stream. <!-- derived: 71,569,343 / 116,469,494.57; matched = 101,525,835.50. -->

## 5. Compaction in the measured runs

| Quantity | S | T | Pooled |
|---|---|---|---|
| `compaction_events` min / median / max | 0 / 2 / 9 | 0 / 3 / 10 | 0 / 2 / 10 | <!-- derived: record fields over 86/86/172 runs -->
| `compaction_completed` min / median / max | 0 / 2 / 9 | 0 / 2.5 / 9 | 0 / 2 / 9 | <!-- derived: record fields -->
| Runs with at least one event | 74 (86.0%) | 75 (87.2%) | 149 (86.6%) | <!-- derived: count and share of runs with events > 0 -->
| Runs where events > completed | 7 | 10 | 17 | <!-- derived: count -->
| Total events / completed | 222 / 213 | 241 / 227 | 463 / 440 | <!-- derived: sums -->
| Completed compactions with an identified request | 213 | 227 | 440 | <!-- derived: start→summary interval matched to a request within 10 s -->
| Compaction request prompt ms | 1,306,383.68 | 669,937.90 | 1,976,321.58 | <!-- derived: sum prompt_ms of matched requests -->
| Compaction request generation ms | 6,183,450.01 | 7,004,689.56 | 13,188,139.57 | <!-- derived: sum predicted_ms of matched requests -->
| Compaction request server ms | 7,489,833.69 | 7,674,627.46 | 15,164,461.15 | <!-- derived: prompt_ms + predicted_ms -->
| Compaction share of agent time | 9.8% | 10.1% | 10.0% | <!-- derived: compaction server ms / agent ms -->
| Compaction share of server busy time | 10.5% | 10.8% | 10.7% | <!-- derived: compaction server ms / busy ms -->

All 440 completed compactions have an identified request. The 23 remaining events (9 S, 14 T)
started but never produced a summary, so no compaction request exists to time. Compaction is
about a tenth of agent time and of server busy time, and its generation phase is larger than
its prefill phase. <!-- derived: 463 - 440 = 23; 9 + 14 = 23; 13,188,139.57 / 15,164,461.15. -->

## 6. How the runs ended

Precedence: a resolved run is resolved even if it also hit a limit; otherwise a recorded limit
(time cap, request cap, response limit) precedes patch status; then empty patch, then failing
patch. "Response limit" is an unresolved run whose `turn_end_reason` is `max-tokens` (a reply
hit the 16,384 cap). "Other" is empty. <!-- derived: category rule applied to the 172 records. -->

| Ending | S | T | Pooled |
|---|---|---|---|
| Resolved | 32 | 35 | 67 | <!-- derived: outcome == resolved -->
| Failing patch | 21 | 16 | 37 | <!-- derived: unresolved, non-empty patch, no limit -->
| Empty patch | 6 | 2 | 8 | <!-- derived: unresolved, patch_bytes == 0, no limit -->
| Time cap | 22 | 22 | 44 | <!-- derived: limit_hit == time-cap -->
| Request cap | 3 | 3 | 6 | <!-- derived: limit_hit == request-cap -->
| Response limit | 2 | 8 | 10 | <!-- derived: unresolved, turn_end_reason == max-tokens, no cap -->
| Other | 0 | 0 | 0 | <!-- derived: none left -->
| Total | 86 | 86 | 172 | <!-- derived: sum -->

The 12 replies-at-limit runs are the 10 in "response limit" plus the 2 resolved runs that also
ended on `max-tokens`; the resolved precedence is why the response-limit row is 10, not 12.
<!-- derived: 12 limit runs = 10 unresolved + 2 resolved. -->

### Reconciling the at-cap counts

Three statements are in circulation. The records support the `reports/bench-report.md`
reading exactly.

- `reports/bench-report.md`: 55 of 172 effective runs at the cap, of which 44 time cap, 3
  request cap, and 8 ended another way after 20 minutes.
- `docs/recon/step1-time-breakdown.md`: 22 time-cap hits per arm and 3 request-cap hits per
  arm (6 in total), "the remaining 5 of the 55" re-scored.
- This analysis: at the 20-minute cap, 55 runs = 44 time cap + 3 request cap + 8 no-limit.

The 6 request-cap runs are real, 3 per arm. Only 3 of the 6 reached the 20-minute cap: the
three 45-minute pilot runs newton-physics S1/T0 and omni-us S1. The other three, all
spack-52244 (S0, T0, T1) in the 20-minute arm, stopped at the 200-request cap at 1,111–1,151 s
and are **not** among the 55. The 8 no-limit at-cap runs are all 45-minute pilot runs re-scored
at 20 minutes: nesquena-hermes-webui S0/S1/T1, newton-physics S0, omni-us T1, and
raullenchai-rapid-mlx S0/S1/T0. So 55 = 44 + 3 + 8, not 44 + 6 + 5. The "5" is what is left
after subtracting all 6 request-cap runs from 55; it is an arithmetic consequence of counting
three runs that never reached the cap. The records therefore support the bench report's
44 / 3 / 8 decomposition. <!-- derived: at-cap query below; 6 request-cap runs; 3 at >= 1200 s; 3 spack runs below. -->

Live reading on 2026-12-02 (read-only; no GPU):

```bash
python3 - <<'PY'
import json, glob, collections
recs = [json.load(open(f)) for f in glob.glob('data/bench/runs/milestone/*__*__*__a*.json')]
units = collections.defaultdict(list)
for r in recs:
    units[(r['task'], r['arm'], r['index'])].append(r)
eff = [[a for a in v if a['outcome'] != 'infrastructure-error'][-1] for v in units.values()]
at = [r for r in eff if (1200.0 if r['limit_hit'] == 'time-cap' else r['agent_seconds']) >= 1200]
print('at_cap', len(at), collections.Counter(
    'time-cap' if r['limit_hit'] == 'time-cap' else
    'request-cap' if r['limit_hit'] == 'request-cap' else 'no-limit' for r in at))
print('request-cap total', sum(1 for r in eff if r['limit_hit'] == 'request-cap'))
PY
# at_cap 55 Counter({'time-cap': 44, 'no-limit': 8, 'request-cap': 3})
# request-cap total 6
```

## 7. Pass rate by task creation month (E-018 rule 4)

Created months come from `data/bench/sources/pool-2026.json`; all 43 measured tasks join. The
rate is the run-level resolved rate (resolved runs / runs), not the R9 task-mean rate; it is
descriptive only, with no test and no interval. Each task contributes 2 runs per arm.
<!-- derived: join created_at[:7]; resolved = outcome == 'resolved'; tasks × 2 = runs per arm. -->

| Month | Tasks | S runs | S resolved | S rate | T runs | T resolved | T rate | Pooled runs | Pooled resolved | Pooled rate |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-01 | 6 | 12 | 7 | 58.3% | 12 | 6 | 50.0% | 24 | 13 | 54.2% | <!-- derived: month join and outcome counts -->
| 2026-02 | 10 | 20 | 15 | 75.0% | 20 | 15 | 75.0% | 40 | 30 | 75.0% | <!-- derived: month join and outcome counts -->
| 2026-03 | 8 | 16 | 2 | 12.5% | 16 | 1 | 6.3% | 32 | 3 | 9.4% | <!-- derived: month join and outcome counts -->
| 2026-04 | 13 | 26 | 5 | 19.2% | 26 | 11 | 42.3% | 52 | 16 | 30.8% | <!-- derived: month join and outcome counts -->
| 2026-05 | 6 | 12 | 3 | 25.0% | 12 | 2 | 16.7% | 24 | 5 | 20.8% | <!-- derived: month join and outcome counts -->
| Total | 43 | 86 | 32 | 37.2% | 86 | 35 | 40.7% | 172 | 67 | 39.0% | <!-- derived: sums; run-level rates -->

Observation, not a test: the two oldest months (January–February) resolve 43 of 64 runs
(67.2%) against 24 of 108 (22.2%) for March–May, so older tasks look easier overall, but the <!-- derived: 43/64 and 24/108 from the §7 table -->
month pattern is not monotone (February is 75.0%, January 54.2%, March 9.4%), so the table is <!-- derived: month rates from the §7 table; no test -->
not a clean age gradient. <!-- derived: 43/64 and 24/108 from the table; no test. -->

## 8. Interpretation, not a result

These are upper bounds computed from the tables above. They are not recommendations and they
assume the whole measured component could be removed, which no planned change can achieve.

- **Avoiding cache misses (project Step 2).** At most the prefill time of the likely-miss
  steps: 8,658,684.22 ms, or 5.7% of pooled agent time (S 7.4%, T 4.0%). The avoidable part is <!-- derived: 8,658,684.22 / 151,939,000 = 5.70%; S 7.4%, T 4.0% -->
  smaller than this because a miss step also contains genuinely new tokens. <!-- derived: §3 falling-step prefill / agent time -->
- **Thinking budgets (Step 2b).** At most the reasoning share of generation time. Measured
  reasoning is 47.1% of agent time (S 45.5%, T 48.7%); the measurable main-step generation <!-- derived: reasoning dt / agent ms; S 45.5%, T 48.7% -->
  time is 70.5% reasoning, so if the unstreamed remainder has the same mix the bound is 54.0% <!-- derived: 0.7049 x 0.7666 = 0.540 -->
  of agent time. The directly measured 47.1% is a floor, not the bound. <!-- derived: 0.7049 × 0.7666 = 0.540; §4 -->
- **Less output (Step 3a).** At most the answer and tool-call generation time: 18.0% of agent <!-- derived: (text + tool) dt / agent ms = 18.0% -->
  time from the stream, plus the 10 unstreamed final replies at the 16,384 cap (2,064,660.78 <!-- derived: sum of predicted_ms of the 10 unstreamed 16,384 replies -->
  ms, 1.4% of agent time), for about 19.4%. <!-- derived: §4 text+tool/agent; 2,064,660.78 / 151,939,000; sum -->
- **Faster tool execution (no step planned).** At most the non-server share: 6.6% of agent <!-- derived: non-server seconds / agent seconds; S 6.8%, T 6.3% -->
  time (S 6.8%, T 6.3%). This includes harness overhead, so tool execution alone is less. <!-- derived: §1 non-server share -->

## What cannot be measured from these records

- **Server-side cache reuse.** `prompt_total` and `cache_n` are null for all 14,384 requests;
  only the dsh usage cache-read field supports the cache figures in §3.
- **A dsh reasoning-token count.** dsh usage has no such field. The transcript stream yields
  block chunk counts and chunk times, not usage token counts; the 91.5% chunk coverage means <!-- derived: chunk coverage of usage outputTokens = 91.5% -->
  the token shares are proxies.
- **Compaction request time for the 23 incomplete compactions.** Those events have no summary
  request, so there is nothing to time.
- **A tool-time / harness-overhead split.** The residual in §1 is the only available measure;
  the records do not separate the two.
- **Final-evaluation time.** It runs after `agent_end` and is outside agent time by
  construction.

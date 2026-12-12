# Dev smoke decision point (D32)

<!-- sources: data/bench/analysis/s2-devsmoke-shares.json, data/bench/runs/s2-devsmoke/beever-ai__beever-atlas-102__B__0__a1.json, data/bench/runs/s2-devsmoke/conan-io__conan-19735_interface__B__0__a1.json, data/bench/runs/s2-devsmoke/koxudaxi__datamodel-code-generator-2993__B__0__a1.json, data/bench/runs/s2-devsmoke/koxudaxi__datamodel-code-generator-3071__B__0__a1.json, data/bench/runs/s2-devsmoke/line__line-bot-sdk-python-981_interface__B__0__a1.json, data/bench/runs/s2-devsmoke/oemof__tespy-921__B__0__a1.json, data/bench/runs/s2-devsmoke/pandas-dev__pandas-64104__B__0__a1.json, data/bench/runs/s2-devsmoke/python-wheel-build__fromager-1106__B__0__a1.json, data/bench/runs/s2-devsmoke/sissbruecker__linkding-1291__B__0__a1.json, data/bench/runs/s2-devsmoke/sunpy__sunpy-8548_interface__B__0__a1.json, data/bench/env/step2-sessions/s2-devsmoke-20261211T192645Z-summary.txt, docs/recon/step2/recon.md -->

**Dev smoke, not a result.** The 10 dev tasks ran once each in arm B. These shares decide only whether reasoning control stays the step's tool (D32); nothing here enters a Step 2 result.

The series status at the end of the session, from the newest session summary:

```text
STEP2 s2-devsmoke ESCALATE blocks=10/10 runs=10 excluded=0 counted_hours=0.00 uncounted_hours=19.83 reason=escalate-link
```

The series stays ESCALATE under E-058: this session's link verification comes from the 10 records' per-run samples, 350 counted and all Gen4 x8. `step2 check-record data/bench/runs/s2-devsmoke` reports `records=10 problems=0`.

## The shares line (verbatim)

```text
SHARES reasoning=53.9 output=22.8 cache_miss_prefill=4.5 other_prefill=3.0 compaction=0.0 non_server=15.7 verdict=KEEP
```

## Shares of pooled agent time (D32)

Pooled agent time over the 10 valid runs: 12267.0 s. <!-- derived: data/bench/analysis/s2-devsmoke-shares.json -->

| component | seconds | share of agent time |
|---|---|---|
| reasoning | 6607.8 | 53.9% | <!-- derived: data/bench/analysis/s2-devsmoke-shares.json -->
| output | 2802.8 | 22.8% | <!-- derived: data/bench/analysis/s2-devsmoke-shares.json -->
| cache-miss prefill | 558.0 | 4.5% | <!-- derived: data/bench/analysis/s2-devsmoke-shares.json -->
| other prefill | 368.6 | 3.0% | <!-- derived: data/bench/analysis/s2-devsmoke-shares.json -->
| compaction | 0.0 | 0.0% | <!-- derived: data/bench/analysis/s2-devsmoke-shares.json -->
| non-server | 1929.9 | 15.7% | <!-- derived: data/bench/analysis/s2-devsmoke-shares.json -->

D32's definitions, as the tool implements them:

- **reasoning**: for each main request, the time from the reply's first reasoning delta to its first non-reasoning delta (or to its last delta if there is none);
- **output**: for each main request, `predicted_ms` minus its reasoning time;
- **cache-miss prefill**: `prompt_ms` of main requests whose `cache_n` is smaller than the whole prompt (`prompt_n` + `cache_n`) of the previous main request in the same run;
- **other prefill**: `prompt_ms` of the other main requests;
- **compaction**: `prompt_ms` + `predicted_ms` of compaction requests and any other auxiliary requests (for example titles);
- **non-server**: agent time minus the sum of `prompt_ms` + `predicted_ms` over all requests.

## Dev outcomes, replies at the limit, compaction and cache (descriptive only)

- Dev pass count: 5 of the 10 runs resolved, 5 unresolved.
- Replies at the response limit: one run (pandas-dev__pandas-64104) ended when one reply hit the limit (`turn_end_reason.kind = "max-tokens"`); that final main reply used 16384 reasoning tokens.
- Compaction events: 46 over the 10 runs, 0 to 14 per run. The compaction share is 0.0%: dsh 0.2.1-rc.5 sends no `purpose` field, so the proxy records compaction requests as main requests (T-215 recorded their content marker), and their server time sits in the main-request components rather than the compaction share. <!-- derived: data/bench/runs/s2-devsmoke/*.json, data/bench/analysis/s2-devsmoke-shares.json -->
- Cache reuse: 91.96%, from `cache_n / (prompt_n + cache_n)` over the 10 records (`22017104 / (1924718 + 22017104)`). <!-- derived: data/bench/runs/s2-devsmoke/*.json -->

Sensitivity to the classification gap: with the content markers instead (46 compaction requests, 10 title requests), reasoning would be 40.0% of agent time and compaction 24.2%, so reasoning would still be the largest share and the verdict would not change. <!-- derived: data/bench/transcripts/s2-devsmoke/*.proxy.jsonl.zst content markers, data/bench/analysis/s2-devsmoke-shares.json -->

## Verdict

Reasoning is 53.9% of pooled agent time: at least every other share and at least 15.0% of agent time, so D32's condition holds and the verdict is **KEEP**. Reasoning control stays the step's tool. <!-- derived: data/bench/analysis/s2-devsmoke-shares.json -->
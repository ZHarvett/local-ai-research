# dsh compaction in the 64K window (E-023 rule 1b)

<!-- sources: third_party/node/node_modules/@deepseek-ai/dsh-compaction-basic/README.md, third_party/node/node_modules/@deepseek-ai/dsh-compaction-basic/package.json, configs/harness/dsh.cordis.patch.yml.tmpl, configs/harness.toml, src/smallpc/harness.py, data/bench/runs/smoke/pandas-dev__pandas-64104__S__0__a2.json, data/bench/gpu-ledger.jsonl -->

Package: `@deepseek-ai/dsh-compaction-basic` 0.2.1-rc.5, the version pinned in
`configs/harness.toml`.

## Why the default never fires

README, "Tuning when condensation starts":

> With context window `W`, effective request output cap `O`, and headroom `B`, the default
> trigger is `floor(min(W × 0.8, W − O − B))`, where `B = 65,536` tokens.

With W = 65,536 the default B leaves `W − O − B` negative, so proactive compaction can never
fire. The README's guidance for this case:

> Small-window deployments must configure headroom that fits their capacity; lower
> `thresholdRatio` to compact earlier.

It gives no explicit small-window value or formula, so E-023's fallback (8192) is used and
`thresholdRatio` stays at its default.

## Configuration

Rendered for both arms by `smallpc.harness` from
`configs/harness/dsh.cordis.patch.yml.tmpl`. `@@COMPACTION_HEADROOM@@` is
`COMPACTION_HEADROOM_TOKENS` in `src/smallpc/harness.py`, so the template carries no literal
window-sized number:

```yaml
- id: compaction-basic
  config:
    auto: true
    thresholdRatio: 0.8
    headroomTokens: 8192
```

Resolved trigger with W = 65,536 and O = 16,384 (`[context_policy]` output_cap in
`configs/harness.toml`):

```
floor(min(W * 0.8, W - O - B)) = floor(min(52,428.8, 40,960)) = 40,960
```

40,960 is greater than 0 and at most 45,056 (W − O − 4,096), as E-023 rule 1b requires.
`maxTokens` and the rest of the harness config are unchanged.

## Smoke check

T-122 S5, 2026-11-26, after Zack's "go" on a quiet machine (E-023 rule 2e, as amended by
E-024 rule 4: at least one run must show `compaction_completed >= 1`). The runner used the
first dev task in D12 canonical order, the stock arm at 64K, the 20-minute smoke cap, and
stopped after one run because that run compacted.

| Run | Task | Outcome | agent s | requests | max context tokens | compaction start | compaction summary | max_prompt_eval_ms | turn end |
|---|---|---|---|---|---|---|---|---|---|
| `pandas-dev__pandas-64104__S__0__a2` | pandas-dev__pandas-64104 | unresolved | 450 | 57 | 41007 | 1 | 1 | 37948.0 | completed |

- Per-slot context: 65,536 tokens (4 slots), from `/props`.
- No TRANSPORT ending: the dsh event stream ends in `{"kind": "completed"}` and the events
  log contains no TRANSPORT line.
- The session log was copied out of the container before teardown and decoded on the host
  (E-024 rule 1). The decoded JSONL holds `compaction/start` 1, `compaction/summary` 1 and
  `compaction/end` 1; `compaction_events` equals `compaction_completed`, so E-024 rule 4's
  escalation condition does not arise.
- The run is attempt 2 because T-108's stock attempt 1 already sits in the same smoke
  directory; the gate counts runs, and this was the only run.
- GPU time: ledger id `9b8cbc64e2cc42fbb694a21817f44598`, 480 s, campaign `smoke` — 0.13 GPU <!-- derived: data/bench/gpu-ledger.jsonl end line 480 s / 3600 -->
  hours, inside the 2-GPU-hour limit.
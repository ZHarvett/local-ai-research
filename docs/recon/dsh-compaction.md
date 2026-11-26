# dsh compaction in the 64K window (E-023 rule 1b)

<!-- sources: third_party/node/node_modules/@deepseek-ai/dsh-compaction-basic/README.md, third_party/node/node_modules/@deepseek-ai/dsh-compaction-basic/package.json, configs/harness/dsh.cordis.patch.yml.tmpl, configs/harness.toml, src/smallpc/harness.py -->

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

To be recorded by S5 of T-122: dev tasks only, stock arm at 64K, D12 canonical order, at most
3 runs or 2 GPU hours; must show at least one compaction event, no TRANSPORT ending and a
`max_prompt_eval_ms` value.
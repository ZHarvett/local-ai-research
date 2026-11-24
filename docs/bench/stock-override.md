# Stock bench copy — override check (D10)

<!-- sources: docs/recon/T-101.md, docs/recon/bench-commands.env, configs/server/stock-64k.toml, configs/bench/server/stock-64k.toml -->

D10 requires every benchmark conversation to have 65,536 tokens of context per slot.
`configs/bench/server/stock-64k.toml` is a copy of Step 0's `configs/server/stock-64k.toml`;
exactly one setting may be added to the copy — the parallel slot count 1 in the field
`PARALLEL_FIELD` names — if the stock per-slot context is below 65,536 or unknown.

setting_added: no

A28 (docs/recon/T-101.md) measured stock-64k on b12208:

- `total_slots = 4`, `default_generation_settings.n_ctx = 65536`
  (data/harness/smoke-dsh-20261108T184729Z/props.json; stock argv confirmed by
  data/logs/smoke-dsh-20261108T184731Z/argv.txt).
- `n_parallel is set to auto, using n_parallel = 4 and kv_unified = true`;
  `n_slots = 4, n_ctx_slot = 65536, kv_unified = 'true'` (server-slots.txt, same directory).
- Stage 4 run 2 confirms every instance: `props.total_slots = 4`,
  `props.n_ctx_per_slot = 65536` (data/raw/stage4-run2/cells/stock-64K-22dc1178.json).

With `kv_unified = true` each slot can use the full 65,536-token context, so stock already
gives 65,536 tokens per slot. `STOCK_PER_SLOT_CTX='65536'` in docs/recon/bench-commands.env
is a number not below 65536, so under D10 the copy stays byte-identical and no `-np 1`
addition is made. `PARALLEL_FIELD='parallel'` (mapped to `-np` by src/smallpc/render.py:56)
is recorded here for completeness; no override is needed.

```text
$ diff -u configs/server/stock-64k.toml configs/bench/server/stock-64k.toml
(no output: the files are byte-identical)
```

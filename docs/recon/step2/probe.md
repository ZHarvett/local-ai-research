# Tuning probe on the pinned build (T-216)

T-216 ran the six tuning knobs of the card in their stated order, then the MTP output checks,
then the expert-cache headroom re-check with the chosen MTP setting. Everything ran on the
pinned llama.cpp b13085 and the C2 model (`configs/bench/step2/model.toml`), at a full 64K
context and one slot. The final configuration is
`configs/bench/step2/server/qwen4-64k.toml`.

<!-- sources: configs/bench/step2/probe-plan.toml, configs/bench/step2/model.toml, configs/bench/step2/server/qwen4-64k.toml, data/bench/probe/step2/probe-20261211T102300Z/probe.json, data/bench/probe/step2/probe-20261211T102300Z/ple_placement-build-default.json, data/bench/probe/step2/probe-20261211T102300Z/ple_placement-cpu-ot.json, data/bench/probe/step2/probe-20261211T102300Z/ple_placement-lazy-on.json, data/bench/probe/step2/probe-20261211T102300Z/ple_placement-lazy-auto.json, data/bench/probe/step2/probe-20261211T102300Z/ple_placement-lazy-off.json, data/bench/probe/step2/probe-20261211T102300Z/kv_cache-f16.json, data/bench/probe/step2/probe-20261211T102300Z/kv_cache-q8_0.json, data/bench/probe/step2/probe-20261211T102300Z/expert_cache-1024.json, data/bench/probe/step2/probe-20261211T102300Z/expert_cache-6656.json, data/bench/probe/step2/probe-20261211T102300Z/expert_cache-7936.json, data/bench/probe/step2/probe-20261211T102300Z/expert_cache-8192.json, data/bench/probe/step2/probe-20261211T102300Z/expert_cache-8448.json, data/bench/probe/step2/probe-20261211T102300Z/expert_cache-8704.json, data/bench/probe/step2/probe-20261211T102300Z/expert_cache-9472.json, data/bench/probe/step2/probe-20261211T102300Z/expert_cache-12288.json, data/bench/probe/step2/probe-20261211T102300Z/expert_cache-recheck-8448.json, data/bench/probe/step2/probe-20261211T102300Z/batch_ubatch-4096-4096.json, data/bench/probe/step2/probe-20261211T102300Z/batch_ubatch-2048-2048.json, data/bench/probe/step2/probe-20261211T102300Z/batch_ubatch-4096-1024.json, data/bench/probe/step2/probe-20261211T102300Z/flash_attn-on.json, data/bench/probe/step2/probe-20261211T102300Z/cache_ram-2048.json, data/bench/probe/step2/probe-20261211T102300Z/cache_ram-4096.json, data/bench/probe/step2/probe-20261211T102300Z/cache_ram-8192.json, data/bench/probe/step2/expert-cache-only-plan.toml, data/bench/probe/step2/mtp-off-config.toml, data/bench/probe/step2/mtp-depth-1.toml, data/bench/probe/step2/mtp-depth-2.toml, data/bench/probe/step2/mtp-depth-3.toml, data/bench/probe/step2/probe-20261211T113411Z/probe.json, data/bench/probe/step2/probe-20261211T113411Z/expert_cache-1024.json, data/bench/probe/step2/probe-20261211T113411Z/expert_cache-6656.json, data/bench/probe/step2/probe-20261211T113411Z/expert_cache-9472.json, data/bench/probe/step2/probe-20261211T113411Z/expert_cache-10240.json, data/bench/probe/step2/probe-20261211T113411Z/expert_cache-10496.json, data/bench/probe/step2/probe-20261211T113411Z/expert_cache-11008.json, data/bench/probe/step2/probe-20261211T113411Z/expert_cache-12288.json, data/bench/probe/step2/probe-20261211T113411Z/expert_cache-recheck-10240.json, data/bench/probe/step2/mtp-20261211T111956Z/mtp-check.json, data/bench/probe/step2/mtp-20261211T112432Z/mtp-check.json, data/bench/probe/step2/mtp-20261211T112900Z/mtp-check.json, data/bench/probe/step2/s2-mtp-summary.txt, data/bench/probe/step2/speed-20261211T112159Z/speed.json, data/bench/probe/step2/speed-20261211T112630Z/speed.json, data/bench/probe/step2/speed-20261211T113100Z/speed.json, data/logs/jobs/t216-probe-s1-20261211T102300Z/job.log, data/logs/jobs/t216-s2-mtp-20261211T111956Z/job.log, data/logs/jobs/t216-s2-recheck-20261211T113411Z/job.log, data/logs/probe-expert_cache-recheck-10240-20261211T114508Z-750345318/server.log, data/bench/gpu-ledger-step2.jsonl, docs/bench/step2/probe-tools.md -->

## S1: the six knobs, in card order

Each knob was applied on top of the choices already made, so every candidate below was measured
with the earlier winners in force. `step2 probe --plan configs/bench/step2/probe-plan.toml
--kind probe --out /tmp/s2-probe.toml` ran detached as job
`t216-probe-s1-20261211T102300Z` (exit 0). The probe result lines, verbatim:

```text
PROBE ple_placement chosen=lazy-on
PROBE kv_cache chosen=f16
PROBE expert_cache chosen=8448
PROBE batch_ubatch chosen=4096/4096
PROBE flash_attn chosen=on
PROBE cache_ram chosen=4096
```

Every candidate is listed; decode and prefill are llama-server `timings` on the R32 speed-gate
prompt (prefill with about 8,192 new tokens at about 24K depth), VRAM is the `nvidia-smi` peak
and minimum free at a full 64K context, and the paging columns are measured while the two dev
tasks' suites run.

### Per-layer embedding placement (metric: decode in the paging check)

```text
candidate        decode t/s  prefill t/s  peak VRAM  min free  paging decode  swap growth  major faults  outcome
build-default    89.48       2099.71      14700      1611      104.22         106.89       14            ok
cpu-ot           91.38       2068.12      14700      1611      107.24         139.38       889           ok
lazy-on          89.33       2078.94      14700      1611      115.16         69.18        0             ok
lazy-auto        95.89       2104.75      14700      1611      109.85         18.07        7             ok
lazy-off         82.48       2104.05      14700      1611      99.83          1.04         3312          ok
```

Choice `lazy-on`. Rule: highest decode speed in the paging check; 115.16 t/s beats the next
candidate by more than the 2% tie band. The `-ot` CPU placement of
`model.toml`'s `per_layer_token_embd.weight` is part of every lazy candidate; the flag is the
pinned build's `--lazy-mode` (env `LLAMA_ARG_LAZY_MODE`).

### KV cache type (metric: decode speed at 32K depth)

```text
candidate  decode t/s  prefill t/s  peak VRAM  min free  paging decode  swap growth  major faults  outcome
f16        89.07       2090.59      14700      1611      108.82         1.27         7             ok
q8_0       87.38       2088.84      14024      2287      113.00         0.54         7             ok
```

Choice `f16`. Rule: highest decode speed at 32K depth; the two are inside the 2% tie band, so
the tie goes to the candidate closer to llama-server's default, `f16`.

### Expert cache (rule: largest 256 MiB step that leaves at least 512 MiB free at 64K)

```text
candidate      decode t/s  prefill t/s  peak VRAM  min free  paging decode  swap growth  major faults  outcome
1024           45.30       1796.93      8296       8015      49.76          0.41         7             ok
6656           93.28       2071.55      13934      2377      109.99         0.00         0             ok
7936           93.87       2091.03      15212      1099      115.99         0.25         0             ok
8192           89.83       2103.67      15472      839       110.62         0.00         4             ok
8448           89.23       2117.29      15724      587       112.60         1.05         0             ok
8704           -            -            -          -         -              -            -             did not start
9472           -            -            -          -         -              -            -             failed to start
12288          -            -            -          -         -              -            -             failed to start
recheck-8448   91.36       2127.65      15724      587       115.49         6.88         3             ok
```

Choice `8448` at this stage. Rule: the largest value on the 256 MiB grid that leaves at least
512 MiB free at a full 64K context. 8448 leaves 587 MiB free; the next step, 8704, did not stay
up. The scan measured 1024, 6656, 7936, 8192, 8448 and the failures above, and re-measured the
winner once (`recheck-8448`, its own run directory). This value was superseded in S2 by the
MTP-off re-check below.

### Batch and ubatch (metric: prefill speed)

```text
candidate   decode t/s  prefill t/s  peak VRAM  min free  paging decode  swap growth  major faults  outcome
4096/4096   88.31       2104.36      15724      587       112.91         0.91         0             ok
2048/2048   89.84       1702.74      14140      2171      109.42         21.63        0             ok
4096/1024   92.72       1262.02      13456      2855      115.01         4.59         0             ok
```

Choice `4096/4096`. Rule: highest prefill speed; 2104.36 t/s beats both alternatives by more
than the 2% tie band.

### Flash attention (rule: start; off only if on fails)

```text
candidate  decode t/s  prefill t/s  peak VRAM  min free  paging decode  swap growth  major faults  outcome
on         90.76       2089.83      15724      587       109.39         0.86         0             ok
```

Choice `on`. The on candidate started and was healthy, so the off candidate was not tried, as
the plan directs.

### Cache-ram (rule: largest paging decode within 2% of the best, swap growth at most 256 MiB)

```text
candidate  decode t/s  prefill t/s  peak VRAM  min free  paging decode  swap growth  major faults  outcome
2048       90.54       2129.43      15724      587       111.43         0.46         0             ok
4096       89.80       2086.04      15724      587       114.19         0.04         0             ok
8192       94.04       2122.22      15724      587       105.16         0.00         0             ok
```

Choice `4096`. Rule: the best paging decode is 4096's; 2048's and 8192's are more than 2% below
it, and every candidate's swap growth is well under 256 MiB. The decode column is not the
deciding metric for this knob.

## S2: MTP last, then the expert-cache re-check with the chosen setting

Only the built-in MTP head was tried: E-050 keeps one model file and removed the separate Q8_0
head, so the card's "if D21 included it" condition does not apply. Each depth ran
`step2 mtp-check` (MTP on against MTP off, the 20 fixed prompts) and a `step2 speed` run at 32K
depth, detached as job `t216-s2-mtp-20261211T111956Z` (exit 0). The result lines, verbatim:

```text
MTP-CHECK depth=1 head=builtin identical=1/20 divergences_ok=no verdict=FAIL
SPEED median_tps=108.1 n=5
MTP-CHECK depth=2 head=builtin identical=1/20 divergences_ok=no verdict=FAIL
SPEED median_tps=109.6 n=5
MTP-CHECK depth=3 head=builtin identical=0/20 divergences_ok=no verdict=FAIL
SPEED median_tps=102.3 n=5
```

The MTP table (`identical` is the number of the 20 token streams equal to MTP off; the last
column is how many of the differing streams first diverge before token index 32, from the raw
`mtp-check.json`):

```text
depth  head     identical  divergences_ok  verdict  SPEED median t/s  differing streams  first divergence before index 32
1      builtin  1/20       no              FAIL     108.1             19                 12
2      builtin  1/20       no              FAIL     109.6             19                 10
3      builtin  0/20       no              FAIL     102.3             20                 8
```

R33 requires at least 18 of 20 identical streams and every divergence after its 32nd token on
a near-tie below 0.5 nats. No depth passes even the identity count, and the divergences that do
occur are early. Rule: the fastest candidate R33 allows; none is allowed, so the choice is MTP
off (`spec_type = "none"`). No depth-2 or depth-3 soak and no dev-task runs were made, because
the card runs them only for depth-2/3 candidates that pass the output check. There are therefore
no SOAK result lines for this task.

### Expert-cache headroom with MTP off

The S1 expert cache was chosen with the base config's MTP setting. S2 re-ran the expert-cache
scan at full 64K with the chosen MTP setting by starting `step2 probe` on a config that already
carries `spec_type = "none"` and a reduced plan holding only the expert cache
(`data/bench/probe/step2/expert-cache-only-plan.toml`). Job
`t216-s2-recheck-20261211T113411Z` exited 0. Its result line, verbatim:

```text
PROBE expert_cache chosen=10240
```

```text
candidate        decode t/s  prefill t/s  peak VRAM  min free  paging decode  swap growth  major faults  outcome
1024             44.42       1906.15      6480       9831      48.97          24.99        3             ok
6656             76.86       2228.56      12116      4195      89.39          13.13        0             ok
9472             77.08       2269.50      14924      1387      89.65          0.10         0             ok
10240            77.01       2252.53      15704      607       89.65          0.00         0             ok
10496            -            -            -          -         -              -            -             did not start
11008            -            -            -          -         -              -            -             failed to start
12288            -            -            -          -         -              -            -             failed to start
recheck-10240    76.43       2242.27      15704      607       88.78          0.00         0             ok
```

Choice `10240`. Rule: the largest 256 MiB step that leaves at least 512 MiB free at a full 64K
context with MTP off. 10240 leaves 607 MiB free; 10496 did not stay up. The final
`qwen4-64k.toml` carries 10240, not S1's 8448.

## Final configuration and its per-turn speeds

`configs/bench/step2/server/qwen4-64k.toml` carries: 64K context, one slot, CPU experts with a
10240 MiB VRAM expert cache, batch and ubatch 4096, f16 K/V, flash attention on, cache-ram 4096,
PLE tensors on the CPU with lazy mode on, MTP off, and D21's thinking-mode sampling. It sets no
reasoning budget (the server default -1 applies), and the file contains no reasoning-budget key.

The final configuration's measurement is the recheck's `recheck-10240` candidate. A turn's two
halves, plus the paging window and the rate the health check's WARNING rule reads:

```text
final configuration: configs/bench/step2/server/qwen4-64k.toml (MTP off)
decode (R32 speed-gate prompt, generation half of a turn):        76.43046356424924 t/s
prefill (12,265 new tokens at 21,600 cached, prompt half of a turn): 2242.266420373856 t/s
decode in the paging check (32K depth):                           88.77611293440005 t/s
peak VRAM at 64K: 15704 MiB; minimum free VRAM: 607 MiB
swap growth: 0.0 MiB; major page faults: 0
paging request duration (server.log task 300, total time): 1553.46 ms
majflt rate = 0.0 /s
```

<!-- derived: 0 major faults over the 1553.46 ms paging request; 0 / 1.55346 s = 0.0 faults/s -->

The health check compares a run's 5-minute major-fault rate with the last `majflt rate` value
above and warns when the run is above 10 times it. The recorded rate is zero, so on this
configuration any major fault in the 5-minute window is above 10 times the recorded rate.

## GPU time

The probe ledger at the end of S2:

```text
KIND probe hours=1.40 cap=6.00
```

The two probe jobs (S1 plus the recheck) and the MTP job are inside the 6-hour cap. The three
detached jobs exited 0, and no llama-server process was left running.

## MTP diagnosis (T-240)

T-240 diagnosed the failed MTP output check with four fresh-server comparisons and applied
E-055's fixed classification rules: the verdict is BUG. The built-in MTP head at depth 1 changes
the greedy token stream, so the final setting stays MTP off (`spec_type = "none"`; depths 2 and
3 were not tried). The evidence and the classification are in
`docs/recon/step2/mtp-diagnosis.md`; the read-only upstream search and the unfiled issue draft
are in `docs/upstream/llamacpp-mtp-qwen4-output.md`.

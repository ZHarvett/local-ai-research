# Speed gate (T-217)

<!-- sources: docs/recon/step2/speed-prompt.json, configs/bench/step2/server/qwen4-64k.toml, data/bench/probe/step2/speed-20261211T120349Z/speed.json, data/bench/probe/step2/speed-20261211T120349Z/configs/speed.toml, data/logs/jobs/t217-speed-20261211T120349Z/job.log, data/logs/probe-speed-20261211T120349Z-804492681/server.log, data/logs/probe-speed-20261211T120349Z-804492681/argv.txt, data/logs/probe-speed-20261211T120349Z-804492681/stop-status.json, data/bench/gpu-ledger-step2.jsonl, docs/recon/step2/probe.md -->

R32's gate measurement on T-216's final configuration:
`configs/bench/step2/server/qwen4-64k.toml` (64K context, one slot, the 10240 MiB expert
cache, MTP off, D21 sampling). It ran detached as job `t217-speed-20261211T120349Z` (exit 0).
The command and its result line, verbatim:

```text
step2 speed --server-config configs/bench/step2/server/qwen4-64k.toml --prompt docs/recon/step2/speed-prompt.json --repeats 5 --kind gate
SPEED median_tps=87.0 n=5
```

One warm-up request, then five requests, each the fixed prompt in
`docs/recon/step2/speed-prompt.json`, reasoning effort high, D21 sampling, max_tokens 1024 and
`cache_prompt: false` in each request, as R32 states. The five speeds
(`timings.predicted_per_second`, raw values from
`data/bench/probe/step2/speed-20261211T120349Z/speed.json`):

```text
request  predicted_per_second
1        86.65671286268545
2        86.90454669636995
3        87.06754960935352
4        86.97535179744384
5        87.024561342618

median   86.97535179744384
```

The configuration file's SHA-256 (the committed file measured, and the prepared copy the tool
wrote, which differs only by the trailing newline):

```text
2feb84f993d00d2ebfac9b960ebc186410ecc1360fb3c6369b4002536a14458d  configs/bench/step2/server/qwen4-64k.toml
e2816add6167e6c6581aca8441cfcffbd11f1f2e55721fed49200dba74a280d4  data/bench/probe/step2/speed-20261211T120349Z/configs/speed.toml
```

The server ran on the pinned b13085 with the C2 main file, started at 12:03:49Z and stopped by
SIGINT at 12:06:24Z with exit code 0; no llama-server process or port 8080 listener remained.
The gate ledger pair records 154.257092 s (reserve 12 minutes) against the gate cap:

```text
KIND gate hours=0.04 cap=1.00
```

The median is above the gate's 60 tokens-per-second continue threshold, so the gate continues.

Result: speed CONTINUE
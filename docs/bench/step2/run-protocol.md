# Step 2 run protocol (T-209)

<!-- sources: src/smallbench/step2/run.py, src/smallbench/step2/preflight.py, src/smallbench/step2/proxy.py, src/smallbench/step2/server.py, src/smallbench/step2/record.py, src/smallbench/ledger.py, configs/bench/step2/arms.toml, configs/bench/step2/limits.toml, configs/bench/step2/budget.toml, configs/bench/step2/server/qwen4-64k.toml, configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl, configs/harness/dsh.cordis.patch.yml.tmpl, configs/harness.toml, docs/recon/step2/first-light.md, docs/bench/step2/render-ignore-keys.txt -->

## One attempt

`smallbench step2 run-unit --campaign C --task T --arm B|E --index K --kind KIND` runs one
attempt (arms file: `configs/bench/step2/arms.toml`, limits: `configs/bench/step2/limits.toml`).

1. The shared pre-flight (`src/smallbench/step2/preflight.py`): the E-019 idle link check, the
   E-022 storage gate, a leftover run-directory refusal, the GPU lock, the D35 GPU-busy flag
   (written with a 20-minute expiry, written again at the end), and a wait of up to 10 minutes
   for a running Tier B job container (`label=smallbench.tierb-job`); a container still running
   after that refuses the attempt. Every Step 2 GPU tool uses this function.
2. An uncounted kind starts only if `kinds` for that kind plus its reservation is within its
   D26 cap (`configs/bench/step2/budget.toml`); otherwise the attempt stops with ESCALATE.
3. The image is loaded through the image manager.
4. The ledger start line is written and fsynced with the D26 kind and the reservation
   `cap_minutes + overhead_minutes` (`data/bench/gpu-ledger-step2.jsonl`).
5. A fresh llama-server is started through `scripts/launch-server-step2.sh` with the D14
   watchdog armed for cap + O. Its log directory is
   `data/logs/step2-<campaign>__<task>__<arm>__<k>__a<n>/`; the campaign keeps two campaigns'
   attempts apart, and a launch refuses when that directory already exists. Logs written
   before T-234 keep the old `data/logs/step2-<task>__<arm>__<k>__a<n>/` name, and the health
   check and other readers fall back to it when the campaign-named directory does not exist.
   The server TOML is `configs/bench/step2/server/qwen4-64k.toml`;
   the Step 2-only keys (`override_tensor`, `lazy_mode`, `jinja`, `[sampling]`) are rendered
   into llama-server's documented `LLAMA_ARG_*` environment by `src/smallbench/step2/server.py`,
   because Step 0's strict renderer has no fields for them (the T-228 first-light deviation).
6. `/props` must report one slot with 65,536 tokens; otherwise the attempt stops with ESCALATE.
7. A fresh effortctl proxy is started on port `server port + 1` (explicit; 8081 with the
   provisional 8080 server port) with the arm's mode and policy and the arms file's flags. Its
   `/effortctl/health` must answer before the agent starts.
8. The container's unix-socket bridge and the dsh template target the **proxy** port, so the
   agent never reaches llama-server directly.
9. The dsh agent runs to the agent-time cap or the 200-request cap. After it ends and before
   the server stops, each reply's reasoning text (from the proxy log) is sent to the server's
   `/tokenize` for the R22 reasoning token count.
10. The proxy is stopped first, then the server, then the ledger end line is written. The
    evaluation runs in a fresh container, and the proxy log is compressed with
    `zstd --long=27` into `data/bench/transcripts/<campaign>/` (gitignored).
11. One record file per attempt, `data/bench/runs/<campaign>/<task>__<arm>__<k>__a<n>.json`,
    never overwritten. `smallbench step2 check-record DIR` checks every record against the
    Step 2 schema.

## Record fields (R22)

Per attempt: campaign, task, arm (B/E), index, attempt, block position, cap and overhead,
timestamps, agent seconds, outcome and infrastructure kind, limit hit, proxy mode, policy path
and SHA-256, the arms flags in force, MTP setting, model and server SHA-256s, the chat
template's SHA-256 from `/props`, server start-to-healthy seconds, the requests list, dsh's own
per-step usage events (a separate list, never attached to requests), request totals, maximum
context, turn-end reason, compaction counts, props, telemetry (including minimum free VRAM),
mean and 95th-percentile CPU use outside the run, link samples, commit, executor model, patch
SHA-256 and bytes, proxy log SHA-256, ledger id and kind, server seconds, image id, dsh exit
code, evaluation report, run directory and the recording time.

Per request, paired only by its proxy `request_id`, never by order: request id, path, request
kind (main/compaction/other), turn class, the server's `timings` (prompt_n, cache_n,
predicted_n, prompt_ms, predicted_ms), the OpenAI-style `usage`, the effort and budget fields
as sent upstream, the three delta times of D31, the HTTP status and its R27 class, and the
reasoning token count.

R27 upstream classes: a connection failure or 5xx is `infrastructure`; a 400 naming a reasoning
or template field on a main or compaction request is `configuration_error`; a 400 naming the
context limit is `context_overflow`; any other 4xx is `other_error`; a 2xx is `ok`.

## dsh template difference from Step 0

Only the reasoning setting and the comments differ; the endpoint placeholders are Step 0's and
are rendered with the proxy's host and port. A51 found dsh sends no sampling fields by default,
so D21's temperature, top_p, top_k, min_p, presence and repetition penalties stay server
defaults; the `--strip-sampling` flag exists for D23's fallback and is off.

```diff
--- configs/harness/dsh.cordis.patch.yml.tmpl
+++ configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl
@@
-        apiKeyEnv: DSH_LOCAL_API_KEY
+        apiKeyEnv: DSH_LOCAL_API_KEY
+        reasoning: high
         models:
           - id: "@@MODEL_ID@@"
             name: "@@MODEL_ID@@"
             contextWindow: @@CONTEXT@@
             maxTokens: @@OUTPUT@@
+            reasoningEfforts:
+              low: low
+              high: high
+              xhigh: xhigh
```

The comment block at the top of the file also differs. `reasoningEfforts` adds pi-ai's
`thinkingLevelMap` and `reasoning: high` sets the profile's default level, so dsh sends
`reasoning_effort: high` on every main and compaction request (A51's mechanism); the valid
levels are the template's `low`, `high` and `xhigh` (`/props`' `reasoning_effort_levels`).

## Render check

`smallbench step2 render-check` renders the milestone report into a fresh `/tmp` directory and
compares it with `data/bench/analysis/milestone.json`. The only key that differs is
`generated_utc` (a time of rendering), listed in `docs/bench/step2/render-ignore-keys.txt`;
the command prints `RENDER-CHECK identical ignored=<n>` and exits 0, or
`RENDER-CHECK different <dotted paths>` and exits 1. Every later card that changes a Step 1
file runs it.

## Configs

- `arms.toml`: D35's schema; both arms use the same server config and harness, and the proxy's
  mode is the only difference. `E` has no policy yet (T-218 writes it).
- `limits.toml`: run, cap and watchdog limits only; each provisional value names the card that
  sets it.
- `budget.toml`: the counted kinds (pilot, milestone, tierb; 80.0-hour hard cap, 65.0 soft
  target, 20.0 pilot maximum) and the D26 uncounted caps.
- `server/qwen4-64k.toml`: provisional values throughout (T-216 selects; T-214 fills the
  binary and model on pin day). The expert cache starts at T-228's first-light 7,424 MiB, which
  is the value that survived the 32K workload with `-ot` disabling `--fit`.
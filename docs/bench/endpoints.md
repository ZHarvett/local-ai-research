# Any OpenAI-compatible endpoint (T-109, decision D20)

<!-- sources: src/smallbench/endpoint/config.py, src/smallbench/endpoint/bridge.py, src/smallbench/endpoint/run.py, src/smallbench/commands/run.py, src/smallbench/run/harbor.py, src/smallbench/run/unit.py, configs/bench/endpoints/example.toml, configs/bench/limits.toml, configs/harness/dsh.cordis.patch.yml.tmpl, tests/bench/stub_openai.py, tests/bench/test_endpoint.py, docs/bench/run-record.md, docs/bench/dsh-agent.md -->

Recorded 2026-11-24. Executor: see docs/recon/executor-model.txt (D18).

`smallbench run unit --endpoint FILE` runs one task against an OpenAI-compatible
chat-completions endpoint instead of a locally started llama-server. It is an integration
feature, not a benchmark arm: campaigns accept only the arms of configs/bench/arms.toml and
`run unit --endpoint` refuses `--campaign milestone` (exit 2). No campaign code path takes an
endpoint file, so every measured S and T run still goes through R11.

## The TOML

configs/bench/endpoints/example.toml is the template. The four named keys (D20):

| Key | Meaning |
|---|---|
| base_url | the OpenAI-compatible base, usually ending in `/v1`; http or https |
| model | the model id the rendered dsh config tells the agent to use |
| api_key_env | the **name** of the environment variable holding the key; the key itself is never in the file |
| context_tokens | the harness `contextWindow`; no `/props` is read, so this is the only context source |

Optional `[llama_server] config = "..."` names a server TOML that smallbench starts and stops
itself. With that table the attempt is exactly a T-108 run (docs/bench/run-record.md): the GPU
lock, the ledger, `/props` per-slot 65536, the watchdog, telemetry, link sampling and the
server-log timings all apply, and the four keys above are not used. Without it none of those
apply, and the rest of this document describes the run.

## What runs, and what does not

Reused unchanged from T-108: the image through the image manager (D16, R17 retries), the
Harbor nop trial with the spike's no-network overlay and R11 mounts, the pinned dsh headless
invocation with the D14 agent-time cap (`timeout --signal=INT --kill-after=30`), the request
cap (200 completion requests, configs/bench/limits.toml), the fresh-container R8 evaluation,
the record schema and the append-only attempt files.

Not used, because smallbench starts no server (D20): llama-server and its `timings`, the GPU
lock, the ledger (no start or end line is written), `/props`, the D14 server watchdog, the
telemetry sampler, R12 link sampling, and the E-019 idle-link and frozen-identity gates. The
record's `props`, `ledger_id` and `run_dir` are null and `telemetry.samples` is 0.

The request cap is counted from the bridge's finished requests instead of the server log; the
agent-time cap is the same `timeout` on dsh, so a run that hits either limit is unresolved
(R8) with `limit_hit` set.

## The endpoint bridge

The container half is the T-106 mechanism unchanged (docs/bench/dsh-agent.md): the attempt's
unix socket under /tmp/local-ai-research-bridge/, `netbridge.py` in the container, loopback
only, and the Step 0 dsh template's `http://127.0.0.1:<port>/v1` with the dummy
`DSH_LOCAL_API_KEY`. The host half is `smallbench.endpoint.bridge.EndpointBridge` instead of
`netbridge.serve_unix_to_tcp`: it speaks HTTP, so it can

- inject `Authorization: Bearer <key from api_key_env>` host-side. The real key never enters
  the container, the record, the transcript or any log (R19); the container only ever sends
  the dummy key, which the bridge replaces;
- talk http **or https** to the endpoint (`http.client`, certificate verification against the
  endpoint's own hostname). TLS ends at the bridge, so the unchanged template's plain-http
  loopback URL needs no modification;
- stream the reply back as it arrives (an SSE stream is forwarded chunk by chunk, not
  buffered), and answer the container setup's `GET /health` itself — that check proves the
  bridge path, not the endpoint's health;
- record one entry per finished request: the response's `usage` fields verbatim, the HTTP
  status, whether the request asked for streaming, the model, the upstream path, any bridge
  error, and the wall time it measured.

`base_url` may or may not end in `/v1`: the container's `/v1/...` path is mapped onto it
without doubling the prefix.

## What the record shows

The record is schema 1 (docs/bench/run-record.md) with these differences, all checked by
`run check-record`:

| Field | Endpoint run |
|---|---|
| requests | one entry per finished bridge request, in arrival order, classified main/auxiliary by the same dsh rule (the k-th largest prompts are the main steps). `prompt_total` = the response's `prompt_tokens`, `cache_n` = `prompt_tokens_details.cached_tokens`, `prompt_n` = the difference, `predicted_n` = `completion_tokens`, `time_ms` = the bridge's measured wall time. `prompt_ms` and `predicted_ms` are null: an OpenAI-compatible endpoint reports no prefill/generation split, and D20 forbids substituting llama-server timings |
| usage_totals | summed from the responses' `usage` fields (D20), not from the dsh `step_end` events: `input_tokens` = new (uncached) prompt tokens, `output_tokens` = completion tokens, `cache_read_tokens` = cached tokens, `steps` = responses that carried usage |
| max_context_tokens, turn_end_reason | still from the dsh event stream (fallback: the largest `prompt_total`) |
| timestamps | `server_start` and `server_ready` are the same instant: the moment the bridge was handed to the container trial. There is no server startup phase, so the two fields mark one event; `container_ready`, `agent_start`, `agent_end` and `evaluation_end` mean exactly what R11 says |
| server_seconds | the bridge's lifetime (hand-over to teardown), not a server's |
| cap_minutes, overhead_minutes | the cap used and the configured O; O reserves nothing here, since there is no server watchdog |
| endpoint | the TOML's base_url, model, api_key_env and context_tokens — never the key |

Transcripts, patches and dsh debug logs go to data/bench/transcripts/<campaign>/ exactly as in
T-108 (gitignored, D17); the record under data/bench/runs/<campaign>/ is public.

## The tested interface

Support is claimed for the interface the stub tests exercise, not for every provider's
dialect. tests/bench/stub_openai.py is a standard-library OpenAI-compatible server that speaks
what dsh uses:

- `POST /v1/chat/completions`, non-streaming (one JSON body with `choices[0].message` and
  `usage`) and streaming (`text/event-stream` deltas, a `finish_reason` chunk, a final `usage`
  chunk, `data: [DONE]`), chosen by the request's own `stream` flag;
- tool calls in the form dsh uses: an OpenAI `tool_calls` array whose function name is one of
  dsh's own tools (`bash`) with a JSON-string arguments object. A scripted tool call is served
  only to a request that carries `tools`, so it reaches the main loop and not dsh's auxiliary
  title request;
- `usage` with `prompt_tokens`, `completion_tokens`, `total_tokens` and
  `prompt_tokens_details.cached_tokens`;
- `GET /v1/models`.

tests/bench/test_endpoint.py covers the TOML parsing, the usage accounting, both reply forms,
the tool-call round trip, the key injection, an unreachable endpoint (502, recorded, no
usage), the attempt with no server started and no ledger written, both D14 caps, the
harness-start infrastructure error, attempt numbering, the milestone refusal and the
`[llama_server]` mode; one `docker`-marked test runs the pinned dsh on the spike task against
the stub through `run unit --endpoint` end to end.

## Running it

```bash
EXAMPLE_API_KEY=... uv run python -m smallbench run unit \
  --campaign stub --task <instance-id> --arm S --index 0 \
  --endpoint configs/bench/endpoints/example.toml [--cap-minutes M]
```

The task must be the spike task or an admitted task (R15/B2), exactly as for `run unit`. Exit
codes are T-108's: 0 a valid outcome, 4 an infrastructure error, 2 a usage error (a bad TOML,
a missing key variable, `--campaign milestone`, or a unit that already has two attempts).
Nothing is pushed and no ledger line is written, so an endpoint run spends no GPU budget.

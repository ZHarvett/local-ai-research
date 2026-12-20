<!-- sources: effortctl/src/effortctl/proxy.py, effortctl/src/effortctl/policy.py, effortctl/src/effortctl/turns.py, effortctl/src/effortctl/cli.py, effortctl/tests/support.py -->
# Design

effortctl (working name) is a localhost HTTP proxy in front of llama-server. It forwards
every method and path, streams server-sent events chunk by chunk, and writes one JSONL
record per forwarded request. In policy mode it may also set a reasoning effort level and
a per-request reasoning budget on the request. It never changes any other request or
response field.

## Workspace

effortctl is a uv workspace member of the umbrella repository: the root `pyproject.toml`
declares `[tool.uv.workspace] members = ["effortctl"]`, and `uv.lock` holds the member.
The project has its own `pyproject.toml`, tests, CI workflow, README and changelog so it
can be split into its own repository at release. The workflow at
`effortctl/.github/workflows/ci.yml` is inert in the umbrella repo (GitHub reads only the
root `.github/`); it becomes the tool repository's CI at the split.

The project and command names are defined only in `effortctl/pyproject.toml` (the
`name` and the `[project.scripts]` key) and the package directory name
(`src/effortctl/`; the import name is the project name with hyphens replaced by
underscores). `effortctl/scripts/rename.sh NEWNAME` renames the package directory, the
project and command names, imports and every textual mention under `effortctl/`, and
refuses a name that does not match `^[a-z][a-z0-9-]{1,38}$`. The test suite copies the
tree to a temporary directory, runs the script there and runs the copy's tests.

## Modes (D23, D31)

- `--mode passthrough`: request and response bytes are forwarded unchanged unless
  `--reattach-reasoning`, `--enforce-effort` or `--strip-sampling` is set. The policy file
  is still read for the compaction classifier and error patterns, so the turn class is
  computed identically in both arms; its table is not applied.
- `--mode policy`: the policy table supplies the effort level and budget for each turn
  class (see below). The proxy changes only those two fields.

## Command

```
effortctl serve --listen 127.0.0.1:PORT --upstream http://127.0.0.1:PORT \
    --mode passthrough|policy --policy FILE --log FILE \
    [--reattach-reasoning] [--enforce-effort LEVEL --effort-field NAME] [--strip-sampling]
```

`--policy` is optional in passthrough and required in policy mode. `--enforce-effort` and
`--effort-field` are used together.

## Forwarding

- Every method and path is forwarded to `--upstream` + the request's raw path (query
  included).
- Responses whose `Content-Type` is `text/event-stream` are streamed: each received chunk
  is written downstream as it arrives, before it is parsed. Other responses are read in
  full and returned with the same body bytes.
- Request and response headers are forwarded except hop-by-hop and length/framing headers
  (`host`, `content-length`, `transfer-encoding`, `connection`, `keep-alive`,
  `proxy-*`, `te`, `trailers`, `upgrade`, `expect`). Request headers are never logged.
- The upstream client is constructed with `ClientTimeout(total=None, connect=10.0,
  sock_connect=10.0, sock_read=None)`: a 10-second connect timeout and no read or total
  timeout, replacing aiohttp's default total timeout explicitly.
- Request bodies are accepted up to 64 MiB (`web.Application(client_max_size=64 MiB)`).
- `GET /effortctl/health` answers `{"ok": true}` locally. It is not forwarded and is not
  logged, so readiness polling does not flood the request log.

## Log schema (D31, R22)

One JSON object per forwarded request, one line each, appended and flushed as the request
ends. Request bodies and response bodies are logged in full. Authorization is never
logged (no request headers are logged at all).

| Field | Meaning |
| --- | --- |
| `request_id` | UUID4 hex, unique per request |
| `received_utc`, `end_utc` | UTC timestamps when the handler started and ended |
| `mode` | `passthrough` or `policy` |
| `method`, `path` | Request method and raw path (query included) |
| `kind` | For chat completions, `request_kind`: `main`, `compaction` (purpose equals the policy's `compaction_purpose` or the compaction content marker) or `other` (a title prompt or any other `purpose`); `null` for other paths |
| `turn_class` | D31 class for chat completions, `null` otherwise |
| `t_upstream_send` | Seconds since receipt, just before the upstream request is issued |
| `t_upstream_first_byte` | Seconds since receipt at the first upstream body chunk (non-stream: when the body has been read) |
| `t_downstream_first_byte` | Seconds since receipt at the first downstream body write (non-stream: just before the response is returned) |
| `t_first_reasoning_delta` | Seconds since receipt at the first delta carrying `reasoning_content` or `reasoning` (streams only) |
| `t_first_non_reasoning_delta` | Seconds since receipt at the first delta carrying `content` or `tool_calls` (streams only) |
| `t_last_delta` | Seconds since receipt at the last non-empty delta event (streams only) |
| `t_end` | Seconds since receipt when the request finished |
| `upstream_status` | Upstream HTTP status (`502` if the upstream connection failed) |
| `usage` | Parsed OpenAI-style `usage` (last value seen), or `null` |
| `timings` | Parsed llama-server `timings` (last value seen), or `null` |
| `effort_field`, `effort` | Name and value of the reasoning-effort field as sent upstream, or `null` |
| `budget_field`, `budget` | Name and value of the reasoning-budget field as sent upstream, or `null` |
| `request_body` | Parsed JSON body, or the decoded text when the body is not JSON |
| `response_body` | Parsed JSON body or decoded text; for streams, the SSE `data:` payloads in order (including `[DONE]`) |

Times are relative to the handler's receipt of the request, from a monotonic clock. For a
non-streaming reply the two first-byte times are proxy-side approximations (body receipt
and response return); streams are timestamped at the actual first upstream chunk and first
downstream write.

Upstream connection failures (`aiohttp.ClientError` or `OSError`) answer 502 with a short
text body and are logged with `upstream_status: 502`.

## Turn classification (D31)

`turns.turn_class` evaluates, in order:

1. `compaction` — the body's `purpose` equals the policy's `compaction_purpose`, or the
   last message begins with the hard-coded `COMPACTION_PROMPT` in `turns.py`.
2. `first` — no message has role `assistant`.
3. `error` — the last message is a `tool` result whose content matches any policy
   `error_patterns` regex.
4. `repeat` — the last two assistant tool calls, flattened in order, have the same
   function name and arguments.
5. `success` — the last message is any other `tool` result.
6. `other` — anything else.

`request_kind` maps `request_class` to `compaction` (the purpose or the hard-coded
compaction content marker), `title` (the first developer message begins with the
hard-coded `TITLE_PROMPT`) and `other` (any other purpose) to `other`, and no purpose and
no marker to `main`.

## Policy format (D31, D23, R29)

A policy is a TOML file:

```toml
effort_field = "reasoning_effort"        # or "none"
budget_field = "reasoning_budget_tokens" # or "none"
switching = "cache-unsafe"               # unknown | cache-safe | cache-unsafe (T-215)
compaction_purpose = "compaction"
levels = ["low", "high", "xhigh"]        # the template-valid set (T-215)
error_patterns = ["(?im)^error", "(?i)traceback"]

[classes.first]
level = "high"
budget = "none"
# one table for each of first, compaction, error, repeat, success, other
```

The loader refuses unknown turn classes, missing classes, levels outside `levels`,
budgets outside `{none, 1024, 2048, 4096, 8192, 12288}`, an unknown `switching` value and
bad regexes. Application rules:

- The effort field is set to the class's level only when `switching = "cache-safe"`
  (R29); otherwise the received level is left alone and only the budget is controlled.
- The budget field is set when it is a real field and the class's budget is not `none`.
- No other field is changed. Applying a policy to a body where nothing changes leaves the
  original bytes untouched.

`policies/passthrough.toml` maps every class to the D23 level with no budget, with
`effort_field = "none"` and `budget_field = "reasoning_budget_tokens"`; it is what the
passthrough arm passes for classification. `policies/v1.toml` is the earlier policy from
the dev smoke probes; `policies/example.toml` is for tests only.

## Flags

- `--reattach-reasoning` (R30): the proxy remembers each reply's reasoning text (streamed
  `reasoning_content`/`reasoning` deltas, or the non-stream message's field), keyed by the
  assistant message's `content` plus `tool_calls`. A later request's assistant message
  that has no non-empty reasoning is given `reasoning_content` from that record. An
  existing non-empty value is never replaced, and no other field is touched.
- `--enforce-effort LEVEL --effort-field NAME` (D23): set `NAME` to `LEVEL` on every
  `main` and `compaction` request; other kinds are untouched. It applies in both modes.
- `--strip-sampling` (D23): remove `temperature`, `top_p`, `top_k`, `min_p`,
  `presence_penalty`, `frequency_penalty` and `repeat_penalty` from JSON request bodies.

Flags apply only to JSON object bodies; a non-JSON body is forwarded untouched.

## CI

`BENCH_CI_CMD` in `docs/recon/bench-commands.env` and the root
`.github/workflows/ci.yml` gained two things for this project: the effortctl test run
(`uv run --package effortctl pytest -q effortctl/tests`) and `shellcheck` on
`effortctl/scripts/rename.sh`; the existing root ruff check and format check already
cover `effortctl/`. The slow timeout test is excluded from the default pytest run by the
project's `addopts` and is run once, explicitly.

## Tests and recorded checks

The suite in `effortctl/tests/` runs against a stub upstream and needs no GPU. It covers:
byte-identical request and response forwarding (non-streaming and streaming), two
concurrent requests, the whole log schema including the three delta times, `usage` and
`timings` parsing with a non-zero cache read, the turn classifier on hand-written
dsh-shaped requests, policy application changing only the two fields, loader refusals,
re-attachment, enforce-effort, strip-sampling, and the rename script on a temporary copy
whose tests then pass.

- **No upstream read/total timeout**: `tests/test_timeout.py` (marked `slow`, excluded
  from the default run by the project's pytest `addopts`) keeps the upstream silent for
  360 seconds and then replies; the reply arrives intact. It was run once explicitly with
  `-m slow` and passed in 360.15 s.
- **Added latency**: against the stub, 100 sequential `GET /plain` requests were timed
  directly and through the proxy after 20 warm-up requests. Median direct 0.059 ms,
  median through the proxy 0.153 ms, median added latency **0.093 ms** <!-- derived: medians of 100 paired loopback request durations, warm-up excluded --> (95th
  percentile 0.100 ms), no GPU.

Known limits, stated so later cards do not mistake them for guarantees: the upstream and
downstream first-byte times for non-streaming replies are proxy-side approximations; a
compressed upstream body is forwarded byte-identically but its log fields are not parsed
(`auto_decompress` is off so the bytes stay unchanged); the health endpoint is not logged;
re-attachment matches by exact `content`/`tool_calls`, so a reply that dsh rewrites before
resending is not matched.
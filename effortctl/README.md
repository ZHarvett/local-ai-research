# effortctl

<!-- sources: LICENSE, effortctl/pyproject.toml, effortctl/CHANGELOG.md, effortctl/docs/design.md, effortctl/docs/policy.md, effortctl/docs/dependencies.md, effortctl/policies/v2.toml, configs/bench/step2/arms.toml, docs/recon/step2/recon.md, docs/bench/step2/b11-proxy-check.md, reports/step2-report.md, CHANGELOG.md -->

effortctl is a localhost HTTP proxy for llama-server. It forwards every method and path to
the server (streaming and non-streaming) and logs every request and response in full. In
policy mode it additionally sets a reasoning effort level and a per-request reasoning budget
on selected request classes; nothing else in a request or response is changed.

This is a working name. The tool is built inside the umbrella repository as a uv workspace
member and is split into its own public repository at release (see `docs/design.md` and
`CHANGELOG.md`). Version 0.1.0 is its first release. Its home is
github.com/ZHarvett/effortctl.

## Install

Install needs uv and Python 3.12 or later; versions are pinned in `uv.lock`.

```bash
uv sync --frozen
uv run effortctl serve ...
```

The same commands work in the umbrella repository, where effortctl is a workspace member.
Its only runtime dependency is `aiohttp` (3.14.5); the locked dependency closure and licences
are in `docs/dependencies.md`.

## Configure and run

```bash
effortctl serve --listen 127.0.0.1:9932 --upstream http://127.0.0.1:9931 \
    --mode passthrough|policy --policy FILE --log run/proxy.jsonl \
    [--reattach-reasoning] [--enforce-effort LEVEL --effort-field NAME] \
    [--strip-sampling]
```

- `--mode passthrough` forwards request and response bytes unchanged unless one of the
  flags below is set. The policy file is still read for the turn classifier and error
  patterns, so the turn class is computed identically in both arms; its table is not
  applied.
- `--mode policy` applies the policy table's effort level and budget to each request. The
  policy changes only those two fields.
- `--policy FILE` is the policy TOML (optional in pass-through mode, required in policy
  mode).
- `--log FILE` is the JSONL request/response log.
- `--reattach-reasoning` remembers each reply's reasoning text and puts it into later
  requests' assistant messages that lack `reasoning_content`, keyed by the message's
  `content` plus `tool_calls`. An existing non-empty value is never replaced.
- `--enforce-effort LEVEL --effort-field NAME` sets NAME to LEVEL on every main and
  compaction request; other request kinds are untouched. It applies in both modes.
- `--strip-sampling` removes `temperature`, `top_p`, `top_k`, `min_p`,
  `presence_penalty`, `frequency_penalty` and `repeat_penalty` from JSON request bodies.

Flags apply only to JSON object bodies; a non-JSON body is forwarded untouched. `GET
/effortctl/health` answers `{"ok": true}` locally and is not logged.

## Policy format

A policy is a TOML file:

```toml
effort_field = "reasoning_effort"        # or "none"
budget_field = "reasoning_budget_tokens" # or "none"
switching = "cache-unsafe"               # unknown | cache-safe | cache-unsafe
compaction_purpose = "compaction"
levels = ["low", "high", "xhigh"]        # the template-valid set
error_patterns = ["(?im)^error", "(?i)traceback"]

[classes.first]
level = "high"
budget = 1024
# one table for each of first, compaction, error, repeat, success, other
```

The loader refuses unknown turn classes, missing classes, levels outside `levels`, budgets
outside `{none, 1024, 2048, 4096, 8192, 12288}`, an unknown `switching` value and bad
regexes. Turn classes (D31), evaluated in order: `compaction` (the body's `purpose` equals
`compaction_purpose`, or the last message begins with the `COMPACTION_PROMPT` constant in
`turns.py`); `first` (no assistant message yet); `error` (the last message is a
tool result matching an error pattern); `repeat` (the last two assistant tool calls have
the same name and arguments); `success` (the last message is any other tool result); `other`.

Application rules: the effort field is set to the class's level only when
`switching = "cache-safe"`; otherwise only the budget is controlled. The budget field is set
when it is a real field and the class's budget is not `none`. No other field is changed. The
shipped policies are `policies/passthrough.toml` (every class at `high`, every budget
`none`, `effort_field = "none"` and `budget_field = "reasoning_budget_tokens"`),
`policies/v1.toml` (the earlier policy from the dev smoke probes) and `policies/v2.toml`
(the frozen Step 2 policy: level `high` everywhere, budgets first 1024,
success/error/other/compaction 2048, repeat none). `policies/example.toml` is for tests
only. The rule behind v2 is in `docs/policy.md`.

## Logs

One JSON object per forwarded request is appended and flushed as the request ends. Request
bodies and response bodies are logged in full; request headers are never logged, so no
Authorization header is stored. Fields include `request_id`, timestamps, `mode`, `method`,
`path`, `kind`, `turn_class`, the three D31 delta times (first reasoning delta, first
non-reasoning delta, last delta), `upstream_status`, the last parsed `usage` and `timings`
from llama-server, the effort and budget fields as sent upstream, and the request and
response bodies.

Proxy logs are transcripts: in the umbrella project they stay out of git under the
gitignored `data/bench/transcripts/` and are published at release only after the scrub and
licence rules (D17/D29). They are compressed with `zstd --long=27` by the runner.

## Limits

- Upstream client: a 10-second connect timeout and no read or total timeout.
- Request bodies are accepted up to 64 MiB.
- The health endpoint is not logged; response headers are forwarded except hop-by-hop and
  framing headers.
- Known limits: for non-streaming replies the first-byte times are proxy-side
  approximations; a compressed upstream body is forwarded byte-identically but its log
  fields are not parsed; re-attachment matches by exact `content`/`tool_calls`, so a reply
  dsh rewrites before resending is not matched.
- Tests against a stub upstream measured median added latency 0.093 ms over 100 sequential
  loopback requests; the Step 2 recon run measured `OVERHEAD median_ms=0.6 p95_ms=15.8
  n=20` through a pass-through proxy against llama-server.

## How it was measured

effortctl was measured in Step 2 of the umbrella project on Qwen4-35B-A3B with llama.cpp
b13085 and plain dsh `0.2.1-rc.5`: arm B ran the proxy in pass-through mode and arm E in
policy mode with policy v2, on 54 Tier A and 15 Tier B tasks. Result: no detectable change. At the point estimate arm E used 9.3% less agent time (time ratio 0.907, 95% CI [0.770, 1.063]) and had a resolved rate 11.11 percentage points higher (95% CI [-1.85, 23.15]). The full report is
[`reports/step2-report.md`](https://github.com/ZHarvett/local-ai-research/blob/v0.3.0/reports/step2-report.md) (with rendered tables under [`reports/step2/`](https://github.com/ZHarvett/local-ai-research/tree/v0.3.0/reports/step2)); the summary
write-up is [`reports/step2-writeup.md`](https://github.com/ZHarvett/local-ai-research/blob/v0.3.0/reports/step2-writeup.md). Request integrity (B11) was judged for arm B from the kept proxy logs and for arm E from its run records ([`docs/bench/step2/b11-proxy-check.md`](https://github.com/ZHarvett/local-ai-research/blob/v0.3.0/docs/bench/step2/b11-proxy-check.md)).

## Layout

- `src/effortctl/` — code
- `policies/` — policy TOML files
- `docs/design.md` — modes, flags, log schema, policy format
- `docs/policy.md` — the policy design and rules
- `docs/dependencies.md` — locked dependencies and licences
- `scripts/rename.sh NEWNAME` — rename the project and package

## Licence

MIT — see `LICENSE`.
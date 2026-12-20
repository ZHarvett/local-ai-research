<!-- DRAFT — NOT FILED. Prepared 2026-12-20 by task T-224 for review before anything is posted upstream. -->
<!-- sources: docs/recon/step2/scouting.md, docs/recon/step2/recon.md, docs/bench/step2/decision-point.md, docs/bench/step2/policy-check.md, effortctl/policies/passthrough.toml, effortctl/docs/policy.md, configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl, configs/bench/step2/arms.toml, third_party/node/node_modules/@deepseek-ai/dsh/package.json, third_party/node/node_modules/@deepseek-ai/dsh/README.md -->

# Discussion draft for deepseek-ai/deepseek-harness — dsh sends no `purpose` field on title and compaction requests

**Status:** draft, not filed. Filing is a later, gated step; this file collects the evidence
and a proposed text. Nothing has been filed upstream.

## Summary

dsh `0.2.1-rc.5` sends `reasoning_effort` on every main and compaction request and resends
earlier reasoning as `reasoning_content` on assistant messages, which worked as needed in
Step 2. One gap made request classification harder: none of the requests carried a
`purpose` field, so a proxy in front of llama-server could not tell title and compaction
requests apart from main requests by any explicit field, only by content markers. This is a
request for documentation or a field in the request body, not a defect claim.

## Evidence

- **No `purpose` field.** In T-215's two dev runs, and in all 147 chat requests of T-213's
  scouting runs, `purpose` was absent on every request
  (`docs/recon/step2/scouting.md`, `docs/recon/step2/recon.md`). dsh sends no `purpose`
  field on any request, so a purpose-based classifier labels title and compaction requests
  as `main`.
- **Content markers only.** Title requests are recognised by their first developer message
  beginning "Create a concise title for an AI coding-assistant session", their `low`
  reasoning effort and their 4,096-token allowance; compaction requests by their last user
  message beginning "You are now acting as a compaction engine for this AI coding
  assistant", their 8,192-token allowance and `max_completion_tokens: 8192`
  (`docs/recon/step2/recon.md`). In the dev smoke proxy logs there were 46 requests with
  the compaction content marker and 10 title requests (`docs/bench/step2/decision-point.md`).
- **What dsh does send.** Every main and compaction request carried
  `reasoning_effort: high` (title requests `low`); no request carried sampling fields
  (temperature, top_p, top_k, min_p, penalties, seed, stop) or `chat_template_kwargs`; and
  assistant messages that produced reasoning carry `reasoning_content` when resent
  (`docs/recon/step2/recon.md`, `docs/recon/step2/scouting.md`). In 3,027 assistant
  messages across the two T-215 runs, only replies that produced no reasoning at all lacked
  `reasoning_content`.

## Proposed discussion text

> **Title:** Request bodies carry no `purpose` field for title and compaction requests
>
> In dsh 0.2.1-rc.5, chat-completion requests to a custom OpenAI-compatible provider do not
> include a `purpose` field, so a client-side proxy cannot distinguish title and compaction
> requests from main requests without matching the prompt text ("Create a concise title for
> an AI coding-assistant session", "You are now acting as a compaction engine for this AI
> coding assistant"). Both request kinds are visible in the `--json` event stream, and the
> compaction and title allowances differ (8,192 and 4,096 tokens), so the proxy sees them
> arrive, but the request body itself has no explicit kind.
>
> Would you consider documenting the request shapes for title and compaction requests, or
> adding an explicit `purpose` (or similar) field to the request body? A proxy that logs
> requests and optionally sets per-request reasoning fields currently has to rely on the
> prompt text to classify them. I also want to confirm that sending `reasoning_effort` on
> every main and compaction request, no sampling fields, and resending `reasoning_content`
> on assistant messages is the intended behaviour; it worked well for my measurements.
>
> Measurement context: dsh 0.2.1-rc.5 with a llama.cpp server on Qwen4-35B-A3B; evidence
> and raw request logs are in `docs/recon/step2/recon.md` and
> `docs/recon/step2/scouting.md` of `github.com/ZHarvett/local-ai-research`. AI tools were
> used to prepare this draft; I reviewed the text and the underlying measurements.

## Upstream contribution guidelines

Read on 2026-12-20 from
`https://raw.githubusercontent.com/deepseek-ai/deepseek-harness/master/CONTRIBUTING.md` (HTTP
200; the repository's manifest names `https://github.com/deepseek-ai/deepseek-harness` as
its home, and the installed `0.2.1-rc.5` package has no CONTRIBUTING file). The points that
shape this draft:

- The project is at an early stage and states that it cannot accept external pull
  requests at the moment.
- It asks people to identify and report issues or bugs in GitHub Discussions and to upvote
  discussions they want brought to the team's attention; it monitors them when allocating
  resources.
- Nothing has been filed; nothing is posted as a pull request, and no upstream request is
  made by this repository in T-224.
<!-- DRAFT COMMENT — NOT FILED. Prepared 2026-12-20 by task T-224 for review before anything is posted upstream. -->
<!-- sources: docs/recon/step2/scouting.md, docs/recon/step2/recon.md, docs/recon/step2/probe.md, docs/bench/step2/probe-tools.md, docs/bench/step2/policy-check.md, data/bench/probe/step2/switch-20261211T025821Z/switch.json, configs/bench/step2/model.toml, configs/bench/step2/server/qwen4-64k.toml, third_party/llama.cpp-b13085/CONTRIBUTING.md, third_party/llama.cpp-b13085/AGENTS.md -->

# Issue draft for ggml-org/llama.cpp — changing `reasoning_effort` inside a conversation misses the prompt cache on Qwen4

**Status:** draft, not filed. Filing is a later, gated step; this file collects the evidence
and a proposed text. Nothing has been filed upstream.

## Summary

On llama.cpp b13085 (commit `aa16847d7c49c1094d076dc8e1cdd2413b485a98`, CUDA, RTX 5060 Ti)
with Qwen4-35B-A3B (the project's C2 GGUF, IQ3_XXS main weights with the IQ4_NL
per-layer embedding table), changing `reasoning_effort` between turns of the same
conversation misses the prompt cache on the next turn, while the per-request
`reasoning_budget_tokens` field leaves both the rendered prompt and the cache unchanged.

This is expected from the chat template (it renders the effort level into the prompt), but
it is not obvious to a client that wants to tune reasoning per turn, and it is worth
confirming whether that behaviour is intended. The observation is from a small controlled
test, not a benchmark claim.

## Evidence

The template lines (`chat_template` reported by `/props`, quoted in
`docs/recon/step2/scouting.md`):

```text
line  98  {%- set reasoning_effort = reasoning_effort | default(none) -%}
line  99  {%- if reasoning_effort is not none and reasoning_effort not in ('xhigh', 'high', 'low', 'off') -%}
line 103      {%- set effort = reasoning_effort if reasoning_effort is not none else 'high' -%}
line 216      {{- ' thinking' -}}
line 218      {{- ' response' -}}
```

The R29 3-turn test sent conversation X with levels high, low, high on turns 1 to 3 and
conversation Y with high on all three, with the same messages (`-np 1`, 65,536-token slot,
f16 K/V, flash attention on, cache-ram 4,096, MTP off). Per turn:

```text
turn  Y level  prompt_n  cache_n    X level  prompt_n  cache_n   X/Y
1     high      51        0          high      4         47        n/a (different prefix)
2     high      32        47         low       79        0         0.0
3     high      27        75         high      4         98        1.3067
```

The threshold declared before the test was X's `cache_n` at least 0.95 times Y's on turns 2
and 3; turn 2 failed with 0.0. The raw result is
`data/bench/probe/step2/switch-20261211T025821Z/switch.json` and the verbatim tool line is
`SWITCH verdict=UNSAFE turn2=0.00 turn3=1.31`.

The same test with the per-request budget field `reasoning_budget_tokens = 2048` on every
turn gave an identical rendered prompt and cache ratios of 1.5957 (turn 2) and 1.3067
(turn 3): `BUDGET-FIELD name=reasoning_budget_tokens prompt_identical=yes cache_ratio=1.31
verdict=OK`. The pinned source reads `reasoning_budget_tokens` with
`thinking_budget_tokens` as its fallback; `reasoning_budget` was ignored.

## Proposed issue text

> **Title:** Qwen4 chat template: changing `reasoning_effort` mid-conversation invalidates the prompt prefix cache; `reasoning_budget_tokens` does not
>
> With Qwen4-35B-A3B on b13085, switching `reasoning_effort` between turns of the same
> conversation misses the prompt cache on the following turn. In a 3-turn test with the
> same messages, a conversation at high -> low -> high read `cache_n` 0 against 47 for a
> high -> high -> high control on turn 2 (ratio 0.0, below the pre-declared 0.95
> threshold), and 98 against 75 on turn 3. The per-request `reasoning_budget_tokens` field
> did not change the rendered prompt and kept the cache (ratios 1.5957 and 1.3067).
>
> The cause is visible in the template, which writes the effort level into the rendered
> prompt. I am not claiming this is a bug rather than intended template behaviour; I am
> reporting it because clients that want per-turn reasoning control need to know that
> changing `reasoning_effort` costs the cache while `reasoning_budget_tokens` does not,
> and to ask whether the template could place the effort outside the cached prefix or
> whether this should be documented for `/v1/chat/completions`.
>
> Reproduction details: llama.cpp b13085, CUDA, single slot 65,536, Qwen4-35B-A3B GGUF
> (IQ3_XXS main weights with the IQ4_NL per-layer embedding table), f16 K/V, flash
> attention on, cache-ram 4,096, MTP off. Full records and commands are in
> `docs/recon/step2/scouting.md` and `docs/recon/step2/recon.md` of
> `github.com/ZHarvett/local-ai-research`. AI tools were used to prepare this draft; I
> reviewed the text and the underlying measurements.

## Upstream contribution guidelines

Read on 2026-12-20 from the pinned tree's `third_party/llama.cpp-b13085/CONTRIBUTING.md`
and `third_party/llama.cpp-b13085/AGENTS.md`. The points that shape this draft:

- Search for existing discussions and PRs first; bug-fix PRs must include a reproducible
  issue and usually a regression test that fails before the change.
- AI-generated code is allowed, with the user 100% responsible for every line; any public
  text prepared with AI tools must disclose that, and the PR template's AI usage disclosure
  must be filled in truthfully.
- Public issue/PR comments must ask the user for confirmation before posting and follow the
  repository's writing guidelines; no automated batch submissions.
- Nothing has been filed; no upstream request is made by this repository in T-224.
# T-225 scrub report, release checks and archive (2026-12-20)

<!-- sources: scripts/release-check.sh, data/bench/release/transcripts-v0.3.0.sha256, data/bench/sets/milestone.json, data/bench/sets/tierb.json, configs/bench/sources.toml, docs/bench/ATTRIBUTION.md, docs/bench/design.md, data/bench/probe/step2/overhead-20261211T025846Z/proxy.jsonl -->

**Result of `bash scripts/release-check.sh`: exit 1 — 5 of 17 checks FAILED (b, f, g, l, q).**
Under T-225 S2, a finding stops the step and is escalated; this report holds counts and
locations only, never any matched value. The check script is read-only and shellcheck-clean
(`shellcheck scripts/release-check.sh` exit 0); checks a to k are unchanged and l to q are
new. The full run took place detached at commit 729157c plus the uncommitted T-225 changes.

## S1 — v0.3.0 transcript archive

Built from `data/bench/transcripts/s2-milestone/` and `data/bench/transcripts/s2-tierb/`,
one top `transcripts-v0.3.0/` tree with `s2-milestone/` and `s2-tierb/` below it. D17's two
conditions for Tier A (`configs/bench/sources.toml` `[result] licence = "cc-by-4.0"` and
`data/bench/sets/milestone.json`): 54 of 54 tasks qualify (MIT 28, Apache-2.0 18,
BSD-3-Clause 8; 0 excluded). Tier B: 15 of 15 tasks qualify by D25 (MIT 11, Apache-2.0 2,
BSD-3-Clause 2; 0 excluded).

- Source entries: 1,240 files (218 Tier A runs and 30 Tier B runs; each run has debug.log,
  events.jsonl, patch, proxy log and dsh session log). Proxy logs (`.zst`) and session logs
  (`.zstd`) were decompressed into the archive with the compression suffix removed.
- R19 authorization headers removed as each member was written: 0 header lines and 0 JSON
  header fields were found (the proxy log format stores no request headers).
- Tar metadata is normalised (sorted names, mtime 0, owner and group 0). Compression:
  `zstd --long=27 -T0`.
- Archive `data/bench/release/transcripts-v0.3.0.tar.zst`: 172,075,589 bytes (below the
  2,147,483,648-byte limit; gitignored).
- `data/bench/release/transcripts-v0.3.0.sha256` (tracked) holds
  `863f3c28e7fea8aad435702f4d0a6454411b34a9277a09f8d44c0ae49891f494  transcripts-v0.3.0.tar.zst`.

## Checks a to q

| Check | Result | Counts observed |
|---|---|---|
| a) published-set scrub | PASS | 2,383 tracked files plus archive; 0 findings |
| b) full-history scan | FAIL | 978 commits; 6 known finding lines; 1 beyond the allowlist |
| c) doc numbers (Step 0) | PASS | README.md 169/101; reports/baseline-report.md 795/57; reports/writeup.md 68/7 |
| d) TODO-T010 placeholders | PASS | 0 in the four publication docs |
| e) licences | PASS | LICENSE and LICENSE-DATA.md exist |
| f) scrub and R19 secrets (Step 1) | FAIL | 46,392 files scanned; 839 findings |
| g) Step 1 doc numbers | FAIL | reports/bench-report.md 1 of 53 unverified; other 4 files pass |
| h) v0.2.0 archive SHA-256 and D17 | PASS | sha256 matches; 784 files, 43 tasks; 54 qualifying tasks |
| i) dev and milestone attribution | PASS | 64 task(s), 0 missing from ATTRIBUTION.md |
| j) no Co-Authored-By since v0.1.0 | PASS | none |
| k) size and tracked artifacts | PASS | largest tracked file 5,609,250 bytes; 0 transcripts or patches tracked |
| l) Step 2 scrub, R19 and Tailscale | FAIL | 46,939 files plus 1,240 archive members; 1,536 findings |
| m) Step 2 doc numbers (T-224 files) | PASS | README.md 169/101; reports/step2-report.md 257/113; reports/step2-writeup.md 44/30; docs/bench/step2/methodology.md 10/23; effortctl/README.md 7/11; reports/bench-addendum-months.md 2/4 |
| n) v0.3.0 archive SHA-256, size, tasks | PASS | sha256 matches; 172,075,589 bytes; 1,240 files; 54 Tier A and 15 Tier B tasks; 54 qualifying Tier A tasks |
| o) Tier B attribution | PASS | 15 task(s), 0 missing from ATTRIBUTION.md |
| p) AI attribution lines since v0.2.0 | PASS | 438 commits, 0 matching lines |
| q) tracked sizes; transcripts, proxy logs, Tier A patches | FAIL | largest 5,609,250 bytes; 1 tracked proxy log |

## Findings (locations only)

- **b)** 1 finding beyond the allowlist: commit `fe6832a`, path `escalations/E-045.md`,
  line 1, kind `username`. The existing allowlist covers 6 known lines in 4 earlier commits.
- **f)** 839 findings: `data/bench/cache/` 810 in 175 files (authorization-header 42, aws-access-key 16, private-key 5, token 746, username 1), and `data/bench/transcripts/` 29 in 7 files (token 29). These are the check l locations outside the archive and excluding the 6 Tailscale-address matches, which check f does not test.
- **g)** `reports/bench-report.md:223`: one number not found in sources (the line's
  derived marker sits on line 224).
- **l)** 1,536 findings in three places, none in the tracked publication roots
  (`reports/`, `docs/bench`, `configs/bench`, `src/smallbench`, `effortctl`):
  - archive contents: 691 findings (token 691) in 21 members, all in two Tier A tasks' transcripts (`nesquena__hermes-webui-1818`, `nesquena__hermes-webui-330_interface`);
  - `data/bench/cache/`: 816 findings (authorization-header 42, aws-access-key 16, private-key 5, tailscale-address 6, token 746, username 1) in 175 files;
  - `data/bench/transcripts/`: 29 findings (token 29) in 7 files.
- **q)** 1 tracked proxy log: `data/bench/probe/step2/overhead-20261211T025846Z/proxy.jsonl`.

The archive `token` findings are matches on repository source text carried inside the
transcripts (Python keyword arguments and a sentinel string in the task repository's code),
not credentials; the cache findings are in gitignored third-party trees and package caches
under `data/bench/cache/` (llama.cpp source and tests, uv package archives, Tier B job
repositories and code copy), never published. This judgement is the reason for the T-225
escalation; no pattern or scope was changed here.

## Locations for check l (and check f, which is the subset outside the archive without Tailscale)

```text
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-1818__B__0__a2.events.jsonl: 2 (token) lines 202,205
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-1818__B__0__a2.proxy.jsonl: 33 (token) lines 39-61
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-1818__B__0__a2.sessions/--testbed--__session-85efc12e-c6f2-479f-b44c-f014a55caf0f__session.v4.jsonl: 8 (token) lines 267,276,330-331
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-1818__B__1__a1.events.jsonl: 1 (token) lines 159
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-1818__B__1__a1.proxy.jsonl: 55 (token) lines 28-82
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-1818__B__1__a1.sessions/--testbed--__session-983ad2fc-206d-4969-9eaf-5a6d5adc8033__session.v4.jsonl: 11 (token) lines 216,282-283,401-402,487-488
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-1818__E__1__a1.events.jsonl: 5 (token) lines 238,244,423,544,617
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-1818__E__1__a1.proxy.jsonl: 91 (token) lines 11-21,47-64,82-88,105-107,109-153
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-1818__E__1__a1.sessions/--testbed--__session-986b18e1-ae91-4b5a-a486-1eaa8efb2cc6__session.v4.jsonl: 30 (token) lines 81,105,337,340,351,414-415,576,722,743,813-814,832,873-874,969-970
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__B__0__a1.events.jsonl: 3 (token) lines 39,230,250
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__B__0__a1.proxy.jsonl: 50 (token) lines 9-35,41-56
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__B__0__a1.sessions/--testbed--__session-2320f9ab-bcef-4494-9fac-fea10cf91c1e__session.v4.jsonl: 11 (token) lines 61,91,157,192-193,352,379,458
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__B__1__a1.events.jsonl: 5 (token) lines 37,69,145,200,292
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__B__1__a1.proxy.jsonl: 93 (token) lines 9-21,28-47,60-79,88-90,92-109
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__B__1__a1.sessions/--testbed--__session-93d83689-ea60-433a-b007-c2ed9b5c97cd__session.v4.jsonl: 29 (token) lines 62,64,86,105,137,202,244-245,273,304,396,398,481-482,527-528,636
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__E__0__a1.events.jsonl: 8 (token) lines 204,255,258,294,297,354,434,488
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__E__0__a1.proxy.jsonl: 150 (token) lines 15-17,31-32,41-148
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__E__0__a1.sessions/--testbed--__session-018c22c2-fc49-4be6-af08-fc9ba9931f3f__session.v4.jsonl: 53 (token) lines 96,118,210,225,285,324-325,349,352,370,382-383,403,406,417,445-446,479,493,544-545,584,599,622-623,647,728-729,821-822,911-912
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__E__1__a1.events.jsonl: 5 (token) lines 39,46,145,192,269
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__E__1__a1.proxy.jsonl: 36 (token) lines 9-19,26-30,35-40,49-50,52-61
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__E__1__a1.sessions/--testbed--__session-1af07d1f-32e6-47fc-b464-40c8987d5250__session.v4.jsonl: 12 (token) lines 57,64,93,208,271,363,449
data/bench/cache/llama.cpp-b13081/common/common.h: 1 (token) lines 158
data/bench/cache/llama.cpp-b13081/common/download.cpp: 1 (token) lines 995
data/bench/cache/llama.cpp-b13081/tests/test-backend-sampler.cpp: 21 (token) lines 337,341,347,479,519,535,672,680,724,732,769,778,791,822,827,1499,1610,1627,1645,1664,2054
data/bench/cache/llama.cpp-b13081/tests/test-thread-safety.cpp: 1 (token) lines 132
data/bench/cache/llama.cpp-b13081/tools/llama-bench/llama-bench.cpp: 1 (token) lines 2176
data/bench/cache/llama.cpp-b13081/tools/server/README.md: 3 (token) lines 1449,1504,1723
data/bench/cache/llama.cpp-b13081/tools/server/server-common.cpp: 1 (tailscale-address) lines 1376
data/bench/cache/llama.cpp-b13081/tools/server/tests/unit/test_basic.py: 1 (token) lines 35
data/bench/cache/llama.cpp-b13081/tools/server/tests/unit/test_proxy.py: 1 (tailscale-address) lines 84
data/bench/cache/llama.cpp-b13081/tools/server/tests/unit/test_router.py: 1 (token) lines 422
data/bench/cache/llama.cpp-b13081/tools/server/tests/unit/test_security.py: 1 (token) lines 9
data/bench/cache/llama.cpp-b13081/ui/apps/chat/src/lib/components/app/chat/ChatForm/ChatForm.svelte: 1 (token) lines 763
data/bench/cache/llama.cpp-b13081/ui/apps/chat/src/lib/constants/headers.constants.ts: 1 (authorization-header) lines 7
data/bench/cache/llama.cpp-b13081/ui/apps/chat/src/lib/hooks/use-chat-form-pickers.svelte.ts: 1 (token) lines 252
data/bench/cache/llama.cpp-b13081/ui/apps/chat/src/lib/utils/command-token.ts: 1 (token) lines 134
data/bench/cache/llama.cpp-b13081/ui/apps/chat/src/lib/utils/mention-token.ts: 1 (token) lines 76
data/bench/cache/llama.cpp-b13081/ui/apps/chat/tests/unit/mcp-service.test.ts: 1 (authorization-header) lines 120
data/bench/cache/llama.cpp-b13081/ui/apps/chat/tests/unit/sanitize-headers.test.ts: 1 (authorization-header) lines 21
data/bench/cache/llama.cpp-b13081/ui/lib/ui/src/lib/components/mockups/MacMenu.svelte: 1 (tailscale-address) lines 113
data/bench/cache/llama.cpp-b13081/vendor/cpp-httplib/httplib.cpp: 1 (token) lines 3063
data/bench/cache/llama.cpp-b13081/vendor/stb/stb_image.h: 4 (token) lines 7035,7044,7105,7114
data/bench/cache/quant/bcb/v0.1.4.jsonl: 1 (token) lines 79
data/bench/cache/quant/h2h/eval/C2/samples-sanitized-calibrated.jsonl: 1 (token) lines 77
data/bench/cache/quant/h2h/eval/C2/samples-sanitized-calibrated_eval_results.json: 2 (private-key,token) lines 820,824
data/bench/cache/quant/h2h/eval/C2/samples.jsonl: 1 (token) lines 77
data/bench/cache/quant/h2h/eval/C6/samples-sanitized-calibrated.jsonl: 1 (token) lines 77
data/bench/cache/quant/h2h/eval/C6/samples-sanitized-calibrated_eval_results.json: 1 (token) lines 828
data/bench/cache/quant/h2h/eval/C6/samples.jsonl: 1 (token) lines 77
data/bench/cache/quant/h2h/raw/C2/BigCodeBench_583.json: 4 (token) lines 35-36,67-68
data/bench/cache/quant/h2h/raw/C6/BigCodeBench_583.json: 6 (token) lines 35-36,67-68
data/bench/cache/runs/s2-milestone/nesquena__hermes-webui-1818__B__0__a2/proxy.jsonl: 33 (token) lines 39-61
data/bench/cache/runs/s2-milestone/nesquena__hermes-webui-1818__B__1__a1/proxy.jsonl: 55 (token) lines 28-82
data/bench/cache/runs/s2-milestone/nesquena__hermes-webui-1818__E__1__a1/proxy.jsonl: 91 (token) lines 11-21,47-64,82-88,105-107,109-153
data/bench/cache/runs/s2-milestone/nesquena__hermes-webui-330_interface__B__0__a1/proxy.jsonl: 50 (token) lines 9-35,41-56
data/bench/cache/runs/s2-milestone/nesquena__hermes-webui-330_interface__B__1__a1/proxy.jsonl: 93 (token) lines 9-21,28-47,60-79,88-90,92-109
data/bench/cache/runs/s2-milestone/nesquena__hermes-webui-330_interface__E__0__a1/proxy.jsonl: 150 (token) lines 15-17,31-32,41-148
data/bench/cache/runs/s2-milestone/nesquena__hermes-webui-330_interface__E__1__a1/proxy.jsonl: 36 (token) lines 9-19,26-30,35-40,49-50,52-61
data/bench/cache/tierb-job/code/PLAN.md: 1 (tailscale-address) lines 1104
data/bench/cache/tierb-job/repos/nesquena__hermes-webui-1818/api/routes.py: 2 (token) lines 7058,7682
data/bench/cache/tierb-job/repos/nesquena__hermes-webui-1818/api/streaming.py: 1 (token) lines 2311
data/bench/cache/tierb-job/repos/nesquena__hermes-webui-1818/tests/test_issue1094_provider_bugs.py: 1 (token) lines 155
data/bench/cache/tierb-job/repos/nesquena__hermes-webui-1818/tests/test_provider_quota_status.py: 1 (token) lines 76
data/bench/cache/tierb-job/repos/nesquena__hermes-webui-1818/tests/test_security_redaction.py: 1 (aws-access-key) lines 44
data/bench/cache/tierb-job/repos/scikit-learn__scikit-learn-33168/doc/about.rst: 5 (token) lines 188,211,228,245,262
data/bench/cache/tierb-job/repos/scikit-learn__scikit-learn-33168/doc/scss/custom.scss: 2 (token) lines 247,251
data/bench/cache/tierb-job/repos/scikit-learn__scikit-learn-33168/doc/scss/index.scss: 1 (token) lines 167
data/bench/cache/tierb-job/repos/scikit-learn__scikit-learn-33168/doc/templates/index.html: 1 (token) lines 291
data/bench/cache/tierb-job/repos/scikit-learn__scikit-learn-33168/doc/testimonials/testimonials.rst: 29 (token) lines 14,38,60,86,114,141,166,189,216,246,270,295,321,346,369,396,422,449,474,497,522,548,576,604,629,655,680,705,730
data/bench/cache/tierb-job/repos/scikit-learn__scikit-learn-33168/sklearn/utils/_repr_html/estimator.css: 3 (token) lines 167,175,213
data/bench/cache/tierb-job/repos/scikit-learn__scikit-learn-33168/sklearn/utils/_repr_html/estimator.py: 1 (token) lines 200
data/bench/cache/tierb-job/repos/scikit-learn__scikit-learn-33168/sklearn/utils/_repr_html/tests/test_estimator.py: 6 (token) lines 59,266,275,312,362,607
data/bench/cache/uv/archive-v0/-NlKNiuWPOeO-RLc/requests/adapters.py: 2 (token) lines 284,627
data/bench/cache/uv/archive-v0/-NlKNiuWPOeO-RLc/requests/sessions.py: 1 (token) lines 359
data/bench/cache/uv/archive-v0/A41VnYQ-OZ09yyCH/anyio/_core/_eventloop.py: 1 (token) lines 79
data/bench/cache/uv/archive-v0/A41VnYQ-OZ09yyCH/anyio/pytest_plugin.py: 1 (token) lines 68
data/bench/cache/uv/archive-v0/JENiUeY8VdE7GXMG/websockets/asyncio/server.py: 1 (token) lines 957
data/bench/cache/uv/archive-v0/JENiUeY8VdE7GXMG/websockets/legacy/auth.py: 1 (token) lines 98
data/bench/cache/uv/archive-v0/JENiUeY8VdE7GXMG/websockets/sync/server.py: 1 (token) lines 743
data/bench/cache/uv/archive-v0/JnEd5wCxYTaMfOTo/huggingface_hub/inference/_client.py: 1 (token) lines 2793
data/bench/cache/uv/archive-v0/JnEd5wCxYTaMfOTo/huggingface_hub/inference/_generated/_async_client.py: 1 (token) lines 2841
data/bench/cache/uv/archive-v0/RcPqr1AtxabUnFrM/cryptography/hazmat/primitives/serialization/ssh.py: 1 (private-key) lines 77
data/bench/cache/uv/archive-v0/SdTLTv9mCaY_Jwrp/jinja2/lexer.py: 1 (token) lines 631
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/lib/azure.py: 2 (token) lines 349,726
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/beta/beta_response_tool_search_output_item_param.py: 1 (authorization-header) lines 130
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/beta/beta_response_tool_search_output_item_param_param.py: 1 (authorization-header) lines 131
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/beta/beta_tool.py: 1 (authorization-header) lines 128
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/beta/beta_tool_param.py: 1 (authorization-header) lines 129
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/beta/mcp_transport_param.py: 1 (authorization-header) lines 22
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/realtime/realtime_response_create_mcp_tool.py: 1 (authorization-header) lines 103
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/realtime/realtime_response_create_mcp_tool_param.py: 1 (authorization-header) lines 105
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/realtime/realtime_session_create_response.py: 1 (authorization-header) lines 333
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/realtime/realtime_tools_config_param.py: 1 (authorization-header) lines 108
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/realtime/realtime_tools_config_union.py: 1 (authorization-header) lines 106
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/realtime/realtime_tools_config_union_param.py: 1 (authorization-header) lines 107
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/responses/response_tool_search_output_item_param.py: 1 (authorization-header) lines 129
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/responses/response_tool_search_output_item_param_param.py: 1 (authorization-header) lines 130
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/responses/tool.py: 1 (authorization-header) lines 133
data/bench/cache/uv/archive-v0/YsprJP3dgmDDR2vA/openai/types/responses/tool_param.py: 1 (authorization-header) lines 135
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/_redis.py: 1 (token) lines 754
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/_redis_credential_provider.py: 1 (token) lines 99
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/caching/valkey_semantic_cache.py: 1 (token) lines 116
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/decisions/call.py: 1 (token) lines 565
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/experimental_mcp_client/client.py: 1 (token) lines 382
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/integrations/arize/README.md: 4 (token) lines 23,39,55,72
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/integrations/weave/weave_otel.py: 1 (token) lines 327
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/anthropic/common_utils.py: 2 (token) lines 1311,1361
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/anthropic/pass_through/messages/transformation.py: 1 (token) lines 276
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/azure/common_utils.py: 1 (token) lines 967
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/azure_ai/agents/transformation.py: 1 (token) lines 355
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/bedrock/base_aws_llm.py: 1 (token) lines 1469
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/bedrock/chat/chat_completions/transformation.py: 1 (token) lines 348
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/gemini/realtime/transformation.py: 1 (token) lines 202
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/huggingface/huggingface_llms_metadata/hf_text_generation_models.txt: 2 (token,username) lines 8094,13179
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/oci/common_utils.py: 1 (authorization-header) lines 475
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/openai/chat/o_series_transformation.py: 1 (token) lines 66
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/openai/common_utils.py: 1 (token) lines 445
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/openai/openai.py: 2 (token) lines 448,470
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/openai/workload_identity.py: 2 (token) lines 188,244
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/watsonx/common_utils.py: 2 (token) lines 76,261
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/watsonx/rerank/transformation.py: 1 (token) lines 94
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/llms/xai/responses/transformation.py: 1 (token) lines 212
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/main.py: 1 (token) lines 9029
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/passthrough/main.py: 2 (token) lines 538,589
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/policy_templates_backup.json: 1 (aws-access-key) lines 393
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/_experimental/mcp_server/bridge_token_flow.py: 1 (token) lines 255
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/_experimental/mcp_server/byok_oauth_endpoints.py: 1 (token) lines 224
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/_experimental/mcp_server/mcp_server_manager.py: 1 (authorization-header) lines 1264
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/_experimental/mcp_server/server.py: 1 (authorization-header) lines 1068
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/_experimental/mcp_server/subscriptions.py: 2 (authorization-header) lines 356,454
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/_experimental/out/_next/static/chunks/1vcdpgs9v713z.js: 6 (private-key,token) lines 8,26,38,57,69,74
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/_experimental/out/_next/static/chunks/2hk8n3azev--d.js: 1 (token) lines 14
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/auth/auth_exception_handler.py: 1 (token) lines 187
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/auth/user_api_key_auth.py: 8 (token) lines 1405,1408,1411,1414,1417,2145,2713,4369
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/client/cli/commands/agents.py: 1 (token) lines 758
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/custom_auth_auto.py: 1 (token) lines 15
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/example_config_yaml/custom_auth_basic.py: 1 (token) lines 9
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/guardrails/guardrail_hooks/compresr/compresr.py: 1 (tailscale-address) lines 105
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/guardrails/guardrail_hooks/wingback/wingback.py: 1 (token) lines 55
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/management_endpoints/key_management_endpoints.py: 6 (token) lines 4368,4372,4380,6175,7659,7773
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/management_endpoints/sso/saml_sso.py: 1 (token) lines 399
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/management_endpoints/tag_management_endpoints.py: 1 (token) lines 780
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/pass_through_endpoints/llm_passthrough_endpoints.py: 2 (authorization-header,token) lines 313,732
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/pass_through_endpoints/passthrough_endpoint_router.py: 1 (token) lines 124
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/public_endpoints/provider_create_fields.json: 1 (private-key) lines 2926
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/roi_calculator/gitlab.py: 1 (authorization-header) lines 114
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/spend_tracking/spend_management_endpoints.py: 4 (token) lines 126,1478,1967,3572
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/swagger/swagger-ui-bundle.js: 2 (token) lines 2
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/proxy/utils.py: 2 (token) lines 5853,6358
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/realtime_api/main.py: 1 (token) lines 810
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/responses/main.py: 1 (token) lines 2640
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/router_strategy/complexity_router/jev_classifier.py: 1 (authorization-header) lines 180
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/secret_managers/main.py: 1 (token) lines 338
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/types/llms/meta.py: 1 (authorization-header) lines 15
data/bench/cache/uv/archive-v0/aM4FX7-ZSH9HvUvM/litellm/types/proxy/auth/user_api_key_auth.py: 3 (token) lines 282,298,314
data/bench/cache/uv/archive-v0/gr3ZRM0GdKt8VZNg/botocore/credentials.py: 1 (token) lines 2789
data/bench/cache/uv/archive-v0/gr3ZRM0GdKt8VZNg/botocore/data/iam/2010-05-08/examples-1.json: 8 (aws-access-key,private-key) lines 130,280,305,847,870,876,1403,1526
data/bench/cache/uv/archive-v0/gr3ZRM0GdKt8VZNg/botocore/data/sts/2011-06-15/examples-1.json: 6 (aws-access-key) lines 36,108,154,172,222,253
data/bench/cache/uv/archive-v0/gr3ZRM0GdKt8VZNg/botocore/session.py: 1 (token) lines 967
data/bench/cache/uv/archive-v0/gr3ZRM0GdKt8VZNg/botocore/tokens.py: 1 (token) lines 424
data/bench/cache/uv/archive-v0/gr3ZRM0GdKt8VZNg/botocore/utils.py: 1 (token) lines 392
data/bench/cache/uv/archive-v0/h6ATbD_eq-vVoDYF/authlib/integrations/flask_oauth2/authorization_server.py: 1 (token) lines 116
data/bench/cache/uv/archive-v0/h6ATbD_eq-vVoDYF/authlib/oauth1/rfc5849/authorization_server.py: 2 (authorization-header) lines 79,213
data/bench/cache/uv/archive-v0/h6ATbD_eq-vVoDYF/authlib/oauth1/rfc5849/parameters.py: 1 (authorization-header) lines 24
data/bench/cache/uv/archive-v0/h6ATbD_eq-vVoDYF/authlib/oauth2/client.py: 1 (token) lines 273
data/bench/cache/uv/archive-v0/h6ATbD_eq-vVoDYF/authlib/oauth2/rfc6749/grants/authorization_code.py: 1 (authorization-header) lines 198
data/bench/cache/uv/archive-v0/h6ATbD_eq-vVoDYF/authlib/oauth2/rfc6749/grants/base.py: 1 (authorization-header) lines 61
data/bench/cache/uv/archive-v0/h6ATbD_eq-vVoDYF/authlib/oauth2/rfc6749/grants/client_credentials.py: 1 (authorization-header) lines 58
data/bench/cache/uv/archive-v0/h6ATbD_eq-vVoDYF/authlib/oauth2/rfc6749/grants/refresh_token.py: 1 (authorization-header) lines 98
data/bench/cache/uv/archive-v0/h6ATbD_eq-vVoDYF/authlib/oauth2/rfc6749/grants/resource_owner_password_credentials.py: 1 (authorization-header) lines 81
data/bench/cache/uv/archive-v0/h6ATbD_eq-vVoDYF/authlib/oauth2/rfc6749/resource_protector.py: 1 (authorization-header) lines 114
data/bench/cache/uv/archive-v0/h6ATbD_eq-vVoDYF/authlib/oauth2/rfc6750/parameters.py: 1 (authorization-header) lines 18
data/bench/cache/uv/archive-v0/h6ATbD_eq-vVoDYF/authlib/oauth2/rfc7009/revocation.py: 2 (authorization-header,token) lines 53,55
data/bench/cache/uv/archive-v0/iHuciMoAM4xNBTHB/fastapi/security/http.py: 1 (authorization-header) lines 42
data/bench/cache/uv/archive-v0/icsGUT7tgrzfJoZL/mcp/server/request_state.py: 1 (token) lines 88
data/bench/cache/uv/archive-v0/m0l7UQypzXyKgRYR/aiohttp/hdrs.py: 1 (authorization-header) lines 44
data/bench/cache/uv/archive-v0/m81l5TfKWUWMzWgY/fastmcp/cli/deploy/authentication.py: 1 (authorization-header) lines 34
data/bench/cache/uv/archive-v0/m81l5TfKWUWMzWgY/fastmcp/cli/deploy/output.py: 1 (authorization-header) lines 85
data/bench/cache/uv/archive-v0/m81l5TfKWUWMzWgY/fastmcp/server/auth/providers/in_memory.py: 4 (token) lines 197,203,269,275
data/bench/cache/uv/archive-v0/m81l5TfKWUWMzWgY/fastmcp/server/auth/ssrf.py: 1 (tailscale-address) lines 148
data/bench/cache/uv/archive-v0/m81l5TfKWUWMzWgY/fastmcp/server/dependencies.py: 3 (token) lines 713,1379,1432
data/bench/cache/uv/archive-v0/m81l5TfKWUWMzWgY/fastmcp/server/middleware/authorization.py: 8 (token) lines 151,225,289,322,389,422,449,499
data/bench/cache/uv/archive-v0/m81l5TfKWUWMzWgY/fastmcp/server/middleware/caching.py: 1 (token) lines 685
data/bench/cache/uv/archive-v0/m81l5TfKWUWMzWgY/fastmcp/server/sessions.py: 1 (token) lines 146
data/bench/cache/uv/archive-v0/m81l5TfKWUWMzWgY/fastmcp/server/telemetry.py: 1 (token) lines 65
data/bench/cache/uv/archive-v0/ox4-Dawv8t8hRU1_/lib/python3.14/site-packages/anyio/_core/_eventloop.py: 1 (token) lines 79
data/bench/cache/uv/archive-v0/ox4-Dawv8t8hRU1_/lib/python3.14/site-packages/anyio/pytest_plugin.py: 1 (token) lines 68
data/bench/cache/uv/archive-v0/ox4-Dawv8t8hRU1_/lib/python3.14/site-packages/huggingface_hub/_inference_endpoints.py: 1 (token) lines 211
data/bench/cache/uv/archive-v0/ox4-Dawv8t8hRU1_/lib/python3.14/site-packages/huggingface_hub/inference/_client.py: 1 (token) lines 2764
data/bench/cache/uv/archive-v0/ox4-Dawv8t8hRU1_/lib/python3.14/site-packages/huggingface_hub/inference/_generated/_async_client.py: 1 (token) lines 2810
data/bench/cache/uv/archive-v0/pcZIqiqJ7qON-NWY/fontTools/misc/psCharStrings.py: 2 (token) lines 1304,1333
data/bench/cache/uv/archive-v0/v_ehx9wNWjB4p4BY/supabase_functions-2.34.1.dist-info/METADATA: 2 (token) lines 55,79
data/bench/cache/uv/archive-v0/vfcJzZT5h92Ubr98/boto3/examples/cloudfront.rst: 1 (aws-access-key) lines 25
data/bench/cache/uv/archive-v0/y7IcIJvlvd_spTop/huggingface_hub/_inference_endpoints.py: 1 (token) lines 211
data/bench/cache/uv/archive-v0/y7IcIJvlvd_spTop/huggingface_hub/inference/_client.py: 1 (token) lines 2764
data/bench/cache/uv/archive-v0/y7IcIJvlvd_spTop/huggingface_hub/inference/_generated/_async_client.py: 1 (token) lines 2810
data/bench/transcripts/s2-milestone/nesquena__hermes-webui-1818__B__0__a2.events.jsonl: 2 (token) lines 202,205
data/bench/transcripts/s2-milestone/nesquena__hermes-webui-1818__B__1__a1.events.jsonl: 1 (token) lines 159
data/bench/transcripts/s2-milestone/nesquena__hermes-webui-1818__E__1__a1.events.jsonl: 5 (token) lines 238,244,423,544,617
data/bench/transcripts/s2-milestone/nesquena__hermes-webui-330_interface__B__0__a1.events.jsonl: 3 (token) lines 39,230,250
data/bench/transcripts/s2-milestone/nesquena__hermes-webui-330_interface__B__1__a1.events.jsonl: 5 (token) lines 37,69,145,200,292
data/bench/transcripts/s2-milestone/nesquena__hermes-webui-330_interface__E__0__a1.events.jsonl: 8 (token) lines 204,255,258,294,297,354,434,488
data/bench/transcripts/s2-milestone/nesquena__hermes-webui-330_interface__E__1__a1.events.jsonl: 5 (token) lines 39,46,145,192,269
```

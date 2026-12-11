# Review T-215 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1017 — the single model configured for executor and reviewer
(`.workflow/config.toml:5`). Reviewed from the committed tree (`0b91ef0`, task commits
`79c9fe8..0b91ef0` over `60e8cf5`) against the card, the acceptance record, the evidence files
and the code, without the executor's reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-215` myself (run 3, failures: 0). The three evidence-file
hashes still match the record. No GPU or exclusive-machine task was in progress, and none of
the acceptance items is heavy, so nothing was deferred. I also independently re-derived the S2
probe readings from the committed JSONs and the S3 statistics from the local proxy logs.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Exit 0; `check_doc_numbers: docs/recon/step2/recon.md: 5 numbers verified, 15 sources`; the document ends `Result: recon PASS`. |
| A2 | PASS | Re-read `arms.toml`/`limits.toml` with tomllib: `effort_field = "reasoning_effort"`, `budget_field = "reasoning_budget_tokens"`, all three fallback flags booleans, `overhead_minutes = 5`, `watchdog_no_progress_minutes = 10`. The budget check passes because switching is UNSAFE and a real budget field was found. |
| A3 | PASS | The three lines are present and match their JSONs: `switch.json` gives turn-2 cache ratio `0/47 = 0.00` and turn-3 `97/74 = 1.31`; `leak.json` has `leaks = 0`, `restores = 8`, `reused = 8`; the overhead list's median is `0.644 ms` (`0.6`) and its 95th percentile `15.768 ms` (`15.8`), n = 20. |
| A4 | PASS | `CHECK-RECORD data/bench/runs/s2-recon records=2 problems=0`, exit 0; `pgrep -x llama-server` finds nothing. |
| A5 | PASS | Judgement item. Every listed check has a section and an evidence file; I re-derived the S3 counts that the manual item relies on (below). R29's UNSAFE outcome and R30's no-re-attachment outcome follow their rules; D23's fallbacks were not needed, consistently with `scouting.md`; O = 5 is correct (`server_seconds - agent_seconds` = 4 s and 6 s; `max(5, ceil(1.5 × 6 s)) = 5`). W's stated input is off by one second but the floor still applies (F-2). |

Re-derived from `data/bench/transcripts/s2-recon/*.proxy.jsonl.zst` (gitignored, local):
pandas = 1 title / 95 main / 4 compaction, all main and compaction at `reasoning_effort: high`,
no sampling field and no `chat_template_kwargs`; oemof = 1 / 111 / 8, same. Assistant messages:
pandas 1,393 with 1,285 carrying `reasoning_content` (108 exceptions, 4 distinct); oemof 1,634 /
1,494 (140 exceptions, 6 distinct). The run records' `reasoning_tokens` are null on exactly 4
(pandas) and 7 (oemof) replies; completion is at `predicted_n` on 100/100 and 119/119 paired
requests; no main reply reaches 16,384 (the one at 8,192 in the oemof record is a compaction
reply). The largest contexts (42,432 / 42,740) and the trigger arithmetic
(`floor(min(65,536 × 0.8, 65,536 − 16,384 − 8,192)) = 40,960`) match `docs/recon/dsh-compaction.md`.
The one `summarization truncated at the token cap (incomplete checkpoint)` string exists once in
the oemof session log; `compaction_completed = 7` of 8 matches.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-CODE | `data/bench/runs/s2-recon/pandas-dev__pandas-64104__B__0__a1.json:54` and oemof equivalent (101 and 121 `"effort": null`, zero `"effort": "high"`); proxy logs show `reasoning_effort: high` on every main/compaction request; `effortctl/src/effortctl/proxy.py:387-410`; `effortctl/policies/passthrough.toml:15` | R22 says the run record keeps the reasoning effort as sent upstream, per request. In passthrough mode the policy header names no effort field (`effort_field = "none"`), so the proxy logs `effort: null` and `record.build_requests` copies that; the recon's effort evidence lives only in the ad-hoc `recon-devcheck` JSON. Setting the real field name in the passthrough header is used for logging only (the proxy applies a policy only in policy mode, `proxy.py:273-274`), so it fixes future records without touching the bytes. T-215's result stands; the campaign records inherit the gap until fixed. |
| F-2 | MINOR | FIX-DOC | `docs/recon/step2/recon.md:135`; `configs/bench/step2/limits.toml:9`; `data/bench/runs/s2-recon/oemof__tespy-921__B__0__a1.json:40` (`server_health_seconds = 3.0`), `:4606` (`server_seconds = 1206`), `:19` (`agent_seconds = 1200`) | The W derivation says "the longest gap without progress outside agent time is the 2 s server start to healthy". The pandas run was 2 s, but the oemof run was 3 s and its non-agent server time 6 s. W = 10 is still right (2 × 3 s = 6 s and 2 × 6 s = 12 s are below the floor), but the stated input does not match the evidence. State the 3 s (or the measured watchdog gap) and show the floor applies. |
| F-3 | NOTE | FIX-CODE | `data/bench/probe/step2/recon-checks-20261211T025747Z/checks.json`; `data/bench/probe/step2/recon-devcheck-20261211T033757Z.json`; no producer of `requests_by_content`/`copied_requests` under `src/` or `tools/`; `.gitignore:40` ignores `data/bench/transcripts/` | The S2 hand-built checks and the S3 analysis were produced by code that is not in the repo, and the proxy logs they read are gitignored. The committed JSONs are the raw evidence (I re-derived the S3 counts from the local logs), but a repository reader cannot reproduce them. Commit the analysis (or the exact commands) with the next recon; not required for T-215's conclusion. |
| F-4 | NOTE | FIX-CODE | `src/smallbench/step2/record.py:292`; `tests/bench/test_step2_run.py:371` | `check_dir` now skips every `*.json` whose name does not match the attempt regex. That was needed for `s2-scout`'s `s1-results.json`/`s2-results.json` (E-054 rule 4), but a mistyped record file name in a campaign directory is now silently unchecked. Count and warn on skipped files, or restrict the skip to the known analysis names. |
| F-5 | NOTE | FIX-DOC | Card T-215 S5 vs `effortctl/src/effortctl/policy.py:20` (`SWITCHING = ("unknown", "cache-safe", "cache-unsafe")`); `effortctl/policies/passthrough.toml:17` | S5 asks for `switching = "safe"` or `"one-level"`. The schema accepts only `unknown/cache-safe/cache-unsafe`, and `"one-level"` would fail `load_policy`; the executor wrote `cache-unsafe`, which is semantically correct. Align the plan/card wording with the schema. |
| F-6 | NOTE | FIX-DOC | `docs/recon/step2/recon.md` S3; `data/bench/runs/s2-recon/oemof__tespy-921__B__0__a1.json` (one request `status 502`, `status_class: infrastructure`, on the last request as the cap ended the run) | The report's S3 does not mention the one 502, so the reader sees "119 of 119 paired" without the 120th request's outcome. It is the expected cap-time transport error recorded in `scouting.md`, not a template/reasoning failure; a one-line note in S3 would keep the raw evidence complete. |

No BLOCKER or MAJOR finding. The mechanical acceptance is honest: the evidence hashes match,
the probe lines re-derive to their JSONs, the S3 numbers re-derive from the proxy logs, the
policy/config values match the findings, and the E-054 change is the scope the decision
allowed (reading side only, records untouched; `check-record` on both directories exits 0).

## Task verdict

accepted

## What I did not verify

- Did not re-run any GPU recon measurement. The acceptance items are cheap and no GPU or
  exclusive-machine task was in progress, so nothing was formally deferred; the model runs
  behind the S3 record (two 20-minute dev runs) were not repeated.
- Did not rebuild `speed-prompt.json`/`mtp-prompts.jsonl` from the container image or the pandas
  checkout; verified their SHA-256, the build record (1,639 files, 6,795,994 source tokens,
  32,768 taken, 32,823 prompt tokens) and the instruction tail.
- Did not re-derive the exact mapping of the 4/6 distinct `reasoning_content` exceptions to the
  no-reasoning replies; the counts agree with the 4/7 null `reasoning_tokens`, which is the
  report's claim.
- Did not run the full non-GPU suite. I ran the 59 tests in the four changed test files (all
  pass) and `ruff check` on the changed files; I did not re-run `ruff format --check` or the
  full 1,739-test suite the progress log cites.
- Did not verify the producers of `recon-checks.json` and `recon-devcheck-...json` (F-3); I
  re-derived the S3 numbers from the local logs with my own script.
- Did not re-run `switch-test`, `leak-check` or `overhead` (no GPU); re-derived their printed
  readings from the committed JSONs.
- Did not inspect the dsh session log beyond the one `summarization truncated...` string and the
  compaction counts in the record.
- Did not verify the container image's `git ls-files` behind the 1,639 source files or the
  tokenizer's token boundaries beyond the build record.
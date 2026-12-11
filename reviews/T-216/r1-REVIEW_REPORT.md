# Review T-216 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1017 — the single model configured for executor and reviewer
(`.workflow/config.toml`). Reviewed from the committed tree (`7881898`) against the card,
`.workflow/acceptance/T-216.json`, the archived evidence and the raw JSON, without the
executor's reasoning. The diff reviewed is `5324bb0..7881898`.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-216` myself (run 2, failures: 0). The two evidence-file
hashes still match the record. No GPU or exclusive-machine task was in progress, so nothing was
deferred; none of the acceptance commands is heavy. I also re-derived every table in
`docs/recon/step2/probe.md` from the committed JSON and the server/job logs.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Exit 0; the document holds 7 `PROBE … chosen=` lines — the six S1 knobs plus S2's `expert_cache chosen=10240` — and they match `probe-20261211T102300Z/probe.json` and the recheck's `probe.json`. |
| A2 | PASS | Exit 0; the depth-1 `MTP-CHECK` line is present with `identical=1/20 divergences_ok=no verdict=FAIL`; `check_doc_numbers` reports 3 numbers verified, 54 sources (all 54 exist); the final server TOML has no `reasoning_budget` key (checked both spellings, not just the hyphen the command greps). |
| A3 | PASS | Exit 0; `KIND probe hours=1.40 cap=6.00`. I re-summed the ledger's probe end records: 40 pairs, 1.3968 h, all dated 2026-12-11 10:25–11:47 UTC. `pgrep -x llama-server` finds nothing. |
| A4 | PASS | Judgement item, supported. Re-derived: every candidate's decode/prefill/VRAM/swap/faults from its JSON (S1 23 candidates, S2 8); the six choice rules are followed (PLE 115.16 vs 109.85; KV 89.07 vs 87.38 inside the 2 % tie to the f16 default; expert cache the largest 256 MiB step with ≥512 MiB free; batch 2104.36 prefill; flash on; cache-ram the largest paging decode within 2 % of the best); depths 1–3 all fail R33's identity count, so no depth 2/3 was chosen and no soak/dev run was owed; the expert cache was re-checked with MTP off (10240, 607 MiB free); every measurement in the card's S3 list is in the doc or its JSON. |

## Evidence re-derivation (spot checks that matter)

- PLE table: 89.48/2099.71/14700/1611/104.22/106.89/14; cpu-ot; lazy-on 115.16; lazy-auto
  109.85; lazy-off — all match the five JSONs exactly.
- Expert cache S1: 1024/6656/7936/8192/8448/recheck-8448 match; 8704 "server disconnected",
  9472/12288 CUDA OOM, as the doc says. S2 recheck: 1024/6656/9472/10240/recheck-10240 match;
  10496 disconnected, 11008/12288 OOM.
- MTP: recomputed the 20-pair token streams from `logprobs` (not just `tokens`): identical 1/1/0,
  early divergences 12/10/8 — exactly the doc's table. Medians 108.1/109.6/102.3 re-derived
  (108.1103, 109.5717, 102.2741).
- Final configuration: parse-equal to the recheck-10240 candidate (no TOML value differs), and
  its sampling equals `configs/bench/step2/model.toml`'s D21 thinking values. The reported
  76.43046356424924 / 2242.266420373856 / 88.77611293440005 t/s figures match the JSON; the
  1553.46 ms paging total is `task 300` in the recheck server log, whose eval line is 88.78 t/s.
- Jobs: S1, MTP and recheck `status.json` all exit 0; the MTP scratch script used
  `docs/recon/step2/mtp-prompts.jsonl`, `--head builtin`, depths 1–3.

No BLOCKER or MAJOR finding: the executor's report and this re-run agree, the evidence files
are machine-produced and hash-stable, and the cards' settings are stock llama-server options.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `configs/bench/step2/server/qwen4-64k.toml:18`; `data/bench/probe/step2/probe-20261211T102300Z/kv_cache-f16.json`, `kv_cache-q8_0.json` | The comment says "q8_0 was 1.93% slower". Against the best speed (f16 89.0653 t/s), q8_0 (87.3798 t/s) is 1.892% lower; 1.93% is the reciprocal (f16 relative to q8_0). Both readings are inside the 2% tie, so the default-f16 choice is unchanged. Write 1.89% (or state the ratio's direction). |
| F-2 | MINOR | FIX-DOC | `docs/recon/step2/probe.md:145`; same file's MTP table line 136-140; `data/bench/probe/step2/mtp-20261211T111956Z/mtp-check.json` etc. | "the divergences that do occur are early" is contradicted by the table's own data: 7 of 19 (depth 1), 9 of 19 (depth 2) and 12 of 20 (depth 3) differing streams first diverge at or after index 32. The verdict is unaffected — the identity count alone fails R33 — but the sentence overstates the evidence. Say "many first diverge early; the identity count alone fails R33". |
| F-3 | MINOR | FIX-DOC | `docs/recon/step2/probe.md:27` vs `:190`; `data/bench/probe/step2/probe-20261211T113411Z/expert_cache-recheck-10240.json` | The S1 preamble says prefill is "about 8,192 new tokens at about 24K depth", but every recorded candidate has `prefill_prompt_n` 9,197–12,265 with 21,600–24,668 cached, and line 190 itself says 12,265 new at 21,600. The per-candidate actuals are recorded, so the comparison stands, but the description should state the actual range. |

## Task verdict

accepted

## What I did not verify

- Did not re-run the GPU probe (S1, MTP, recheck). The card marks S1/S2 "not redo-safe", the
  measurement is device- and load-dependent, and the acceptance commands are cheap. I re-ran
  only acceptance and re-derived all numbers from the committed data and logs.
- Did not verify that the two dev-task test suites were actually running during each paging
  window. `default_paging` starts them in threads and silently drops a suite that raises
  (`src/smallbench/step2/probe/base.py:471-513`), and no container outcome is committed. The
  paging `decode/swap/major_faults` values themselves are raw and recorded; this is a
  reproducibility limit of the probe tool, not a change in T-216.
- Did not re-tokenize the speed-gate or MTP prompt files; I checked that the MTP job used
  `docs/recon/step2/mtp-prompts.jsonl` and that the 20 outputs are present.
- Did not exercise the `--lazy-mode`/`-ot` env path directly. The server logs cannot show env
  vars; I confirmed the flag name in the pinned binary's `--help`, that each candidate config
  carries the expected keys, and that the five PLE candidates produced distinct measurements.
- Did not run the non-GPU test suite or ruff; T-216 changed no `src/` or `tests/` code.
- Did not assess the operational consequence of the recorded `majflt rate = 0.0 /s`: the health
  check warns on any positive rate (`scripts/step2-health.py:458-461`), which the document
  itself notes. That is faithful to the measurement, but the planning chat may want a floor
  before the campaign.
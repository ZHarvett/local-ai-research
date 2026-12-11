# Review T-240 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1017 — the single model configured for executor and reviewer
(`.workflow/config.toml`). Reviewed from the committed tree (`4473d84`) against the card, the
acceptance record, the archived evidence and the raw JSON, without the executor's reasoning.
The diff reviewed is `0dc62fc..HEAD`.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-240` myself (run 2, failures: 0; record
`.workflow/acceptance/T-240.json`). No GPU or exclusive-machine task was in progress, so nothing
was deferred; none of the acceptance commands is heavy. I also re-derived every comparison
number from the committed JSON, the server logs and the ledger.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Exit 0; `MTP-DIAG verdict=BUG …` is present and `check_doc_numbers.py` passes on both `mtp-diagnosis.md` and `probe.md`. |
| A2 | PASS | Exit 0; the verdict is BUG, so the command's second branch applies — `configs/bench/step2/server/qwen4-64k.toml` is unchanged and contains no `E-055` (git diff confirms it is not in the task's file list). |
| A3 | PASS | Exit 0; `KIND probe hours=1.54 cap=6.00`. Independently re-summed: 1.5358 h cumulative, including T-240's 8 pairs (500 s). |
| A4 | PASS | Exit 0; `pytest -m "not gpu"`, `ruff check` and `ruff format --check` all pass (375.4 s in this run). |
| A5 | PASS | Exit 0; no `llama-server`, `s2-devsmoke` is `NOT-STARTED`, and `docs/progress-log.md` has the T-240 entry. |
| A6 | PASS | Judgement item, re-derived: S3's fixed rules applied to R0–R3 give exactly BUG (TOOL no, NOISE no, BUG yes); all four comparisons used the same 20 prompts and greedy settings on fresh servers; the final config did not change; depths 2 and 3 were not tried; every acceptance item has a test or a recorded check. |

## Evidence re-derivation

- **R0–R3 identical counts** (`data/bench/probe/step2/mtp-diag-20261211T141149Z/R*.json`):
  recomputed 1/20, 20/20, 20/20, 20/20. R0 has 19 differing streams; the first divergences,
  gaps and ranks match the document's table and the S1 depth-1 table exactly.
- **S1 depth tables** (`mtp-s1-analysis.json` + T-216's `mtp-check.json`): recomputed every
  first divergence, MTP-off top-2 gap and MTP-on token rank for all 58 differing streams across
  depths 1–3 — 0 mismatches. Draft acceptance recomputed from the three MTP-on server logs:
  0.815396, 0.742658 and 0.628270 (document rounds 0.8154, 0.7427, 0.6283).
- **S3 classification**: TOOL no (temperature 0 / top_k 1 recorded, configs differ only in
  `spec_type`/`spec_draft_n_max`, R2 differs 0 while R1 differs 0); NOISE no (prompt 20 gap
  1.748535 nats and prompt 14 outside top 2); BUG yes (same two). Verdict BUG is forced by the
  rules fixed in E-055.
- **R0 reproduces T-216**: R0's reference and other token streams equal T-216's depth-1 off/on
  streams in 20/20 prompts, and the 8 server directories under `data/logs/probe-mtp-diag-*`
  match the 8 ledger pairs (14:11:52–14:20:21 UTC).
- **Configs**: per-run `server.toml` confirms R0 differs only in the MTP keys at 8448; R1 is
  off/off at 10240; R2 is depth-1/depth-1 at 8448 (a repeatability control); R3 is off at
  10240 vs off at 8448. The final server config is byte-unchanged.
- **Prompts**: all four R files' 20 prompt SHA-256 values match `mtp-prompts.jsonl`; the 20
  prompts are the same set in every comparison.
- **Ledger**: 8 `probe` start/end pairs, all paired, 500 s total; cumulative probe 1.5358 h of
  the 6.00 cap. No unpaired line was introduced.

No BLOCKER or MAJOR finding: the executor's report and this re-run agree, and the raw evidence
is machine-produced and internally consistent. The findings below are documentation notes.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `docs/recon/step2/mtp-diagnosis.md` §S2 (R2 line); `data/bench/probe/step2/mtp-diag-20261211T141149Z/configs/mtp-diag-r2-{reference,other}.toml` (both `moe_cache_mib = 8448`) | R2 is a repeatability control (depth 1 at 8448 against itself), not a cache comparison. The diagnosis doc's "R2 MTP depth 1 against MTP depth 1 at expert cache 8448" can be read as a 10240-vs-8448 comparison, which the run was not. The progress log and the upstream draft already say "against itself". Add that wording in `mtp-diagnosis.md`; no number or verdict changes. |
| F-2 | MINOR | FIX-DOC | `docs/bench/step2/probe-tools.md` (lifetime table and result lines); `src/smallbench/step2/cli_probe.py:32` (`mtp-compare`); `src/smallbench/step2/probe/mtp.py:32` (`MTP_EXPECTED_MINUTES = 25`) | The new `step2 mtp-compare` subcommand is not listed in `probe-tools.md`; R25 says each probe tool states its expected lifetime there. It reuses `mtp-check`'s 25 min / 30 min reservation, which the ledger confirms. The T-240 card's `files_write` did not include `probe-tools.md`, so add the row in a card that names the file (e.g. with T-220). |
| F-3 | NOTE | none | `docs/progress-log.md` T-240 entry; `git diff --stat step-1-final -- tests/bench` | The rule-2 proof command (`git diff --quiet step-1-final -- … tests/bench`) is red because T-239 changed `test_admit.py`/`test_endpoint.py` under E-052. T-240's changed test file (`tests/bench/test_step2_probe.py`) is not in `step-1-final`, and the executor disclosed the reason. Not a T-240 defect. |
| F-4 | NOTE | none | `docs/recon/step2/mtp-diagnosis.md` §S1; `data/bench/probe/step2/mtp-s1-analysis.json` (`sampling_evidence`) | The greedy settings are the code path's body (`generation_body`), not a captured wire body, because the stored responses and server logs do not carry them. The document states this. The TOOL rule is still satisfied: both modes use the same builder, and R1/R2 show each mode is deterministic. |
| F-5 | NOTE | none | `docs/upstream/llamacpp-mtp-qwen4-output.md`; `docs/recon/step2/mtp-diagnosis.md` §S4 | The six upstream issue/PR states were not independently re-checked by this reviewer (no GitHub read was made). The draft is explicitly unfiled, and no escalation was owed because the search found no merged fix; this rests on the recorded search. |

## Task verdict

accepted

## What I did not verify

- Did not re-run the GPU comparisons. T-216's raw runs already exist, S4's BUG path was
  applied, and every number is re-derivable from the committed JSON and the (gitignored) server
  logs; the acceptance has no GPU item. I did not independently reproduce the token streams by
  re-querying the server.
- Did not verify the upstream issue/PR states with GitHub (`#34210`, `#34213`, `#23335`,
  `#34117`, `#33673`, `#34216`); the issue draft is not filed, and this claim is recorded, not
  independently confirmed.
- Did not re-tokenize `mtp-prompts.jsonl`; I verified the four comparisons' prompt SHA-256
  values equal the prompt file's.
- Did not re-check the pinned binary's SHA-256 or the C2 model file; both are outside this card
  and were verified in T-214/T-216.
- Did not read the executor's session reasoning (not available). Did not inspect the
  `scripts/step2-health.py` "newest speed-gate median" path, which belongs to the NOISE branch
  and was correctly not taken.
- Did not run `pytest` from a pristine checkout; the acceptance run used the current tree with
  only the uncommitted acceptance record.
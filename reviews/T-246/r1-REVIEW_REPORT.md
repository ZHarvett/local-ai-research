# Review T-246 (cycle 1)

## Model

deepseek-v4.1-flash-1017 (executor and reviewer share one configured model).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-246` myself (run 2, failures 0): A1–A4 exit 0, A5 is the
manual item and was re-derived independently from the committed records, the tool output and
`effortctl/policies/v2.toml`. Git HEAD `a3a8259`. The evidence file still hashes to the value
recorded at accept time (`docs/bench/step2/policy-check.md` `6211b4dd…`, 22,524 bytes).

| item | verdict | note |
|---|---|---|
| A1 | PASS | Re-ran the exact command: exit 0. Exactly one line starts with `DEVCHECK` (`policy-check.md:110`): `DEVCHECK config_errors=0 policy_mismatches=0 classes_reduced=1/1 classes_insufficient=4 limit_replies_B=1 limit_replies_E=0 solved_B=5 solved_E=5 time_ratio=0.934 verdict=PASS`. The T-219 line is quoted inline after "Verdict under T-219's rule:" (line 11) and the `policy_mismatches=20 classes_reduced=2/4` text is retained. "Re-run under decision E-069" is present (line 98). |
| A2 | PASS | `sha256sum effortctl/policies/v2.toml` → `8eb2cc81cdd3827cbe96ead1ba7c8bfbf7d44ce1cc6b5b4d16b9ba8c4bd45b73`, matching the `Result: policy FROZEN` line; `echo "$S  $F" | sha256sum -c` passes; `configs/bench/step2/arms.toml:22` names `effortctl/policies/v2.toml`. All 10 `s2-devpolicy2` records carry `policy_sha256` = that value. |
| A3 | PASS | `tools/check_doc_numbers.py docs/bench/step2/policy-check.md` exits 0 (it reports "no decimal numbers to check", so this check is weak — the key figures were re-derived by hand, below); `git status --porcelain -- data/bench/runs data/bench/env effortctl configs` is empty. |
| A4 | PASS | Re-ran the exact command: exit 0. A separate `uv run pytest -q -m "not gpu"` gives `1782 passed, 2 deselected in 381.32s` (executor claimed 1782 passed); `ruff check` and `ruff format --check` passed as part of the accept command; the `step-1-final`/`1723d15` test-file guards pass. |
| A5 | PASS | Independently re-derived: `pgrep -x llama-server` empty and the protected paths are clean (no GPU, no record changed); `step2 devcheck s2-devsmoke s2-devpolicy2` reproduces the document exactly (`LEFT-OUT health=10 title=10`; `success` 43 of 701 baseline replies above 2,048, mean 544.9 → 474.0; `first`/`compaction`/`error`/`other` descriptive; 1/1 reduced); the per-class means and "above budget" counts match to the decimal; `compaction_summary.summarize_series` reproduces both E-064 rows (`B 46/11/9/34/37/34`, `E 42/0/2/40/40/40`, medians 2069.5 and 2048, p90 8192/2048, max 8192/2056); T-219's FAIL and its tables remain on record. The checker diff only implements E-069's two rule changes; the four required tests are present and pass. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | NOTE | FIX-DOC | `.workflow/state.json` (T-246 `steps_done: ["S1","S2"]`), `PROGRESS.md` last events (no S3 step-done), card T-246 (S1–S3), `docs/progress-log.md` T-246 entry | S3 was executed (freeze line, tests, progress-log entry, commit) but never recorded with `wf.sh step-done T-246 S3`; the task is now terminal, so `step-done` refuses. The kit's `cmd_done` does not require every step (precedent: T-217 has `["S1"]`), so this is bookkeeping only. Record the gap in the close-out; no acceptance impact. |
| F-2 | NOTE | FIX-DOC | Card T-246 `files_write`; `git diff a5dfe9a..HEAD -- tests/bench/test_step2_report.py`; `docs/progress-log.md` "Deviation" sentence | `tests/bench/test_step2_report.py` is outside the card's `files_write`. The change is necessary — three devcheck tests/fixtures encoded the superseded rule (B replies at 100 tokens against 1,024/2,048 budgets, and `print_table`'s former first line) — and no assertion about a condition or threshold changed. The progress log documents it; add the file to `files_write` if the card is ever revised. |

## Task verdict

accepted

## What I did not verify

- The executor's chat reasoning and final session report; a reviewer does not have them. I read
  only the card, `docs/decisions.md` (E-069), `escalations/E-069.md`, the progress-log entry,
  the commits, the evidence document and the raw dev records.
- The GPU-side provenance of the 10 `s2-devsmoke` and 10 `s2-devpolicy2` runs (T-218/T-243/T-249
  accepted scope). I took the record and proxy-log files as given and re-derived every T-246
  number from them.
- The internal correctness of `reclassify`/`effective_attempt` beyond what the new tests and the
  reproduced outputs exercise; I did not write an independent classifier.
- The semantics of `tools/check_doc_numbers.py`: on this document it reports "no decimal numbers
  to check", so its exit 0 proves little; I re-derived the per-class means, above-budget counts
  and compaction counts myself instead of trusting it.
- The exact per-line content of every proxy log. I re-ran `devcheck` and
  `compaction_summary.summarize_series` against them, but did not hand-parse each response.
- That the PASS was observed before the freeze line was written: S2 and S3 share one commit
  (`6e37b62`), so temporal order is not provable from git; the document's structure and the
  acceptance evidence are consistent with it.
- The historical T-219 per-class table under the old rule: I confirmed the diff leaves its text
  unchanged but did not re-run the pre-E-069 checker.
- No heavy (GPU or exclusive-machine) acceptance item existed and no heavy task was in progress
  (`pgrep -x llama-server` empty), so nothing was deferred.
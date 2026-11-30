# Review T-125 (cycle 1)

## Model

deepseek-v4.1-flash-1017 — the same model configured for executor and reviewer
(`.workflow/config.toml: model_note`); reviewed adversarially, every claim re-derived from the
run records and the committed tree, without the executor's reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-125` myself (run 3, HEAD `b67cbf0`, 0 failures). The
committed HEAD files hash exactly to the executor's run-2 evidence: report.py `3e5491ab960d`,
test_report.py `3a747d0f1cec`, milestone.json `046238a411d4`, milestone.md `114a3f373f44`.
(A4 re-renders the analysis, so my working-tree copy now differs from HEAD only in
`generated_utc`; the committed values were checked separately.)

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest tests/bench/test_report.py -m "not gpu" -q` → `25 passed in 0.19s`, exit 0. Re-ran independently; also ran `tests/bench -m "not gpu"` → `263 passed in 67.10s`. |
| A2 | PASS | `uv run ruff check src/smallbench/report.py tests/bench/test_report.py` → `All checks passed!`, exit 0. |
| A3 | PASS | `uv run python tools/check_doc_numbers.py reports/bench/milestone.md` → `1 numbers verified, 4 sources`, exit 0. E-034 rule 3's other file, `docs/bench/pilot-decision.md`, also exits 0 (`no decimal numbers to check`); `reports/bench/` holds only milestone.md. |
| A4 | PASS | `uv run python -m smallbench report render milestone` → exit 0. The re-rendered analysis reproduces the committed values exactly (S `1365.300583090379`, T `1546.137164308403`) and changes only `generated_utc`. |
| A5 | PASS | Each claim re-derived (see below): convention 13,786/13,786; audit complete; fixture 12/40/3/2 → 6.0 and 1.5; analysis diff limited to the two token fields plus the timestamp; no run record, ledger line, outcome, scope or R17 decision changed. |

A5 evidence. Over the 204 `data/bench/runs/milestone/*__*__*__a*.json` records:
13,786 `requests[*].usage` entries, **0** where `inputTokens + outputTokens + cacheReadTokens
(absent = 0) != totalTokens`; 172 entries omit `cacheReadTokens`. Recomputing from the raw step
usages over the 172 effective units (the 32 records without `usage_totals` are all
`infrastructure-error`) gives S 9,365,962/6,860 = `1365.300583090379` and T 10,708,546/6,926 =
`1546.137164308403`, matching the rendered analysis. A recursive diff of
`data/bench/analysis/milestone.json` against `4a08a26` (unchanged through `f5aaa84`) reports
only `/extras/S/new_tokens_per_turn`, `/extras/T/new_tokens_per_turn` and `/generated_utc`;
Δ, the ratio, the bootstrap and every criterion value are identical. `git diff --name-only
f5aaa84..b67cbf0` touches no run record, ledger line, scope or R17 decision. The audit in the
progress log is complete: a recursive grep for `input_tokens`, `cache_read_tokens`,
`inputTokens`, `cacheReadTokens` and `cached_tokens` in `src/smallbench` finds exactly the six
cited sites and no others.

Review side effect (disclosure): the wider non-GPU suite includes the Docker-marked end-to-end
stub test (`tests/bench/test_endpoint.py:511`), which by design appends to the real
`data/bench/runs/stub/` and refreshes `data/bench/images/index.json`'s `last_used`. My run left
`data/bench/runs/stub/pandas-dev__pandas-64104__S__14__a1.json` and a refreshed index timestamp
(the campaign already held indices 12–13 from earlier test runs). This is test residue, not
T-125 work, and nothing was deleted.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | NOTE | FIX-DOC | docs/progress-log.md:1106 | The T-125 entry records date, status and key results but omits the `commit` field (and an explicit open-issues line) that §12.5 requires; it was committed inside `b67cbf0`, so it cannot name itself. Optional: append `commit b67cbf0` in the next bookkeeping commit. |
| F-2 | NOTE | FIX-DOC | reports/bench/milestone.md:64-65 | The corrected `cache_reuse` formula has no visible effect in the milestone report — both arms still show `—` — because no milestone request reports `cache_n` (0 of 14,384). The formula itself is right: on the 39 stub requests that do report it, `prompt_total = prompt_n + cache_n` holds, and the new unit test covers the 70/(30+70) case. Optionally note this in the progress log so the unchanged column is not read as a failed fix. |

## Task verdict

accepted

## What I did not verify

- I did not re-derive the correctness of Δ, the time ratio or the R9 bootstrap; I verified only
  that they are byte-identical before and after T-125. Their correctness belongs to the
  accepted T-115 review.
- I did not check that the three new tests fail against the pre-fix code; that they distinguish
  old from new is reasoned from the diff (`(inp - cache_read) / steps` → `inp / steps`;
  `cache_n / prompt_n` → `cache_n / (prompt_n + cache_n)`).
- I re-ran only the non-GPU bench suite; GPU-marked tests were not run (none is relevant to a
  light report task).
- I did not audit token derivations outside `src/smallbench` (e.g. `src/smallpc/`, which is
  Step 0-frozen and out of this card's scope).
- I did not verify the `cache_n` semantics on a measured llama-server run, because none of the
  measured records reports `cache_n`; the 39-request check used the stub campaign.
- The A4 re-render changed only `generated_utc` in the working tree's
  `data/bench/analysis/milestone.json`; I left it in place (read-only review) rather than
  restoring it. The committed HEAD evidence the executor recorded is unaffected.
- I did not inspect the executor's chat reasoning, and no GPU or exclusive-machine work was
  running, so nothing was deferred.
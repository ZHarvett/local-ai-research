# Review T-204 (cycle 1)

## Model

deepseek-v4.1-flash-1017 — the same model configured for executor and reviewer
(`.workflow/config.toml: model_note`); reviewed from the lane-2 worktree at HEAD `72fa84a`
(T-204's commits are `ae8b6f4`, `f6370c0`, `72fa84a`), re-deriving the acceptance and both
generated outputs from the tree without the executor's chat reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-204` myself (run 2 of the lane record): A1–A4 PASS, A5
judgement re-derived below, 0 failures, evidence files unchanged from the executor's record
(`usage-attachment.md` `7a937ad87f19`, addendum `25f5045ea2f5`, tests `ebd2b18af3a2` /
`5b4fa6e6a1e8`). T-202 is marked in-progress with `resources: gpu`, but its claim pid 12405
is not alive, no llama-server is running and no machine lock exists; T-204 has no heavy
acceptance item in any case, so nothing was DEFERRED.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest -q tests/bench/test_usage_match.py tests/bench/test_months.py` → `9 passed in 0.10s`, exit 0. The tests cover matched/unmatched/ambiguous, non-zero cache reads, a duplicate key, a missing usage and a compaction/auxiliary request between main steps. |
| A2 | PASS | `uv run ruff check … && uv run ruff format --check …` → `All checks passed!`, `5 files already formatted`, exit 0. |
| A3 | PASS | `uv run python tools/check_doc_numbers.py reports/bench-addendum-months.md` → `2 numbers verified, 4 sources`; the usage note → `no decimal numbers to check`; exit 0. |
| A4 | PASS | Files non-empty; `data/bench/runs` and `data/bench/analysis/milestone.json` clean; 14 `tests/bench` files at `step-1-final` are byte-identical (`git diff --quiet` exit 0). The check is non-vacuous — `step-1-final` has 14 files under `tests/bench`. |
| A5 | PASS | Judgement re-derived, not copied: no Step 1 record, report or existing test changed (the task diff is all additions); both generated files reproduce byte-for-byte from the tree; the re-scored totals equal R_S = 0.349 / R_T = 0.407; the as-recorded counts equal the analysis's month table (one 0.1 pp rate-rendering cell differs — F-1); fixtures carry non-zero cache reads. |

### Re-derived evidence (not copied from the executor)

- **S1 bug count.** My own script over the 204 milestone attempt files, using
  `stats.effective_attempt` (172 effective runs) and the card's definition, gives **166 of 172
  runs** with at least one disagreeing attachment and **12,623 of 13,786** attached usages,
  exactly the note's figures. The documented example is real: request `task` 2 of
  `agronholm__anyio-1134__S__0__a1.json` has `(prompt_n, predicted_n) = (6797, 148)`, which is
  the usage attached to request `task` 0.
- **S2 rematch.** Regenerated with `usage_match.rematch()` into `/tmp`: counts
  `records=172 skipped=32 requests=14384 matched=13710 unmatched=598 ambiguous=76`, and the
  output is byte-identical to the committed `data/bench/analysis/step1-usage-rematched.jsonl`
  (`sha256 5e2eb798…`). All 32 transcript-less files are infrastructure-error attempts; all 172
  records' parsed step counts equal `usage_totals.steps`.
- **S3 month tables.** Regenerated with `months.run()` into `/tmp`: both
  `data/bench/analysis/step1-months.json` (`410906dd…`) and
  `reports/bench-addendum-months.md` (`25f5045e…`) are byte-identical to the committed files.
  The only re-scoring change is the two raullenchai S runs recorded resolved at 1974 s and
  1707 s (both 2026-05): rescored totals 30/86 and 35/86, observed 32/86 and 35/86.
- **Step 1 inputs.** `git diff --name-status b0008ac..72fa84a` is all `A` (new files only):
  no Step 1 record, test, report or analysis file was edited. `docs/recon/step1-agent-time-
  analysis.md` differs from the `step-1-final` tag only because it was added afterwards by
  `de797dd` (2026-12-02); T-204 does not touch it.
- **Command.** `uv run python -m smallbench step1extra {rematch,months}` is registered and
  auto-discovered (`src/smallbench/cli.py:20-24`); both subcommands parse.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `reports/bench-addendum-months.md:24,30` vs `docs/recon/step1-agent-time-analysis.md:289`; `src/smallbench/months.py:137-163,165` | The observed table's 2026-03 T rate renders as **6.2%** (1/16 with Python's round-half-even) while the reference analysis shows **6.3%** (round-half-up). All counts reproduce and no total moves; `check_observed` compares counts only. The addendum's sentence "reproduces the month table" (line 24) is therefore one rounding cell short. Cheapest sufficient fix: reword to "reproduces the month table's counts" (or state the rounding convention). Do not touch the data. |
| F-2 | NOTE | FIX-DOC | `docs/step-1-closeout-snapshot.md` (no `166`); `docs/recon/step1-agent-time-analysis.md:33` | The card's S1 says the close-out snapshot records "166 of 172", but that file contains no such figure; the figure lives in the agent-time analysis. The recomputed count is 166, so no escalation is triggered and the note correctly cites the analysis. Correct the card citation at the next plan revision (card text is outside this task's write set). |

## Task verdict

accepted

## What I did not verify

- I did not read or request the executor's chat reasoning; every check above is from the tree,
  the committed records and my own re-runs.
- I did not independently re-implement the R9 bootstrap/statistics; I compared the regenerated
  totals to `data/bench/analysis/milestone.json` (86 runs, rates 0.34884 / 0.40698), not to a
  fresh statistics run.
- I did not inspect all 14,384 rematched lines against the dsh transcripts; I used the module's
  parsing, the documented example, the count invariants and byte-identical regeneration.
- I did not run the CLI writing into the repo (only `--help` plus the module functions writing
  to `/tmp`); this avoids leaving the tree dirty but means the default output paths were not
  exercised end to end.
- The Step 1 records store **absolute** transcript paths
  (`/mnt/data/local-ai-research/data/bench/transcripts/...`). Re-running `step1extra rematch`
  from a checkout at another path would fail loudly; I verified the committed output instead.
- I did not verify the 12,623/13,786 figure against the analysis's own script output beyond
  my independent recomputation reproducing the same numbers.
- T-202 (lane 1, gpu) is marked in-progress with a dead claim pid; I did not run its work or
  check whether it should be resumed. No heavy item was run or deferred for T-204.
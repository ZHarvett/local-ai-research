# Review T-243 (cycle 1)

## Model

deepseek-v4.1-flash-1017 (executor and reviewer share one configured model).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-243` myself (run 2, failures 0): A1–A5 exit 0, A6 is
the manual item. I also re-ran `step2 check-record`, `step2 shares` and `step2 series
status` directly, and re-derived the decision-point and policy numbers from the committed
run records and proxy logs (see A2/A6). Git HEAD `7ea966c`.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `STEP2 s2-devsmoke ESCALATE blocks=10/10 runs=10 excluded=0 counted_hours=0.00 uncounted_hours=19.83 reason=escalate-link` matches the regex; `docs/bench/step2/decision-point.md` contains `E-058`. The status line is identical to the newest session summary (`s2-devsmoke-20261211T192645Z-summary.txt`). |
| A2 | PASS | The SHARES line matches the regex and the tool. I recomputed all six components independently from the 10 `data/bench/runs/s2-devsmoke/*.json` records (D32 formulas, ms→s): reasoning 6607.8 s (53.9%), output 2802.8 (22.8%), cache-miss prefill 558.0 (4.5%), other prefill 368.6 (3.0%), compaction 0.0 (0.0%), non-server 1929.9 (15.7%); pooled agent time 12,267.0 s. Every figure equals `data/bench/analysis/s2-devsmoke-shares.json` and the doc. |
| A3 | PASS | `verdict=KEEP` present (SHARES line) and `tools/check_doc_numbers.py docs/bench/step2/decision-point.md` exits 0. The KEEP verdict itself is correct under D32: reasoning 53.9% is the largest share and exceeds 15.0%. |
| A4 | PASS | `effortctl/policies/v1.toml` exists and `configs/bench/step2/arms.toml` `[arms.E]` points at it; `pytest -q effortctl/tests`, `ruff check`, `ruff format --check` and `check_doc_numbers.py effortctl/docs/policy.md` all exit 0. |
| A5 | PASS | `git status --porcelain -- data/bench/runs data/bench/env docs/bench effortctl configs` is empty. The only working-tree change is `.workflow/acceptance/T-243.json`, written by my own `wf.sh accept` re-run; nothing under the five guarded paths moved. |
| A6 | PASS | Verified, not just asserted: (a) the doc's six shares and the sensitivity paragraph reproduce from the records/proxy logs — with the 46 compaction and 10 title content markers reclassified, reasoning is 40.0% and compaction 24.2%, exactly as written; (b) the policy's per-class table reproduces from the 10 records — first 20 req/540 tok/median 17/p95 86/max 96, success 701/375462/158/2196 (12 null), error 57/30948/200/2164, other 81/160915/825/8192, repeat and compaction 0, and the 43/689 and 4/57 over-budget shares match the doc (40.0% and 33.3% of reasoning time); (c) the budgets follow the stated rule and stay inside D31's set `{none,1024,2048,4096,8192,12288}` with D23's `high` level; (d) `switching="cache-unsafe"` matches R29's outcome, and `test_policy_v1.py` proves `apply_policy` sets only `reasoning_budget_tokens` and asserts all six class mappings; (e) T-218's commits contain what the progress log says — `dc763f3` (10 records, start snapshot/summary, 20 ledger lines), `75ec5bd` (decision point + shares json), `fb6a912` (v1.toml, tests, policy.md, arm E); nothing was redone. |

## Findings

No findings. Every acceptance item passed re-derivation; the evidence files' numbers
support the claims, and no hash/file mismatch was found.

| id | severity | action | evidence | required action |
|---|---|---|---|---|

## Task verdict

accepted

## What I did not verify

- The GPU-side link facts behind E-058 (the 350 counted per-run samples all Gen4 x8 and the
  420 empty series-sampler lines). I read E-058 and the committed `link_samples`, but did not
  parse all samples or re-run `nvidia-smi`.
- T-215's cache-unsafe finding and the budget-field cache result (R29). I took the committed
  `effortctl/policies/passthrough.toml` / T-215 record as the input; re-running that probe is
  GPU work and out of this card's scope.
- The full repository test suite; only A4's `effortctl` tests and lints were run. I did not
  re-run the `-m "not gpu"` suite.
- The shares tool's implementation in `src/smallbench/step2/` (T-211's accepted scope). I
  verified its output against an independent recomputation from the records, not its code.
- The session log at `/tmp/local-ai-research-step2-jWHst2/session.log` (outside the readable
  sandbox, as E-058 records).
- The proxy logs beyond the request bodies used for content markers and the timing fields
  used for the sensitivity recomputation; I did not audit them line by line.
- No heavy (GPU or exclusive-machine) items were deferred: T-243's acceptance is light and no
  GPU task was in progress.
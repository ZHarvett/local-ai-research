# Review T-110 (cycle 1)

## Model

Running as: qwen4-max-preview (the config's single executor/reviewer model).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-110` myself (run 3, 0 failures; matches the
executor's runs 1 and 2 in .workflow/acceptance/T-110.json). All items are light
(resources: light, no GPU/container); nothing deferred despite the admission job
running in the main checkout — this review only read data/bench/admission/ and
never wrote it. A5 was re-derived from scratch: the prior review pass left no
T-110 report (the worktree root held a stale T-108 report, archived under
reviews/T-108/), so every clause below was checked against docs/bench/design.md
and the code, not taken on trust.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest -q tests/bench/test_stats.py tests/bench/test_sets.py tests/bench/test_pilot.py tests/bench/test_report.py` exit 0. The tests are substantive known-answer tests, not stubs: I independently re-derived the hand-computed variance cases (one-missing-run: v_obs 1.125, w_S 0.5, w_T 0, v_task 0.75, SE_ach 0.75 > SE_proj sqrt(0.5); complete design: SE_ach == SE_proj; ln t: v_task 0.5, SDD exp(1.4)), the 10-pp construction, the 25%-zero-resample ratio case, N_c = min(60, 1+floor(35/0.8)) = 44, block hours 4x(120+600)/3600 = 0.8, projected total 10+(60-1)x0.8 = 57.2, and the K=10 denominator case (8/10 at 20 min < 90%, 10/10 at 30 -> recommend 30). The two 200-replication planted-variance tests use correct models (E[within-task sample variance of 2 Bernoulli] = p(1-p); grid-integrated clipped-normal planted values) with stated tolerances. |
| A2 | PASS | `uv run ruff check src/smallbench tests/bench && uv run ruff format --check src/smallbench tests/bench` exit 0. |
| A3 | PASS | `criteria check --help` lists B4; `pilot analyze --help` names campaign. CLI contracts match the card: `criteria check B<n> --campaign C` prints one line `B<n> PASS`/`B<n> FAIL <reason>` and exits 0/1 (commands/criteria.py); `sets verify FILE...` exits 0 only when verify() returns no problems. |
| A4 | PASS | `git status --porcelain -- src/smallpc` empty. The committed diff 88dcf53..e10a1f7 is 2953 insertions, 0 deletions, all in files_write plus the kit acceptance record, escalations/E-021.md and one stub data record (F-5). No Step 0 frozen file touched. |
| A5 | PASS (judgement) | Clause by clause against design.md: **R9** — inclusion (both arms n_ia>=1, missing run never unresolved, N stated), R_a mean of per-task means, Delta in pp, ratio gated on R_S>0 and >=99% positive resamples, t=cap only for time-cap stops (request-cap keeps observed time), m_ia mean ln t, time ratio exp(mean diff), two-level bootstrap (10,000, seed 20261116, tasks with replacement then each arm's runs independently with replacement, one draw carries outcome+ln t, single run resampled as itself — verified in _bootstrap's shared task_idx and per-arm run_idx), percentile 2.5/97.5, d_i/v_obs(ddof=1)/w_a(exactly-2 tasks)/v_task(max(0,.))/SE_ach/SE_proj exactly as written and equal at complete design, SDD 2.80xSE in pp and exp() for ln t, not-estimable case, pass@2 over all tasks with 2 valid runs in that arm with its N. **R18** — resolved iff resolved and t<=c, time min(t,c), and build_tasks raises if the decided cap exceeds a run's own cap (c<=c0 guard). **D13** — pooled arm-blind (labels dropped before any statistic; pool sorted by arm-independent key; shuffle-invariance tested on JSON and doc), valid runs only, per-cap re-scored rate labelled "pilot, not a result", resolved-time distribution, share at cap (t>=c), block hours 4x(mean non-agent per attempt + mean min(t,c)), N_c formula, assumed-variance illustration 2.80x0.30/sqrt(N_c) and exp(2.80x0.50/sqrt(N_c)) labelled "assumption, not measured", K>=10 smallest-c-90% rule with K denominator, inconclusive below 10, flag k<=1 or k>=v-1, per-option soft-target question, blinding paragraph, ledger never lowered. **E-021** — projected total = ledger + (admitted milestone - completed blocks) x block hours, exactly the recorded reading (b) (decision 4e00b07); N_c unchanged; doc and tests name E-021. **R10** — only Delta (primary, with its ratio) and the time ratio (secondary) under "Results (R10)"; per-arm summary and extras labelled exploratory; variance section gated until status COMPLETE in both JSON and markdown (tested both directions); infra count and server time reported separately; excluded units with reasons; slot count and per-slot context beside every table. statistics.md carries every formula, both rationale sections, the re-scoring rule, the assumed-variance example (0.1084 -> 10.84 pp; exp(0.1807) = 1.198, re-derived) and a sources line; check_doc_numbers: 3 numbers verified. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | NOTE | (process; this report is the fix) | worktree REVIEW_REPORT.md before this review; reviews/T-108/r1-REVIEW_REPORT.md | The prior review pass's claimed T-110 report did not exist — the worktree root held the archived T-108 report. This cycle re-derived the whole review from the card, design.md and the code. No executor defect; recorded so the cycle history is honest. |
| F-2 | NOTE | (informational) | src/smallbench/stats.py:217 vs src/smallbench/report.py:161-165 | stats.analyze computes variance_components unconditionally; report.py then replaces it with a gated dict unless status is COMPLETE. R9's "computed only after COMPLETE" holds for every written/reported artifact (nothing pre-COMPLETE leaks), but the values are transiently computed. No observable difference; a literal-compliance refactor would pass a flag into analyze. Not worth a change now. |
| F-3 | NOTE | FIX-DOC (optional, one sentence) | src/smallbench/stats.py:124-129; docs/bench/statistics.md:62-72 | When the ratio is reported (R_S=0 in <=1% of resamples), _ci drops the non-finite ratio resamples before taking percentiles. R9 does not specify this convention; at most 1% of resamples are affected. Add one sentence to the bootstrap section stating undefined-ratio resamples are excluded from the ratio percentile. Module internals are within the card's decision rights, so this is a disclosure nicety, not a violation. |
| F-4 | NOTE | (informational) | src/smallbench/pilot.py:131 | N_c clamps the floor term at 0 (max(0, ...)), deviating from D13's literal formula only when ledger hours > 45 — unreachable for the pilot, whose ledger is bounded by D13's 15-hour strict limit. Sensible guard; no action. |
| F-5 | NOTE | (informational) | data/bench/runs/stub/pandas-dev__pandas-64104__S__4__a1.json; commit c5c69af | A stub infrastructure-error record (dsh exit 127, harness-start, campaign "stub", cap 5 min) written by the docker-marked endpoint test during the full-suite run under admission-job docker contention was committed, not deleted — outside files_write but required by the append-only data rule, disclosed in the commit message, and never entering any result (R10; campaign "stub" is not analysed). Same pattern T-109's decision kept. |
| F-6 | NOTE | (informational) | src/smallbench/criteria.py:112-125 | B3 requires per-slot 65536 on every non-infra record and on infra records only when props is present. An infra attempt whose server never became healthy has no /props; failing B3 on it would contradict B1's <=5% exclusion allowance. This is the coherent reading of B3; recorded as the judgement it is. |

No BLOCKER or MAJOR. The executor's acceptance runs and my re-run agree on every
item, and every number I re-derived matched.

## Task verdict

accepted

## What I did not verify

- No GPU, container or measurement work was run or re-run. This review is pure
  code/test/doc verification on synthetic data; the admission job in the main
  checkout was left untouched (its files read-only, never written).
- I did not re-run the full BENCH_CI_CMD suite (the card requires only the four
  test files, ruff and the help greps); the executor's commit c5c69af mentions a
  full-suite run, which I did not reproduce.
- I read test_report.py's R18/R10/gating/criteria test bodies and all test names,
  and test_sets.py's names only — its 8 bodies were not line-by-line re-derived
  (they passed in my accept re-run).
- sets.py takes candidates.json already in D12 order and the admission job's
  `set` assignment as given; I did not re-verify T-107/T-112's canonicalization,
  seeded shuffle or dev-first fill (those are accepted cards' scope).
- The campaign-side D13/R16 logic (8-block/15-hour pilot stop, INTERIM status,
  block-boundary projection, night sampler) is T-111's; only the standalone
  analysis/render/check contracts were exercised here.
- E-021's decision authority (driver under standing authorization, flagged for
  planning-chat overrule) is a process matter for the planning chat; I verified
  only that the code matches the recorded decision text.
- I did not read PLAN.md whole or the executor's chat reasoning.

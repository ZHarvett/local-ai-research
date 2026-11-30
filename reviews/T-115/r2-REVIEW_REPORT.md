# Review T-115 (cycle 2)

## Model

deepseek-v4.1-flash-1017 — the same model configured for executor and reviewer
(`.workflow/config.toml: model_note`); reviewed adversarially, without the executor's
reasoning: every number re-derived from the 204 run records, the ledger, the analysis JSON and
the committed tree.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-115` myself: run 4, start `2026-11-30T18:10:21Z` at HEAD
`014c067`, **0 failures**. Evidence hashes on disk match the run-3 record the closure rests on:
`reports/bench/milestone.md` `114a3f373f44`, `docs/bench/milestone-conditions.md`
`b571ac171a6f` (the F-2/F-4-fixed version), `data/bench/analysis/milestone.json`
`a8ce690947ed`. The report and analysis JSON are byte-identical to cycle 1; only the conditions
doc changed (`b0368145` → `b571ac17`), in the two lines `0f3094a` claims to change.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run python -m smallbench campaign verify milestone` → `VERIFY milestone problems=0`, exit 0 (28 bytes). |
| A2 | PASS | All six `B<n> PASS` lines present. I also re-ran each criterion against the campaign: `criteria check --campaign milestone B1..B6` → six `PASS` with exit 0. |
| A3 | PASS | `check_doc_numbers.py` → report `1 numbers verified, 4 sources`; conditions doc `21 numbers verified, 15 sources`; both exit 0. |
| A4 | PASS | `smallbench ledger total` → `GPU_HOURS 47.81` ≤ 60.0; my own pairing of all 244 ledger start/end lines gives `47.8068` h (milestone 46.6827 + smoke 0.5247 + spike 0.5994), matching the conditions doc. |
| A5 | PASS | Every report number re-derived from `milestone.json` and the records (below): the four R10 quantities, both SDD scales, per-arm rates, all extras, the infra totals, and the ledger all match; the cap is re-scored at 20 on every run including the pilot's; all six tables carry the slot/context line; no excluded units; only the 32 R17 a2 re-runs exist. |

Independent re-derivation (not the prior review's numbers, recomputed from raw records):

- Δ **5.813953 pp**, CI **[−5.813953, 18.604651]**; ratio **1.166667**, CI **[0.851852,
  1.684211]**; time ratio **0.9741807**, CI **[0.862949, 1.096771]** — all identical to
  `milestone.json` and the report. I reproduced the R9 bootstrap (10,000 resamples, seed
  20261116, tasks then runs, independently per arm) from the records; its percentile CIs match
  byte-for-byte and `R_S > 0` in 100% of resamples.
- Variance reproduced: outcome v_obs 0.109635, w_S 0.093023, w_T 0.104651, v_task 0.010797,
  SE 0.050494, SDD 14.138 pp; ln t 0.098836 / 0.136034 / 0.139118 / 0, SE 0.056564, SDD 1.171609.
- Per-arm: S 86 effective runs, rate 30/86 = 0.348837, pass@2 19/43 = 0.441860; T 86, 35/86 =
  0.406977, pass@2 22/43 = 0.511628.
- Extras reproduced exactly: S 6,860 turns, 1,365.3 / 557.2 tok/turn, max ctx 54,371, peak VRAM
  14,973 MiB, time-cap 22, req-cap 3; T 6,926 turns, 1,546.1 / 593.2, max ctx 56,550, 15,303,
  22, 3. All 204 records `escalate: false`. Infra: 32 attempts (28 server-health + 4 container),
  766.0 server-seconds = 0.213 h; the only a2 records are the 32 re-runs of those a1 infra
  attempts, so nothing was re-run beyond R17.
- **Cap applied to the pilot.** The 32 effective pilot units carry `cap_minutes: 45` and all are
  re-scored to 20. Exactly two S runs (`raullenchai__rapid-mlx-289`, indices 0 at 32.9 min and 1
  at 28.45 min, `limit_hit: null`) resolve at a 45-minute cap but not at 20; the analysed Δ is
  5.81 pp at cap 20 versus 3.49 pp at cap 45. So the rendered primary analysis counts both
  unresolved under D14/R18 — E-035 rule 3's condition is already satisfied by the data.
- Context/ledger: `scope.json` cap 20, N 43; context S slots=4, T slots=1, both ctx 65536;
  per-night GPU 3.21 / 8.57 / 12.76 / 1.30 / 5.41 / 12.49 / 2.94 h and cumulative "ledger after"
  4.20 / 12.90 / 25.66 / 26.97 / 32.38 / 44.86 / 47.81 h (inclusive night-end cutoffs) all
  reproduce; six snapshot `counted_link_samples` (366/998/1417/150/1398/316) match the table, and
  all 4,768 record-counted link samples are `gen 4, width 8` (0 violations).

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MAJOR (carried) | DECIDE | reports/bench/milestone.md:17 and :70; docs/decisions.md:1849-1867 (E-035); docs/progress-log.md:1142-1150 | E-027 rule 4 is still not implemented by the renderer: the Secondary agent-time figure has no "agent time, capped at 20 minutes" label and the report states no pooled at-cap share. **DECISION E-035 (option A) has been recorded: this is carried to T-116**, whose files_write widens to `src/smallbench/report.py` + its test for that change only; T-116's post-review must confirm (a) the label, (b) the pooled count/total/percentage with the "including pilot runs re-scored from the 45-minute pilot cap" clause, (c) a fixture test. Per E-035 rule 1 this does not keep T-115 changes-requested, and no run, value, interval or criterion is affected. The honest pooled share is 55 of 172 effective runs (32.0%), which I independently confirmed (44 time-cap + 11 runs ≥ 20 min without a run cap; 2 of the 55 were the re-scored pilot runs). |
| F-2 | NOTE (resolved) | FIX-DOC | docs/bench/milestone-conditions.md:67 | Cycle-1 rounding note: fixed in `0f3094a` — now "46.6827 + 0.5247 + 0.5994: 47.8068 GPU hours (47.81 rounded)". Verified against the ledger; closed. |
| F-3 | NOTE | DECIDE | reports/bench/milestone.md:30-37; E-035 rule 2(d) | R9's "every table states N" is still not in the Sensitivity (B5) table. Rejected in cycle 1 as presentation-only; E-035 rule 2(d) permits it in T-116 only if presentation-only within the renderer. Optional, no data impact. |
| F-4 | NOTE (resolved) | FIX-DOC | docs/bench/milestone-conditions.md:89 | Cycle-1 mixed-indexing note: fixed in `0f3094a` — now "position 28 (block 29, `copier-org__copier-2646`)". Both indices correct per E-032; closed. |
| F-5 | NOTE | DECIDE | docs/decisions.md:1867 (E-035 rule 3); data/bench/runs/milestone/raullenchai__rapid-mlx-289__S__{0,1}__a2.json | E-035 rule 3's recording step (pooled facts for the two pre-re-scoring runs, then "record it in milestone-conditions.md") is a T-116-session action as the progress log says; no T-115 action. I confirm the condition it depends on: both are unresolved in the rendered cap-20 analysis. No defect here. |

## Task verdict

accepted

All five acceptance items pass on my own run 4, and every measured number was independently
reproduced. F-1 is a real, unimplemented planning-chat requirement (E-027 rule 4), but DECISION
E-035 explicitly makes T-115's closure turn on the review recording it as carried to T-116 with
acceptance passing — both hold (rule 1). The two cycle-1 NOTE fixes are correct; nothing else
changed. No re-analysis or re-measure is warranted.

## What I did not verify

- No measured run was re-executed (none can be, and none need be: records, ledger, snapshots and
  analysis were re-derived statically). No GPU or exclusive-machine task was in progress, so
  nothing was deferred.
- I did not read all 204 records line by line; I aggregated them programmatically and
  spot-checked field shapes (`infra_kind`, `attempt`, `cap_minutes`, `limit_hit`,
  `link_samples.counted`, `usage_totals`).
- The 2026-11-28 21:07 night has no snapshot; its wall/GPU/link values were checked against its
  20 records and E-032, not a night snapshot. I did not re-verify E-032's preflight/status reset
  beyond the committed `status.json` (`first_commit 2d8f637`, `COMPLETE`, no excluded units).
- B2 was checked only through `criteria check B2`; I did not re-open the admission images or the
  upstream datasets. B5's estimability rule was taken from `stats.py`'s definition.
- I did not verify transcript/patch data or the T-117 scrub; no transcript is in scope.
- I did not inspect the T-116 renderer fix (F-1 is a carry, not a T-115 change) and did not
  re-run pytest/ruff; T-115's acceptance does not include them and T-125 already covered
  `report.py` and its tests.
# Review T-115 (cycle 1)

## Model

deepseek-v4.1-flash-1017 — the same model configured for executor and reviewer
(`.workflow/config.toml: model_note`); reviewed adversarially, without the executor's
reasoning: every number re-derived from the run records, the ledger, the analysis JSON and the
committed tree.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-115` myself: run 2, start `2026-11-30T17:51:51Z` at HEAD
`d9c25c7`, **0 failures**. The three evidence files hash exactly to the executor's run-1 record
(`reports/bench/milestone.md` `114a3f373f44`, `docs/bench/milestone-conditions.md`
`b0368145aba1`, `data/bench/analysis/milestone.json` `a8ce690947ed`).

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run python -m smallbench campaign verify milestone` → exit 0, `VERIFY milestone problems=0` (28 bytes). |
| A2 | PASS | All six `B<n> PASS` lines are present. I also re-ran each criterion itself: `criteria check --campaign milestone B1..B6` → all six PASS (B1 172 units complete/0 excluded, B2 64 dev+milestone admitted, B3 204 records per-slot 65536, B4 arm T 40.7% in window, B5 both SDD versions stated, B6 47.81 ≤ 60.0). |
| A3 | PASS | `check_doc_numbers.py` on the report → `1 numbers verified, 4 sources`, exit 0; on the conditions log → `21 numbers verified, 15 sources`, exit 0. |
| A4 | PASS | `smallbench ledger total` → `GPU_HOURS 47.81` ≤ 60.0. |
| A5 | PASS | Every number re-derived from `milestone.json` and the 204 records (below); two runs of the decided cap were applied to the pilot data; all six tables carry the slot/context line; no excluded units; within the 43-block campaign there are exactly the 32 R17 re-runs and no other. |

A5 evidence — I re-derived, independently of the `smallbench` code, from the 204 run records
(grouping units, taking the non-infrastructure attempt, applying R9's cap replacement and R18's
re-score at 20 min):

- Δ = **5.813953 pp**, CI **[−5.813953, 18.604651]**; ratio **1.166667**, CI **[0.851852,
  1.684211]**; time ratio **0.9741807**, CI **[0.862949, 1.096771]** — all identical to
  `milestone.json` and the report.
- R9 bootstrap reproduced exactly (10,000 resamples, seed 20261116, tasks then runs within tasks,
  independently per arm); `R_S > 0` in 100% of resamples, so the ratio is defined.
- Variance/SDD reproduced exactly: outcome v_obs 0.109635, w_S 0.093023, w_T 0.104651, v_task
  0.010797, SE 0.050494, SDD 14.138 pp; ln t 0.098836 / 0.136034 / 0.139118 / 0, SE 0.056564,
  SDD ratio 1.171609.
- Per-arm: S 86 runs, rate 0.348837, pass@2 0.441860; T 86 runs, rate 0.406977, pass@2 0.511628.
- Extras reproduce: S 6,860 turns, 1,365.3 new and 557.2 generated tokens/turn, max context
  54,371; T 6,926 turns, 1,546.1 / 593.2, max context 56,550 (all 204 records `escalate: false`).
- Infra: 32 attempts = 28 `server-health` + 4 `container`; 766.0 server-seconds = 0.213 h; every
  R17 re-run completed as attempt 2 in the same block; 0 of 172 units excluded.
- **Cap applied to the pilot.** 32 effective runs (the 8 pilot tasks, plan positions 0–7) carry
  `cap_minutes: 45`; all are re-scored to 20. Exactly 2 resolved pilot runs (raullenchai
  `rapid-mlx-289` S index 0 at 32.9 min, index 1 at 28.4 min) flip to unresolved at cap 20; the
  un-rescored Δ would have been 3.49 pp, so the report's 5.81 pp is the re-scored value. A5's
  "cap applied to every run including the pilot's" is real, not nominal.
- Ledger reproduced: 244 start/end pairs, no unclosed attempt; 47.8068 h total (milestone
  46.683, smoke 0.5247, spike 0.5994). Per-night GPU and cumulative "ledger after" (3.209/8.569/
  12.762/1.304/5.408/12.486/2.944 h; 4.20/12.90/25.66/26.97/32.38/44.86/47.81 h) match the
  conditions table; the 43 blocks split 7+15+1+5+12+3 over nights 2–7, and the six snapshotted
  nights plus the 21:07 night reconcile to 216 + 20 = 236 milestone starts.
- R12: every one of the 4,768 counted link samples in the records is `gen 4, width 8`; the six
  snapshots carry identical R13 baseline hashes captured 2026-11-24T12:39:29; night 5's 20
  records give the stated 557 counted samples.
- Pilot v1 (32 records, commit `5d22204`, executor Qwen4 Max Preview) is in
  `data/bench/runs/superseded/` and does not enter any result; its max context is 64,893, its
  ledger hours stay counted. The milestone directory holds exactly 43 tasks × 2 arms × 2 units
  + 32 R17 a1 attempts = 204 records.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MAJOR | DECIDE | reports/bench/milestone.md:17 and :70; docs/decisions.md:1652 (E-027 rule 4); docs/progress-log.md:1031 | E-027 rule 4 binds "T-115 and every later Step 1 analysis and report": *"Every Step 1 table and figure of agent time is labelled 'agent time, capped at 20 minutes', and the report states the pooled share of runs recorded at the cap."* The Secondary agent-time figure (report:17) carries no such label, and the report states no pooled share — only per-arm `time-cap` counts (22/22, report:70). Under R18 the honest share is **55 of 172 effective runs (32.0%)** whose recorded time equals the 20-minute cap: 44 stopped by the time cap plus 11 that ran ≥20 min without hitting the run cap (2 of the 55 were resolved before re-scoring). T-123's log (progress-log:1031) recorded this requirement "for later reports". Options: **(A, recommended)** fold a small `src/smallbench/report.py` change into T-116 — emit the label on the Secondary heading and the pooled at-cap share (derivable from `extras[*].time_cap_hits`/`n_runs` plus the re-scored count), re-render `reports/bench/milestone.md`, re-run T-115 acceptance; **(B)** do the same now under a decision, since `report.py` is outside T-115's `files_write` and R14/E-023 rule 6 still govern `src/`; **(C)** if the planning chat rules the conditions doc sufficient, add the label and share to `docs/bench/milestone-conditions.md` inline (FIX-DOC) and carry the renderer line to T-116. No data or number changes in any option. |
| F-2 | NOTE | FIX-DOC | docs/bench/milestone-conditions.md:68 | "46.68 + 0.52 + 0.60: 47.81 GPU hours in total" — the rounded components sum to 47.80. The exact values are 46.6827 + 0.5247 + 0.5994 = 47.8068, so 47.81 is the correct total and the 0.01 gap is rounding. Optional: mark the components `≈` or state the total is unrounded. |
| F-3 | NOTE | FIX-DOC | reports/bench/milestone.md:30-37 | R9 says "every table states the resulting N"; the Sensitivity (B5) table does not restate N=43 (N is stated in the Results and in the per-arm pass@2 column). Inherited from the T-110 renderer, so optional — fold the `N = 43` line into the same renderer change as F-1 if that path is taken. |
| F-4 | NOTE | FIX-DOC | docs/bench/milestone-conditions.md:82 and :89 | The same task (`copier-org__copier-2646`) is called "position 28" (0-indexed) and "block 29" (1-indexed); both are correct and match E-032, but the mixed indexing reads as if block 29 skipped a block. Optional: "position 28 (block 29)". |

## Task verdict

changes-requested

All four mechanical acceptance items pass and every measured number was independently
reproduced, but F-1 is a genuine, narrow, unimplemented planning-chat requirement (E-027 rule 4)
on T-115 — the report that rule names. Per the T-107 precedent I report it rather than wave it
through. It is a reporting defect only: no run, outcome, timing, interval, criterion or ledger
value is wrong, and no re-measure is needed.

## What I did not verify

- No measured run was re-executed (none can be, and none need be: the raw records, ledger and
  snapshots were re-derived statically). No GPU or exclusive-machine task was in progress, so
  nothing was deferred.
- I did not read all 204 records line by line; I aggregated them programmatically and spot-checked
  the field shapes (`props`, `link_samples`, `cap_minutes`, `infra_kind`, `attempt`,
  `block_position`).
- The 2026-11-28 21:07 night has no snapshot; its wall/GPU/link values were checked against its
  20 records and E-032, not against a night snapshot. I did not re-verify E-032's preflight/status
  reset beyond the committed `status.json` (`first_commit 2d8f637`, `COMPLETE`, no excluded units).
- B2 was checked only through `criteria check B2` (all 64 dev+milestone tasks' latest admission
  records carry `verdict: admitted` and all seven R15 checks); I did not re-open the admission
  images or the upstream datasets.
- I did not verify the transcript/patch data or the T-117 scrub; no transcript is in scope here.
- I did not check the renderer fix path in F-1 (it is a recommendation, not a change), nor the
  E-033/E-034 correctness question beyond confirming the final rendered values match the analysis
  JSON (T-125's review covers those).
- I did not re-run the full pytest/ruff suites; T-115's acceptance does not include them and T-125
  already covered `report.py` and its tests.
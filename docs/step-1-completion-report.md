# Step 1 completion report — the benchmark (stock vs tuned on agent tasks)

<!-- sources: reports/bench-report.md, reports/bench-writeup.md, reports/bench/milestone.md, data/bench/analysis/milestone.json, data/bench/analysis/pilot.json, data/bench/runs/milestone/scope.json, data/bench/runs/milestone/status.json, data/bench/runs/milestone/plan.json, data/bench/admission/records.jsonl, data/bench/sets/dev.json, data/bench/sets/milestone.json, data/bench/sets/reserved.json, data/bench/env/baseline.json, data/bench/gpu-ledger.jsonl, docs/bench/milestone-conditions.md, docs/bench/pilot-decision.md, docs/bench/methodology.md, docs/bench/README.md, docs/bench/design.md, docs/bench/ATTRIBUTION.md, docs/decisions.md, docs/progress-log.md, reports/baseline-report.md, docs/plans/project-plan.md, PLAN.md, README.md, CHANGELOG.md, configs/bench/arms.toml, configs/bench/limits.toml, configs/bench/budget.toml, configs/bench/sources.toml, docs/bench/stock-override.md, docs/recon/runner-spike.md, docs/recon/bench-commands.env, docs/recon/executor-model.txt, data/env/build-info.json, configs/model.toml, configs/harness.toml, pyproject.toml, LICENSE, LICENSE-DATA.md, docs/upstream/harbor-dsh-agent.md -->

> **For the executive (planning) chat.** Step 1 (the benchmark) is measured and complete:
> the campaign is COMPLETE with 43 of 43 tasks, 0 excluded units and 47.81 GPU hours; B1–B6
> pass. B7 (the release) is pending T-119. At the time of writing, this report has been reviewed
> by the planning chat (decision E-038); T-119 (release v0.2.0) is the only todo task; every earlier Step 1 task is done
> or accepted, except T-114, which T-123 superseded. Full tables: `reports/bench-report.md`;
> public narrative: `reports/bench-writeup.md`. Every decimal number here is copied from a
> named repo file (the `sources:` line) or marked `derived:`; `tools/check_doc_numbers.py`
> verifies this. Date: 2026-11-30. Executor: see `docs/recon/executor-model.txt` (D18).

## 1. What was built

`smallbench` (`src/smallbench/`) is a standalone benchmark package built beside Step 0's
`smallpc`: Tier A sourcing and R15 admission, an image manager with the HDD archive, a
Harbor `0.26.0` runner with a dsh agent and a per-attempt unix-socket endpoint bridge,
campaign nights with the GPU ledger and R12 link sampler, D20 endpoint support, the R9
statistics, the B1–B6 criteria checks and the report renderer. Data are append-only under
`data/bench/`: 64 admitted images (10 dev, 54 milestone; 92.9 GB in the archive), three set
manifests, 204 run records for 172 effective runs, six night snapshots, and the GPU ledger.
The release checks (`scripts/release-check.sh`) were extended for Step 1 (checks f–k) and the
transcripts were packed into a local-only archive with a tracked SHA-256.

The source is the 215-id 2026 subset of the SWE-rebench leaderboard (decision E-018), because
D11's fresh-task rule found no Python task created on or after 2026-08-20 with a pre-built
image. Every table carries D11's label: **"pre-release tasks, contamination not excluded"**.
The tasks were created before Ornith's release on 19 August 2026 and its training cutoff is
unknown; only the paired difference between the arms is claimed to be free of contamination
effects.

## 2. Results

Two arms, both plain dsh `0.2.1-rc.5`, 43 milestone tasks, two runs per arm, 20-minute
agent-time cap (E-027), every patch evaluated in a fresh container. Only Δ and the agent-time
ratio are results (R10).

| quantity | value | 95% CI | N |
|---|---|---|---|
| Δ = R_T − R_S | 5.81 pp | [−5.81, 18.60] | 43 tasks |
| ratio R_T / R_S | 1.167 | [0.852, 1.684] | 43 tasks |
| R_S (stock) | 0.349 | — | 86 valid runs |
| R_T (tuned) | 0.407 | — | 86 valid runs |
| agent-time ratio | 0.974 | [0.863, 1.097] | 43 tasks |
| pass@2, stock / tuned | 0.442 / 0.512 | — | 43 tasks |

<!-- derived: data/bench/analysis/milestone.json comparison -->

The tuned point estimate is 5.81 pp above stock and about 2.6% faster in agent time, but both
intervals include no difference. At N = 43 the smallest detectable difference is **14.14 pp**
on the resolved rate and **1.1716** on the time ratio (B5), so the observed effects are below
what this design can resolve. B4 holds: the tuned resolved rate (0.407) is inside 20–80%.

The cap was chosen by treatment-blinded adaptive selection from pooled pilot data that also
enter these results (D13, E-027). The ordinary intervals therefore do not account for the
cap-selection uncertainty; this is not an independent fixed-cap validation. 55 of 172
effective runs (32.0%) are recorded at the cap after R18 re-scoring, which also pulls the
agent-time ratio towards 1.0.

## 3. Success criteria B1–B7 with evidence

| criterion | verdict | evidence |
|---|---|---|
| B1 completeness | PASS | 172 units, 0 excluded (limit 5%); 32 infrastructure-error attempts, each re-run once |
| B2 validity | PASS | 64 dev+milestone tasks each have a passing R15 admission record |
| B3 context | PASS | 172 effective run records show a `/props` per-slot context of 65,536 tokens |
| B4 window | PASS | arm T resolved rate 0.407, inside 20–80% |
| B5 sensitivity | PASS | variance components and both SDD versions in `reports/bench-report.md` §Sensitivity |
| B6 budget | PASS | ledger total 47.81 GPU hours, at most 60.0 |
| B7 release | **PENDING T-119** | this checklist and `scripts/release-check.sh` pass; tag, GitHub release, archive attachment and CI on the tagged commit are T-119's work |

The recorded criterion lines are in `docs/decisions.md` under "2026: Step 1 criteria, milestone
campaign".

## 4. GPU hours against the budget

| item | GPU hours |
|---|---|
| milestone work | 46.6827 |
| smoke work | 0.5247 |
| spike work | 0.5994 |
| **total ledger** | **47.81** |
| hard cap (R16) | 60.0 |
| soft target (R16) | 45.0 |
| approved projection (E-027) | 44.58 |
| BUDGET pause for the approved scope (E-027) | 49.58 |

<!-- derived: data/bench/gpu-ledger.jsonl summed by campaign/what; docs/bench/pilot-decision.md; docs/decisions.md E-027 -->

Seven nights ran. The first ran the superseded pilot v1 (3.21 GPU hours, still counted by
R16); the other six produced the 43 valid blocks. The actual total is **2.81 GPU hours above
the 45-hour soft target** and below the 49.58-hour BUDGET pause, so no pause fired. The excess
comes from measured blocks costing about 0.97 GPU hours against the 0.88-hour projection;
pilot v1's 3.21 hours were already inside the 12.91-hour ledger that E-027 projected from.
<!-- derived: 47.81 - 45.0; (47.81 - 12.91) / 36 blocks; data/bench/gpu-ledger.jsonl; docs/bench/pilot-decision.md; docs/bench/milestone-conditions.md -->

## 5. Deviations and decisions

- **E-018 — Tier A source.** D11 found 0 fresh Python tasks in every source and fell through to
  FALLBACK; E-018 approved the 215-id SWE-rebench 2026 subset, labelled as above.
- **E-019 — environment.** Step 1 ran on kernel `7.3.6-1-cachyos` and NVIDIA driver `620.73.04`
  (driver CUDA 13.5), newer than Step 0's released results: Stage 3 (and run 1) ran on `7.3.1-1-cachyos` / `615.78.08` and run 2 on `7.3.4-1-cachyos` / `620.70.06` (`reports/baseline-report.md`, E-009); the comparison is within Step 1 only. The PCIe link stayed "4, 8" in every counted sample. <!-- derived: reports/baseline-report.md, E-009 kernel/driver confound -->
- **E-022 — storage.** 12 admission pulls failed because the root filesystem was full; after
  Zack's containerd move they were re-processed (7 admitted, 3 rejected by the 10 GB cap, 2 by
  genuine checks). No measured run changed.
- **E-023 — pilot v1 superseded.** dsh compaction could never fire at the 64K window and the
  bridge cut requests whose prefill passed 10 seconds. T-122 fixed both (compaction fires at
  40,960 tokens; the bridge timeout now applies to connect only); pilot v1's runs are kept but
  enter no result.
- **E-027 — scope.** Cap 20 minutes, N 43, projected 44.58 GPU hours; the soft target was not
  approved for exceeding, and the approved scope fits within it by projection.
- **E-032 — stale admission row.** One night stopped at block 29 because the run loader read
  the first admission record rather than the newest; T-124 fixed the loader with tests, R14's
  frozen-code baseline moved to `2d8f637`, and the five completed blocks stand.
- **E-033 / E-034 / E-035 — reporting.** The per-turn token column formula and the sources
  line were corrected, and every agent-time line is labelled "agent time, capped at 20
  minutes"; no outcome, timing, interval or ledger value changed.
- **E-036 / E-037 — release checks.** Check a) is scoped to the published set (tracked files
  plus the transcript archive); two T-124 files were reformatted with the pinned ruff, proved
  formatting-only by identical ASTs.
- **D10 stock deviation.** None was needed: the stock copy already gave 65,536 tokens per slot
  with 4 slots, so it is byte-identical to Step 0's `configs/server/stock-64k.toml`.
- **D18 executor switch.** Night 1 ran under Qwen4 Max Preview; later nights under
  `deepseek-v4.1-flash-1017`. The executor never enters either arm; T-121 re-calibrated the
  reviewer after the switch. E-025 restored the one-line contract of the executor file.

## 6. Open issues

1. **B7 is not done.** v0.2.0 is untagged: the tag, GitHub release, transcript-archive asset,
   green CI on the tagged commit and the publish gate are T-119. Rule 5 forbids pushing before
   T-119.
2. **The 16,384-token per-response limit** ended 4 of the 28 pilot runs, identically in both
   arms (E-027). It is a known limitation to carry into Step 2b; it was not investigated here.
3. **Scope.** 43 of the 54 admitted milestone tasks were run; the other 11 and the 115 reserved
   candidates are not results. The reserved pool is held back by rule, not kept secret.
4. **Paging was present on both arms.** Major-fault / `vmswap` / `pswpin` growth totals were
   S 884,655 / 81,354,020 KiB / 2,232,547 and T 1,067,143 / 11,285,316 KiB / 1,247,750. The
   benchmark reports this; it does not change the outcome comparison.
5. **Cache reuse is not reported in this release**; it is computable from dsh usage in a later step. These llama-server request records carry no `cache_n`.
6. **Upstream drift** (§10): the llama.cpp, dsh and Harbor pins are now behind. Re-pinning is a
   next-step decision under the 7-day rule, not a Step 1 change.
7. **No upstream contribution was filed.** `docs/upstream/harbor-dsh-agent.md` holds a
   ready-to-file issue text for a dsh agent in Harbor; filing is Zack's call.
8. **Kit follow-ups after release** (recorded in `docs/decisions.md`): supersede re-pointing dependents, blocked-decision returning to todo, and plan amends keeping added cards (E-030); task-less decision notes and refreshing an added card's hash (E-031); step-reset (E-026); campaign-exit status hardening (E-032); the executor-model shape check (E-025); and `ruff format --check` in Python cards' acceptance (E-037).

## 7. What later steps should know

- **Real per-turn token counts.** New tokens per turn: S **1,365.3**, T **1,546.1**; generated
  tokens per turn: S 557.2, T 593.2. These are dsh `usage` values totalled over the runs'
  steps, not the synthetic 3,000+400 turn Step 0 measured. Auxiliary requests (compaction
  summaries) appear in server totals, not in these columns.
- **Where the server time goes.** Generation took 79.0% (S) and 85.1% (T) of prefill-plus-generation time. Tuned spent 29.2% less time in prefill and 7.7% more in generation, and total server time was almost equal. Step 0's 3,000+400 synthetic turn under-weighted generation compared with real agent turns. This is an interpretation, not a tested result. <!-- derived: data/bench/analysis/milestone.json extras prefill_ms and generation_ms; generation share = generation_ms/(prefill_ms+generation_ms); prefill change = (S.prefill_ms - T.prefill_ms)/S.prefill_ms; generation change = (T.generation_ms - S.generation_ms)/S.generation_ms -->
- **Stock paged far more.** Its swap growth was about 7.2 times tuned's, which is consistent with Step 0's `--cache-ram 8192` finding. A later step comparing against stock should expect this. <!-- derived: data/bench/analysis/milestone.json extras; 7.2 = S.vmswap_growth_kib / T.vmswap_growth_kib -->
- **Context reached against 64K.** The largest context was 54,371 tokens (S) and 56,550 (T); **no run came within 10% of the 65,536-token window**. Compaction (trigger 40,960 tokens, E-023) kept conversations below the window, so the window size shaped these runs through compaction rather than by being reached. Whether a smaller window would cost solves is not tested here. <!-- derived: docs/decisions.md E-023 compaction trigger 40,960 tokens -->
- **Smallest detectable difference.** 14.14 pp on the resolved rate and 1.1716 on the time
  ratio at 43 tasks. For guidance only (there is no detection target): with the measured
  variance components, about 86 tasks would be needed to detect 10 pp, and about 119 for a
  10% time ratio, both at 80% power with two runs per arm. <!-- derived: (2.80 / 0.10)^2 x (v_task + (w_S + w_T)/2) on the outcome scale, and 0.13755 / (ln(1.10) / 2.80)^2 on ln t, data/bench/analysis/milestone.json variance --> A later step should choose N from the effect it wants to detect, before measuring, not after.
- **Minutes per run.** Mean server lifetime per attempt was 14.82 minutes; by the ledger, a measured four-run block cost about 0.97 GPU hours, about 10% above the pilot's 0.88-hour projection. <!-- derived: mean of server_seconds over the 176 run records with a server lifetime; (47.81 - 12.91) / 36 blocks = 0.97 h/block, 0.97 / 0.88 - 1 = 10%; data/bench/gpu-ledger.jsonl; docs/bench/pilot-decision.md --> Budget about one GPU hour per task block at a 20-minute cap on this hardware.
- **Paging during real tasks** was common on both arms (see §6, item 4). Any later step that raises
  context or expert cache should budget for zram/swap behaviour, not treat it as an anomaly.
- **How a later step should run its own paired comparison.** Reuse `smallbench` and
  `configs/bench/arms.toml`: fresh server per attempt, `/props` context check, block of four
  (a, b, b, a), one fresh evaluation container per patch, R17 re-run once, R18 re-scoring,
  the R9 percentile bootstrap with a fixed public seed, and the variance decomposition before
  claiming sensitivity. Pre-register the cap, N and the primary comparison; choose the cap
  blind to the arm; report Δ and the time ratio with intervals and state the design's SDD.

## 8. Suggested project-plan changes

1. Replace Step 1's D11 fresh-task premise with E-018's approved pool and its label; for the
   final locked set, use E-018 rule 5 (re-check SWE-rebench for tasks created on or after
   2026-08-20, then the reserved pool).
2. Section 4.1's "at least 5 runs each" does not match the paired task-level design that was
   declared and run (2 runs per arm per task, N tasks). State the paired design and its N-based
   power explicitly for later steps.
3. For Step 2, budget about one GPU hour per task block at a 20-minute cap and choose N from
   the measured variance components (§7), not from a target picked after seeing results.
4. Carry the 16,384-token per-response limit into Step 2b.
5. Treat context size as untested. Compaction already limits how far context grows, so a 32K or 128K comparison needs its own paired run before any default changes.
6. Re-pin llama.cpp, dsh and Harbor at the next step boundary under the 7-day rule (§10).
7. Account for zram paging in any step that raises context or expert-cache size.
8. Target generation for agent speed. In real agent turns, generation took 79–85% of server time, so output-side work (Step 3a's leaner output, Step 2b's thinking budgets, Step 7a's faster drafting) is likely to matter more for agent time than further prefill gains.

## 9. Release checklist (project plan section 2) with evidence

| plan §2 item | status | evidence |
|---|---|---|
| Standalone and usable: install path, permissive licence, tagged versioned release with changelog | code/docs done; **tag/release pending T-119** | `docs/bench/README.md` install (`uv sync --frozen`); `LICENSE` (MIT) and `LICENSE-DATA.md` (CC BY 4.0); `CHANGELOG.md` v0.2.0 entry |
| Well documented: problem, how it works, install, configure, use, limitations | done | `README.md` §Benchmark; `docs/bench/README.md`; `docs/bench/methodology.md`; `docs/bench/runbook.md`; limitations in `reports/bench-report.md` and `README.md` |
| Backed by evidence: results with CIs, exact hardware, configuration, commands, raw data | done | `reports/bench-report.md`; `data/bench/env/baseline.json`; `configs/bench/`; `docs/recon/bench-commands.env`; 204 run records; `data/bench/gpu-ledger.jsonl` |
| Tested: automated tests and CI before release | local CI green; **GitHub CI on the tag pending T-119** | `BENCH_CI_CMD` exit 0 on 2026-11-30 (1396 passed, 5 deselected); `.github/workflows/ci.yml`; Step 1 commits are not pushed (rule 5) |
| Written up: public write-up | done | `reports/bench-writeup.md` (1,278 words) |
| Good upstream citizenship: follow guidelines, issue/discussion where appropriate, benchmark evidence | prepared, **nothing filed** | `docs/upstream/harbor-dsh-agent.md` gives the issue text and evidence; filing is Zack's decision |

"A step isn't finished until its release is out": T-119 is the remaining work.

## 10. Upstream re-check (read-only, 2026-11-30)

Method: GitHub REST API (llama.cpp releases), npm registry (dsh), PyPI (Harbor) and the
SWE-rebench leaderboard page, all read unauthenticated on 2026-11-30. No pin was changed.

**llama.cpp.** Built `b12208` (commit `57d04820`, built 2026-11-08). Newest b-tag on
2026-11-30 is **b12868** (commit `3e23348a`, published 2026-11-30T19:39Z), 660 builds past the
pin <!-- derived: 12868 - 12208, GitHub releases API 2026-11-30 -->. Newest semver release is
**v1.1.0**, published 2026-11-26 <!-- derived: GitHub releases API 2026-11-30 -->; at Step 0's
re-check it was v1.0.0. The Step 1 pin stands; a re-pin and re-validation belong to the next
step boundary.

**dsh.** Pinned `0.2.1-rc.5` (published 2026-10-29). npm `latest` is **0.2.2-rc.5** (2026-11-18,
12 days old); newest by publish time is **0.2.3-alpha.3** (2026-11-28) <!-- derived: npm
registry 2026-11-30 -->. Under the 7-day rule the 0.2.2 series is now eligible; Step 1 keeps
its pin.

**Harbor.** Pinned `0.26.0` (PyPI wheel 2026-11-13). Newest stable release is **0.27.0**
(published 2026-11-21, 9 days old) <!-- derived: PyPI JSON API 2026-11-30 -->; daily
`0.27.1.dev…` builds exist but are not releases. The Step 1 pin stands.

**Tier A source.** SWE-rebench's newest public window is still **"June–July 2026"** (`jul_2026`,
newest task date 2026-07-24) <!-- derived: swe-rebench.com leaderboard page 2026-11-30 -->.
No public window contains tasks created on or after 2026-08-20, so E-018 rule 5's refresh
condition is not met and the 215-id pool remains the approved source.

---

*Reviewed by the planning chat (decision E-038); the edits it lists are applied.*
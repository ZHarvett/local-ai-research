# Benchmark report: stock vs tuned llama-server on agent tasks (Step 1)

<!-- sources: data/bench/analysis/milestone.json, data/bench/runs/milestone/scope.json, data/bench/runs/milestone/status.json, data/bench/runs/milestone/plan.json, data/bench/admission/records.jsonl, data/bench/sets/milestone.json, data/bench/sets/dev.json, data/bench/sets/reserved.json, data/bench/env/baseline.json, data/bench/gpu-ledger.jsonl, reports/bench/milestone.md, docs/bench/milestone-conditions.md, docs/bench/pilot-decision.md, docs/decisions.md, configs/bench/arms.toml, configs/bench/limits.toml, configs/bench/budget.toml, configs/bench/sources.toml, configs/bench/server/stock-64k.toml, configs/bench/server/tuned-64k.toml, docs/bench/stock-override.md, docs/recon/runner-spike.md, docs/recon/bench-commands.env, docs/recon/executor-model.txt -->

Recorded 2026-11-30. Executor: see docs/recon/executor-model.txt (D18).

**Task label (D11): every task in every table below is a "pre-release task, contamination not
excluded".**

## Summary

Two arms, both plain dsh 0.2.1-rc.5, ran 43 Tier A Python tasks in blocks of four runs
(two per arm), under a decided 20-minute agent-time cap. Only the primary difference and the
secondary agent-time ratio are results (R10); the full rendered tables are in
`reports/bench/milestone.md`.

- **Primary result.** Δ = R_T − R_S = **5.81 percentage points**, 95% CI [−5.81, 18.60], over
  the 43 included tasks. Ratio **R_T / R_S = 1.167**, 95% CI [0.852, 1.684]. In plain words:
  the tuned arm resolved 40.7% of its runs and the stock arm 34.9%; the interval on the <!-- derived: data/bench/analysis/milestone.json arms rates -->
  difference includes zero, and so does the interval on the ratio (it includes 1.0). This
  benchmark does not show a clear difference between the arms. <!-- derived: reports/bench/milestone.md; data/bench/analysis/milestone.json -->
- **Secondary result.** Agent-time ratio **0.974**, 95% CI [0.863, 1.097]: tuned runs took
  about 2.6% less agent time on average, and the interval includes 1.0. The 20-minute cap <!-- derived: data/bench/analysis/milestone.json time_ratio -->
  truncates the slowest runs, and 55 of 172 effective runs sit at the cap, which pulls this
  ratio towards no difference. <!-- derived: data/bench/analysis/milestone.json cap_share; docs/decisions.md E-027 -->
- **Budget and completeness.** 43 tasks, 172 units, 204 run records; 32 infrastructure-error
  attempts, all re-run once, 0 units excluded (B1); 47.81 GPU hours in the Step 1 ledger
  (B6). <!-- derived: data/bench/runs/milestone/status.json, data/bench/gpu-ledger.jsonl, reports/bench/milestone.md -->

**Cap-selection caveat.** The cap was chosen by treatment-blinded adaptive selection from
pooled pilot data that also enter these results (D13, E-027). The ordinary intervals therefore
do not account for the uncertainty of choosing the cap from the same data, and these are not an
independent fixed-cap validation (see `docs/bench/methodology.md`).

## Setup and provenance

<!-- sources: data/bench/env/baseline.json, data/bench/runs/milestone/status.json, configs/bench/arms.toml, configs/bench/server/stock-64k.toml, configs/bench/server/tuned-64k.toml, configs/bench/limits.toml, configs/bench/sources.toml, pyproject.toml, configs/model.toml, configs/harness.toml, docs/bench/stock-override.md, docs/recon/runner-spike.md, docs/recon/bench-commands.env, data/bench/runs/milestone/plan.json -->

- **Model under test.** Ornith-1.5-35B-A3B, Q4_K_M GGUF
  (`Ornith-1.5-35B-Q4_K_M.gguf`), SHA-256
  `42739874cc2ccfdb8523b23fbe52e29b2a7555c8176737ca9ca0b5d59859d41f`;
  served by mainline llama.cpp `b12208` (build `57d04820dfef7a3519aac276d018a6fd71251895`).
- **Harness.** dsh `0.2.1-rc.5` (the Step 0 pinned install), plain, with no research tool;
  Node.js `26.13.0` from the pinned runtime, both mounted read-only. <!-- derived: configs/harness.toml, docs/recon/bench-commands.env -->
- **Runner.** Harbor `0.26.0` (PyPI wheel uploaded 2026-11-13, ten days old at pinning); a
  Harbor nop trial creates the task container from the admitted image, and dsh is driven
  inside it by docker exec over the T-106 bridge. <!-- derived: pyproject.toml, docs/recon/runner-spike.md -->
- **Arms (D10).** S = `configs/bench/server/stock-64k.toml` (stock: 4 slots, 65,536 tokens per
  slot, `kv_unified`); T = `configs/bench/server/tuned-64k.toml` (tuned: 1 slot, 65,536 tokens
  per slot, expert cache 9,472 MiB, batch/ubatch 4,096, FP16 KV, MTP draft length 1,
  `--cache-ram 2048`). Both ran at context 65,536; every run record's `/props` reported 65,536
  per slot (B3). <!-- derived: data/bench/analysis/milestone.json context; data/bench/runs/milestone/*.json props -->
- **D10 stock deviation.** None was needed: the stock copy already gives 65,536 tokens per
  slot with 4 slots, so it stays byte-identical to Step 0's
  `configs/server/stock-64k.toml` and no `-np 1` was added (`docs/bench/stock-override.md`).
- **System identity (R13).** Kernel `7.3.6-1-cachyos`, NVIDIA driver `620.73.04` (driver CUDA
  13.5); the libcudart, llama-server, model, dsh-lockfile, dsh-tree, Node.js runtime and
  bench-commands hashes are recorded in `data/bench/env/baseline.json` and every measured
  night compared all of them before it started. <!-- derived: data/bench/env/baseline.json -->
- **Images.** 64 images were admitted (10 dev tasks, 54 milestone tasks); each admission
  record carries its image id, registry digest (equal to the image id for these locally built
  images), uncompressed size and repository licence, and every image was saved once to the
  HDD archive (92.9 GB across 64 images). <!-- derived: data/bench/admission/records.jsonl, docs/bench/admission-result.md --> The 43 measured images, in campaign order, are listed in
  the appendix by id.

## The tasks

<!-- sources: configs/bench/sources.toml, docs/decisions.md, data/bench/admission/records.jsonl, docs/bench/admission-result.md, data/bench/sets/dev.json, data/bench/sets/milestone.json, data/bench/sets/reserved.json, data/bench/runs/milestone/scope.json, docs/plans/archive/step-1-PLAN-v2.2.md -->

- **Source and the D11 label.** D11's fresh-candidate rule found 0 tasks (no source and no
  union of SWE-rebench and SWE-bench-Live reached 150 tasks created on or after 2026-08-20),
  so it fell through to FALLBACK; decision E-018 approved the 215-id 2026 subset of the
  SWE-rebench leaderboard (dataset `nebius/SWE-rebench-leaderboard`, split `test`, licence
  CC-BY-4.0). **Every table in this report therefore carries D11's label: "pre-release tasks,
  contamination not excluded".**
- **Admission (R15).** 100 candidates were processed through the D12 order; 64 were admitted
  (10 dev, 54 milestone) and 36 rejected: 27 genuine R15 check failures and 9 images above
  10 GB uncompressed. Twelve first-pass pulls failed on a full root filesystem and were
  re-processed after Zack's storage fix (E-022); 7 of them were admitted. Every admitted
  task's problem text passed the R15 d leak check.
- **Sets and scope.** Dev has 10 tasks, milestone 54, reserved pool 115 (candidates never
  processed; held back by D12's rule, publicly derivable from the seed, not a held-out set).
  E-027 set the measured scope to the first 43 milestone tasks in campaign order (the 7 pilot-v2 tasks plus the next 36, the first of which is the eighth pilot task); the remaining 11 admitted milestone tasks were not run.
- **Admission outcomes (after E-022 re-runs).**

| R15 check | a | b | c | d | e | f | g |
|---|---|---|---|---|---|---|---|
| rejected tasks failing it | 8 | 10 | 0 | 13 | 0 | 0 | 2 |

A task can fail more than one check; 27 tasks failed at least one, and 9 more were rejected
by the size cap alone. <!-- derived: data/bench/admission/records.jsonl, docs/bench/admission-result.md -->

## Method

The full method is `docs/bench/methodology.md`; in brief:

- Each task has one block of four runs, two per arm, in the order (a, b, b, a) determined by
  the public seed 20261116 and the task's position. A fresh llama-server starts through
  `scripts/launch-server.sh` before every run, `/props` must report 65,536 tokens per slot, and
  the dsh harness runs inside the task container with no network beyond a per-attempt unix
  socket bridge to the server (R11).
- A run is resolved only if a fresh evaluation container passes every FAIL_TO_PASS and
  PASS_TO_PASS test (R8). A run stops at the 20-minute agent-time cap or at 200 completion
  requests and is then unresolved; an infrastructure error is re-run once (R17).
- All analysis applies the decided 20-minute cap to every run by re-scoring (R18): a run is
  resolved only if it was resolved and its agent time was at most 20 minutes, and its time is
  `min(t, 20)`. The pilot ran at 45 minutes and is re-scored the same way; its runs are
  milestone data, not separate results (R10).
- The primary comparison is Δ = R_T − R_S in percentage points with the ratio R_T / R_S; the
  secondary is the agent-time ratio. Intervals are the R9 percentile bootstrap (10,000
  resamples, seed 20261116; `R_S > 0` in 100% of resamples, so the ratio is defined).
- The cap was chosen by treatment-blinded adaptive selection (D13): the pooled pilot decision
  recommended 20 minutes, and E-027 chose cap 20 and N 43 from that document alone. Because
  the cap was chosen from data that also enter the results, the ordinary intervals do not
  account for that choice; the results are not an independent fixed-cap validation.

## Results

<!-- sources: data/bench/analysis/milestone.json, reports/bench/milestone.md -->

### Primary: resolved-rate difference

| quantity | value | 95% CI | N |
|---|---|---|---|
| Δ = R_T − R_S | 5.81 pp | [−5.81, 18.60] | 43 included tasks |
| ratio R_T / R_S | 1.167 | [0.852, 1.684] | 43 included tasks |
| R_S (stock) | 0.349 | — | 86 valid runs |
| R_T (tuned) | 0.407 | — | 86 valid runs |
| pass@2, stock | 0.442 | — | 43 tasks |
| pass@2, tuned | 0.512 | — | 43 tasks |

<!-- derived: data/bench/analysis/milestone.json comparison -->

The point estimate favours the tuned arm by 5.8 percentage points; the interval spans zero. <!-- derived: data/bench/analysis/milestone.json delta -->
With the ratio's interval spanning 1.0, neither result separates the arms.

### Sensitivity (B5)

The measured variance components and both smallest detectable differences (R9) are:

| scale | v_obs | w_S | w_T | v_task | SE_ach | SE_proj | SDD_ach | SDD_proj |
|---|---|---|---|---|---|---|---|---|
| outcome | 0.1096 | 0.0930 | 0.1047 | 0.0108 | 0.0505 | 0.0505 | 14.14 pp | 14.14 pp | <!-- derived: data/bench/analysis/milestone.json comparison.variance -->
| ln t (agent time, capped at 20 minutes) | 0.0988 | 0.1360 | 0.1391 | 0.0000 | 0.0566 | 0.0566 | 1.1716 | 1.1716 | <!-- derived: data/bench/analysis/milestone.json comparison.variance -->

<!-- derived: data/bench/analysis/milestone.json comparison.variance -->

SDD = 2.80 × SE (one two-sided 5% test at 80% power). At 43 tasks and 2 valid runs per arm the
achieved and projected designs coincide. **The benchmark can detect a difference of about 14
percentage points**, or an agent-time ratio of about 1.17 or worse; the observed 5.8 pp and 0.974 <!-- derived: data/bench/analysis/milestone.json comparison -->
are both smaller than that. There is no detection target (B5).

## Time, tokens, cache and context (exploratory; R9 extras, not results)

<!-- sources: data/bench/analysis/milestone.json, reports/bench/milestone.md -->

This table is exploratory (R9 extras); it is not a result.

| arm | runs | turns | new tok/turn | generated tok/turn | prefill ms (total) | generation ms (total) | max context | near-65536 share | peak VRAM MiB |
|---|---|---|---|---|---|---|---|---|---|
| S | 86 | 6,860 | 1,365.3 | 557.2 | 14,932,921 | 56,064,804 | 54,371 | 0.000 | 14,973 |
| T | 86 | 6,926 | 1,546.1 | 593.2 | 10,573,372 | 60,404,690 | 56,550 | 0.000 | 15,303 |

<!-- derived: data/bench/analysis/milestone.json extras -->

- New tokens per turn are the agent's uncached prompt tokens per step (dsh `usage`); auxiliary
  requests such as compaction summaries are counted in server totals, not in this column.
- Prefill and generation are server-side totals from the request log, not agent time.
- Generation dominated server time: 79.0% (S) and 85.1% (T) of prefill plus generation. Tuned spent 29.2% less time in prefill and 7.7% more in generation, so total server processing time was almost the same in both arms. This is the likeliest reason Step 0's per-turn speed-up did not appear in agent time. It is an interpretation, not a tested result. <!-- derived: data/bench/analysis/milestone.json extras prefill_ms and generation_ms; generation share = generation_ms/(prefill_ms+generation_ms); prefill change = (S.prefill_ms - T.prefill_ms)/S.prefill_ms; generation change = (T.generation_ms - S.generation_ms)/S.generation_ms -->
- Cache reuse is not reported in this release. The request log has no `cache_n`. dsh's usage records do carry cache-read tokens, so a later step can compute it.
- No run came within 10% of the 65,536-token window; the largest reached 56,550 tokens.
- Paging was present and is reported, not hidden: major-fault, `vmswap` and `pswpin` growth
  totals are S 884,655 / 81,354,020 KiB / 2,232,547 and T 1,067,143 / 11,285,316 KiB /
  1,247,750. Stock's swap growth was about 7.2 times tuned's, which is consistent with Step 0's finding that llama-server's default `--cache-ram 8192`, which stock keeps, pushes this machine into paging. <!-- derived: data/bench/analysis/milestone.json extras; 7.2 = S.vmswap_growth_kib / T.vmswap_growth_kib -->
- **Agent-time cap (E-035).** **55 of 172 effective runs (32.0%)** are recorded at the
  20-minute cap after re-scoring, including pilot runs re-scored from the 45-minute pilot cap.
  Of the 55, 44 hit the time cap, 3 hit the request cap and 8 ended for other reasons after
  20 minutes; 22 runs per arm hit the time cap. <!-- derived: data/bench/analysis/milestone.json cap_share and extras; run records -->

## Success criteria B1–B6

The recorded lines are in `docs/decisions.md` under "2026: Step 1 criteria, milestone
campaign":

```
B1 PASS
B2 PASS
B3 PASS
B4 PASS
B5 PASS
B6 PASS
```

Their evidence, from the checks that produced them:

| criterion | what it checks | evidence |
|---|---|---|
| B1 completeness | every unit has an effective result or an R17 exclusion; at most 5% excluded | 172 units complete, 0 excluded |
| B2 validity | every dev and milestone task has a passing R15 admission record | 64 dev+milestone tasks admitted |
| B3 context | every run record shows 65,536 tokens per slot from `/props` | 172 effective run records show per-slot context 65536 (the 28 attempts whose server never became healthy have no props) |
| B4 window | arm T's resolved rate is within 20–80% | arm T resolved rate 40.7% | <!-- derived: data/bench/analysis/milestone.json arms.T.rate -->
| B5 sensitivity | variance components and both SDD versions are stated | report's Sensitivity table |
| B6 budget | the ledger total is at most 60.0 GPU hours | ledger total 47.81 GPU hours |

<!-- derived: uv run python -m smallbench criteria check B1..B6 --campaign milestone; docs/decisions.md -->

B7 (release) is outside this report; it is checked by T-118/T-119.

## Pilot decision and GPU hours

<!-- sources: docs/bench/pilot-decision.md, data/bench/runs/milestone/scope.json, data/bench/gpu-ledger.jsonl, docs/bench/milestone-conditions.md, docs/decisions.md -->

- The pilot's first night (pilot v1, 8 blocks, 32 records, commit `5d22204`) was superseded by
  E-023 and moved to `data/bench/runs/superseded/pilot-v1-E-023/`, never deleted; its 3.21
  GPU hours remain in the ledger. <!-- derived: data/bench/runs/superseded/pilot-v1-E-023/status.json, data/bench/gpu-ledger.jsonl -->
- The pooled pilot decision (`docs/bench/pilot-decision.md`) recommended cap 20 minutes from
  K = 10 valid pilot runs resolved within 45 minutes; E-027 chose cap 20 and N = 43 with a
  projected total of 44.58 GPU hours and explicitly did not approve exceeding the 45-hour soft
  target. It also records that 4 of the 28 pilot runs ended at the 16,384-token per-response
  limit, identical in both arms — a known limitation carried to Step 2b.
- Actual ledger: 47.81 GPU hours total — milestone work 46.6827 (including the superseded
  pilot v1's 3.21), smoke runs 0.5247, spike work 0.5994. The campaign's own hours are below
  R16's BUDGET pause threshold for the approved scope (44.58 + 5.0 = 49.58 GPU hours) and well
  below the 60.0 hard cap (B6). <!-- derived: data/bench/gpu-ledger.jsonl, docs/bench/milestone-conditions.md -->
- Seven nights ran: the superseded pilot v1 night and six later nights. Six of the seven wrote a night snapshot (all except the 2026-11-28 21:07 night). Those six ran 216 milestone attempts, 32 of them pilot v1's, and the 2026-11-28 night added 20. Every counted PCIe link sample was
  "4, 8"; no night was link-unverified. The R13 identity held across all six snapshots.
  <!-- derived: docs/bench/milestone-conditions.md, data/bench/env/nights/ -->

## What the benchmark can and cannot detect

- **It cannot resolve an effect of the size observed.** At N = 43 the smallest detectable
  difference is 14.1 pp on the resolved rate and 1.17 on the agent-time ratio; the observed <!-- derived: data/bench/analysis/milestone.json comparison.sdd -->
  differences are 5.8 pp and 0.974. Reporting the point estimates as "a gain" would overstate <!-- derived: data/bench/analysis/milestone.json comparison -->
  what the data can support.
- **The cap changes what the time comparison means.** Agent time is capped at 20 minutes
  (E-027); 32.0% of effective runs are recorded at the cap, so slow runs are truncated and
  the secondary ratio is pulled towards 1. Speed can still show up as tasks solved, but not as
  a large time ratio.
- **The cap was chosen from the data.** Adaptive, treatment-blinded selection means the
  intervals do not cover the cap-selection uncertainty; this is not a fixed-cap validation.
- **Scope.** 43 of 54 admitted milestone tasks were run; the 11 unmeasured admitted tasks and
  the 115 reserved candidates are not results. The reserved pool is held back by rule, not
  secret (D12).
- **Generality.** One machine, one model, one quant, one llama.cpp build, one harness (plain
  dsh) and a pre-release task source whose contamination is not excluded (D11 label). The
  results do not transfer to other hardware, other quantizations or other agents.
- **Known limitations.** The 16,384-token per-response limit (4 of 28 pilot runs, E-027) is
  identical in both arms and is carried to Step 2b. Paging was present on both arms. Cache
  reuse is not available from these records.

## Deviations and escalation decisions that touched data

- **E-022 (storage).** Twelve admission pulls failed on a full root filesystem; after Zack's
  fix the 12 were re-processed (7 admitted, 3 rejected by the 10 GB cap, 2 by genuine checks)
  and the 40 GB Docker cap was re-read to cover containerd's store. No measured run changed.
- **E-023 (pilot v1 superseded).** The first pilot night's 8 blocks were superseded and kept;
  they enter no result.
- **E-027 (scope).** Cap 20 minutes, N 43, projected 44.58 GPU hours; the soft target was not
  exceeded. The pilot v2 first-attempt failures (28 `server-health` attempts, a stale log
  directory) are recorded as R17 infrastructure errors and were re-run once.
- **E-032 (stale admission row).** The 2026-11-28 21:07 night stopped at block 29 because the
  run loader read the first admission row rather than the newest (T-124 fixed the loader); the
  night wrote no snapshot. R14's frozen-code baseline moved from `1f50661e` to `2d8f637` after
  a check that the only code change was the loader. Its five completed blocks stand.
- **E-033/E-034 (reporting).** The per-turn token columns (E-033) and the sources line and
  footnote (E-034) were corrected before release; no outcome, timing, interval or ledger value
  changed.
- **E-035 (reporting).** E-027 rule 4's requirement was implemented in the renderer: every
  agent-time item is labelled "agent time, capped at 20 minutes" and the pooled at-cap share
  is stated. Reporting only; no data changed.

## Appendix: the 43 measured tasks and images by id

Campaign order is plan positions 0 to 42 (`data/bench/runs/milestone/plan.json`). All 43 are
labelled "pre-release tasks, contamination not excluded" (D11). Repository licence per task is
in `docs/bench/ATTRIBUTION.md`; the image id and registry digest are in the admission records.

| position | task | image id |
|---|---|---|
| 0 | `nesquena__hermes-webui-1818` | `sha256:3dfbacf1f9bae59ad9cee8439f7c6d982cb6fdef72fe9be1c779de253f7734e6` |
| 1 | `tobymao__sqlglot-7457` | `sha256:cb6163acbc55a287e669b8e144c75f29e5c1ae5ab0a2f8cf2ee3b908e1c59e89` |
| 2 | `newton-physics__newton-1653` | `sha256:33c25430d2993f61523dd7ad4ccd257cc6b31601309e23ceaf543558b8de3f38` |
| 3 | `stravalib__stravalib-709_interface` | `sha256:5e0a4e7230f32ed2fb39f49aafd466349bd978930c0c28980c349348b68a6ac8` |
| 4 | `psd-tools__psd-tools-593` | `sha256:eb1277e5cc12e3f6986b35ac1d4e454f4c7679b2bd078d4598db38b2f9fc6838` |
| 5 | `conan-io__conan-19604` | `sha256:a79eb716bef039cf4b3fa094ea7aca74067fcc3730412c90377a8501569a7b7b` |
| 6 | `omni-us__jsonargparse-839` | `sha256:cade3a1c450dfc2feadccbfab0e6184dfb8628fd93ce0088862890f1c8b3a294` |
| 7 | `raullenchai__rapid-mlx-289` | `sha256:c518273fc729729206db46632ff3ae99052e00d2279aad795302692b4a6e02b0` |
| 8 | `beeware__briefcase-2651` | `sha256:a051738aedb4996aca250196f85312c1cd659d29f59f41a7935fddecd861a3a1` |
| 9 | `jlowin__fastmcp-3237_interface` | `sha256:04bf337bf6685d4dd97b53765accb98ef42f54b3c2c00a108e41128590c7ab55` |
| 10 | `sciunto-org__python-bibtexparser-515` | `sha256:9053d62410648081e430f9414b3b067ecabd734ced6a8b5a9013b0fefb73a0a7` |
| 11 | `pallets__click-3239` | `sha256:e63b10ca62e0f45c923e76e7f6bc9b50eebda772e7fbaea932697c660011439f` |
| 12 | `zarr-developers__virtualizarr-979` | `sha256:d8b6d05d6e668a53fb4356aaabaa40d99f7cdfacf2d0e6145e2dc7fcd68fba74` |
| 13 | `raullenchai__rapid-mlx-227` | `sha256:813471001c6124fea572da82a6767c21df0dcd37ba73302c18b60ded3834df6d` |
| 14 | `jlowin__fastmcp-3235` | `sha256:3e261e9886693fafdb46de59da81a4b91f5e4ce1d957b532485feab158b6218d` |
| 15 | `deepset-ai__haystack-10547` | `sha256:74dd3912c163ca2169dde11ad223de3034125df90aeee65db1e5378cd0cb5a49` |
| 16 | `sqlfluff__sqlfluff-7617` | `sha256:3ef30a4b7bbc707a57b1de77c31d2bf54509e6a12a829153bf7546f87bbe7ff2` |
| 17 | `marshmallow-code__marshmallow-2925_interface` | `sha256:967a07ee58cd51e937b4f6575c89d1c37bdc24ba18003914a50bc5d1e7f50589` |
| 18 | `deltares__hydrolib-core-1049_interface` | `sha256:04d3d1ba2f09b9ef8a0d200fc93a18ccdf26e3722ed7853d751720cdb3fc2f07` |
| 19 | `aws__bedrock-agentcore-sdk-python-279_interface` | `sha256:4dfe004346a64cc8fdc1dfecd0d839923ab1e50f5ffab969fc0def85da001789` |
| 20 | `nolar__kopf-1225` | `sha256:c9344b122a31dcb189ab83598c2e3998441caecc716858bbb4cd221ec3ae4724` |
| 21 | `scikit-learn__scikit-learn-33168` | `sha256:cccd8183e8d3c0e20cca1d8b1c91674cb8805df9818b0d1c36e7025104572343` |
| 22 | `spack__spack-52244` | `sha256:69ea3673932d1fdaa2f4062d24368ebc69b9b9a734ac847fdc530f0ae0b5b26f` |
| 23 | `pyinfra-dev__pyinfra-1665` | `sha256:138a496547f392c77a1d472fd259e3c3fff6dd20bf5cba084335888857f395a3` |
| 24 | `itsdnns__docsight-437` | `sha256:2a5f7d8b1131ed2fa4435bf50aa789f871271150ddabc607e000331ba74690be` |
| 25 | `databricks__dbt-databricks-1428` | `sha256:6f8a87b157e081ac2f738f239cf8fc99f4d7f3648e781feb8f38e12999ebc734` |
| 26 | `ultraplot__ultraplot-696` | `sha256:93adcb08a95ee7fb4a6a7451ca82160730b895e914e7a25353266785f1e51e7d` |
| 27 | `tox-dev__tox-3846` | `sha256:269a32558d3aeac5f9e9b6fc451302667b83a85f260f0b915babe1838b50b3bc` |
| 28 | `copier-org__copier-2646` | `sha256:bb745d823b4f629441f1db4cab88719e352cf430dccabf7e59ad9003b75b6d4c` |
| 29 | `tobymao__sqlglot-7187` | `sha256:43c43d77e3bed15361140767e3f3fd84811e0bad5b58f6afcba83f79b8e58303` |
| 30 | `astronomy-commons__lsdb-1349` | `sha256:44300fa3f5ab7ea4c7bb8bb68e60f1faa75f199faf5769d1911d6ee970a71c0c` |
| 31 | `agronholm__anyio-1134` | `sha256:d7997027864d2bfb32d649e7e544381f5d1b161df8f1682c719d222d66489dc0` |
| 32 | `delgan__loguru-1425` | `sha256:d17b08d588164e773885006c055edb8ce4925fcc1e65249d551455f98249b09b` |
| 33 | `tox-dev__tox-3666` | `sha256:84d8ce1f23e5ac16903f28621432121cd1ed574b66de503e76e3a26c29714418` |
| 34 | `alibaba__opensandbox-816` | `sha256:eb2223e2f7957ad3f8bf3a69946fed4ca7b9abc309ec9c14f388786785d02ea0` |
| 35 | `apache__iceberg-python-3295` | `sha256:10595208bda942416f6673a2629c9fb66bd5226818bbe62ce1ef99a3bef8e6d1` |
| 36 | `tox-dev__tox-3931` | `sha256:6c44571aa2f3c2e01be2ba54b3330efcb4b5ba0d00983aa4a309d27853804896` |
| 37 | `pennylaneai__pennylane-9298` | `sha256:fab072dc01e046ad71303bf9830e6a34b69713644b8822cc16f8231c01e206c9` |
| 38 | `jsonpickle__jsonpickle-588` | `sha256:0eae843824198c5cfb0b6bb25b5c9b50c1b415ea7295867a314a3a8ce65c7fb4` |
| 39 | `astropy__astropy-19438` | `sha256:4875091c77368bb0e941168e2a344806f68934c8d40c32c1156d1b793007891a` |
| 40 | `meltano__meltano-9950` | `sha256:2ddfef1ea390993bb585cd76a4757de152d9c30ba5f46833ddd1cce7accbf786` |
| 41 | `joke2k__django-environ-592` | `sha256:9d95b539e1f0a5d7efeddf8d64855420fddceeb8fe20c337f7b5bedee370e55d` |
| 42 | `scikit-learn__scikit-learn-33565` | `sha256:aa5735206e98b81466c33d5013d5fd993a8925a08c3ba607b7c75179e4b47149` |
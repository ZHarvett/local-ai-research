# Step 1 close-out snapshot — for the Step 2 planning chat

Date: 2026-12-01. Written by the close-out session after v0.2.0 was released and T-126 was
accepted. Self-contained: the planning chat cannot see the repo. Every factual claim names
its source file, and derived lines carry a `<!-- derived: ... -->` marker. Account name,
hostname and home paths are scrubbed by convention (`~`, `<account-name>`).

<!-- sources: docs/step-1-completion-report.md, reports/bench-report.md, reports/bench-writeup.md, reports/bench/milestone.md, data/bench/analysis/milestone.json, data/bench/analysis/pilot.json, data/bench/gpu-ledger.jsonl, data/bench/runs/milestone/status.json, docs/decisions.md, docs/progress-log.md, docs/bench/README.md, docs/bench/design.md, docs/bench/methodology.md, docs/bench/admission-result.md, docs/bench/pilot-decision.md, configs/bench/limits.toml, configs/bench/arms.toml, configs/bench/sources.toml, docs/recon/executor-model.txt, docs/recon/T-102-kit-fixes.md, PLAN.md, PLAN-ADDED.md -->

## 1. Repo state

- HEAD at this snapshot: `a307c8aa8821933029188129f35946af32153933` (`workflow: bookkeeping`).
  This file and `docs/recon/step1-time-breakdown.md` are the commits immediately after it.
- `git status`: clean (live reading, 2026-12-01).
- Branches: `main` (current), `lane-2`, `lane-3`. Both lane branches are fully merged into
  `main` (live reading: `git branch --merged main`).
- Tags: `step-0-final` (local), `v0.1.0`, `v0.2.0`. The close-out adds the local tag
  `step-1-final` at the close-out commit; it is not pushed.
- Remote: `origin` = `https://github.com/ZHarvett/local-ai-research.git`. The repo has been
  public since Step 0, so every push is public.
- **v0.2.0** is the Step 1 release: annotated tag on commit `20dfeb9`, released 2026-11-30
  21:25 UTC. Main is two commits ahead of the tag: T-119's close-out and its bookkeeping
  commit. The release has `transcripts-v0.2.0.tar.zst` attached (40,423,564 bytes, SHA-256
  `a8b324ce8e807a1d9a12ff22c4d8b2cd4da82e385e652658fc7e73b008854bfc`): the scrubbed
  transcripts of the 43 measured tasks, permissive licences only. CI was green on the tagged
  commit (run 46515183265).
  <!-- derived: docs/step-1-completion-report.md §3 B7 and §6 item 1; git log 20dfeb9..HEAD -->

## 2. Kit state

Full `bash scripts/wf.sh status` (live reading, 2026-12-01):

```text
plan: Step 1: the benchmark (runner, Tier A tasks, stock vs tuned with plain dsh, release v0.2.0) (PLAN.md)
phase: -
T-101  done               lane 1  Recon (read-only)
T-102  accepted           lane 2  Kit fixes for unattended running
T-103  done               lane 1  Docker Engine (Zack installs, this card verifies)
T-104  done               lane 1  Tier A source inventory
T-105  done               lane 1  Package skeleton, configs, ledger and CI
T-106  done               lane 1  Runner spike: images, isolation, dsh in a container
T-107  accepted           lane 1  Tasks, image manager and admission validator
T-108  accepted           lane 1  Run executor, dsh agent and smoke runs
T-109  done               lane 1  Any OpenAI-compatible endpoint
T-110  accepted           lane 2  Statistics, pilot analysis, reports and criteria
T-111  accepted           lane 1  Campaign and the night script
T-112  done               lane 1  Start the admission job
T-113  done               lane 1  Admission result and the campaign plan
T-114  superseded         lane 1  Pilot nights and the scope decision
T-115  accepted           lane 1  Measured nights, report and criteria
T-116  accepted           lane 1  README, benchmark report, write-up, methodology, changelog
T-117  accepted           lane 1  Scrub, transcript archive and release checks
T-118  done               lane 1  Completion report and planning-chat review
T-119  done               lane 1  Release v0.2.0
T-120  accepted           lane 1  E-022 storage gates and re-run-aware admission accounting
T-121  accepted           lane 1  Reviewer calibration after the executor switch
T-122  accepted           lane 1  Bridge read timeout and dsh compaction for the 64K window
T-123  accepted           lane 1  Pilot v2 nights and the scope decision
T-124  accepted           lane 1  Run loader reads the newest admission record
T-125  accepted           lane 1  Token-field derivations in the report
T-126  accepted           lane 1  Loop tests independent of the host git identity
```

- `bash scripts/wf.sh ready`: no ready tasks. `bash scripts/wf.sh open-escalations`: nothing
  open (live reading). The kit's state has no escalation in `open`, including E-029; the
  close-out brief's claim that E-029 still shows open does not hold at this HEAD.
- The next escalation id is **E-041** (the state holds E-017 to E-040). <!-- derived: live reading of .workflow/state.json escalations keys, 2026-12-01 -->
- PLAN.md is at **v2.2** (25 cards, T-101 to T-125). **T-126 exists only in
  `PLAN-ADDED.md`**, not in PLAN.md; see §6 for what that means for an amend.
- `PROGRESS.md` is rendered from the kit state; the history is `docs/progress-log.md`
  (append-only).

## 3. Decisions E-017 to E-040 (one line each; full text in `docs/decisions.md`)

Where the close-out brief said "not ruled on by this planning chat", the decision text was
read: E-017, E-020, E-021 and E-040 are **driver** decisions under Zack's explicit standing
authorization, not planning-chat rulings.

- **E-017** (driver): T-103's check-quiet NOT QUIET ruled environmental (open IDE apps, idle
  daemon, CPU busy 0.0%); measurement nights still require check-quiet to pass.
- **E-018**: Tier A pool = the 215 SWE-rebench Python tasks created 2026-01-01 to 2026-05-12;
  every results table labelled "pre-release tasks, contamination not excluded"; licences from
  the GitHub API; one descriptive pass-rate-by-creation-month table (rule 4); freshness
  re-check before the final locked set (rule 5).
- **E-019**: the PCIe link had trained at Gen3; repaired by cold power-off, reseat and BIOS
  Gen4; every GPU session starts with an idle `pcie.link.gen.max,width.max` check that must
  read "4, 8".
- **E-020** (driver): `check_record` compares R11 timestamps at whole-second precision.
- **E-021** (driver): the projected total covers the full admitted milestone set; the
  soft-target question fires when it exceeds 45 hours.
- **E-022**: containerd's store moved to `/mnt/data/containerd` and bind-mounted on
  `/var/lib/containerd`; storage gates before every pull and GPU session; storage-caused
  rejections re-processed as infrastructure re-runs; the newest admission record wins.
- **E-023**: pilot v1 superseded and moved aside with its hours kept; T-122's bridge timeout
  applies to connecting only; dsh compaction headroom 8,192 (trigger 40,960); run records
  gain compaction and prompt-eval fields; TRANSPORT endings count as infrastructure errors;
  code frozen until COMPLETE.
- **E-024**: compaction is counted from dsh's persisted session log
  (`$DSH_HOME/sessions/*.jsonl.zstd`); fields `compaction_events` and `compaction_completed`.
- **E-025**: `docs/recon/executor-model.txt` is one bare line again.
- **E-026**: the kit cannot rewind a task's steps, so T-114 was superseded by T-123 rather
  than resumed.
- **E-027**: scope fixed at a 20-minute cap and N = 43, projected 44.58 GPU hours, no
  approval to exceed the 45-hour soft target; BUDGET pause at 49.58; report labels carry the
  cap and the pooled at-cap share.
- **E-028**: T-123's acceptance check uses the tool's real key, `n_tasks`.
- **E-029**: superseded by E-030; closed by a progress-log line because the kit could not
  record it.
- **E-030**: PLAN.md v2.1 rebuilt with all cards; T-115 depends on T-123; hash pre-checks,
  state post-checks and rollback around the amend.
- **E-031**: a controlled hash exception for T-123's re-issued card (proved to differ only in
  A1); a bookkeeping commit after task-less decisions.
- **E-032**: T-124 makes the run loader read the newest admission record; R14 re-baselined
  after proving the code change was the only one; the stale RUNNING status reset.
- **E-033**: T-125 fixed the report's new-tokens-per-turn and cache-reuse formulas; dsh's
  input, output and cache-read counts are disjoint (checked on all 13,786 step entries).
- **E-034**: the renderer's sources line no longer names a directory and includes `stats.py`.
- **E-035**: the cap label and the at-cap share carried into T-116; plan v2.2 folded in
  T-124 and T-125.
- **E-036**: the release scrub check covers exactly the published set (tracked files plus the
  transcript archive inputs) and still catches a planted finding.
- **E-037**: `ruff format` applied to two T-124 files, proved formatting-only by identical
  ASTs; every future Python card includes `ruff format --check`.
- **E-038**: the planning-chat review of the completion report, benchmark report and
  write-up; edits W1–W7, R1–R5, C1–C5 (see §8 for R5 and C1 outcomes).
- **E-039**: T-126 made the loop tests independent of the host git identity
  (`wf-test@example.invalid`).
- **E-040** (driver): a test-only import fallback in `tests/test_wf_step1_fixes.py`.

## 4. Pinned versions and configuration facts Step 2 relies on

**llama.cpp**: `b12208`, commit `57d04820dfef7a3519aac276d018a6fd71251895`.

**Model**: `ornith-ai/Ornith-1.5-35B-A3B-GGUF`, revision
`f60452672689e0040be350560267a614cc172a18`, file `Ornith-1.5-35B-Q4_K_M.gguf`,
21,713,463,040 bytes, SHA-256
`42739874cc2ccfdb8523b23fbe52e29b2a7555c8176737ca9ca0b5d59859d41f`. Sampling from the model
card: temperature 0.6, top_p 0.95, top_k 20.

**Harness**: plain dsh `0.2.1-rc.5` in both arms (`configs/bench/arms.toml`), rendered by
Step 0's dsh template. Node 26.13.0. Harbor 0.26.0. OpenCode 1.19.5 (installed, not used in
Step 1).

**Machine**: kernel `7.3.6-1-cachyos`, NVIDIA driver `620.73.04` (CUDA 13.5, E-019 frozen
until release). The freezes have now ended: the kernel/driver/CUDA freeze (E-019), the
frozen-code rule for measurement (R14, E-023 rule 6) and the "no system updates" instruction.
Update the system before Step 2's measurement starts, then freeze again.

**Tuned 64K configuration**: `-cmoe` (all experts in host RAM), expert cache 9,472 MiB,
batch and ubatch 4096, one slot, FP16 KV, flash attention on, `--cache-ram 2048`, MTP draft
length 1.
**Stock**: llama-server's defaults, which at 64K give 4 slots of 65,536 tokens with unified
KV and `--cache-ram 8192`. The stock copy is byte-identical to Step 0's
`configs/server/stock-64k.toml`; no `-np 1` was needed.

**dsh as plain dsh**: contextWindow 65,536, maxTokens 16,384 (`min(16384, per-slot context //
4)`), compaction-basic with auto on, thresholdRatio 0.8, headroomTokens 8,192, trigger
40,960. The headless profile runs with `--json`. Compaction events appear only in the
session log under `$DSH_HOME/sessions`. dsh's input, output and cache-read counts are
disjoint and add up to the total.

**Benchmark limits** (`configs/bench/limits.toml`): measured cap 20 minutes (E-027; the file
still records the pilot cap of 45 and the candidate set 20/30/45), 200 completion requests,
overhead O = 6 minutes, 2 runs per arm, image cap 10 GB, Docker SSD cap 40 GB, archive cap
400 GB. The watchdog stops each server at cap + O.

**Isolation**: each container runs with `--network none` and reaches the server only through
a unix socket under `/tmp/local-ai-research-bridge/`; an explicit environment allowlist; no
host configuration mounts.

**Machine checks before any GPU session**: idle link check must read "4, 8"; R13 identity;
R14 frozen code; free space (root at least 10 GB, `/mnt/data` at least 20 GB); no leftover
log directories; no other benchmark process. The link is sampled under load during a run.

**Upstream drift**: the llama.cpp, dsh and Harbor pins are all behind upstream. Re-pinning is
a Step 2 decision under the 7-day rule, not a Step 1 change.

## 5. Results and budget

From `reports/bench-report.md` and `docs/step-1-completion-report.md`; every table carries
the label "pre-release tasks, contamination not excluded".

| Quantity | Value | 95% CI | N |
|---|---|---|---|
| Δ = R_T − R_S (primary) | +5.81 pp | [−5.81, 18.60] | 43 tasks |
| Ratio R_T / R_S | 1.167 | [0.852, 1.684] | 43 tasks |
| R_S (stock), R_T (tuned) | 0.349, 0.407 | — | 86 valid runs each |
| Agent-time ratio T/S (secondary) | 0.974 | [0.863, 1.097] | 43 tasks |
| pass@2 stock / tuned | 0.442 / 0.512 | — | 43 tasks |
| Smallest detectable difference | 14.14 pp; time ratio 1.1716 | — | 43 tasks |
| Variance components (outcome) | v_obs 0.1096, w_S 0.0930, w_T 0.1047, v_task 0.0108 | — | — |
| Variance components (ln t) | v_obs 0.0988, w_S 0.1360, w_T 0.1391, v_task 0.0000 | — | — |

**Verdict.** No detectable difference between the stock and tuned servers in agent task
success or agent time at this scale.

**Exploratory figures** (not results):
- New prompt tokens per turn: S 1,365.3, T 1,546.1; generated per turn: S 557.2, T 593.2;
  turns S 6,860, T 6,926.
- Server time: prefill S 14,932,921 ms, T 10,573,372 ms; generation S 56,064,804 ms,
  T 60,404,690 ms. Generation was 79.0% (S) and 85.1% (T) of prefill plus generation; tuned
  spent 29.2% less time in prefill and 7.7% more in generation. This is the likeliest reason
  Step 0's per-turn speed-up did not show up in agent time (an interpretation, not a tested
  result).
- Largest context reached: S 54,371, T 56,550 tokens; no run came within 10% of 65,536.
- Peak VRAM: S 14,973 MiB, T 15,303 MiB.
- Paging (major faults / vmswap growth / pswpin): S 884,655 / 81,354,020 KiB / 2,232,547;
  T 1,067,143 / 11,285,316 KiB / 1,247,750. Stock's swap growth was about 7.2 times tuned's.
- At the cap: 55 of 172 effective runs (32.0%), including pilot runs re-scored from 45
  minutes: 44 time-cap, 3 request-cap, 8 other endings after 20 minutes; 22 time-cap per arm.
- Compaction fired in 149 of the 204 milestone attempt records (463 events, at most 10 in one
  run). <!-- derived: data/bench/runs/milestone/ compaction_events summed over attempt records -->
- Cache reuse is not reported: the request log has no `cache_n` (E-038 R5 fallback).

**Pilot v2 diagnostic** (28 runs, pooled): 10 resolved. Of the 18 unresolved, 2 hit the
45-minute limit, 3 the 200-request limit, 5 produced a failing patch, 4 an empty patch, and 4
ended when a single reply hit the 16,384-token response limit (3 of those after compaction).
Compaction fired in 19 of 28 runs.

**Admission** (after the E-022 re-runs): 100 processed, 64 admitted, 27 failed an R15 check,
9 were over the 10 GB image cap. Failing tasks per check: a 8, b 10, c 0, d 13, e 0, f 0, g 2.

**Budget**:

| Item | GPU hours |
|---|---|
| Milestone work (includes pilot v1's 3.21) | 46.6827 |
| Smoke | 0.5247 |
| Spike | 0.5994 |
| **Total** | **47.81** |
| Hard cap / soft target / E-027 projection / BUDGET pause | 60.0 / 45.0 / 44.58 / 49.58 |

The total ended 2.81 h over the soft target and below the BUDGET pause, so no approval was
needed. A measured block cost about 0.97 GPU hours against 0.88 projected. Seven nights ran;
six wrote snapshots (all but the 2026-11-28 21:07 night). The full time accounting is in
`docs/recon/step1-time-breakdown.md`. <!-- derived: 47.81 - 45.0 = 2.81 -->

## 6. How to start the Step 2 plan in this kit

Read from `scripts/_wf.py` at this HEAD and corrected by T-102's fixes; the Step 0 close-out's
import investigation is still the background (`docs/recon/step-0-closeout.md` §6).

- **A fresh import is still refused while state exists.** `wf.sh plan-import PLAN.md` without
  `--amend` dies with "state already exists; use --amend to re-issue a plan". A fresh state
  would need `.workflow/state.json` deleted, which is a forbidden hand-edit and would restart
  E-numbering at E-001, colliding with the existing escalation files.
- **An amend is the supported path** (`bash scripts/wf.sh plan-import PLAN.md --amend`). At
  this HEAD it: adds new cards as `todo`; keeps a byte-identical card's status; for a changed
  card, refuses while the task is active or in review, otherwise keeps a done/accepted card's
  status and `steps_done` unless the id is passed in `--reset` (T-102 fix 4), and resets any
  other changed card to `todo`; **deletes every card that is absent from the new PLAN.md**;
  updates the state title and `plan_file`; and continues E-numbering.
- **T-126 is the first casualty to watch.** It is `accepted` in state but present only in
  `PLAN-ADDED.md`. An amend against a Step 2 PLAN.md that does not contain T-126 will delete
  its state record (silently — removal events are written only for non-terminal cards). Fold
  T-126 into the new PLAN.md, or accept that its kit record is lost (its code is committed and
  the progress log records it).
- **Still-open kit follow-ups** that matter for the import (from `docs/decisions.md`, none
  built): a supersede does not re-point dependents to the replacement (E-030); a
  `blocked-decision` card cannot return to `todo` (E-030); an amend still deletes added cards
  that are missing from PLAN.md (E-030); re-issued added cards keep a stale stored hash
  (E-031); there is no step-reset command (E-026); `wf-loop` cannot select a
  changes-requested task for `/review` or `/address-review`, and its stranded-task scan takes
  the lowest id first (T-126's report).
- **`docs/plans/project-plan.md` is an older copy of the project plan.** Sync it in Step 2's
  first card.

Safest exact sequence (for the planning chat to approve; **not run in this close-out**):

```bash
# 0. Zack decides T-126: fold it into the new PLAN.md, or accept losing its kit record.
# 1. Step 1 is archived: local tag step-1-final at the close-out commit (done by this file's commit).
# 2. Write the Step 2 plan to PLAN.md (the old one stays readable at the tag).
# 3. Import:
bash scripts/wf.sh plan-import PLAN.md --amend
# 4. Verify:
bash scripts/wf.sh status && bash scripts/wf.sh ready && bash scripts/wf-guard.sh
#    expect: only Step 2 tasks; E-numbering continues at E-041; no Step 1 accepted card reset.
```

## 7. What already exists for Step 2

**Repo layout** (live reading 2026-12-01; gitignored data, caches and venvs omitted):

```text
configs/
  bench/                      arms.toml, limits.toml, budget.toml, sources.toml, pool-2026.txt,
                              server/{stock,tuned}-64k.toml, endpoints/example.toml
  harness.toml, machine.toml, model.toml, quiet-check.toml
  harness/                    opencode.json.tmpl, dsh.cordis.patch.yml.tmpl, package-lock.json
  server/                     Step 0's six released configs (frozen)
data/
  bench/                      admission/ sets/ runs/ env/ (baseline + nights) gpu-ledger.jsonl
                              analysis/ (milestone.json, pilot.json)
  raw/ analysis/ ...          Step 0 data (frozen)
docs/
  bench/                      README, design, methodology, runbook, run-record, dsh-agent,
                              endpoints, statistics, admission, admission-result,
                              pilot-decision, pilot-conditions, milestone-conditions,
                              stock-override, ATTRIBUTION
  plans/                      project-plan.md, step-0-baseline.md
  recon/                      runner-spike, pcie-link, dsh-compaction, reviewer-calibration,
                              executor-model.txt, bench-commands.env, T-102-kit-fixes,
                              step-0-closeout, step1-time-breakdown
  upstream/                   harbor-dsh-agent.md (ready to file, not filed)
  decisions.md, progress-log.md, WORKFLOW.md, methodology.md, environment.md,
  step-0-completion-report.md, step-1-completion-report.md, step-1-closeout-snapshot.md
reports/                      bench-report.md, bench-writeup.md, bench/milestone.md,
                              release-notes-v0.2.0.md, Step 0 reports (frozen)
src/smallbench/               the Step 1 benchmark package (below)
src/smallpc/                  Step 0's measurement package (frozen)
tests/                        pytest suite (bench tests are the Step 1 ones)
tools/                        check_doc_numbers.py, scrub helpers
scripts/                      launch-server.sh, run-detached.sh, bench-campaign.sh,
                              release-check.sh, wf*.sh, _wf.py
workflow-kit/                 the kit's own source and tests
```

**`src/smallbench/` modules** (one line each):
- `admit/` — R15 admission validator, newest-record accounting, image manager hooks.
- `agents/` — the dsh agent: overlay YAML, task-file probe, dsh command.
- `campaign/` — nights: run directory, limits, budget, R12 link samples, R13 identity,
  R14 frozen-code check, block hours.
- `commands/` — the `smallbench` subcommand registration.
- `endpoint/` — D20: any OpenAI-compatible endpoint, usage/cache accounting, unit runs.
- `images/` — Docker image manager with the HDD archive, storage gates, 40 GB cap.
- `run/` — attempt executor: idle link check, storage gate, identity, patch eval, Harbor
  trial, record checker, GPU lock, attempt naming.
- `tasks/` — Tier A sourcing: rows, licences, task construction.
- Top level: `build_parser`, `main`, B1–B6 criteria (`check_b1`…), pilot and campaign
  analysis, set building, re-scoring, report rendering.

**CLI**: `uv run python -m smallbench <admit|build-sets|run|analyze-pilot|analyze-campaign|
report|criteria|rescope|...>`; nights via `scripts/bench-campaign.sh milestone <hours>` and
`... milestone status`.

**Reuse for Step 2**: the campaign runner, the two-level bootstrap (R9), the variance
decomposition and SDD, the criteria checks and the report renderer all operate on run records
and are independent of what is being compared. A Step 2 proxy or config comparison can reuse
`configs/bench/arms.toml`, `limits.toml` and the same run protocol (fresh server, `/props`
check, a/b/b/a blocks, R17 re-run, R18 re-scoring).

## 8. Verification findings and uncertain items

**Checked in this close-out** (the four items the Step 1 close-out brief left open):

1. **E-017, E-020, E-021, E-040 text.** All four are driver decisions under Zack's explicit
   standing authorization, not planning-chat rulings. E-017: check-quiet ruled environmental
   for T-103 only. E-020: whole-second timestamp ordering in `check_record`. E-021:
   projected total covers the full admitted milestone set. E-040: test-only import fallback.
2. **E-038 R5 (cache reuse).** `data/bench/analysis/milestone.json` does not carry per-arm
   sums of input and cache-read tokens (`extras.S.cache_reuse` and `extras.T.cache_reuse` are
   null), so the fallback wording was used: cache reuse is not reported in this release
   (`reports/bench-report.md` line 170, `docs/step-1-completion-report.md` §6 item 5).
3. **E-038 C1 (Step 0 versions).** Applied: `docs/step-1-completion-report.md` §5 E-019 gives
   Stage 3 and run 1 on `7.3.1-1-cachyos` / `615.78.08`, run 2 on `7.3.4-1-cachyos` /
   `620.70.06`, citing `reports/baseline-report.md` (E-009).
4. **Compaction in the measured runs** (as opposed to the pilot): 149 of 204 milestone attempt
   records have at least one `compaction_events` entry; 463 events in total; the maximum in
   one run is 10. <!-- derived: data/bench/runs/milestone/ attempt records, compaction_events -->
5. **T-102 deferrals.** None: `docs/recon/T-102-kit-fixes.md` states no fix was deferred.

**Found missing — the planning chat should decide on it:**

- **E-018 rule 4's pass-rate-by-creation-month table was never produced.** It is not in
  `reports/bench-report.md`, `reports/bench/milestone.md` or
  `data/bench/analysis/milestone.json`. The only month information in the repo is the T-104
  inventory histogram for the 215-task pool (2026-01 to 2026-05: 48 / 57 / 46 / 43 / 21). The
  rule needs no GPU time: it is an analysis/renderer change over the existing run records
  once each task's `created_at` is joined back in. E-018 rule 5's freshness re-check is not
  missing: the completion report states that no public window holds tasks created on or after
  2026-08-20.

**Corrections to the close-out brief's own text:**

- It said E-029 still shows as open in the kit's state. At this HEAD there is no open
  escalation at all (`wf.sh open-escalations` prints nothing; the state's escalation entries
  are all closed).
- "PLAN.md v2.2, 25 cards, T-101 to T-125" is correct; T-126 is only in `PLAN-ADDED.md`, as
  the brief says.

**Uncertain / not checked:**

- No under-load PCIe check was run this session (no GPU work allowed). The pinned evidence is
  the nights' counted link samples, every one "4, 8".
- Upstream versions were not re-checked live this session; the pins in §4 are as recorded at
  release.
- The pass-rate-by-creation-month table cannot exist until it is built, so this snapshot
  cannot say whether it would show a contamination signal.
- Step 0 residue is still out of scope unless a Step 2 card names it: R3's stale wording, the
  telemetry thread warning at `src/smallpc/telemetry.py:333`, and the two sandbox tests CI
  skips.
- Review commands still do not commit their own artifacts (Step 0 follow-up, still open);
  `REVIEW_REPORT.md` in the repo root is the last review's output, committed by bookkeeping.
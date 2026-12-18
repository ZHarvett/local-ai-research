# PROGRESS — GENERATED, DO NOT EDIT BY HAND

Rendered by `wf-progress.sh render` from `.workflow/state.json` and the lane
files; change them through the scripts only.

**Plan:** Step 2: reasoning control for Qwen4 (effortctl, Tier B tasks, release v0.3.0)  
**Phase:** P5

## Tasks

| id | title | status | lane | review |
|---|---|---|---|---|
| T-201 | Housekeeping after the Step 2 import | done | 1 | none |
| T-202 | Recon (read-only, plus the fallback canary) | done | 1 | none |
| T-203 | Kit fixes queued after Step 1 | accepted (judgement) | 2 | post |
| T-204 | Step 1 re-derivations: per-request usage and the creation-month table | accepted (judgement) | 2 | post |
| T-205 | Pinned llama.cpp builds beside b12208 | accepted (judgement) | 1 | post |
| T-206 | Download Qwen4-35B-A3B, check its MTP heads and record its pin | done | 3 | none |
| T-207 | effortctl skeleton: the pass-through proxy with full logging | accepted (judgement) | 1 | post |
| T-208 | Tier B: the generation job | accepted (judgement) | 3 | post |
| T-209 | Step 2 run executor: arms B and E with the proxy in the path | accepted (judgement) | 1 | post |
| T-210 | Continuous sessions: start, graceful stop, health check and watchdog | accepted (judgement) | 2 | post |
| T-211 | Step 2 statistics, pilot rule, shares, report and criteria | accepted (judgement) | 3 | post |
| T-212 | Probe tools: speed, MTP check, switching, leak and overhead tests | accepted (judgement) | 2 | post |
| T-213 | Scouting with dsh on the newest build (daytime; never evidence) | done | 1 | none |
| T-214 | Pin day: llama.cpp tag, model re-check and canary | done | 1 | none |
| T-215 | Official recon on the pinned build | accepted (judgement) | 1 | post |
| T-216 | Tuning probe: stock, vendor-recommended features only | accepted (judgement) | 1 | post |
| T-217 | Speed gate | done | 1 | none |
| T-218 | Dev smoke runs, the decision point and policy v1 | superseded (judgement) | 1 | post |
| T-219 | Policy check on dev tasks, and freeze | superseded | 1 | post |
| T-220 | Tier B admission, campaign plans, identity baseline and pre-measurement checks | accepted (judgement) | 1 | post |
| T-221 | Pilot, quality gate and scope | accepted (judgement) | 1 | post |
| T-222 | Ornith archive script | done | 2 | none |
| T-223 | Measured campaign, report and criteria | superseded | 1 | post |
| T-224 | README, Step 2 report, write-up, effortctl docs, addendum, changelog | todo | 1 | post |
| T-225 | Scrub, release checks and a rehearsal of the tool's split | todo | 1 | post |
| T-226 | Completion report and planning-chat review | todo | 1 | none |
| T-227 | Release v0.3.0 and the tool's own repository | todo | 1 | none |
| T-228 | First light: Qwen4 on the newest build (not evidence) | done | 1 | none |
| T-229 | Tier B: baseline-failing tests, R31 sub-check reasons and a 160-candidate limit | accepted | 3 | post |
| T-230 | Quant study, layer 1: speed, memory, closeness to UD-Q4_K_XL and CRUXEval-O (not evidence) | done (judgement) | 1 | none |
| T-231 | Quant study, layer 2: the dev tasks on the baseline and Zack's finalists (not evidence) | done (judgement) | 1 | none |
| T-232 | Quant study controls: does our setup compute the models correctly? (not evidence) | done (judgement) | 1 | none |
| T-233 | Step 2 run logs: the campaign in the directory name, and the stray stub record | superseded | 2 | post |
| T-234 | Step 2 run logs: the campaign in the directory name (replaces T-233) | accepted (judgement) | 2 | post |
| T-235 | Quant study: clean closeness of C2 and C6 to UD-Q4_K_XL (not evidence) | done (judgement) | 1 | none |
| T-236 | Quant head-to-head, preparation: cleanup, downloads, MTP head check, BigCodeBench-Hard setup (no GPU) | done (judgement) | 1 | none |
| T-237 | Quant head-to-head, stage 1: C2 against C6 on BigCodeBench-Hard (not evidence) | done (judgement) | 1 | none |
| T-238 | Model switch to C2: pin, head record and cleanup (no GPU) | done (judgement) | 1 | none |
| T-239 | Tests must not write run records into the repo's data/ (no GPU) | done (judgement) | 1 | none |
| T-240 | MTP diagnosis on the pinned build, and MTP at depth 1 if the differences are numerical noise | accepted (judgement) | 1 | post |
| T-241 | Series tools: the runner must not see its own wrappers, start confirms the runner, health units and free space (no GPU) | accepted (judgement) | 1 | post |
| T-242 | The series link sampler records real samples (no GPU) | accepted (judgement) | 1 | post |
| T-243 | Close T-218 under E-058 and E-059: check its decision point and policy v1, with the dev smoke series' ESCALATE status accepted | accepted (judgement) | 1 | post |
| T-244 | Policy revision before the policy check: D31's compaction classifier, budget options from dev data, policy v2 (no GPU) | accepted (judgement) | 1 | post |
| T-245 | Series runner: no watchdog kill during model load, and R17's re-run after an infrastructure error (no GPU) | accepted (judgement) | 1 | post |
| T-246 | Policy check revised under E-069: checker scope and the binding rule, re-run on the recorded series, then freeze v2 (no GPU) | accepted (judgement) | 1 | post |
| T-247 | R24 segments: continue a series after a decision-approved code change (no GPU) | accepted (judgement) | 1 | post |
| T-248 | The missing Tier B commands: tierb sets and tierb verify (no GPU) | accepted (judgement) | 1 | post |
| T-249 | Per-task Tier B hubs, checked end to end through the real evaluation path (no GPU) | accepted (judgement) | 1 | post |
| T-250 | Identity collector reads the driver's CUDA version (no GPU) | accepted (judgement) | 1 | post |
| T-251 | Declare effortctl as a dependency of the root project, so a clean sync keeps it (no GPU) | accepted (judgement) | 1 | post |
| T-252 | A client disconnect at the cap is not an infrastructure error: proxy, classification and unit settlement (no GPU) | accepted (judgement) | 1 | post |
| T-253 | R23 identity follows an authorized segment, for code hashes only (no GPU) | accepted (judgement) | 1 | post |
| T-254 | Measured campaign, report and criteria under E-080's 105-hour counted cap (replaces T-223, E-082) | blocked-decision | 1 | post |

## READY (grouped by lane)

_(none)_

## Escalation queue

- **E-082** (problem, task T-223) — open
- **E-083** (problem, task T-254) — open

## Review queue

_(none)_

## Lanes

| lane | lock | worktree | tasks |
|---|---|---|---|
| 1 | pid 624124 | - | - |

## Last events

- 2026-12-14T16:28:39Z dependency-repointed T-224 — T-223 -> T-254
- 2026-12-14T16:28:58Z claimed T-254 — lane 1, pid 624124
- 2026-12-14T16:28:59Z started T-254 — lane 1
- 2026-12-14T16:29:33Z gate-wait T-254 — Measured campaign. First move Ornith to the HDD (about 5 minutes) with `cd /mnt/data/local-ai-research && bash scripts/step2-archive-ornith.sh`. Then start the remaining Tier A tasks and the Tier B tasks with `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh start s2-measured` (docs/bench/step2/pilot-decision.md gives the time estimate; the counted hard cap is 105 GPU hours under E-080). Check it with `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh status s2-measured`. To pause after the current block use `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh stop s2-measured`; to pause after the current run use `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh stop-soon s2-measured`; to resume use the start command again. Light use and Sunshine are fine; don't update the system. When the status line no longer says RUNNING and you haven't paused it reply go and paste that line and the archive script's last line.
- 2026-12-18T09:08:35Z escalated T-254 — E-083 (problem)

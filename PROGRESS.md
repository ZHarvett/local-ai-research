# PROGRESS — GENERATED, DO NOT EDIT BY HAND

Rendered by `wf-progress.sh render` from `.workflow/state.json` and the lane
files; change them through the scripts only.

**Plan:** Step 1: the benchmark (runner, Tier A tasks, stock vs tuned with plain dsh, release v0.2.0)  
**Phase:** P3

## Tasks

| id | title | status | lane | review |
|---|---|---|---|---|
| T-101 | Recon (read-only) | done | 1 | none |
| T-102 | Kit fixes for unattended running | accepted (judgement) | 2 | post |
| T-103 | Docker Engine (Zack installs, this card verifies) | done | 1 | none |
| T-104 | Tier A source inventory | done | 1 | none |
| T-105 | Package skeleton, configs, ledger and CI | done | 1 | none |
| T-106 | Runner spike: images, isolation, dsh in a container | done | 1 | none |
| T-107 | Tasks, image manager and admission validator | accepted (judgement) | 1 | post |
| T-108 | Run executor, dsh agent and smoke runs | accepted (judgement) | 1 | post |
| T-109 | Any OpenAI-compatible endpoint | done | 1 | none |
| T-110 | Statistics, pilot analysis, reports and criteria | accepted (judgement) | 2 | post |
| T-111 | Campaign and the night script | accepted (judgement) | 1 | post |
| T-112 | Start the admission job | done | 1 | none |
| T-113 | Admission result and the campaign plan | done | 1 | none |
| T-114 | Pilot nights and the scope decision | superseded | 1 | post |
| T-115 | Measured nights, report and criteria | blocked-decision ⚠ re-acknowledge | 1 | post |
| T-116 | README, benchmark report, write-up, methodology, changelog | todo | 1 | post |
| T-117 | Scrub, transcript archive and release checks | todo | 1 | post |
| T-118 | Completion report and planning-chat review | todo | 1 | none |
| T-119 | Release v0.2.0 | todo | 1 | none |
| T-120 | E-022 storage gates and re-run-aware admission accounting | accepted | 1 | post |
| T-121 | Reviewer calibration after the executor switch | accepted (judgement) | 1 | post |
| T-122 | Bridge read timeout and dsh compaction for the 64K window | accepted (judgement) | 1 | post |
| T-123 | Pilot v2 nights and the scope decision | accepted ⚠ re-acknowledge (judgement) | 1 | post |

## READY (grouped by lane)

_(none)_

## Escalation queue

- **E-029** (problem, task T-115) — open
- **E-032** (problem, task T-115) — open

## Review queue

_(none)_

## Lanes

| lane | lock | worktree | tasks |
|---|---|---|---|
| 1 | - | - | - |

## Last events

- 2026-11-27T10:05:45Z ready T-115 — dependencies satisfied
- 2026-11-27T10:06:50Z claimed T-115 — lane 1, pid 1090951
- 2026-11-27T10:06:50Z started T-115 — lane 1
- 2026-11-27T10:09:33Z gate-wait T-115 — Measured nights (docs/bench/pilot-decision.md gives the estimate for the scope you chose). Each evening: close every app except one terminal, keep the PC on mains power, and run `cd /mnt/data/local-ai-research && bash scripts/bench-campaign.sh milestone 10` (any whole number of hours up to 14). Don't use the PC until `cd /mnt/data/local-ai-research && bash scripts/bench-campaign.sh milestone status` no longer says RUNNING. Don't update the kernel, the NVIDIA driver or CUDA. Repeat each evening until the status line says COMPLETE, then reply go. If it ever says ESCALATE or BUDGET, reply go and say so.
- 2026-11-29T12:06:47Z escalated T-115 — E-032 (problem)

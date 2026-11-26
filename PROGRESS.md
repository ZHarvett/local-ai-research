# PROGRESS — GENERATED, DO NOT EDIT BY HAND

Rendered by `wf-progress.sh render` from `.workflow/state.json` and the lane
files; change them through the scripts only.

**Plan:** Step 0, remaining work: Stage 4, release v0.1.0, completion report  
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
| T-115 | Measured nights, report and criteria | todo | 1 | post |
| T-116 | README, benchmark report, write-up, methodology, changelog | todo | 1 | post |
| T-117 | Scrub, transcript archive and release checks | todo | 1 | post |
| T-118 | Completion report and planning-chat review | todo | 1 | none |
| T-119 | Release v0.2.0 | todo | 1 | none |
| T-120 | E-022 storage gates and re-run-aware admission accounting | accepted | 1 | post |
| T-121 | Reviewer calibration after the executor switch | accepted (judgement) | 1 | post |
| T-122 | Bridge read timeout and dsh compaction for the 64K window | accepted (judgement) | 1 | post |
| T-123 | Pilot v2 nights and the scope decision | awaiting-gate | 1 | post |

## READY (grouped by lane)

_(none)_

## Escalation queue

_(none)_

## Review queue

_(none)_

## Lanes

| lane | lock | worktree | tasks |
|---|---|---|---|
| 1 | pid 955007 | - | - |

## Last events

- 2026-11-26T16:39:19Z ready T-123 — dependencies satisfied
- 2026-11-26T16:39:19Z superseded T-114 — by T-123: DECISION E-026: pilot v1 superseded by E-023; T-123 carries pilot v2
- 2026-11-26T16:40:41Z claimed T-123 — lane 1, pid 955007
- 2026-11-26T16:40:41Z started T-123 — lane 1
- 2026-11-26T16:40:58Z gate-wait T-123 — Pilot nights (about 1 or 2 nights; the pilot stops by itself after 8 tasks or 15 GPU hours). Each evening: close every app except one terminal, keep the PC on mains power, and run `cd /mnt/data/local-ai-research && bash scripts/bench-campaign.sh milestone 10` (10 is the number of hours; any whole number up to 14). If it refuses, it prints why; docs/bench/runbook.md says what to do. Don't use the PC until `cd /mnt/data/local-ai-research && bash scripts/bench-campaign.sh milestone status` no longer says RUNNING. Repeat each evening until that status line says INTERIM, then reply go. If it ever says ESCALATE or BUDGET, reply go and say so.

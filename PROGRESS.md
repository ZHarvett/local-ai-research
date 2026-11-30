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
| T-115 | Measured nights, report and criteria | changes-requested ⚠ re-acknowledge (judgement) | 1 | post |
| T-116 | README, benchmark report, write-up, methodology, changelog | todo | 1 | post |
| T-117 | Scrub, transcript archive and release checks | todo | 1 | post |
| T-118 | Completion report and planning-chat review | todo | 1 | none |
| T-119 | Release v0.2.0 | todo | 1 | none |
| T-120 | E-022 storage gates and re-run-aware admission accounting | accepted | 1 | post |
| T-121 | Reviewer calibration after the executor switch | accepted (judgement) | 1 | post |
| T-122 | Bridge read timeout and dsh compaction for the 64K window | accepted (judgement) | 1 | post |
| T-123 | Pilot v2 nights and the scope decision | accepted ⚠ re-acknowledge (judgement) | 1 | post |
| T-124 | Run loader reads the newest admission record | accepted (judgement) | 1 | post |
| T-125 | Token-field derivations in the report | accepted (judgement) | 1 | post |

## READY (grouped by lane)

_(none)_

## Escalation queue

_(none)_

## Review queue

- **T-115** Measured nights, report and criteria — changes-requested (cycle 1, max 2)

## Lanes

| lane | lock | worktree | tasks |
|---|---|---|---|
| 1 | - | - | - |

## Last events

- 2026-11-30T18:02:19Z note T-115 — disposition F-4: accept
- 2026-11-30T18:03:09Z escalated T-115 — E-035 (decision)
- 2026-11-30T18:05:15Z unblocked T-115 — restored to changes-requested
- 2026-11-30T18:05:15Z note T-115 — decision E-035 recorded
- 2026-11-30T18:08:24Z note T-115 — disposition F-1: escalate

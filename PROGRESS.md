# PROGRESS — GENERATED, DO NOT EDIT BY HAND

Rendered by `wf-progress.sh render` from `.workflow/state.json` and the lane
files; change them through the scripts only.

**Plan:** Step 1: the benchmark (runner, Tier A tasks, stock vs tuned with plain dsh, release v0.2.0)  
**Phase:** P4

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
| T-115 | Measured nights, report and criteria | accepted ⚠ re-acknowledge (judgement) | 1 | post |
| T-116 | README, benchmark report, write-up, methodology, changelog | accepted ⚠ re-acknowledge (judgement) | 1 | post |
| T-117 | Scrub, transcript archive and release checks | accepted (judgement) | 1 | post |
| T-118 | Completion report and planning-chat review | done | 1 | none |
| T-119 | Release v0.2.0 | blocked-decision | 1 | none |
| T-120 | E-022 storage gates and re-run-aware admission accounting | accepted | 1 | post |
| T-121 | Reviewer calibration after the executor switch | accepted (judgement) | 1 | post |
| T-122 | Bridge read timeout and dsh compaction for the 64K window | accepted (judgement) | 1 | post |
| T-123 | Pilot v2 nights and the scope decision | accepted ⚠ re-acknowledge (judgement) | 1 | post |
| T-124 | Run loader reads the newest admission record | accepted (judgement) | 1 | post |
| T-125 | Token-field derivations in the report | accepted (judgement) | 1 | post |

## READY (grouped by lane)

_(none)_

## Escalation queue

- **E-039** (problem, task T-119) — open

## Review queue

_(none)_

## Lanes

| lane | lock | worktree | tasks |
|---|---|---|---|
| 1 | - | - | - |

## Last events

- 2026-11-30T20:09:17Z step-done T-119 — S1
- 2026-11-30T20:09:21Z gate-wait T-119 — Release v0.2.0. Run `gh auth status`; if it is not logged in, run `gh auth login` (GitHub.com, HTTPS, log in with a browser). Then reply go. Your go confirms that Claude Code may push main to the PUBLIC repo ZHarvett/local-ai-research, push the tag v0.2.0, and create the GitHub release v0.2.0 from reports/release-notes-v0.2.0.md with the transcript archive attached. File docs/upstream/harbor-dsh-agent.md yourself afterwards if you want to.
- 2026-11-30T20:11:15Z gate-release T-119 — Zack said go
- 2026-11-30T20:23:45Z resumed T-119 — from S2
- 2026-11-30T20:33:54Z escalated T-119 — E-039 (problem)

# PROGRESS — GENERATED, DO NOT EDIT BY HAND

Rendered by `wf-progress.sh render` from `.workflow/state.json` and the lane
files; change them through the scripts only.

**Plan:** Step 0, remaining work: Stage 4, release v0.1.0, completion report  
**Phase:** P0

## Tasks

| id | title | status | lane | review |
|---|---|---|---|---|
| T-101 | Recon (read-only) | done | 1 | none |
| T-102 | Kit fixes for unattended running | ready | 2 | post |
| T-103 | Docker Engine (Zack installs, this card verifies) | awaiting-gate | 1 | none |
| T-104 | Tier A source inventory | ready | 1 | none |
| T-105 | Package skeleton, configs, ledger and CI | todo | 1 | none |
| T-106 | Runner spike: images, isolation, dsh in a container | todo | 1 | none |
| T-107 | Tasks, image manager and admission validator | todo | 1 | post |
| T-108 | Run executor, dsh agent and smoke runs | todo | 1 | post |
| T-109 | Any OpenAI-compatible endpoint | todo | 1 | none |
| T-110 | Statistics, pilot analysis, reports and criteria | todo | 2 | post |
| T-111 | Campaign and the night script | todo | 1 | post |
| T-112 | Start the admission job | todo | 1 | none |
| T-113 | Admission result and the campaign plan | todo | 1 | none |
| T-114 | Pilot nights and the scope decision | todo | 1 | post |
| T-115 | Measured nights, report and criteria | todo | 1 | post |
| T-116 | README, benchmark report, write-up, methodology, changelog | todo | 1 | post |
| T-117 | Scrub, transcript archive and release checks | todo | 1 | post |
| T-118 | Completion report and planning-chat review | todo | 1 | none |
| T-119 | Release v0.2.0 | todo | 1 | none |

## READY (grouped by lane)

- lane 1: **T-104** Tier A source inventory
- lane 2: **T-102** Kit fixes for unattended running

## Escalation queue

_(none)_

## Review queue

_(none)_

## Lanes

| lane | lock | worktree | tasks |
|---|---|---|---|
| 1 | pid 33925 | - | - |

## Last events

- 2026-11-23T22:32:23Z ready T-103 — dependencies satisfied
- 2026-11-23T22:32:23Z ready T-104 — dependencies satisfied
- 2026-11-23T22:33:18Z claimed T-103 — lane 1, pid 33925
- 2026-11-23T22:33:18Z started T-103 — lane 1
- 2026-11-23T22:33:54Z gate-wait T-103 — Install Docker Engine once (it needs sudo, which Claude Code may not use). Being in the docker group is equivalent to root access on this PC. First check what is already there: run `command -v docker; ls -l /etc/docker/daemon.json; findmnt -no SOURCE /mnt/data`. If docker is already installed or /etc/docker/daemon.json already exists, run nothing below and tell the planning chat what those commands printed: an existing Docker must not be reconfigured or restarted without a plan. If findmnt does not print the SK hynix NVMe partition that docs/recon/T-101.md records for A30, stop and tell the planning chat. Otherwise, in a terminal, run these commands one at a time: `sudo pacman -S --needed docker docker-compose` then `sudo mkdir -p /mnt/data/docker /etc/docker` then `printf '{\n  "data-root": "/mnt/data/docker"\n}\n' | sudo tee /etc/docker/daemon.json` then `sudo systemctl enable docker.service` then `sudo systemctl restart docker.service` then `sudo usermod -aG docker "$USER"`. Log out and back in (or reboot) so the group applies, check that `docker info --format '{{.DockerRootDir}}'` prints /mnt/data/docker and that `docker run --rm hello-world` prints "Hello from Docker!", and reply go. If pacman reports a 404 or asks for a full system upgrade, stop and tell the planning chat instead; never run pacman -Syu during Step 1 (R13).

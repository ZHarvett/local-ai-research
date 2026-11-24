# Benchmark night runbook (T-111)

<!-- sources: configs/bench/budget.toml, configs/bench/limits.toml, scripts/bench-campaign.sh, src/smallbench/campaign/book.py, src/smallbench/campaign/run.py, src/smallbench/campaign/preflight.py -->

Recorded 2026-11-24. Executor: see docs/recon/executor-model.txt (D18).

## The two commands Zack uses

Start a night (HOURS is a whole number from 1 to 14):

```
bash scripts/bench-campaign.sh milestone HOURS
```

Read the status (any time, read-only):

```
bash scripts/bench-campaign.sh milestone status
```

The start command runs the ordered refusal checks below, then starts the R12 link sampler,
confirms it is running and has written its first sample, and starts `campaign run` detached
under systemd-inhibit with its log in /tmp. It prints the log path and the latest possible
stop time, then returns; the night keeps running after the terminal closes. It never needs
sudo and never uses --allow-dirty.

**Nobody uses the PC while a night is running.** The night owns the GPU for its whole
duration: its image loads, containers and evaluations are part of the night. Close the
blocklisted apps (the quiet check must pass before the night starts), do not start another
GPU job, and do not run a second night or the admission job — the start command refuses all
of these. A benchmark night is the only heavy thing on the machine until it stops.

## Reading the status line

```
CAMPAIGN milestone STOPPED tasks=8/12 runs=40 excluded=1 gpu_hours=12.34
```

- `milestone` — the campaign name.
- `STOPPED` — the status (below).
- `tasks=8/12` — complete blocks over the scope. The scope is the pilot task count (8)
  until a scope decision is set, then the decided N.
- `runs=40` — attempt record files written for this campaign (a re-run adds one).
- `excluded=1` — in-scope units with no effective result, counted under B1 (R17).
- `gpu_hours` — the whole Step 1 GPU ledger total (R16), not just this campaign; the
  hard cap is 60 hours.

## What the statuses mean

- `NOT-STARTED` — no plan or no night yet. `campaign plan milestone` writes the plan.
- `RUNNING` — a night is in progress. Do not start another.
- `STOPPED` — a night ended (deadline or hard cap) with the scope unfinished; resumable.
  Start another night to continue; finished blocks are skipped.
- `INTERIM` — the pilot ended: 8 complete blocks, or the next block could take the ledger
  past 15 GPU hours (D13's strict limit). The campaign waits for the scope decision; it
  refuses to run until `set-scope` writes scope.json.
- `COMPLETE` — every block in the scope has an effective result or an R17 exclusion for
  each of its 4 units. Run `campaign verify` and then the report (T-115).
- `ESCALATE` — a link violation (R12), a link-unverified night (fewer than 20 counted
  samples), an R13 identity mismatch, or a props context that is not 65,536. Nothing more
  starts until an approved decision. The night's records are kept.
- `BUDGET` — after the pilot, the projected total passed 50 GPU hours (or, when Zack
  approved exceeding the soft target, the approved projection plus 5). Nothing more starts
  until an approved decision (R16).

## The scope decision (after INTERIM)

T-114 renders docs/bench/pilot-decision.md (blinded, pooled). Zack decides the cap, N and
any soft-target approval from that document only, through a planning-chat decision, then:

```
uv run python -m smallbench campaign set-scope milestone --tasks N --cap-minutes C --decision E-NNN [--over-soft-approved]
```

It refuses unless C is one of the cap candidates (20, 30, 45), N is at least the completed
pilot blocks and at most the milestone size, the decision id has the form E-NNN, and
--over-soft-approved is given when the projection for that cap and N exceeds the 45-hour
soft target. It writes scope.json and moves INTERIM to STOPPED; the next night resumes
under the decided cap (R18 re-scoring applies it to every run).

## Each refusal and what to do (in this order)

1. **another benchmark night / admission job / llama-server is running** — wait for it to
   finish; only one GPU job runs at a time.
2. **/mnt/hdd is not mounted** — Zack mounts the HDD archive disk; nothing is written there
   until `mountpoint -q /mnt/hdd` succeeds (D16).
3. **the Docker daemon does not answer** — Zack starts Docker; the session runs no sudo.
4. **R14 frozen code** — an uncommitted change, or a committed change since the first
   night, under src/, scripts/, configs/, pyproject.toml, uv.lock or
   docs/recon/bench-commands.env. Commit or revert it; data, docs and bookkeeping may
   change. A code change after the first night needs an approved decision.
5. **R13 frozen identity differs** — the campaign goes to ESCALATE. Measurement resumes
   only after an approved decision naming how the change is checked. Zack does not update
   the kernel, driver or CUDA during Step 1.
6. **check-quiet.sh: the machine is not quiet** — close the blocklisted apps and retry.
7. **the status does not allow running** — INTERIM needs a scope decision; ESCALATE and
   BUDGET need an approved decision; COMPLETE is already done.

## Verify (read-only)

```
uv run python -m smallbench campaign verify milestone
```

Exits 0 only if the status is COMPLETE and every block in the scope has a valid record for
each unit or an R17 exclusion. It is fast and changes nothing.

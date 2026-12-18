# Step 2 session runbook (T-210)

<!-- sources: src/smallbench/step2/series.py, src/smallbench/step2/sessions.py, src/smallbench/step2/watchdog.py, scripts/step2-campaign.sh, scripts/step2-health.py, configs/bench/step2/series.toml, configs/bench/step2/quiet-check.toml, configs/bench/step2/limits.toml, configs/bench/step2/budget.toml, configs/bench/step2/arms.toml -->

Recorded 2026-12-09. Executor: see `docs/recon/executor-model.txt`.

A series runs without a session deadline: it keeps going block after block until the pilot
ends, the scope is complete, the budget stops it, a check escalates, a stop request arrives or
the watchdog acts. Start it once and leave it alone; check it now and then.

## The commands

Start a series (run them from the main checkout, `/mnt/data/local-ai-research`):

```
cd /mnt/data/local-ai-research
bash scripts/step2-campaign.sh start s2-devsmoke
```

Read the status line (read-only, any time):

```
cd /mnt/data/local-ai-research
bash scripts/step2-campaign.sh status s2-devsmoke
```

Check the machine and the current run (read-only, any time; safe over SSH):

```
cd /mnt/data/local-ai-research
bash scripts/step2-campaign.sh health
```

Stop after the current block finishes (graceful; the series may then be started again):

```
cd /mnt/data/local-ai-research
bash scripts/step2-campaign.sh stop s2-measured
```

Stop after the current run finishes, leaving the block partial; the next start resumes the
partial block first, in its planned order:

```
cd /mnt/data/local-ai-research
bash scripts/step2-campaign.sh stop-soon s2-measured
```

Wait for the runner to exit and print the newest session summary:

```
cd /mnt/data/local-ai-research
bash scripts/step2-campaign.sh stop s2-measured --wait
```

Recover after a crash (the runner is gone but the status still says RUNNING):

```
cd /mnt/data/local-ai-research
bash scripts/step2-campaign.sh reset-stale s2-measured
```

`reset-stale` works only in that STALE state: the status must say RUNNING, and no runner,
llama-server, effortctl proxy or smallbench container may be running and the GPU lock must be
free; it refuses otherwise. The crash recovery is recorded in `status.json` at the status
level: the interrupted attempt's task, arm and run are kept under `interrupted`, the attempt's
working directory is renamed aside and the status becomes STOPPED with the reason
`interrupted`. No R22 attempt record is written (the record schema has no `interrupted` kind);
the unit stays unsettled, so R17's single automatic re-run happens at the next start.

The series names are `s2-devsmoke` (the 10 dev tasks, arm B, one run each), `s2-devpolicy`
(the same tasks, arm E, one run each) and `s2-measured` (the milestone campaign, then Tier B;
the first 8 milestone blocks are the pilot).

`start` runs these checks in order and refuses with one line if any fails:

1. no other session, admission job, llama-server or proxy is running;
2. no Tier B job container is running (it waits up to 10 minutes for the current one, and the
   GPU-busy flag stops the job from starting another);
3. `/mnt/hdd` is mounted;
4. the Docker daemon answers;
5. R24: no uncommitted and no committed change under the frozen paths since the first session;
6. R23: the system identity matches `data/bench/env/step2-baseline.json` (and any identity
   entries, E-079);
7. the Step 2 quiet check: CPU use outside the run at most 50% averaged over 60 seconds;
8. every arm the series uses is fully configured in `configs/bench/step2/arms.toml`;
9. the status allows running.

Then it starts `smallbench step2 series run` detached under systemd-inhibit, prints the log
path, and confirms the runner. It waits up to 15 minutes for the series' status to say
`RUNNING` and only then prints `STARTED <SERIES>`. If the runner exits first it prints
`START FAILED <SERIES>: <last line of the session log>`, removes the GPU-busy flag that start
wrote (a pre-existing flag is left to expire) and exits non-zero. If the time limit passes
first it prints `START UNCONFIRMED <SERIES> log=<path>` and exits non-zero without stopping
the runner. The session log is under `/tmp`; the health check reads it.

## Continuing after an approved code change (R24 segments)

R24 freezes the code from the first session of a series. When an approved decision allows a
change, append a segment before the next start:

```
cd /mnt/data/local-ai-research
uv run python -m smallbench step2 series authorize-change s2-measured --decision E-070
```

The command is used only under an approved decision, by the session the decision names, and
never to change what is measured. It refuses unless the series has had a first session, the
decision id is recorded in `docs/decisions.md`, the tree is clean, and no frozen change since
the series' current baseline touches `effortctl/policies/`, `configs/bench/step2/arms.toml`,
`configs/bench/step2/server/`, `configs/bench/step2/model.toml` or
`configs/bench/step2/series.toml` (such a change needs a new campaign, not a segment). On
success it prints `R24-SEGMENT <series> <index> <from>..<to> <decision> <paths>` and records
the segment in `status.json`. Every later R24 check compares with the newest segment's
to-commit; run records carry their segment index (records without one are segment 0),
`status` shows the number of segments when there is more than one, and the report lists them.

## Continuing after an approved code change (R23 identity, E-079)

R23's `effortctl_sha256` hashes `effortctl/src` together with `effortctl/policies`; R23 also
hashes `docs/recon/bench-commands.env` and `configs/bench/step2`. A segment that changes
`effortctl/src`, `docs/recon/bench-commands.env` or `configs/bench/step2` leaves the start
check refusing `R23 differs`. A change to `effortctl/policies` moves `effortctl_sha256` too,
but it is T-247 protected and never rebaselineable: it needs a new campaign, not an identity
entry. After `authorize-change`, record the new code hashes under the same or a later
decision (the command accepts any recorded decision; it does not enforce the ordering):

```
cd /mnt/data/local-ai-research
uv run python -m smallbench step2 series rebaseline-identity s2-measured --decision E-079 --dry-run
uv run python -m smallbench step2 series rebaseline-identity s2-measured --decision E-079
```

It prints `IDENTITY-REBASELINE <series> <decision> fields=<list>` and appends an entry to
`status.json`; `--dry-run` prints the same line and writes nothing. It refuses unless the
decision is recorded in `docs/decisions.md`, the tree is clean, the series has a segment, and
every other R23 value still matches `data/bench/env/step2-baseline.json`. It also refuses when
any path hashed by a rebaselineable field changed after the newest segment, including
`effortctl/policies` (which moves `effortctl_sha256` but is never rebaselineable). Only the
fields whose hashed path a recorded segment changed may move — system, driver, build and model
values can never be rebaselined, and the baseline file is never written. Each later R23 check
takes a field's expected value from the newest identity entry that holds it, else from the
baseline; `status` and the report list the entries with their decision, fields and values.
Then start.

## The status line

```
STEP2 s2-devsmoke NOT-STARTED blocks=0/10 runs=0 excluded=0 counted_hours=0.00 uncounted_hours=0.05 reason=none
```

- `blocks=<done>/<scope>`: complete blocks over the in-scope blocks. Before a scope decision,
  `s2-measured` shows the pilot's 8 blocks.
- `runs=<n>`: attempt record files written for the series' campaigns (a re-run adds one).
- `excluded=<n>`: in-scope units with no effective result, counted under R17. It is derived
  from the records under the current request classification, not from `status.json`'s stored
  list; a unit excluded only because of E-078's old 502 text is settled instead.
- `counted_hours` and `uncounted_hours`: the whole Step 2 GPU ledger. Counted kinds are pilot,
  milestone and tierb (hard cap 80 hours); uncounted kinds have their own D26 caps.
- `reason=none` while NOT-STARTED or RUNNING; otherwise the last stop's cause.
- `identity=<index>:<decision>:<field>=<value>[,<field>=<value>…][;…]`: one clause per R23
  identity entry (E-079), oldest first, fields comma-separated and entries semicolon-separated.
  It is omitted when no entry is recorded; see "Continuing after an approved code change".

Status words:

- `NOT-STARTED` — no session has run yet.
- `RUNNING` — a session is running. Do not start another.
- `STOPPED` — a session ended normally (a stop request, a crash recovery or a watchdog stop).
  The reason says which; `stop-request` and `interrupted` resume with `start`, the others go
  through the planning chat first.
- `INTERIM` — the pilot ended (8 complete blocks, or the next block could pass 20 counted
  GPU hours). Run T-221's analysis and `step2 series set-scope`; the status then says STOPPED
  and keeps the reason `interim`.
- `COMPLETE` — every in-scope unit has an effective result or an R17 exclusion. Run
  `step2 series verify`.
- `ESCALATE` — R12 (link), R23 (identity), R24 (frozen code), a configuration error, an
  uncounted cap, or a props context that is not 65536. Nothing more starts until an approved
  decision. The records are kept.
- `BUDGET` — the counted total or the projection crossed R25's threshold. Nothing more starts
  until an approved decision, then `start` again.

Reason words: `complete`, `interim`, `budget`, `stop-request`, `interrupted`,
`infra-errors` (an R17 exclusion after two attempts, or three consecutive infrastructure
attempts), `incomplete-blocks`, `escalate-<cause>` (for example `escalate-link`,
`escalate-identity`, `escalate-frozen`, `escalate-config`, `escalate-uncounted-cap`) and
`watchdog-<trigger>` (for example `watchdog-no-progress`).

## Deriving which unit counts (E-078)

A unit is settled by its first attempt that is not an infrastructure error; later attempts stay
in the records and are listed by the report as not counted. A client disconnect — dsh killed at
the time cap — is `client-closed`, never `infrastructure`: the proxy keeps the upstream status
it received (normally 200) and logs `client_disconnected: true` instead of a 502. Records
written before the fix are reclassified from their proxy log when only the old proxy's exact
502 text `upstream error: Cannot write to closing transport` is present; a genuine upstream
502 and a failed connection to llama-server stay infrastructure errors with R17's re-run.

At every session start the runner derives settled and excluded units from the records and
writes one `SESSION-SETTLE series=<s> unit=<task/arm/index> from=<old> to=<new> decision=E-078`
line for each unit whose status changes. The read-only check on the committed records:

```
uv run python -m smallbench step2 series derive s2-measured
DERIVED settled=<n> excluded=<n> not_counted=<n> next=<task>/<arm>/<index>
```

## The health check

Its last line is one of:

- `HEALTH OK` — the runner is alive, the heartbeat is fresh and no warning rule fired.
- `HEALTH WARNING <reason>` — the runner is alive but one of these holds: free space below
  twice an E-022 minimum (`free-space`); swap grew by more than 1 GiB this session
  (`swap-growth`); the server's major page-fault rate is above 10 times the rate T-216
  recorded (`pagefault-rate`); minimum free VRAM below 256 MiB (`low-vram`); a Sunshine process
  was seen on the RTX card this session (`sunshine-gpu`); an error line appeared in the last
  10 minutes (`log-error`); recent tokens per second are below half the speed gate's median
  (`slow-tokens`).
- `HEALTH STALLED <reason>` — the heartbeat is older than 3 minutes. Look at the detail lines
  and the session log; a real stall ends by the watchdog.
- `HEALTH STOPPED <reason>` — no runner is alive. The reason is the status and reason word
  joined by a colon (for example `INTERIM:interim`), `STALE` when the status still says
  RUNNING, or `no-series` when no series has run.

The detail lines show the runner and heartbeat, the series, task and run index, the attempt's
elapsed time (`attempt_elapsed_s`, from the attempt's start, against the agent-time cap),
llama-server's `/health`, the time since the last generated token and recent tokens per second,
whether the GPU card answers and whether a compute process is present, minimum free VRAM, free
space, RAM and swap (both in MiB), the server's major page-fault rate over the last 5 minutes
(from the telemetry CSV), the session log's last error lines, the GPU hours and the R25
projection. Free space and the GPU line are shown even when no series has run. The health
check never prints the arm or the proxy mode (R34).

## Remote use

A Moonlight terminal is the main way to run these commands from another computer. If Zack has
set up SSH himself, each command also works as a one-line `ssh` command through a host alias he
creates on the other computer; use the machine's Tailscale address, not MagicDNS. The alias and
the address never go into this repo. The status, stop, stop-soon, health and reset-stale
commands need only bash, coreutils, procps and the system python3, so they work with
`PATH=/usr/bin:/bin`.

Sunshine and light desktop use are fine during a session (D34). Heavy use (compiling, games)
adds timing noise; the run records it, and no run is excluded for it.

## What the runner does between runs

- R24 and the light R23 check (model file size, mtime and inode) run before every block, not
  only at the start. R24 compares with the newest authorized segment's to-commit, or with the
  first session's commit before any segment.
- R25 checks the hard cap before a block and before a re-run; a unit whose re-run does not fit
  is excluded. After the pilot, the projection against the pause threshold can stop the series
  with BUDGET.
- R27's watchdog polls while a run is in flight: no progress outside agent time, agent time
  past the cap plus the grace period, the server or proxy dying, a server log with a CUDA or
  out-of-memory error, and free space below the E-022 minimums. A missing proxy is
  `proxy-died` only after the attempt's proxy was started (its `proxy.jsonl` exists or its
  process is live); while the server is loading, the attempt is bounded only by
  launch-server's health timeout and the no-progress threshold W.
- R17: an attempt that ends in an infrastructure error gets one automatic re-run of the same
  unit when R25's re-run check allows. A unit is excluded after its second infrastructure
  attempt (or when the re-run does not fit); three consecutive infrastructure attempts across
  units stop the session. `infra-errors` is written only by those two R17 stops. A
  `client-closed` request is not an infrastructure attempt: the unit counts by its first
  non-infrastructure attempt and the later attempts are not counted (E-078).
- Every session stop writes one
  `SESSION-STOP series=<s> status=<s> reason=<r> branch=<b> unit=<task/arm/index|-> attempt=<n|->`
  line to the session log. A block loop that ends with work left is the distinct stop
  `incomplete-blocks`, never `infra-errors`. An unexpected exception that escapes a unit
  attempt and is not otherwise handled ends the session with `ESCALATE` and reason
  `unexpected-error`, naming the exception type and message in the session log and summary
  and logging the traceback, with the attempt directory left in place and no record written.
- A stop request is read before a block (`stop`) and after each run (`stop-soon`). A
  `stop-soon` leaves `block_interrupted` in `status.json`; the next start resumes the block's
  remaining units in their planned order.
- R12's link sampler runs every 30 seconds for the whole session, with the same `nvidia-smi`
  argv as the per-run sampler in `src/smallbench/run/unit.py`. A failed or empty query writes
  `ERROR link query failed: <reason>` in place of the sample and logs that line to the session
  log, so the health check shows it; an error line is never counted. A session with at least 15
  minutes of GPU load and fewer than 20 counted samples, or a counted sample that is not
  "4, 8", ends with ESCALATE (`escalate-link`); a shorter session is recorded as
  `short_session: true` and link-unverified in `status.json` without escalating.

## Files the session writes

- `data/bench/cache/step2-series/<series>/`: status.json, heartbeat, stop request, runner lock
  and pid, link samples, the dev plan (gitignored operational state).
- `data/bench/env/step2-sessions/<series>-<start UTC>-start.json`: the start snapshot with the
  R23 values, the commit, the executor model line, the quiet check's CPU figure, the Sunshine
  facts and the memory figures.
- `data/bench/env/step2-sessions/<series>-<start UTC>-summary.txt`: the end summary, whose
  first line is the status line at the end.
- `data/bench/runs/<campaign>/`: the attempt records (T-209's R22 schema).

## Interfaces other cards use

- `data/bench/env/step2-baseline.json` is written by T-220 with every R23 value. The runner
  compares it in full at the start and lightly before every block. Dev series run before T-220
  exists, so an absent baseline is recorded as `absent` and does not stop them; a measured
  series refuses without it.
- T-216 records the final configuration's major page-fault rate in
  `docs/recon/step2/probe.md`; the health check reads the last `majflt rate` value there.
- T-217 writes `SPEED median_tps=...` in `docs/recon/step2/speed-gate.md`; the health check
  reads it for the slow-token warning.
- The pilot decision is `data/bench/analysis/s2-pilot.json`; `set-scope s2-measured` compares
  its cap and Tier B runs as numbers, never as text.

`smallbench step2 series plan s2-measured` writes `data/bench/runs/s2-milestone/plan.json`
(54 blocks in the set's order, the first 8 marked pilot at the pilot cap, each with its R27 arm
order) and `data/bench/runs/s2-tierb/plan.json` (one block per admitted Tier B task, runs per
arm set by the scope). T-220 runs it before the freeze.
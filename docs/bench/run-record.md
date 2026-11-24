# The run record and the run executor (T-108)

<!-- sources: src/smallbench/run/record.py, src/smallbench/run/unit.py, src/smallbench/run/env.py, configs/bench/limits.toml, configs/bench/arms.toml, docs/recon/runner-spike.md, docs/recon/bench-commands.env -->

Recorded 2026-11-24. Executor: see docs/recon/executor-model.txt (D18).

## What `smallbench run unit` does

`run unit --campaign C --task T --arm A --index K [--cap-minutes M] [--block-position P]`
does one attempt under R8, R11, D14 and R17 with the runner T-106 chose (HARBOR,
docs/recon/bench-commands.env). In order:

1. E-019 gates before any GPU time is logged: the idle link check
   (`pcie.link.gen.max,pcie.link.width.max` must read "4, 8", rule 3) and the frozen
   identity (kernel, NVIDIA driver, libcudart SHA-256 against data/bench/env/baseline.json,
   rule 4). Either failure prints ESCALATE and exits 3 without a ledger line.
2. The GPU lock for the whole attempt (the same held-lock contract as
   scripts/with-gpu-lock.sh; a busy lock exits 75).
3. The image through the image manager (`ImageManager.ensure`, D16 checks, R17 retries).
   A failure after the retries is an infrastructure error of kind `image-load`.
4. The ledger start line, reservation cap + O minutes, written and fsynced before the
   server starts (R16). The default cap is `smoke_cap_minutes` (20) for campaign "smoke"
   and `pilot_cap_minutes` (45) otherwise; `--cap-minutes` overrides it.
5. A fresh llama-server through scripts/launch-server.sh on the explicit port of
   configs/machine.toml, with D14's watchdog armed at cap + O from server start, waiting
   at most O − 2 minutes for health. A server that never becomes healthy is kind
   `server-health`. The watchdog stops the server at cap + O whatever is happening; if it
   fires, the attempt is kind `watchdog`.
6. /props: a per-slot context of 65,536 tokens (D10), else kind `props-context` with
   `escalate: true` — the run is not started and the campaign status becomes ESCALATE (R11).
7. The dsh config rendered by the unchanged Step 0 template (smallpc.harness.render_dsh)
   from /props; the agent runs behind the T-106 unix-socket bridge (docs/bench/dsh-agent.md).
   The agent-time cap is enforced by `timeout --signal=INT --kill-after=30` on dsh (A27);
   the request cap (200 completion requests, configs/bench/limits.toml) by a monitor that
   parses the server log every 5 s and SIGINTs dsh when the count is reached. A run that
   hits either limit is unresolved (R8) with `limit_hit` set.
8. The server is stopped through scripts/stop-server.sh and the ledger end line written
   with the measured server-start-to-stop seconds — also after every failure (the start
   line is never left open). Then, and only then, the evaluation runs.
9. R8 evaluation in a fresh container (smallbench.run.eval.eval_patch, the T-107/S6 re-run
   mechanism): the agent's `git diff HEAD` patch applied with `git apply`, then the source's
   own tests/test.sh, parser.py and config.json. An empty patch is unresolved without an
   evaluation container (R8 names it explicitly). Resolved only if the report's `resolved`
   is true (every FAIL_TO_PASS and PASS_TO_PASS test passes).
10. One record file `data/bench/runs/<campaign>/<task>__<arm>__<k>__a<n>.json` with the
    next free attempt number n (1 or 2, D14), created exclusively — never an existing file.
    The transcript, patch and dsh debug log go to
    `data/bench/transcripts/<campaign>/<same name>.{events.jsonl,patch,debug.log}`
    (gitignored, D17).

Exit codes: 0 a valid outcome (resolved or unresolved), 4 an infrastructure error,
3 ESCALATE (idle link, frozen identity, props context, link violation), 75 GPU lock busy,
2 a usage or precondition error. `run check-record DIR` exits 0 only if every record in
DIR matches the schema below. `run baseline` writes data/bench/env/baseline.json (R13).

## Record fields (schema 1)

Every field is written by src/smallbench/run/unit.py and checked by
src/smallbench/run/record.py (`check_record`, `check_dir`).

| Field | Meaning |
|---|---|
| schema | 1, this layout |
| campaign, task, arm, index, attempt | the unit identity; arm S or T (configs/bench/arms.toml), attempt 1 or 2 (D14) |
| block_position | the unit's position in its 4-run block (D14), passed by the campaign; null for a standalone unit run |
| cap_minutes, overhead_minutes | the cap used and O (configs/bench/limits.toml) |
| timestamps | the six R11 timestamps, UTC ISO seconds: server_start (launch-server.sh invoked), server_ready (/health ok), container_ready (docker inspect StartedAt), agent_start, agent_end (the dsh docker exec), evaluation_end. Null where an infrastructure error stopped the attempt earlier; a valid outcome has all six, in order |
| agent_seconds | agent_end − agent_start; the time the cap limits and R9 compares (image loads are never part of it) |
| outcome | resolved, unresolved, or infrastructure-error (R8; an infrastructure error is not an outcome) |
| infra_kind, infra_detail | for infrastructure-error: image-load, container, server-health, harness-start, props-context, link or watchdog (R17 plus the R11/D14 stops), and the detail |
| escalate | true when the campaign must go to ESCALATE (props context, link violation, E-019 gates) |
| limit_hit | time-cap or request-cap (D14), else null; a run that hit a limit is unresolved |
| requests | one entry per finished server request, from smallpc.requests.parse_server_requests on the server log: task, slot, prompt_n, cache_n where reported (prompt_total − prompt_n), prompt_total, predicted_n, prompt_ms, predicted_ms, time_ms, truncated, kind (main/auxiliary, the dsh main-steps rule), order, and usage (the matched step_end usage from the dsh events, null for auxiliary requests) |
| request_totals | smallpc.requests.totals over the requests (all/main/auxiliary/unclassified) |
| usage_totals | the dsh step_end usages summed: steps, input_tokens, output_tokens, cache_read_tokens |
| max_context_tokens | the largest totalTokens the dsh events report (fallback: the largest prompt_total) |
| turn_end_reason | the last dsh turn_end reason (e.g. max-tokens), exploratory |
| props | /props as smallpc.harness.parse_props reads it: n_ctx_slot, n_ctx_total, total_slots, model_id, model_path; n_ctx_slot is 65,536 for every valid run (B3) |
| telemetry | from the 2 Hz smallpc.telemetry Sampler over the server's lifetime: samples, peak_vram_mib (max memory.used), min_free_vram_mib (memory.total − peak used; memory.free is not a telemetry column), majflt_growth (server process major page faults, last − first), vmswap_growth_kib (server VmSwap), pswpin_growth (system) |
| link_samples | the R12 query every 30 s during the attempt: time, raw line, gen, width, power_w, pstate, counted (power >= 50 W or pstate P0/P1). A counted sample other than "4, 8" is a violation (R12's single idle-to-load ramp exception applies) and makes the attempt infrastructure-error kind link with escalate |
| commit | git rev-parse HEAD at record time (R14's frozen-code anchor for the campaign) |
| executor_model | the one line of docs/recon/executor-model.txt (D18) |
| patch_sha256, patch_bytes | SHA-256 and byte count of the agent's git diff HEAD patch |
| ledger_id | the R16 start-line id this attempt closed |
| server_seconds | server stop − server start; the non-agent parts are server_start→agent_start and agent_end→server_stop |
| image_id | the loaded image's id (D16) |
| dsh_exit_code | the timeout-wrapped dsh exit code (124 = the time cap fired) |
| eval | the fresh-container report (resolved, fail_to_pass, pass_to_pass, eval_exit), or {"skipped": ...} for an empty patch, or the error detail; null when no evaluation ran |
| run_dir | the launch-server.sh run directory (server log, argv, stop-status) |
| recorded_utc | when the record was written |
| transcript | (when an agent ran) the gitignored transcript path |

## Overhead reservation O (D14)

O is `overhead_minutes` in configs/bench/limits.toml: the larger of 5 minutes and
1.5 × the longest non-agent server time (server start to agent start, plus agent end to
server stop) measured in the spike and smoke runs, rounded up to a whole minute. T-108
sets it before any benchmark night. The measured times and the resulting value are
recorded in the S4 section below.

### S4 measurements (2026-11-24)

<!-- sources: docs/recon/runner-spike.md, data/bench/runs/smoke/pandas-dev__pandas-64104__T__0__a2.json, data/bench/runs/smoke/pandas-dev__pandas-64104__S__0__a1.json, data/bench/env/baseline.json, configs/bench/limits.toml, data/bench/gpu-ledger.jsonl -->

data/bench/env/baseline.json was written first (`smallbench run baseline`): kernel
7.3.6-1-cachyos, driver 620.73.04 (CUDA 13.5), libcudart.so.13.5.37 SHA-256
be114eaabb3f3251cf30b6e334be5e8c3cf1b12c0a11c17295a810dd83cc141a — identical to the E-019
rule-4 freeze (docs/recon/pcie-link.md) — plus the llama-server, model, dsh lockfile, dsh
tree, Node runtime and bench-commands.env SHA-256s (R13).

The smoke runs (campaign "smoke", never reported; the spike task
pandas-dev__pandas-64104, index 0, 20-minute cap, each detached through
scripts/run-detached.sh --gpu and polled to completion):

| Run | Outcome | Agent s | Requests | Sum predicted_n | Per-slot ctx / slots | Counted link samples |
|---|---|---|---|---|---|---|
| T attempt 1 | infrastructure-error (container) | — | 0 | 0 | — | — |
| T attempt 2 (effective) | unresolved (empty patch, context limit) | 497 | 48 | 32246 | 65536 / 1 | 17, all "4, 8" |
| S attempt 1 | unresolved (patch evaluated, resolved=False) | 474 | 67 | 28586 | 65536 / 4 | 16, all "4, 8" |

<!-- derived: the three record files under data/bench/runs/smoke/; agent_seconds, requests, props, link_samples fields -->

T attempt 1 (job t108-smoke-T-20261124T123949Z, ledger id d976cd28…, 402 s) failed on an
executor bug, not on the machine: Harbor's trial id is mixed-case (probe-task__BZGss2N)
while Docker lowercases container names, so the `docker ps --filter name=` discovery never
matched the running container. The fix (lowercase the filter; kill the whole `uv run`
process group in teardown) is in src/smallbench/run/harbor.py with regression tests; the
orphaned trial was torn down through its own keep-alive SIGTERM. Attempt 2 is R17's single
automatic re-run; attempt 1's record stays append-only. Both effective records pass
`run check-record`, sum predicted_n > 0, per-slot context 65,536, and every counted link
sample "4, 8". No server runs afterwards, no containers remain, the GPU lock is free;
ledger total GPU_HOURS 1.00 of 60. <!-- derived: data/bench/gpu-ledger.jsonl -->

Non-agent server times (server start to agent start, plus agent end to server stop):

| Run | start->agent | agent_end->stop | total |
|---|---|---|---|
| Spike S6 re-run (docs/recon/runner-spike.md) | 97 s | 121 s | 218 s |
| Smoke T attempt 2 | 4 s | 13 s | 17 s |
| Smoke S attempt 1 | 6 s | 13 s | 19 s |

<!-- derived: spike timestamps; smoke records' timestamps, server_seconds and agent_seconds (server_stop - agent_end = server_seconds - (agent_start - server_start) - agent_seconds) -->

D14's rule: O = max(5, ceil(1.5 × longest / 60)) minutes. The longest is the spike's
218 s = 3.63 min; 1.5 × 3.63 = 5.45, rounded up = 6; max(5, 6) = **6**. <!-- derived: 218 / 60 = 3.63; 1.5 x 3.63 = 5.45; ceil(5.45) = 6 -->
configs/bench/limits.toml `overhead_minutes = 6`, set before any benchmark night.
(The smoke runs themselves ran with the pre-set O = 5; their 25-minute reservations and
watchdogs used it. The decided O = 6 applies to every later attempt.)

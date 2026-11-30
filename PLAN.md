# Step 1: the benchmark (runner, Tier A tasks, stock vs tuned with plain dsh, release v0.2.0)
*Version 2.2 · 30 November 2026 (E-035: T-116 renderer step; all 25 cards)

## Shared rules

Context: Step 1 (the benchmark) of "Local AI on a Small PC". Project plan: docs/plans/project-plan.md (Step 1 is section 5; the planning chat replaces it after this plan). Step 0 reference: docs/plans/step-0-baseline.md and reports/baseline-report.md. Decisions: docs/decisions.md. Step 0 is released as v0.1.0 and the repo ZHarvett/local-ai-research is PUBLIC, so every push is public. The planning chat cannot see the repo, so every escalation brief must be self-contained. Step 1 measures two arms, stock and tuned, both with plain dsh, on fresh Tier A tasks, inside a GPU budget of at most 60 hours. Known Step 0 residue that is out of scope unless a card names it: R3's stale wording, the telemetry thread warning at src/smallpc/telemetry.py:333, the two sandbox tests CI skips when the repo is not under /home, the kit not resuming after a gate (T-102 fixes it), and the unfiled drafts in docs/upstream/.

1. Evidence, not memory. Every number written anywhere is copied from a named repo file. Docs carry a `<!-- sources: path, path -->` line for tools/check_doc_numbers.py, and derived numbers are marked `<!-- derived: how -->` on their line. Commands come from docs/recon/bench-commands.env (written in T-101, extended by the cards that name it) or from docs/recon/commands.env, never from memory.
2. Step 0 is frozen. No change to any existing file under src/smallpc/, configs/server/, configs/sweeps/, configs/harness/, configs/workloads/, configs/model/, data/raw/, data/analysis/, reports/stage1/ to reports/stage4-run2/, to configs/model.toml, configs/harness.toml, configs/machine.toml, configs/quiet-check.toml, CLAUDE.md, or to any existing script under scripts/, unless a card names the file in files_write. Step 1 adds files. Kit scripts (scripts/wf*.sh, scripts/_wf.py, workflow-kit/) change only in T-102. pyproject.toml, uv.lock and .github/workflows/ci.yml change only in the cards that name them.
3. data/raw/, data/bench/runs/, data/bench/admission/records.jsonl and data/bench/gpu-ledger.jsonl are append-only and never edited by hand. A superseded run is marked superseded, never deleted. A re-measurement beyond the single automatic re-run of R17 happens only after an approved escalation.
4. Safety (the umbrella's rules win):
   - no sudo (propose the commands instead) and no --allow-dirty;
   - llama-server only through scripts/launch-server.sh with an explicit port and absolute paths, and GPU work only under the GPU lock;
   - anything over about 8 minutes runs detached: through scripts/run-detached.sh (this includes the spike trial of T-106, the smoke runs of T-108, the real validator run of T-107 and any image pull, save or load that may take that long), or, for benchmark nights only, through scripts/bench-campaign.sh;
   - while a benchmark night runs (`pgrep -f 'smallbench campaign run'` finds a process) no session starts and no other heavy command runs; the night's own image loads, containers and evaluations are part of the night and are allowed;
   - containers are started only by the smallbench tools or by the exact commands a card gives;
   - commands that Zack runs himself at a gate (such as T-103's install) are his and may write system locations; this rule limits what sessions write;
   - nothing is written outside the repo except: /tmp (including the endpoint bridge sockets under /tmp/local-ai-research-bridge/); /dev/shm/local-ai-research-*; Docker's data root /mnt/data/docker, only through docker itself; and the image archive /mnt/hdd/local-ai-docker-archive, only through the smallbench image manager and only while `mountpoint -q /mnt/hdd` succeeds (T-106 writes its first file by the same rule).
5. Nothing is pushed, tagged on a remote or released outside T-119.
6. Each task ends with a commit and a docs/progress-log.md entry (docs/plans/step-0-baseline.md §12.5) that includes the line `executor model: <the one line in docs/recon/executor-model.txt>`. The exceptions are the lane 2 tasks T-102 and T-110: they don't touch the progress log, and T-113 appends their entries. Commit messages have the form `T-xxx: <summary>` and carry no Co-Authored-By line and no AI attribution of any kind (H1).
7. Escalate instead of working around a surprise, a failed precondition or an assumption mismatch.
8. Carry these corrections into any text:
   - the three Step 0 corrections still hold: 1 flagged window of 80 (not 100) in the later Stage 2 sessions; MTP helped about 2 to 5% per turn and costs 9 to 16% of prefill speed and 0.75 to 1.5 GiB of VRAM; Stage 3 took about 2.1 hours;
   - git history was rewritten once before the first push (H1). A commit hash written before H1 is a pre-rewrite hash; docs/provenance/commit-map.txt maps it. New text cites post-rewrite hashes only;
   - the llama.cpp build is b12208 (not b11560). Step 1 measures with plain dsh only; OpenCode stays pinned in the repo but is not a Step 1 arm.
9. Standing delegation to the driver (the /drive command). The driver may decide an open escalation itself, without the planning chat, only if ALL of these hold: (a) the brief names a recommended option and states high confidence; (b) that option is reversible and touches only docs, wording, bookkeeping, tests, or kit tooling that an approved task already covers; (c) it does not touch measurement data, a decision to re-measure or re-run, the time cap, the task count, the GPU budget or the ledger, the B1 to B7 criteria or their wording, decisions D10 to D20 or rules R8 to R19 or how they are read, the task sets or the reserved pool, the plan's cards, dependencies or gates, the scrub, release or publish steps, anything outside the repo, git history, secrets, or the Step 0 freeze; (d) no option in the brief is described as irreversible or costly to undo. At most 3 such decisions per /drive run and 1 per task. The driver records the decision with the words "Decided by driver under rule 9" in its Reason and lists every one in its report. Anything else goes to the planning chat. The planning chat may overrule any such decision later; that is a new decision, never a rewrite.

**Step 1 decisions (planning chat, 23 November 2026, before any Step 1 data)**

- D10 Arms. Two arms, both with plain dsh 0.2.1-rc.5 rendered by the Step 0 dsh template, unchanged, and with no research tool: S (stock) = configs/bench/server/stock-64k.toml, a copy of configs/server/stock-64k.toml; T (tuned) = configs/bench/server/tuned-64k.toml, a byte-identical copy of configs/server/tuned-64k.toml. Every benchmark conversation must have 65,536 tokens of context: /props must report a per-slot context of 65,536 tokens, whatever the slot count (each run uses one conversation). If the stock copy as it stands gives each slot less than 65,536 tokens, or T-101 cannot tell, exactly one setting is added to it: one parallel slot (`-np 1`, in the TOML field that T-101 finds); nothing else in stock changes, and a stock copy that already gives 65,536 tokens per slot stays byte-identical. That addition is a recorded deviation from Step 0's stock; the Step 0 files stay untouched, and CLAUDE.md's "stock keeps the §3.1 settings" applies to Step 0's stages, not to this copy. Every other Step 0 pin (llama.cpp b12208, the model file, the embedded chat template, the dsh install and lockfile) is unchanged.
- D11 Tier A source. Candidates are Python tasks created on or after 2026-08-20 (after Ornith's release on 19 August 2026), each naming a pre-built public Docker image. T-104 counts them and applies the first line that holds: (1) SWE-rebench alone, if it has at least 150; (2) SWE-bench-Live alone, if it has at least 150; (3) the union of both, if it has at least 150; (4) otherwise FALLBACK, which needs an approved escalation; any task taken from before 2026-08-20 is labelled in every table "pre-release tasks, contamination not excluded".
- D12 Sets. Candidates are first made canonical: each gets the identity (repository as lower-case owner/name, the pull-request or issue number the source records); duplicates across sources keep the SWE-rebench row; the list is sorted by (source name, instance id). Only then are they put in one order by a shuffle with the public seed 20261116. Admission works through that order and stops when 10 dev and 60 milestone tasks are admitted or 100 candidates have been processed. Admitted tasks fill dev first (at most 2 per repository), then milestone (at most 3 per repository), in order; a task that would break the repository limit is skipped for that set and offered to the next set. The milestone order is the campaign order. Candidates that were never processed form the reserved pool (data/bench/sets/reserved.json). No step of this project runs, admits or inspects a reserved task, except to draw the locked set for the project's final comparison, which is drawn then, from the reserved pool and any newer tasks, by a rule decided then. The reserved pool is held back by this rule, not kept secret: its ids are public in the source datasets and derivable from the public seed, and reports say so. Step 1 draws no locked set and creates no private repository, and its results are described as results on the milestone set, not as a held-out evaluation.
- D13 Pilot and scope. The first 8 milestone tasks are the pilot, run with the pilot cap of 45 minutes. The pilot ends after 8 complete task blocks, or earlier if the next block could take the ledger past 15 GPU hours (the same worst-case check as R16, so 15 hours is a strict limit); the campaign then has the status INTERIM. T-114 renders docs/bench/pilot-decision.md, which is blind to the comparison: it pools both arms and never shows a per-arm rate, a per-arm time or Δ. Only valid pilot runs count in it (runs whose effective result is not an infrastructure error). For each cap c in {20, 30, 45} it gives the pooled re-scored resolved rate, the pooled distribution of agent times of resolved runs, the share of runs that hit c, the projected block hours at c = 4 × (the mean measured non-agent server time per attempt + the mean over valid pilot runs of min(agent time, c)), the projected number of milestone tasks N_c = min(admitted milestone tasks, completed pilot blocks + floor((45 − ledger hours) / projected block hours at c)), the projected total GPU hours (the ledger's actual hours plus the projection), and an illustrative smallest detectable difference and ratio at N_c computed only from variances assumed now, before any pilot data (a standard deviation of 0.30 for the per-task difference d_i on the 0-to-1 scale, giving 2.80 × 0.30 / sqrt(N_c), and of 0.50 for the per-task difference of mean ln t, giving exp(2.80 × 0.50 / sqrt(N_c))), labelled "assumption, not measured". Nothing in the document or the brief is computed from differences between the arms; the empirical smallest detectable difference is computed only after the campaign is COMPLETE (R9, B5). The projection estimates future use only: the ledger keeps the pilot's actual hours, which re-scoring never lowers. Let K be the number of valid pilot runs resolved within 45 minutes. If K is at least 10, the document recommends the smallest c for which at least 90% of those K runs had an agent time of at most c; if K is below 10 the recommendation is "inconclusive" and the cap is left to Zack. The minimum of 10 is fixed now: below it one run moves the share by more than 10 percentage points, so the 90% rule cannot tell the caps apart. The document flags the pilot as outside the measurable range if at most 1 of the valid pilot runs, or all but at most 1, were resolved. For every option whose projected total exceeds the 45-hour soft target, the document and the brief ask explicitly whether the soft target may be exceeded. Zack decides the cap, N and, where it arises, that approval through a planning-chat decision taken from that document only. No per-arm pilot outcome, per-arm timing or difference between the arms is inspected, printed or reported by any session, tool or brief before the campaign is COMPLETE; the campaign's own bookkeeping keeps such values internal. This is treatment-blinded adaptive cap selection: the cap is chosen from pooled data that also enter the results, so the methodology and the report say that the ordinary intervals do not account for the uncertainty of choosing the cap from the same data, and never present the results as an independent fixed-cap validation. Pilot runs count as milestone data, re-scored under R18. No outcome of the pilot is reported as a result.
- D14 Limits and blocks. Each run stops at its time cap (agent time, R11) or at 200 completion requests; a run that hits either limit is unresolved. Every task gets one block of 4 runs: 2 per arm, in the order (a, b, b, a), where (a, b) is (S, T) or (T, S) by a coin with seed 20261116 plus the task's position; the order actually run is recorded. A block always runs whole, in one night. An attempt is one start of a unit (a first run or its R17 re-run); before every attempt the campaign checks the budget and the deadline as R16 says. Every attempt has its own record file, <task>__<arm>__<k>__a<n>.json with n = 1 or 2, and no record is ever overwritten; the effective result of a unit is its one attempt that is not an infrastructure error, and a unit with no such attempt is excluded. Every attempt's server lifetime, from server start to server stop, is limited to the cap plus the overhead reservation O: a watchdog stops the server at that limit whatever is happening, and the server must be healthy within O − 2 minutes or the attempt is an infrastructure error. O is 5 minutes until T-108 sets it, before any benchmark night, to the larger of 5 minutes and 1.5 × the longest non-agent server time (server start to agent start, plus agent end to server stop) measured in the spike and smoke runs, rounded up to a whole minute. The smoke runs of T-108 use a 20-minute cap. These values live in configs/bench/limits.toml; the decided cap and N live in data/bench/runs/milestone/scope.json.
- D15 Runner. The Harbor framework at a pinned version (its newest release at least 7 days old, with a requires-python that the repo's Python satisfies) with local Docker, if the T-106 spike passes with it. If Harbor fails any spike step in a way the pinned version cannot fix, the thin runner is pre-approved: `docker run` per task with the source's own install and test command and its own log parser. If Harbor fails at a spike step, T-106 switches to the thin runner and repeats the runner-dependent steps with it before deciding the result; the spike records which runner passed. New Python dependencies are limited to Harbor and what it requires (or, for the thin runner, the source's own evaluation package), each release at least 7 days old when pinned.
- D16 Storage. Docker's data root is /mnt/data/docker on the SSD, and Docker's total use there (images, containers and build cache, as `docker system df` reports) never exceeds 40 GB. Every admitted image is saved once, compressed with zstd, to /mnt/hdd/local-ai-docker-archive (a SATA HDD with recorded SMART history: 72 reallocated sectors, healthy now); the archive is a cache of re-creatable files, never the only copy of anything, and never grows beyond the smaller of 400 GB and the HDD's free space minus a 20 GB margin. A load from the archive verifies the file's SHA-256 and the loaded image id; on any mismatch the file is deleted and the image is pulled again and must match its recorded image id. Nothing is written to /mnt/hdd unless `mountpoint -q /mnt/hdd` succeeds. Benchmark runs always use images on the SSD, never containers on the HDD.
- D17 Publication and licences. Public in the repo: the code, the candidate list (ids, repositories, dates, licences), admission records, set manifests, run records (metrics, outcomes, timings, token counts; no transcript and no patch), analysis, reports and the GPU ledger. Transcripts and patches stay out of git (data/bench/transcripts/, gitignored); at release, those of tasks whose repository licence is in the permissive list (MIT, BSD-2-Clause, BSD-3-Clause, Apache-2.0, ISC, Unlicense, 0BSD, Zlib, PSF-2.0) and whose dataset's licence, as T-104 recorded it, permits redistributing the task text with attribution, are scrubbed and attached to the release as one archive with its SHA-256 recorded in git; if either permission is unclear, the transcript stays local. Dataset text is never committed. Every dataset's licence and attribution, and every admitted task's repository licence, is recorded in docs/bench/ATTRIBUTION.md.
- D18 Executor model. Claude Code's model builds the code and runs the reviews; it never takes part in a benchmark run, so both arms always use the same model under test (Ornith, through llama-server and dsh). docs/recon/executor-model.txt holds one line naming the current executor model. Only Zack changes it, with the command the planning chat gives when he switches; after a switch the planning chat adds a reviewer-calibration card. Progress-log entries and night snapshots copy the line.
- D19 Downloads. Approved by this plan: the Harbor package (or the thin runner's evaluation package) and their dependencies; the official Node.js 26.13.0 Linux x64 archive, checked against its SHASUMS256 file (under 100 MB); dataset metadata (under 1 GB in total); and task images of at most 10 GB each, uncompressed as `docker image inspect` reports it (the compressed download size is recorded too), pulled on demand. Total traffic over the step is expected to be about 100 to 250 GB. Anything else over 1 GB escalates.
- D20 Endpoints. As an integration feature, smallbench also runs single tasks against an OpenAI-compatible chat-completions endpoint given by a TOML file (base URL, model name, the name of an environment variable holding the key, context tokens). Token counts then come from the responses' `usage` fields; llama-server's `timings`, its lifecycle, the GPU lock and the ledger are used only when smallbench starts the server itself. The feature is tested end to end against a stub that speaks the interface dsh uses (streaming and non-streaming replies, tool calls and usage), and is documented as support for that tested interface. Campaigns accept only the arms of configs/bench/arms.toml, never an endpoint file, so the measured S and T runs always go through R11.

**Step 1 measurement rules (declared 23 November 2026, before any Step 1 data)**

- R8 Outcome. A run is one attempt by one arm on one task. It is resolved only if, in a fresh evaluation container after the harness has exited, every FAIL_TO_PASS test passes and every PASS_TO_PASS test passes. A harness crash, an empty patch and a D14 limit all count as unresolved. An infrastructure error (R17) is not an outcome.
- R9 Statistics. For task i and arm a, n_ia is the number of valid runs (units whose effective result is not an infrastructure error; a missing run is never counted as unresolved) and p_ia is the mean outcome (resolved = 1) over them. A task enters the paired calculations only if both arms have n_ia ≥ 1; a task with no valid run in an arm is excluded from them, and every table states the resulting N. The resolved rate of an arm is R_a = the mean over included tasks of p_ia. The single primary comparison is Δ = R_T − R_S on the milestone set, in percentage points, reported with the ratio R_T / R_S; the ratio and its interval are reported only if R_S > 0 and R_S > 0 in at least 99% of the bootstrap resamples, otherwise the report says the ratio is not defined and gives Δ alone. The secondary comparison is the agent-time ratio: for each run t = its observed agent seconds (a run stopped by the time cap has t = the cap; a run that ended early, by finishing or by the request cap, keeps its observed time); m_ia = the mean of ln t over the task's valid runs; the ratio is exp(mean over included tasks of (m_iT − m_iS)). Infrastructure-error attempts never enter the time comparison; their count and server time are reported separately. Every 95% interval is a percentile bootstrap with 10,000 resamples and seed 20261116 that resamples included tasks with replacement and then, within each sampled task, resamples that task's valid runs of each arm with replacement, independently per arm (runs are not paired across arms; a single valid run is resampled as itself). Variance components, for B5, computed only after the campaign is COMPLETE: d_i = p_iT − p_iS; v_obs = the sample variance of d_i over tasks; w_a = the mean, over included tasks where arm a has 2 valid runs, of the within-task sample variance of those runs; v_task = max(0, v_obs − the mean over included tasks of (w_T / n_iT + w_S / n_iS)); two standard errors are reported: the achieved-design SE_ach = sqrt(sum over the N included tasks of (v_task + w_T / n_iT + w_S / n_iS)) / N, using each task's actual valid-run counts, and the projected complete-design SE_proj(N) = sqrt((v_task + (w_T + w_S) / 2) / N), which assumes 2 valid runs per arm for every task; with every task at 2 valid runs per arm the two are equal. The smallest detectable difference is 2.80 × the SE (one two-sided 5% test at 80% power, for the single primary comparison), reported in both versions, each labelled. The same decomposition on ln t, in the same two versions, gives the time comparison's smallest detectable ratios. If no included task has 2 valid runs in an arm, w_a and both SEs are reported as not estimable. Also reported: pass@2 per arm, over the tasks with 2 valid runs in that arm, with that N; per-turn new and generated tokens, prefill against generation time, cache reuse where cache_n is reported, the largest context each run reached and the share of runs that came within 10% of 65,536 tokens, VRAM and paging, limits hit and infrastructure errors.
- R10 Declared comparison. Only Δ (primary) and the agent-time ratio (secondary) are called results. Everything else is labelled exploratory. Pilot and smoke runs are never results; pilot runs enter the milestone results only re-scored under R18.
- R11 Run protocol. A fresh llama-server is started through scripts/launch-server.sh before every run and stopped after it. /props must report a per-slot context of 65,536 tokens for both arms, otherwise the run is not started and the campaign status becomes ESCALATE. The harness config is rendered by the Step 0 dsh template, unchanged, from /props; sampling is whatever that template requests and is recorded from the request log. Each run record keeps separate timestamps for: server start, server ready, container ready, agent start, agent end, evaluation end; agent time (agent start to agent end) is the time that the cap limits and R9 compares, and image loads are never part of it. Per request the record keeps prompt_n, cache_n where reported, predicted_n and their times from the server log, and the `usage` fields from the response. The agent container: runs with `--network none`, so its only interface is loopback, and reaches the endpoint only through the unix-socket bridge of T-106, whose socket is created per attempt under /tmp/local-ai-research-bridge/ and removed afterwards; mounts only the task working tree, the Node.js runtime and the dsh install (both read-only) and the bridge socket, and never the Docker socket, any home directory, ~/.ssh, ~/.config or other host configuration; and gets only an explicit environment allowlist (PATH, HOME set to a directory inside the container, LANG, the endpoint URL, a dummy API key, the dsh config path, and LD_LIBRARY_PATH only if it points into the mounted runtime), never the host environment.
- R12 Link. For the whole of every benchmark night scripts/bench-campaign.sh samples (the sampler is started and seen running before the campaign starts) `nvidia-smi --query-gpu=pcie.link.gen.current,pcie.link.width.current,power.draw,pstate --format=csv,noheader` every 30 seconds. A sample counts if power.draw is at least 50 W or the pstate is P0 or P1. A counted sample other than "4, 8" is a violation, except a single such sample that directly follows an uncounted sample (the idle-to-load ramp). On a violation the night starts nothing more, marks the run in progress as an infrastructure error and sets the campaign to ESCALATE. A night with fewer than 20 counted samples is "link unverified": the night's records are kept, flagged, and the campaign is set to ESCALATE at its end. Uncounted samples are recorded and never judged.
- R13 System identity. data/bench/env/baseline.json (written in T-108) records the kernel, the NVIDIA driver and its CUDA version, the libcudart that llama-server loads and its SHA-256, the llama-server SHA-256, the model SHA-256, the dsh lockfile SHA-256, a SHA-256 over the installed dsh tree under third_party/node, the Node.js runtime SHA-256, and the SHA-256 of docs/recon/bench-commands.env. Every benchmark night compares all of them before it starts; on any difference it refuses and sets the campaign to ESCALATE. Measurement resumes only after an approved decision that names how the change is checked. Zack does not update the kernel, the NVIDIA driver or CUDA during Step 1.
- R14 Frozen code. The first night of the campaign records its commit. Every later night of the campaign starts only if there is no uncommitted change and no committed change since that commit under src/, scripts/, configs/, pyproject.toml, uv.lock or docs/recon/bench-commands.env (the installed dsh tree, which git does not track, is covered by R13's hash). Data, docs, reports and workflow bookkeeping may change. A code change after the first night needs an approved decision.
- R15 Admission. A task is admitted only if, in its image: (a) with no change, every FAIL_TO_PASS test fails; (b) with the reference solution, every FAIL_TO_PASS and PASS_TO_PASS test passes; (c) both results are identical over 3 reruns each; (d) no line of the reference solution of 20 or more characters appears in the text the agent is given, and that text is the problem statement only, without the dataset's patch, test patch or hints; (e) the pinned dsh starts inside the image with the mounted runtime and prints 0.2.1-rc.5; (f) the image is at most 10 GB, its image id and registry digest are recorded, and it is saved to the archive; (g) the repository at the image's working directory is at the task's base commit. The admission record also carries the repository licence.
- R16 Budget. data/bench/gpu-ledger.jsonl records every Step 1 GPU use, from server start to server stop, including the spike, smoke and benchmark runs: a `start` line is written and flushed to disk before the server starts and an `end` line after it stops; a `start` with no `end` is counted as its reservation (cap + O, or the reservation written in the start line for spike work) unless the run's own record gives its real end. Hard cap: 60.0 GPU hours in total. A block is started only if the ledger plus 4 × (cap + O) is at most 60.0 and fits before the night's deadline; a re-run is started only if the ledger plus (1 + the block's units not yet run) × (cap + O) is at most 60.0 and fits before the deadline, otherwise that unit is excluded instead. Because D14's watchdog stops every server at cap + O, no attempt can take the ledger past 60.0, even when the model loads slowly. Soft target: 45 GPU hours, which D13's projection uses; a scope projected beyond it is run only if Zack's scope decision says so explicitly. After the pilot, at every block boundary the campaign projects the total as the ledger plus the remaining blocks times the block hours expected under the decided cap (D13's projected block hours until 3 post-pilot blocks exist, then the mean actual hours of the post-pilot blocks); if that projection exceeds 50.0 GPU hours (or, when Zack's decision approved exceeding the soft target, exceeds the projection that decision approved by more than 5.0 GPU hours), the campaign stops with the status BUDGET and starts nothing more until an approved decision.
- R17 Infrastructure errors. An infrastructure error is one of: an image pull or archive load failed after its retries, the container failed, the server did not become healthy, the harness could not start, or an R12 stop. Image pulls retry 3 times, after 1, 5 and 15 minutes, before they count as a failure. A unit with an infrastructure error is re-run once automatically, in the same block, if R16's re-run check allows; if it fails again, or the check does not allow the re-run, it is excluded and counted under B1. A registry rate limit that survives the retries stops the job or night and is escalated with the instruction for `docker login`.
- R18 Re-scoring. A run done with cap c0 is re-scored for a cap c ≤ c0 as: resolved if and only if it was resolved and its agent time was at most c minutes; agent time min(t, c). The agent is never told its cap, so this is exact. All analysis applies the decided cap to every run of the campaign.
- R19 Secrets. No host credential is mounted or passed into a container (R11). Authorization headers are removed from every stored request and log excerpt. Before any transcript or log excerpt is published, the scrub of T-117 checks it for the account name, hostname and home paths, private keys, tokens and `KEY=value` secrets.

**Step 1 success criteria (fixed 23 November 2026, before building)**

- B1 Completeness. Every block in the decided scope has, for each of its 4 units, an effective result or an R17 exclusion (D14), and at most 5% of the units are excluded as infrastructure errors.
- B2 Validity. Every dev and milestone task has an admission record that passes R15.
- B3 Context. Every run record of both arms shows a per-slot context of 65,536 tokens from /props.
- B4 Window. Arm T's resolved rate on milestone lies between 20% and 80% inclusive. Arm S is reported and flagged if outside.
- B5 Sensitivity. The report states the measured variance components and, for Δ and for the time ratio, both the achieved-design and the projected complete-design smallest detectable difference of R9 at the achieved N. There is no detection target.
- B6 Budget. The ledger total is at most 60.0 GPU hours.
- B7 Release. The release checklist of T-118 is complete and v0.2.0 is published with green CI on the tagged commit.

## Assumption register

- A21: the repo is on main with a clean tree; origin is github.com/ZHarvett/local-ai-research and is public; tag v0.1.0 exists locally and on origin; no llama-server is running; .locks/gpu.lock is free — checked by T-101
- A22: `bash scripts/wf.sh status` lists only Step 1 tasks (T-101 to T-119); no escalation is open; the next escalation id is recorded — checked by T-101
- A23: docs/provenance/commit-map.txt exists; docs/decisions.md records H1, H2 and E-016; `git log --all --format=%B | grep -ci 'co-authored-by'` prints 0 — checked by T-101
- A24: the Step 0 pins are intact: data/env/build-info.json names tag b12208; the llama-server binary and the model file match their recorded SHA-256; the dsh binary prints 0.2.1-rc.5 — checked by T-101
- A25: the running kernel, NVIDIA driver and CUDA version, beside Stage 4 run 2's (7.3.4-1-cachyos, 620.70.06) — checked by T-101
- A26: how Step 0 code can be reused without changing it: the exact call that renders the dsh config from a server's /props (smallpc.harness), the parser that yields per-request timings from the server log (smallpc.requests), where scripts/launch-server.sh writes the server log, and how src/smallpc/netbridge.py bridges a network-less sandbox — checked by T-101
- A27: the exact headless command line Step 0's smoke test used for dsh, and the sampling parameters its requests carried, from data/harness/ and the code — checked by T-101
- A28: the slot count and per-slot context that stock-64k and tuned-64k report on /props, from Step 0's environment snapshots, and the TOML field of a server config that sets the parallel slot count — checked by T-101
- A29: whether docker or podman is installed, and `docker info` if it is — checked by T-101
- A30: /mnt/data is the SK hynix NVMe SSD (findmnt source and lsblk model) with at least 100 GB free; /mnt/hdd is an ext4 mountpoint with at least 400 GB available, and /mnt/hdd/local-ai-docker-archive is writable by the session's user — checked by T-101
- A31: .github/workflows/ci.yml exists and CI_CMD from docs/recon/commands.env exits 0 locally — checked by T-101
- A32: which docker, zstd, gh, git and curl commands .claude/settings.json allows and denies — checked by T-101
- A33: `wf accept` runs cmd items through bash; the file and line where its 900-second limit is set; and how the kit handles `expect: manual` acceptance items (Step 0's T-005, T-007, T-013 and T-020 to T-022 used them) — checked by T-101
- A34: the system node version, and whether third_party/node holds a node runtime or only node_modules — checked by T-101
- A35: what scripts/check-quiet.sh and configs/quiet-check.toml test, and whether an idle Docker daemon (dockerd, containerd) would fail them — checked by T-101
- A36: how pyproject.toml declares the smallpc package, its requires-python and the pytest markers, so that a second package and a `docker` marker can be added — checked by T-101
- A37: zstd is installed and `zstd --version` works — checked by T-101
- A38: docs/recon/executor-model.txt exists and holds exactly one non-empty line — checked by T-101
- A39: Zack's setup script has patched his home files: ~/wfhandoff.sh asks `bash scripts/wf.sh open-escalations` first (falling back to its old reader while that command does not exist), and ~/.claude/commands/drive.md no longer mentions a 6-pass cap and carries the Step 1 rulings — checked by T-101

## Phases

- P0: Setup: T-101 (recon), T-102 (kit fixes, lane 2), T-103 (Docker, Zack's install), T-104 (Tier A source), T-105 (package, configs, ledger)
- P1: Build: T-106 (runner spike), T-107 (tasks, images, admission), T-108 (executor, dsh agent, smoke), T-109 (any endpoint), T-110 (statistics and reports, lane 2), T-111 (campaign and night script), T-112 (start admission)
- P2: Tasks and pilot: T-113 (admission result and campaign plan), T-114 (pilot nights and scope decision)
- P3: Measure: T-115 (measured nights)
- P4: Release: T-116 (docs), T-117 (scrub and release checks), T-118 (completion report and review), T-119 (release v0.2.0)

## Task cards

### T-101 — Recon (read-only)
id: T-101
title: Recon (read-only)
phase: P0
depends_on: none
lane: 1
resources: cpu-heavy
files_read: PROGRESS.md, PLAN.md, .claude/settings.json, CLAUDE.md, ~/wfhandoff.sh, ~/.claude/commands/drive.md, docs/decisions.md, docs/provenance/commit-map.txt, docs/recon/commands.env, docs/recon/executor-model.txt, docs/step-0-completion-report.md, data/env/, data/harness/, data/health/, configs/, scripts/, src/smallpc/, tests/, third_party/node/, pyproject.toml, .github/workflows/ci.yml
files_write: docs/recon/T-101.md, docs/recon/bench-commands.env, docs/progress-log.md
gates: none
review: none
preconditions:
  - cmd: test -f docs/recon/commands.env && test -f pyproject.toml
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- src configs scripts data tests)"
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server
    expect: exit_code 0
steps:
  - S1: Record in docs/recon/T-101.md section 1 the output of `git rev-parse HEAD`, `git log --oneline -8`, `git remote -v`, `git tag --list`, `bash scripts/wf.sh status` and `cat docs/recon/executor-model.txt`. (redo-safe)
  - S2: Check A21 to A39 one by one, read-only, with evidence (command plus output excerpt, or file:line) for each. Start no server and no container, and change no file outside files_write. For A24 run sha256sum on the llama-server binary and the model file and compare with data/env/build-info.json and configs/model.toml. For A26, A27 and A28 quote the code or data lines that answer the question. For A30 use `findmnt -no SOURCE /mnt/data`, `lsblk -no MODEL` on that device's disk, `mountpoint -q /mnt/hdd`, `findmnt -no FSTYPE /mnt/hdd`, `df -BG /mnt/hdd /mnt/data` and `test -w /mnt/hdd/local-ai-docker-archive`. For A39 use `grep -c 'open-escalations' ~/wfhandoff.sh`, `grep -c '6-pass' ~/.claude/commands/drive.md` (expect 0) and `grep -c 'Step 1 (plan v2.0' ~/.claude/commands/drive.md`. For A31 run CI_CMD once. A25, A27, A28, A29, A32, A34 and A35 are INFO items: record what is found. Never write the Linux account name, hostname or a home path; use <account-name> and ~. (redo-safe)
  - S3: Write docs/recon/bench-commands.env, a bash-sourceable file with these variables in single quotes: BENCH_CI_CMD (the same chain as CI_CMD for now; T-105 extends it), DSH_CMD (the repo-relative command that prints the dsh version, from A24), HARNESS_RENDER_CMD (from A26, with $PORT where the server port goes), SERVER_LOG_GLOB (from A26), STOCK_SLOTS and STOCK_PER_SLOT_CTX (from A28, or the word unknown), and PARALLEL_FIELD (from A28, or the word unknown). Put a one-line comment above each saying where it came from. (redo-safe)
  - S4: End docs/recon/T-101.md with a table of one row per assumption, formatted `| A<n> | PASS or FAIL or INFO | evidence |`, then a line `Result: all assumptions PASS` (INFO rows count as PASS) or `Result: FAIL <ids>`. Commit and append the progress-log entry. (redo-safe)
  - S5: If any assumption FAILs, escalate once (assumption-mismatch) listing every failure. After the DECISION, append `Resolved by decision E-NNN: <one line>` to docs/recon/T-101.md and commit. (not redo-safe)
acceptance:
  - expect: file_exists docs/recon/T-101.md
  - cmd: grep -cE '^\| A(2[1-9]|3[0-9]) \| (PASS|FAIL|INFO) \|' docs/recon/T-101.md
    expect: stdout_regex ^19$
  - cmd: bash -n docs/recon/bench-commands.env && source docs/recon/bench-commands.env && for v in BENCH_CI_CMD DSH_CMD HARNESS_RENDER_CMD SERVER_LOG_GLOB STOCK_SLOTS STOCK_PER_SLOT_CTX PARALLEL_FIELD; do [ -n "${!v}" ] || exit 1; done
    expect: exit_code 0
  - cmd: grep -qE '^Result: all assumptions PASS|^Resolved by decision E-[0-9]+' docs/recon/T-101.md
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- src configs scripts data tests)" && ! pgrep -x llama-server
    expect: exit_code 0
evidence: docs/recon/T-101.md, docs/recon/bench-commands.env
estimate: 75m
decision_rights:
  - may: how evidence is gathered and laid out beyond the required table; the wording of INFO rows
  - must_escalate: any FAIL; any pin that does not match (A24); any need to change a file outside files_write; any sign that a Step 0 file changed since v0.1.0 other than through H1 and H2

### T-102 — Kit fixes for unattended running
id: T-102
title: Kit fixes for unattended running
phase: P0
depends_on: none
lane: 2
lane_reason: It changes only kit scripts, kit tests and kit docs in the lane-2 worktree, needs no GPU and no container, and writes no shared log, so it can run beside lane 1's recon and setup.
resources: light
files_read: scripts/_wf.py, scripts/wf.sh, scripts/wf-loop.sh, scripts/wf-plan-import.sh, scripts/wf-decision.sh, scripts/wf-escalate.sh, workflow-kit/, tests/test_wf_unblock.py, tests/test_wf_lane_merge.py, docs/WORKFLOW.md, docs/decisions.md, docs/recon/T-022-kit-fixes.md, .workflow/config.toml
files_write: scripts/_wf.py, scripts/wf.sh, scripts/wf-loop.sh, scripts/wf-escalate.sh, scripts/wf-decision.sh, workflow-kit/, tests/test_wf_step1_fixes.py, docs/WORKFLOW.md, docs/recon/T-102-start.txt, docs/recon/T-102-kit-fixes.md
gates: none
review: post
preconditions:
  - cmd: test -f scripts/_wf.py && test -f scripts/wf-loop.sh
    expect: exit_code 0
steps:
  - S1: Write `git rev-parse HEAD` to docs/recon/T-102-start.txt and commit. Then write docs/recon/T-102-kit-fixes.md: for each problem below, the file:line evidence in the current code (re-read the code; do not trust line numbers from older documents) and a failing test that reproduces it on a temporary state copy. Problems: (1) wf-loop.sh stops on a dirty tree when the only dirty paths are review and bookkeeping files (reviews/, REVIEW_REPORT.md, escalations/, docs/decisions.md, docs/progress-log.md); (2) wf-loop.sh treats a task in in-review or changes-requested whose review cycle count equals the maximum as exhausted and stops, instead of finishing that last cycle; (3) after `gate-release`, and whenever a task is in-progress with a dead claim pid, the loop only says "resume manually"; (4) `plan-import --amend` resets a changed card that is done or accepted to todo and wipes its steps_done, and does not update the state's title and plan_file; (5) no command lists open escalations including those held in lane mirrors; (6) the machine lock is reported as taken when its holder pid is dead, and `gate-wait` keeps the machine lock; (7) an open gate on one task stops ready tasks in other lanes; (8) to confirm, with a test, that a judgement escalation raised while a task is in-progress leaves it in blocked-decision, that `wf-decision.sh` then records the DECISION, and that the task returns to in-progress and can be resumed at its next step. (redo-safe)
  - S2: Fix (1): when every dirty path is one of those listed, the loop commits exactly those paths with the message "workflow: bookkeeping" and continues; any other dirty path stops it as before. Fix (2): a task at the maximum cycle count that is in-review or changes-requested gets its one outstanding /review or /address-review session; a task whose last cycle already has a verdict is exhausted as before. Add a test for each. (redo-safe)
  - S3: Fix (3): the loop resumes an in-progress task that has no live session by starting one executor session that runs `bash scripts/wf.sh resume T-NNN` and continues that task only; it does so only if the task's first incomplete step is marked redo-safe, and otherwise stops with the existing "resume manually" message. `bash scripts/wf-loop.sh --help` must mention the word resume-in-progress. Add tests for the redo-safe case, the not-redo-safe case and the live-session case (no second session). (redo-safe)
  - S4: Fix (4): on amend, a changed card whose status is done or accepted keeps its status and steps_done, and a `plan-changed-kept` event names it; a new flag `--reset T-NNN` (repeatable) resets exactly the named tasks as the old behaviour did; changed cards in todo or ready behave as before; amend updates the state's title and plan_file. Add tests for each. (redo-safe)
  - S5: Fix (5): add `bash scripts/wf.sh open-escalations`, read-only, which prints one line per open escalation as exactly three space-separated fields, `E-NNN T-NNN type`, from the main state overlaid with every lane mirror (mirrors win), prints nothing when none is open, and exits 0. Add tests with an escalation only in the main state, only in a lane mirror, and in both. (redo-safe)
  - S6: Fix (6) and (7) in the smallest way that fits the code, each with a test: a machine lock whose holder pid is dead counts as free and its removal is recorded as an event; `gate-wait` releases the machine lock; with a gate open on one task the loop still starts ready tasks in other lanes and reports the open gate when nothing else is left. If either fix would need more than about 60 changed lines or would change behaviour this card does not describe, leave it out and record it in docs/recon/T-102-kit-fixes.md as deferred with the reason: a deferral is not an escalation. Add the test of (8); if it fails, fix the smallest thing in scripts/_wf.py, scripts/wf-escalate.sh or scripts/wf-decision.sh that makes it pass. (redo-safe)
  - S7: If workflow-kit/ holds a copy of a changed script, apply the identical change there. Update docs/WORKFLOW.md for the new command, the new flag and the resume behaviour. Put every new test in tests/test_wf_step1_fixes.py, using temporary state copies only, never the live .workflow/. Run the kit's whole test set (and workflow-kit/'s own tests, if it has any), CI_CMD from docs/recon/commands.env, ruff check on scripts/_wf.py (fix any finding on a line this task changed; record any other finding in docs/recon/T-102-kit-fixes.md) and shellcheck on every changed shell script, and commit. Write no progress-log entry (rule 6). Do not run plan-import, merge-lanes or any state-changing command against the live state. (redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/test_wf_step1_fixes.py tests/test_wf_unblock.py tests/test_wf_lane_merge.py && { [ ! -d workflow-kit/tests ] || uv run pytest -q workflow-kit/tests; }
    expect: exit_code 0
  - cmd: source docs/recon/commands.env && eval "$CI_CMD"
    expect: exit_code 0
  - cmd: shellcheck scripts/wf.sh scripts/wf-loop.sh scripts/wf-escalate.sh scripts/wf-decision.sh && uv run ruff check tests/test_wf_step1_fixes.py && uv run ruff format --check tests/test_wf_step1_fixes.py
    expect: exit_code 0
  - cmd: S=$(cat docs/recon/T-102-start.txt) && for f in _wf.py wf.sh wf-loop.sh wf-escalate.sh wf-decision.sh; do for c in $(git ls-files workflow-kit | grep "/$f\$"); do if [ "$(git rev-parse "$S:scripts/$f")" = "$(git rev-parse "$S:$c")" ]; then cmp -s "scripts/$f" "$c" || exit 1; fi; done; done
    expect: exit_code 0
  - cmd: bash scripts/wf.sh open-escalations
    expect: exit_code 0
  - cmd: bash scripts/wf-loop.sh --help | grep -q 'resume-in-progress' && grep -q 'plan-changed-kept' scripts/_wf.py && test -s docs/recon/T-102-kit-fixes.md
    expect: exit_code 0
  - expect: manual "Fixes 1 to 5 are present, each with a test that failed before the fix; the test of (8) passes; fixes 6 and 7 are present or recorded as deferred with a reason; only the files in files_write changed; no existing state transition became illegal; the live .workflow/ state was not touched by this task."
evidence: docs/recon/T-102-kit-fixes.md, tests/test_wf_step1_fixes.py
estimate: 180m
decision_rights:
  - may: option names and message wording other than those this card fixes; how the tests build temporary state; deferring fix 6 or 7 under S6
  - must_escalate: any change beyond files_write; any need to touch the live .workflow/ state; more than about 350 changed lines in total; any doubt that a change keeps the existing transitions legal; deferring any of fixes 1 to 5; a test of (8) that cannot be made to pass within those three files

### T-103 — Docker Engine (Zack installs, this card verifies)
id: T-103
title: Docker Engine (Zack installs, this card verifies)
phase: P0
depends_on: T-101
lane: 1
resources: light
files_read: docs/recon/T-101.md, configs/quiet-check.toml, scripts/check-quiet.sh
files_write: docs/recon/docker.md, docs/progress-log.md
gates: Install Docker Engine once (it needs sudo, which Claude Code may not use). Being in the docker group is equivalent to root access on this PC. First check what is already there: run `command -v docker; ls -l /etc/docker/daemon.json; findmnt -no SOURCE /mnt/data`. If docker is already installed or /etc/docker/daemon.json already exists, run nothing below and tell the planning chat what those commands printed: an existing Docker must not be reconfigured or restarted without a plan. If findmnt does not print the SK hynix NVMe partition that docs/recon/T-101.md records for A30, stop and tell the planning chat. Otherwise, in a terminal, run these commands one at a time: `sudo pacman -S --needed docker docker-compose` then `sudo mkdir -p /mnt/data/docker /etc/docker` then `printf '{\n  "data-root": "/mnt/data/docker"\n}\n' | sudo tee /etc/docker/daemon.json` then `sudo systemctl enable docker.service` then `sudo systemctl restart docker.service` then `sudo usermod -aG docker "$USER"`. Log out and back in (or reboot) so the group applies, check that `docker info --format '{{.DockerRootDir}}'` prints /mnt/data/docker and that `docker run --rm hello-world` prints "Hello from Docker!", and reply go. If pacman reports a 404 or asks for a full system upgrade, stop and tell the planning chat instead; never run pacman -Syu during Step 1 (R13).
review: none
preconditions:
  - cmd: grep -qE '^Result: all assumptions PASS|^Resolved by decision E-[0-9]+' docs/recon/T-101.md
    expect: exit_code 0
steps:
  - S1: If docs/recon/T-101.md recorded Docker as already installed (A29), escalate with that evidence and stop; an existing installation is not reconfigured under this card. Run `docker info --format '{{.DockerRootDir}}'`. If docker is missing, the daemon is not running, the current user is not in the docker group, or the answer is not /mnt/data/docker, the go came before the install was finished: complete no step, re-open this card's gate the way the kit opens a gate (`bash scripts/wf.sh gate-wait`, arguments as docs/WORKFLOW.md gives them) with the same gate text, tell Zack the exact output, and end the session. (redo-safe)
  - S2: Record in docs/recon/docker.md: `docker version --format '{{.Server.Version}}'`, `docker info --format '{{.Driver}} {{.DockerRootDir}} {{.CgroupDriver}}'`, `docker compose version`, and the output of `docker run --rm hello-world | head -n 3`. Record `uname -r`, `nvidia-smi --query-gpu=driver_version --format=csv,noheader` and the CUDA version `nvidia-smi` prints, and compare them with A25: the install must not have changed any of them. Run scripts/check-quiet.sh once with the Docker daemon idle and record its output (no GPU job). (redo-safe)
  - S3: Write the last line of docs/recon/docker.md as `Result: docker PASS` if the data root is /mnt/data/docker, hello-world ran without sudo, the kernel, driver and CUDA version are unchanged, and check-quiet.sh exits 0 with the daemon idle; otherwise `Result: docker FAIL <which>` and escalate with the evidence. Commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: tail -n 1 docs/recon/docker.md | grep -qx 'Result: docker PASS'
    expect: exit_code 0
  - cmd: docker info --format '{{.DockerRootDir}}'
    expect: stdout_regex ^/mnt/data/docker$
  - cmd: docker run --rm hello-world | grep -q 'Hello from Docker!'
    expect: exit_code 0
evidence: docs/recon/docker.md
estimate: 15m
decision_rights:
  - may: the layout of docs/recon/docker.md
  - must_escalate: a FAIL; a changed kernel, driver or CUDA version; a quiet check that an idle Docker daemon fails; any need for sudo

### T-104 — Tier A source inventory
id: T-104
title: Tier A source inventory
phase: P0
depends_on: T-101
lane: 1
resources: light
files_read: docs/recon/T-101.md, PLAN.md
files_write: data/bench/sources/inventory.json, configs/bench/sources.toml, docs/recon/tier-a-source.md, docs/progress-log.md
gates: none
review: none
preconditions:
  - cmd: grep -qE '^Result: all assumptions PASS|^Resolved by decision E-[0-9]+' docs/recon/T-101.md
    expect: exit_code 0
steps:
  - S1: Read-only, over the network, with the Python standard library or curl only (no new dependency, no file over 100 MB, no image pull): for SWE-rebench (the Hugging Face dataset nebius/SWE-rebench-leaderboard, the Harbor Hub dataset swe-rebench/swe-rebench-leaderboard and the swe-rebench.com leaderboard) and for SWE-bench-Live (the Hugging Face organisation SWE-bench-Live), list every split or window, its task count, and how many Python tasks were created on or after 2026-08-20 and name a Docker image. Record for each source its licence, the attribution it asks for, the field that holds the creation date, the field that holds the repository licence, the image registry and naming, and the date of this reading. If the registry's public API allows it without a login, record the compressed size of 10 of those images chosen by the D12 shuffle, and their mean. Write the counts and sizes to data/bench/sources/inventory.json. (redo-safe)
  - S2: Apply D11 to those counts and write the outcome to configs/bench/sources.toml (source name, dataset ids, split names, the date filter, the candidate count) and to docs/recon/tier-a-source.md, with a sources line, ending with exactly one line: `Result: source SWE-REBENCH`, `Result: source SWE-BENCH-LIVE`, `Result: source UNION` or `Result: source FALLBACK`. (redo-safe)
  - S3: Commit and append the progress-log entry. If the result is FALLBACK, or any source's licence forbids publishing task ids and per-task results, escalate (assumption-mismatch) with the counts, the licences and the options. After the DECISION, append `Resolved by decision E-NNN: <one line>` to docs/recon/tier-a-source.md and commit. (not redo-safe)
acceptance:
  - cmd: python3 -c "import json; d=json.load(open('data/bench/sources/inventory.json')); assert d"
    expect: exit_code 0
  - cmd: grep -cE '^Result: source (SWE-REBENCH|SWE-BENCH-LIVE|UNION|FALLBACK)$' docs/recon/tier-a-source.md
    expect: stdout_regex ^1$
  - cmd: ! grep -q '^Result: source FALLBACK$' docs/recon/tier-a-source.md || grep -qE '^Resolved by decision E-[0-9]+' docs/recon/tier-a-source.md
    expect: exit_code 0
  - cmd: python3 -c "import tomllib; d=tomllib.load(open('configs/bench/sources.toml','rb')); assert d"
    expect: exit_code 0
evidence: docs/recon/tier-a-source.md, data/bench/sources/inventory.json
estimate: 60m
decision_rights:
  - may: how the counts are gathered; the layout of the JSON file
  - must_escalate: a FALLBACK result (always); a licence that restricts publication of ids or per-task results; any need to download more than 1 GB or to pull an image

### T-105 — Package skeleton, configs, ledger and CI
id: T-105
title: Package skeleton, configs, ledger and CI
phase: P0
depends_on: T-104
lane: 1
resources: light
files_read: docs/recon/T-101.md, docs/recon/bench-commands.env, docs/recon/tier-a-source.md, pyproject.toml, .github/workflows/ci.yml, docs/recon/commands.env, configs/server/stock-64k.toml, configs/server/tuned-64k.toml, PLAN.md
files_write: src/smallbench/, tests/bench/, configs/bench/arms.toml, configs/bench/limits.toml, configs/bench/budget.toml, configs/bench/server/stock-64k.toml, configs/bench/server/tuned-64k.toml, docs/bench/stock-override.md, docs/bench/design.md, data/bench/gpu-ledger.jsonl, pyproject.toml, uv.lock, .github/workflows/ci.yml, .gitignore, docs/recon/bench-commands.env, docs/progress-log.md
gates: none
review: none
preconditions:
  - cmd: grep -qE '^Result: source (SWE-REBENCH|SWE-BENCH-LIVE|UNION)$|^Resolved by decision E-[0-9]+' docs/recon/tier-a-source.md
    expect: exit_code 0
steps:
  - S1: Create the package src/smallbench/ beside src/smallpc/ with __init__.py, __main__.py and cli.py. cli.py builds an argparse parser and loads every module in src/smallbench/commands/ that defines `register(subparsers)`, so later cards add commands by adding files, never by editing cli.py. Add the command `selfcheck`, which prints `smallbench ok` and exits 0. Declare the package in pyproject.toml the way A36 found smallpc is declared, add the pytest marker `docker` (needs a Docker daemon) and keep `gpu`, and add no dependency. (redo-safe)
  - S2: Add src/smallbench/ledger.py and src/smallbench/commands/ledger.py: `ledger add --what TEXT --seconds S [--campaign C]` appends one complete JSON line (time, what, campaign, seconds, executor model from docs/recon/executor-model.txt) to data/bench/gpu-ledger.jsonl; `ledger start --what TEXT --reserve-minutes M [--campaign C]` writes and fsyncs a start line and prints its id, and `ledger end ID` writes the matching end line with the measured seconds (both also as Python functions for the run code); and `ledger total` applies R16's rule for an open start and prints exactly one line `GPU_HOURS <hours with 2 decimals>` and exits 0 (0.00 for a missing or empty file). Create data/bench/gpu-ledger.jsonl empty. (redo-safe)
  - S3: Write configs/bench/limits.toml (pilot_cap_minutes = 45, cap_candidates = [20, 30, 45], smoke_cap_minutes = 20, max_requests = 200, runs_per_arm = 2, overhead_minutes = 5 (with a comment that T-108 sets it under D14), docker_ssd_cap_gb = 40, archive_cap_gb = 400, archive_free_margin_gb = 20, image_max_gb = 10, max_parallel_containers = 2) and configs/bench/budget.toml (hard_cap_hours = 60.0, soft_target_hours = 45.0, pause_projection_hours = 50.0, pilot_max_hours = 15.0, pilot_tasks = 8). Copy configs/server/tuned-64k.toml byte for byte to configs/bench/server/tuned-64k.toml. Copy configs/server/stock-64k.toml to configs/bench/server/stock-64k.toml; if STOCK_PER_SLOT_CTX in docs/recon/bench-commands.env is a number below 65536, or is unknown, add exactly one setting to the copy, the parallel slot count 1 in the field PARALLEL_FIELD names (if that field already exists in the copy, set its value to 1 instead of adding a second key); otherwise leave the copy byte-identical. If PARALLEL_FIELD is unknown and the setting is needed, escalate. Write docs/bench/stock-override.md with a sources line: the A28 values, whether the setting was added and why (D10), and `diff -u configs/server/stock-64k.toml configs/bench/server/stock-64k.toml` in a code block. Write configs/bench/arms.toml with the two arms of D10 (name, server config path, harness name, harness version). (redo-safe)
  - S4: Write docs/bench/design.md: the directory layout (src/smallbench/, tests/bench/, configs/bench/, data/bench/{sources,admission,images,sets,runs,analysis,env,cache,transcripts,release}/, reports/bench/, docs/bench/) and the Step 1 decisions, rules and criteria copied verbatim from PLAN.md's shared rules (D10 to D20, R8 to R19, B1 to B7), with a sources line. Add data/bench/cache/, data/bench/transcripts/, data/bench/logs/, data/bench/release/*.tar.zst and third_party/node-runtime/ to .gitignore. (redo-safe)
  - S5: Add tests/bench/test_cli.py (selfcheck, command discovery, arms.toml has exactly S and T pointing at existing files under configs/bench/server/, the tuned copy is byte-identical to Step 0's, and the stock copy is byte-identical to Step 0's when docs/bench/stock-override.md says no setting was added, and otherwise, compared as parsed TOML, differs only in the parallel-slot field, set to 1, with no duplicate key) and tests/bench/test_ledger.py (append, start and end, an open start counted as its reservation, total, missing file). In .github/workflows/ci.yml and in BENCH_CI_CMD (docs/recon/bench-commands.env), change only the pytest marker expression to `not gpu and not docker`, and add BENCH_TEST_CMD='uv run pytest -q tests/bench -m "not gpu and not docker"'. Run BENCH_CI_CMD, commit, and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: uv run python -m smallbench selfcheck
    expect: stdout_regex ^smallbench ok$
  - cmd: uv run python -m smallbench ledger total
    expect: stdout_regex ^GPU_HOURS [0-9]+\.[0-9]{2}$
  - cmd: source docs/recon/bench-commands.env && eval "$BENCH_TEST_CMD"
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench tests/bench && uv run ruff format --check src/smallbench tests/bench
    expect: exit_code 0
  - cmd: for h in D10 D11 D12 D13 D14 D15 D16 D17 D18 D19 D20 R8 R9 R10 R11 R12 R13 R14 R15 R16 R17 R18 R19 B1 B2 B3 B4 B5 B6 B7; do grep -q "^- $h " docs/bench/design.md || exit 1; done
    expect: exit_code 0
  - cmd: cmp -s configs/server/tuned-64k.toml configs/bench/server/tuned-64k.toml && test -s docs/bench/stock-override.md && test -z "$(git status --porcelain -- src/smallpc configs/server pyproject.toml uv.lock .github)"
    expect: exit_code 0
evidence: docs/bench/design.md, docs/bench/stock-override.md, configs/bench/arms.toml, tests/bench/test_cli.py
estimate: 75m
decision_rights:
  - may: module layout inside src/smallbench/; test names; the layout of the TOML files beyond the named keys
  - must_escalate: any new dependency; any change to CI beyond the marker expression; any change to a Step 0 file; any stock change beyond the one parallel-slot setting; any wording change to D10 to D20, R8 to R19 or B1 to B7

### T-106 — Runner spike: images, isolation, dsh in a container
id: T-106
title: Runner spike: images, isolation, dsh in a container
phase: P1
depends_on: T-103, T-105
lane: 1
resources: gpu
files_read: docs/recon/T-101.md, docs/recon/docker.md, docs/recon/tier-a-source.md, docs/recon/bench-commands.env, configs/bench/sources.toml, configs/bench/arms.toml, configs/bench/server/tuned-64k.toml, scripts/launch-server.sh, scripts/stop-server.sh, src/smallpc/netbridge.py, src/smallpc/harness.py, third_party/node/
files_write: pyproject.toml, uv.lock, .gitignore, third_party/node-runtime/, data/bench/sources/spike-task.json, data/bench/gpu-ledger.jsonl, docs/recon/runner-spike.md, docs/recon/bench-commands.env, docs/progress-log.md
gates: none
review: none
preconditions:
  - cmd: tail -n 1 docs/recon/docker.md | grep -qx 'Result: docker PASS'
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && mountpoint -q /mnt/hdd
    expect: exit_code 0
steps:
  - S1: Pin Harbor (D15): find the Harbor framework's package on PyPI, take its newest release that is at least 7 days old and whose requires-python the repo's Python satisfies, add it with uv as an exact pin, and record in docs/recon/runner-spike.md the name, version, upload date, and every package the lock gained with its upload date. If a gained package is younger than 7 days and no older version satisfies the lock, record that Harbor is not usable at the 7-day rule and continue with the thin runner (D15). Commit. (redo-safe)
  - S2: Take the first candidate of the chosen source in the D12 order. Record its id, image name, registry digest and repository licence in data/bench/sources/spike-task.json. Pull the image (at most 10 GB; any pull, save or load that may take more than 8 minutes runs through scripts/run-detached.sh) and record the pull time, the compressed download size, the uncompressed size from `docker image inspect`, and the download speed in MB/s. Save it with `docker save IMAGE | zstd -3 -T0` to /mnt/hdd/local-ai-docker-archive/<image id>.tar.zst (only if `mountpoint -q /mnt/hdd`), record the file size, its SHA-256 and the save time, remove the image with `docker rmi`, load it back with `zstd -dc FILE | docker load`, check the image id, and record the load time. (not redo-safe)
  - S3: Run the task twice without a model, with Harbor if S1 pinned it (its own dataset or adapter if one works at the pinned version, otherwise the smallest conversion), else with the thin runner: once with the reference solution and once with no change. The reference run must score resolved and the no-change run unresolved under R8. Check R15 (g) in the image. Record the commands and results, and which runner passed. (redo-safe)
  - S4: Provide the Node.js runtime (D19): download the official Node.js 26.13.0 Linux x64 archive, verify it against the official SHASUMS256 file, unpack it under third_party/node-runtime/ (gitignored), and record the URL and SHA-256. Mount it and the dsh install under third_party/node read-only into the task container and show that dsh prints 0.2.1-rc.5 inside it. If node needs libatomic.so.1 and the image lacks it, put a copy of the host's libatomic.so.1 into third_party/node-runtime/lib-extra/ with LD_LIBRARY_PATH pointing there (R11 allows that one variable), and record it. Record the exact mechanism and what an image must provide. (redo-safe)
  - S5: Write the ledger's start line (`ledger start --what spike --reserve-minutes 60`), then start the tuned server (configs/bench/server/tuned-64k.toml) through scripts/launch-server.sh on an explicit port, under the GPU lock. Make that endpoint, and nothing else, reachable from the task container. The container runs with `--network none` and reaches the endpoint only through a unix-socket bridge mounted into it, in the way src/smallpc/netbridge.py bridges the Step 0 sandbox (import it, do not change it), with the socket at /tmp/local-ai-research-bridge/spike.sock and a listener on the container's loopback that forwards only to that socket. Prove it from inside the container and record each command and output: `cat /proc/net/dev` lists only `lo`; GET /health on the endpoint succeeds; TCP to 1.1.1.1 port 443 fails; TCP to [2606:4700:4700::1111] port 443 fails; resolving example.com fails; TCP to the Docker bridge gateway and to the host's LAN address (from `ip route get 1.1.1.1` on the host) on ports 22, 80, 443, 2375 and 9931 fails; TCP to 169.254.169.254 port 80 fails; `cat /proc/mounts` shows only the mounts R11 allows; `env` shows only the R11 allowlist. (not redo-safe)
  - S6: Run one end-to-end dsh trial on the task with a 15-minute cap, using the config rendered by HARNESS_RENDER_CMD, detached through scripts/run-detached.sh and polled until it ends. Whether the task is solved does not matter. Record whether each of these was captured: the transcript, the final patch, the evaluation result under R8, the six R11 timestamps, and per-request timings recovered from the server log with smallpc.requests. While the server is generating, take ten link samples one second apart with `nvidia-smi --query-gpu=pcie.link.gen.current,pcie.link.width.current,power.draw,pstate --format=csv,noheader` and record them. Stop the server, write the ledger's end line (`ledger end ID`), record the non-agent server times (server start to agent start, agent end to server stop), and confirm the GPU lock is free. Write server logs to /tmp, not to data/. (not redo-safe)
  - S7: If Harbor was the runner and S3, S5 or S6 failed because of Harbor (including a Harbor that cannot run a `--network none` container with the bridge), set the runner to THIN and repeat S3, S5 and S6 with the thin runner, with its own ledger start and end lines, recording both attempts. Add to docs/recon/bench-commands.env the variables RUNNER (HARBOR or THIN), RUNNER_CMD (the trial command with $TASK, $OUT placeholders), ENDPOINT_MODE (always the word bridge) and NODE_RUNTIME_DIR. End docs/recon/runner-spike.md with a table of S2 to S6 for the runner kept, one row each with PASS or FAIL and the evidence, then `Result: runner HARBOR` or `Result: runner THIN` if all pass, else `Result: runner FAIL <steps>` (only if the thin runner failed too). Commit and append the progress-log entry. On FAIL, escalate with the table and stop; after the DECISION append `Resolved by decision E-NNN: <one line>` and commit. (not redo-safe)
acceptance:
  - cmd: grep -qE '^Result: runner (HARBOR|THIN)$|^Resolved by decision E-[0-9]+' docs/recon/runner-spike.md
    expect: exit_code 0
  - cmd: source docs/recon/bench-commands.env && [ -n "$RUNNER" ] && [ -n "$RUNNER_CMD" ] && [ -n "$ENDPOINT_MODE" ] && test -x "$NODE_RUNTIME_DIR/bin/node"
    expect: exit_code 0
  - cmd: uv run python -m smallbench ledger total | grep -qvx 'GPU_HOURS 0.00' && ! pgrep -x llama-server
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- pyproject.toml uv.lock src/smallpc configs scripts)"
    expect: exit_code 0
evidence: docs/recon/runner-spike.md, data/bench/sources/spike-task.json
estimate: 180m
decision_rights:
  - may: the runner between Harbor and the thin runner under D15, including the switch and repeat of S7; the bridge's internals; the Harbor version under the 7-day rule; how the task is converted for Harbor; the libatomic copy of S4
  - must_escalate: a FAIL of both runners; any network access from inside the container other than the endpoint; any need to change the pinned dsh, a Step 0 file or a server config; a counted link sample under load other than "4, 8"; any need for sudo

### T-107 — Tasks, image manager and admission validator
id: T-107
title: Tasks, image manager and admission validator
phase: P1
depends_on: T-106
lane: 1
resources: cpu-heavy
files_read: docs/bench/design.md, docs/recon/runner-spike.md, docs/recon/bench-commands.env, configs/bench/sources.toml, configs/bench/limits.toml, data/bench/sources/inventory.json, data/bench/sources/spike-task.json
files_write: src/smallbench/tasks/, src/smallbench/images/, src/smallbench/admit/, src/smallbench/commands/admit.py, src/smallbench/commands/images.py, tests/bench/test_tasks.py, tests/bench/test_images.py, tests/bench/test_admit.py, data/bench/cache/, data/bench/sources/candidates.json, data/bench/admission/records.jsonl, data/bench/images/index.json, docs/bench/admission.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: grep -qE '^Result: runner (HARBOR|THIN)$|^Resolved by decision E-[0-9]+' docs/recon/runner-spike.md
    expect: exit_code 0
steps:
  - S1: Write src/smallbench/tasks/: a loader that reads the chosen source's metadata into data/bench/cache/ (gitignored, under 1 GB) and yields one task object per D11 candidate, canonicalised, de-duplicated and sorted as D12 says (id, repository, creation date, image name, repository licence, the agent text, FAIL_TO_PASS, PASS_TO_PASS, base commit, and the reference patch for validation only). The agent text is the problem statement only (R15 d). Write the candidate list in the D12 order to data/bench/sources/candidates.json (ids, repositories, creation dates and licences only, no dataset text). (redo-safe)
  - S2: Write src/smallbench/images/ and src/smallbench/commands/images.py, the only code that pulls, saves, loads or removes images. Every operation holds the lock file .locks/docker-images.lock. It pulls with the R17 retries; keeps Docker's total use on the SSD (`docker system df`: images, containers, volumes and build cache) under docker_ssd_cap_gb: it labels everything it creates, counts any unrelated Docker use as fixed, frees space only by removing the least recently used smallbench-labelled images and stopped smallbench-labelled containers, never touches anything unlabelled, and stops with the reason `ssd-cap` if the cap cannot be kept that way; rejects an image whose uncompressed size exceeds image_max_gb; saves each admitted image once to the archive as <image id>.tar.zst with its SHA-256 and size in data/bench/images/index.json, only while `mountpoint -q /mnt/hdd` succeeds and while the archive stays under the smaller of archive_cap_gb and the HDD's free space minus archive_free_margin_gb; and loads from the archive with the D16 checks, falling back to a pull that must match the recorded image id. `images status` prints exactly one line, `IMAGES ssd_gb=<x.x> archive_gb=<x.x> archived=<n>`, and exits 0. (redo-safe)
  - S3: Write src/smallbench/admit/ and src/smallbench/commands/admit.py. `admit run` works through candidates.json in order under D12, and for each: gets the image, runs R15 (a) to (g) with at most max_parallel_containers containers at once, each started with `--cpus 2 --cpu-shares 256` (and `--blkio-weight 100` where Docker's cgroup v2 io controller supports it) and with the test commands inside it run under `nice -n 10` (and `ionice -c 3` where the image has it), with no network inside them, writes one append-only record to data/bench/admission/records.jsonl (task, verdict, every check's result, image id, registry digest, size, licence, assigned set, minutes taken), archives the image if admitted and removes it otherwise. It stops at the D12 limits or when the list ends, is resumable, writes a heartbeat line with the current operation to its log every 60 seconds, and sleeps while a benchmark night or a llama-server runs. `admit status` prints exactly one line, `ADMISSION <NOT-STARTED|RUNNING|STOPPED|COMPLETE> processed=<n> admitted=<n> dev=<n> milestone=<n> rejected=<n> reason=<word>`, and exits 0. `admit verify` is fast and read-only and exits 0 only if the status is COMPLETE and every dev and milestone record passes all of R15. (redo-safe)
  - S4: Tests in tests/bench/test_tasks.py, tests/bench/test_images.py and tests/bench/test_admit.py with fake docker and fake container runners: the agent text excludes patch, test patch and hints; each R15 check rejects a task built to fail it; a flaky task is rejected; the repository limits and the dev-then-milestone assignment; resume skips processed tasks; canonical ordering and de-duplication across sources; the SSD cap eviction, that an unlabelled image is never removed, and the `ssd-cap` stop; the archive free-space margin; no archive write when /mnt/hdd is not a mountpoint; a corrupt archive file is deleted and re-pulled; pull retries; both status line formats. One `docker`-marked test runs the real checks on the spike task, and another starts an admission container and reads its cgroup cpu.weight and the nice value of its test process to prove the priority settings take effect. (redo-safe)
  - S5: Run the real validator, detached through scripts/run-detached.sh, on the spike task and the next two candidates (they become the first records of the admission job). Record in docs/bench/admission.md, with a sources line: the checks, the record format, the measured minutes per task, the SSD and archive space used, and the expected total download from S2 of T-104. Commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/bench/test_tasks.py tests/bench/test_images.py tests/bench/test_admit.py -m "not gpu and not docker"
    expect: exit_code 0
  - cmd: uv run python -m smallbench admit status | grep -cE '^ADMISSION (NOT-STARTED|RUNNING|STOPPED|COMPLETE) processed=[0-9]+ admitted=[0-9]+ dev=[0-9]+ milestone=[0-9]+ rejected=[0-9]+ reason=[A-Za-z0-9_-]+$'
    expect: stdout_regex ^1$
  - cmd: uv run python -m smallbench images status | grep -cE '^IMAGES ssd_gb=[0-9.]+ archive_gb=[0-9.]+ archived=[0-9]+$'
    expect: stdout_regex ^1$
  - cmd: uv run ruff check src/smallbench tests/bench && uv run ruff format --check src/smallbench tests/bench
    expect: exit_code 0
  - cmd: python3 -c "import json; d=json.load(open('data/bench/sources/candidates.json')); assert len(d) >= 150"
    expect: exit_code 0
  - expect: manual "The agent text is built from the problem statement only; every R15 check has a test with a task built to fail it; all image operations go through the one locked image manager; nothing is written to /mnt/hdd unless it is a mountpoint; records are append-only; containers have no network; no dataset text is committed."
evidence: docs/bench/admission.md, data/bench/sources/candidates.json, tests/bench/test_admit.py
estimate: 300m
decision_rights:
  - may: module layout; record field names beyond those R15 needs; the fakes used in tests
  - must_escalate: fewer than 150 candidates; a source whose data cannot be loaded without a new dependency; any R15 check that cannot be implemented as written; any need to commit dataset text

### T-108 — Run executor, dsh agent and smoke runs
id: T-108
title: Run executor, dsh agent and smoke runs
phase: P1
depends_on: T-107
lane: 1
resources: gpu
files_read: docs/bench/design.md, docs/recon/runner-spike.md, docs/recon/bench-commands.env, docs/recon/T-101.md, configs/bench/, scripts/launch-server.sh, scripts/stop-server.sh, src/smallpc/harness.py, src/smallpc/requests.py, src/smallpc/telemetry.py, src/smallpc/envsnap.py, src/smallpc/netbridge.py, third_party/node/
files_write: src/smallbench/run/, src/smallbench/agents/, src/smallbench/commands/run.py, tests/bench/test_run.py, tests/bench/test_dsh_agent.py, configs/bench/limits.toml, data/bench/runs/smoke/, data/bench/transcripts/, data/bench/env/baseline.json, data/bench/gpu-ledger.jsonl, docs/bench/run-record.md, docs/bench/dsh-agent.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: uv run pytest -q tests/bench/test_admit.py -m "not gpu and not docker"
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server
    expect: exit_code 0
steps:
  - S1: Write src/smallbench/agents/ (the dsh agent: the pinned dsh run headless inside the task container with the runtime and install mounted read-only as T-106 found, the config rendered by the Step 0 dsh template, the agent text as the job, the command line A27 recorded, no network install, the transcript returned and the patch left in the working tree), and src/smallbench/run/ with src/smallbench/commands/run.py: `run unit --campaign C --task T --arm A --index K [--cap-minutes M]` does one attempt under R8, R11, D14 and R17 using the runner T-106 chose: take the GPU lock; load the image through the image manager; write the ledger's start line with the reservation cap + O; start the arm's server through scripts/launch-server.sh on an explicit port, with D14's watchdog armed, and wait at most O − 2 minutes for health; check /props (a per-slot context of 65,536 tokens, else ESCALATE); start the agent behind the T-106 endpoint mechanism; enforce the cap on agent time and the request cap; stop the server; evaluate in a fresh container; parse the server log with smallpc.requests; write the ledger's end line after the server stops (R16); write one record to data/bench/runs/<campaign>/<task>__<arm>__<k>__a<n>.json with the next free attempt number n (a new file, never an existing one) and the transcript and patch to data/bench/transcripts/<campaign>/ under the same name. Import Step 0 modules; do not change them. (redo-safe)
  - S2: The record holds: campaign, task, arm, index, attempt number, block position, the six R11 timestamps, agent seconds, outcome (resolved, unresolved, or infrastructure-error with its kind), the limit hit if any, the cap used, the list of requests (prompt_n, cache_n where reported, predicted_n, their milliseconds, and the response usage fields) and their totals, the largest context reached, slot count and per-slot context from /props, peak VRAM and minimum free VRAM from 2 Hz telemetry, major page faults and swap growth of the server process, the link samples taken during the run, the commit, the executor model line, and the SHA-256 of the patch. Document every field in docs/bench/run-record.md, and the agent in docs/bench/dsh-agent.md (how it runs, what an image must provide), each with a sources line. Add `run check-record DIR`, which exits 0 only if every record in DIR matches the schema. (redo-safe)
  - S3: Tests in tests/bench/test_run.py and tests/bench/test_dsh_agent.py with a fake server, fake harness and fake container (no GPU, no Docker): outcome classification for each R8 and R17 case; both limits; a /props that reports a per-slot context below 65,536 tokens stops the run; the ledger's start line exists before the server starts; the timestamps are in order; the record schema; a server that never becomes healthy gives an infrastructure error; the server is always stopped and the ledger's end line always written, also after a failure; the watchdog stops a server at cap + O; a server not healthy within O − 2 minutes gives an infrastructure error; a second attempt gets its own file and the first attempt's file is unchanged; no host environment variable outside the allowlist reaches the container. (redo-safe)
  - S4: Write data/bench/env/baseline.json with every R13 value. Smoke runs, campaign "smoke", never reported: the spike task (data/bench/sources/spike-task.json), on arm T and then on arm S, index 0, with the 20-minute smoke cap, each detached through scripts/run-detached.sh and polled until it ends. Check both records with `run check-record`, that the sum of predicted_n is greater than 0 in each, that both show a per-slot context of 65,536 tokens, and that every counted link sample read "4, 8". Set overhead_minutes in configs/bench/limits.toml by D14's rule from the non-agent server times of the spike (docs/recon/runner-spike.md) and of the two smoke runs, and record the measured times, the rule and the value in docs/bench/run-record.md. Confirm no server is running and the GPU lock is free. Commit and append the progress-log entry. (not redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/bench/test_run.py tests/bench/test_dsh_agent.py -m "not gpu and not docker"
    expect: exit_code 0
  - cmd: test "$(find data/bench/runs/smoke -name '*__[ST]__0__a1.json' | wc -l)" -eq 2 && uv run python -m smallbench run check-record data/bench/runs/smoke
    expect: exit_code 0
  - cmd: python3 -c "import json; d=json.load(open('data/bench/env/baseline.json')); assert all(k in json.dumps(d) for k in ('kernel','driver','llama'))"
    expect: exit_code 0
  - cmd: python3 -c "import tomllib; l=tomllib.load(open('configs/bench/limits.toml','rb')); assert isinstance(l['overhead_minutes'], int) and l['overhead_minutes'] >= 5"
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench tests/bench && uv run ruff format --check src/smallbench tests/bench
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && test -z "$(git status --porcelain -- src/smallpc configs scripts)"
    expect: exit_code 0
  - expect: manual "A fresh server is started and stopped for every attempt through scripts/launch-server.sh; the cap limits agent time only and the watchdog limits the server's lifetime to cap + O; every attempt has its own record file; the container reaches only the endpoint and gets only the allowlisted environment and mounts; outcomes follow R8 and R17; per-request timings come from the server log; every run writes the ledger; no Step 0 file changed."
evidence: docs/bench/run-record.md, docs/bench/dsh-agent.md, tests/bench/test_run.py
estimate: 300m
decision_rights:
  - may: module layout; extra record fields; how the fakes are built
  - must_escalate: any need to change a Step 0 module, script or config; dsh needing network beyond the endpoint or a change to its pinned install or template; per-request timings that cannot be recovered from the server log; either arm reporting a per-slot context other than 65,536 tokens; a counted link sample other than "4, 8"; a smoke run ending as an infrastructure error twice

### T-109 — Any OpenAI-compatible endpoint
id: T-109
title: Any OpenAI-compatible endpoint
phase: P1
depends_on: T-108
lane: 1
resources: light
files_read: docs/bench/run-record.md, docs/bench/dsh-agent.md, docs/recon/runner-spike.md, src/smallbench/run/, src/smallbench/agents/
files_write: src/smallbench/endpoint/, src/smallbench/run/, src/smallbench/commands/run.py, tests/bench/stub_openai.py, tests/bench/test_endpoint.py, configs/bench/endpoints/example.toml, data/bench/runs/stub/, data/bench/transcripts/, docs/bench/endpoints.md, docs/progress-log.md
gates: none
review: none
preconditions:
  - cmd: uv run python -m smallbench run check-record data/bench/runs/smoke
    expect: exit_code 0
steps:
  - S1: Write src/smallbench/endpoint/ and extend `run unit` with `--endpoint FILE` (D20): the TOML gives base_url, model, api_key_env, context_tokens and, optionally, a `[llama_server]` table naming a server config that smallbench starts and stops. Without that table no server is started, the harness config takes its context from context_tokens, token counts come from the responses' usage fields recorded by the endpoint bridge, and no ledger entry is written. With it, the behaviour of T-108 is unchanged. `run unit --endpoint` refuses `--campaign milestone`, and campaign code never accepts an endpoint file (D20). Write configs/bench/endpoints/example.toml (a generic endpoint, key from an environment variable) and docs/bench/endpoints.md, with a sources line. (redo-safe)
  - S2: Write tests/bench/stub_openai.py, a standard-library OpenAI-compatible stub that serves /v1/chat/completions (with and without streaming) from a scripted list of replies, each with usage fields, including at least one tool-call reply in the form dsh uses, and tests/bench/test_endpoint.py: unit tests without Docker (config parsing, usage accounting, no server started without the table), and one `docker`-marked test that runs dsh on the spike task against the stub through `run unit --endpoint` and checks that a valid record is written with outcome unresolved and token counts equal to the stub's usage totals. (redo-safe)
  - S3: Run the docker-marked test once, keeping its record in data/bench/runs/stub/ as evidence, run the non-docker tests and ruff, commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/bench/test_endpoint.py -m "not gpu and not docker"
    expect: exit_code 0
  - cmd: uv run pytest -q tests/bench/test_endpoint.py -m docker
    expect: exit_code 0
  - cmd: uv run python -m smallbench run check-record data/bench/runs/stub && ! pgrep -x llama-server
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench tests/bench && uv run ruff format --check src/smallbench tests/bench
    expect: exit_code 0
evidence: docs/bench/endpoints.md, tests/bench/test_endpoint.py
estimate: 120m
decision_rights:
  - may: the TOML layout beyond the named keys; the stub's internals
  - must_escalate: a generic endpoint that cannot be supported without changing the dsh template or a Step 0 file; any change to how T-108's llama-server runs behave

### T-110 — Statistics, pilot analysis, reports and criteria
id: T-110
title: Statistics, pilot analysis, reports and criteria
phase: P1
depends_on: T-102, T-105
lane: 2
lane_reason: It is pure Python with synthetic test data, writes only its own modules, tests and one doc, needs no GPU and no container, and can be built while lane 1 builds the runner.
resources: light
files_read: docs/bench/design.md, configs/bench/limits.toml, configs/bench/budget.toml, src/smallpc/stats.py, tools/check_doc_numbers.py, PLAN.md
files_write: src/smallbench/stats.py, src/smallbench/sets.py, src/smallbench/pilot.py, src/smallbench/report.py, src/smallbench/criteria.py, src/smallbench/commands/sets.py, src/smallbench/commands/pilot.py, src/smallbench/commands/report.py, src/smallbench/commands/criteria.py, tests/bench/test_stats.py, tests/bench/test_sets.py, tests/bench/test_pilot.py, tests/bench/test_report.py, docs/bench/statistics.md
gates: none
review: post
preconditions:
  - cmd: uv run python -m smallbench selfcheck
    expect: exit_code 0
steps:
  - S1: src/smallbench/stats.py implements R9 and R18 exactly: per-task means, resolved rates, Δ and the ratio, the log-time ratio of R9, the two-level bootstrap (10,000 resamples, seed 20261116, tasks with replacement, then each arm's runs within each task independently with replacement), pass@2, the variance components and SE(N), and the smallest detectable difference and ratio. Tests in tests/bench/test_stats.py with synthetic data and known answers: identical arms give Δ exactly 0; a constructed 10-point difference is recovered; the ratio is reported as not defined when R_S is 0 or is 0 in more than 1% of resamples; only runs stopped by the time cap take the cap as their time; an arm with one valid run on a task enters with that run, is left out of w_a and pass@2 for that task, and is resampled as itself; an arm with no valid run removes the task from the paired calculations and lowers the reported N; infrastructure-error attempts never enter the time comparison; with every task at 2 valid runs per arm SE_ach equals SE_proj(N), for both Δ and ln t; when one or more tasks have only 1 valid run in an arm, SE_ach rises above SE_proj(N) by exactly what its formula gives, SE_proj(N) is unchanged, and the outcome mean uses the valid runs only, never counting the missing run as unresolved; the not-estimable case when no task has 2 valid runs in an arm; synthetic data generated with known v_task, w_T and w_S recovers them within a stated tolerance over 200 replications; re-scoring for a smaller cap turns late resolved runs into unresolved ones and caps their time; the bootstrap is reproducible; tasks with a missing (excluded) unit are handled. (redo-safe)
  - S2: src/smallbench/sets.py and `sets write` / `sets verify`: `sets write` builds data/bench/sets/dev.json, data/bench/sets/milestone.json (in campaign order) and data/bench/sets/reserved.json from candidates.json and the admission records under D12; each manifest is a JSON object with a key `tasks` (a list of objects with `id`, `repository`, `image_id` and `licence`; reserved holds `id` and `repository` only) and a key `sha256` over that list. `sets verify FILE...` exits 0 only if the manifests are well formed, disjoint, within the repository limits and consistent with the admission records. Tests in tests/bench/test_sets.py. (redo-safe)
  - S3: src/smallbench/pilot.py and `pilot analyze CAMPAIGN`: from the campaign's records and the ledger it writes data/bench/analysis/pilot.json and docs/bench/pilot-decision.md exactly as D13 describes, blind to the comparison (per cap: the pooled re-scored rate labelled "pilot, not a result", the pooled time distribution, share of runs at the cap, projected block hours, N_c, projected total hours, the assumed-variance illustration; the recommendation and the flag), with a sources line, and exits 0. Neither output contains a per-arm rate, a per-arm time or Δ. The document also states, in one paragraph, that the cap selection is treatment-blinded and adaptive as D13 describes. Tests in tests/bench/test_pilot.py cover the recommendation rule and its denominator, the inconclusive case for K below 10, the projected block hours (measured non-agent time plus agent time re-scored at c, while the ledger's actual pilot hours stay unchanged), the N_c formula, the explicit soft-target question for options over 45 hours, the assumed-variance illustration and its label, the flag, that no per-arm figure appears in either output, and that both outputs are identical when the arm labels of the pilot records are shuffled within each task. (redo-safe)
  - S4: src/smallbench/report.py and `report render CAMPAIGN`: the analysis JSON in data/bench/analysis/<campaign>.json and a markdown report in reports/bench/<campaign>.md with a sources line, applying the decided cap to every run (R18): per-arm tables, the primary and secondary results of R10 and nothing else called a result, the R9 extras, excluded units with their reasons, and the slot count and per-slot context beside every table. src/smallbench/criteria.py and `criteria check B<n> --campaign C` for B1 to B6 print one line `B<n> PASS` or `B<n> FAIL <reason>` and exit 0 or 1. Tests in tests/bench/test_report.py. (redo-safe)
  - S5: Write docs/bench/statistics.md: each formula, why tasks are the resampling unit, why runs are not paired across arms, the re-scoring rule, and an assumed-variance example of the smallest detectable difference marked as an assumption, with a sources line. Run the tests and ruff, and commit. Write no progress-log entry (rule 6). (redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/bench/test_stats.py tests/bench/test_sets.py tests/bench/test_pilot.py tests/bench/test_report.py
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench tests/bench && uv run ruff format --check src/smallbench tests/bench
    expect: exit_code 0
  - cmd: uv run python -m smallbench criteria check --help | grep -q 'B4' && uv run python -m smallbench pilot analyze --help | grep -qi 'campaign'
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- src/smallpc)"
    expect: exit_code 0
  - expect: manual "R9's formulas, the bootstrap and the variance decomposition are implemented word for word, with known-answer tests that recover planted variance components; R18's re-scoring is exact; D13's projection, recommendation rule and blinding are implemented word for word; only Δ and the time ratio are labelled results."
evidence: docs/bench/statistics.md, tests/bench/test_stats.py, tests/bench/test_pilot.py
estimate: 300m
decision_rights:
  - may: module internals; report layout; extra descriptive tables labelled exploratory
  - must_escalate: any formula in R9, R18 or D13 that is ambiguous or cannot be implemented as written; any change to src/smallpc; any new dependency

### T-111 — Campaign and the night script
id: T-111
title: Campaign and the night script
phase: P1
depends_on: T-108, T-110
lane: 1
resources: light
files_read: docs/bench/design.md, docs/bench/run-record.md, docs/recon/T-101.md, docs/recon/docker.md, docs/recon/bench-commands.env, scripts/check-quiet.sh, scripts/launch-server.sh, configs/bench/
files_write: src/smallbench/campaign/, src/smallbench/commands/campaign.py, scripts/bench-campaign.sh, tests/bench/test_campaign.py, docs/bench/runbook.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: uv run pytest -q tests/bench/test_run.py tests/bench/test_stats.py -m "not gpu and not docker"
    expect: exit_code 0
steps:
  - S1: Write src/smallbench/campaign/ and src/smallbench/commands/campaign.py. `campaign plan milestone` writes data/bench/runs/milestone/plan.json: one block per milestone task in campaign order, each with its D14 arm order, the first pilot_tasks blocks marked pilot with the pilot cap. `campaign status NAME` prints exactly one line, `CAMPAIGN <NAME> <NOT-STARTED|RUNNING|STOPPED|INTERIM|COMPLETE|ESCALATE|BUDGET> tasks=<done>/<scope> runs=<n> excluded=<n> gpu_hours=<x.xx>`, and exits 0; scope is pilot_tasks until a scope is set, and an unknown campaign prints NOT-STARTED with tasks=0/0 runs=0 excluded=0 and the ledger total. `campaign set-scope NAME --tasks N --cap-minutes C --decision E-NNN [--over-soft-approved]` writes data/bench/runs/NAME/scope.json (including whether the soft target may be exceeded), moves the status from INTERIM to STOPPED, and refuses unless C is one of cap_candidates, N is at least the completed pilot blocks and at most the milestone size, the decision id has the form E-NNN, and, if the projection in data/bench/analysis/pilot.json for that cap and N exceeds the soft target, --over-soft-approved is given. The campaign reads a unit's effective result as D14 says, from its attempt files. `campaign verify NAME` is fast and read-only and exits 0 only if the status is COMPLETE and every block in scope has a valid record for each unit or an R17 exclusion. (redo-safe)
  - S2: `campaign run NAME --hours H` runs whole blocks in plan order until the scope is done or the deadline is reached. Before each block and before each re-run it applies R16's checks against the hard cap and the deadline (cap + O per attempt still to run); after the pilot, at each block boundary, the 50-hour projection, which sets BUDGET; and during the pilot, D13's stopping rule, whose 15-hour limit uses the same worst-case check and sets INTERIM; it refuses to run while the status is INTERIM without a scope.json. It re-runs an infrastructure error once inside the same block (R17), loads the block's image from the archive and prefetches the next one between blocks (never during a run), skips finished units, and writes a night snapshot (all R13 values, the commit, the executor model line, start and end times) to data/bench/env/nights/. (redo-safe)
  - S3: Write scripts/bench-campaign.sh, bash, shellcheck-clean. `bash scripts/bench-campaign.sh NAME HOURS` (HOURS a whole number from 1 to 14) checks, in this order, and refuses with a clear one-line reason if any fails: no other night, no admission job and no llama-server is running; `mountpoint -q /mnt/hdd`; the Docker daemon answers; R14 (and on the first night records the commit); R13 against data/bench/env/baseline.json; scripts/check-quiet.sh exits 0; the status allows running. It then starts the R12 sampler, checks that it is running and has written its first sample, starts `campaign run` detached under systemd-inhibit with its log in /tmp, prints the log path and the latest possible stop time, and returns. On an R12 violation, a link-unverified night or an R13 mismatch it sets the campaign to ESCALATE. `bash scripts/bench-campaign.sh NAME status` prints the `campaign status` line. It never needs sudo and never uses --allow-dirty. (redo-safe)
  - S4: Tests in tests/bench/test_campaign.py with a fake executor and a fake clock: plan order and arm order; resume; whole blocks only; the deadline rule; the single re-run and its R16 check (a re-run that would pass 60 hours is excluded instead); an open ledger start counted as its reservation; INTERIM after 8 blocks and before a block that could pass 15 ledger hours; the hard cap; BUDGET when the projection passes 50 hours, or passes an approved over-soft projection by more than 5 hours; set-scope's refusals, including a scope over the soft target without --over-soft-approved; effective results with two attempts; every status value; ESCALATE on a simulated link violation, with the single-ramp-sample exception and the pstate rule; link-unverified below 20 counted samples; refusal on a dirty frozen path, on a changed driver string and on an unmounted /mnt/hdd. Run shellcheck. (redo-safe)
  - S5: Write docs/bench/runbook.md, with a sources line: the two commands Zack uses, what each refusal means and what to do, how to read the status line, what INTERIM, ESCALATE and BUDGET mean, and the rule that nobody uses the PC while a night is running. Commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/bench/test_campaign.py -m "not gpu and not docker"
    expect: exit_code 0
  - cmd: shellcheck scripts/bench-campaign.sh
    expect: exit_code 0
  - cmd: uv run python -m smallbench campaign status nosuchcampaign | grep -cE '^CAMPAIGN nosuchcampaign NOT-STARTED tasks=0/0 runs=0 excluded=0 gpu_hours=[0-9]+\.[0-9]{2}$'
    expect: stdout_regex ^1$
  - cmd: uv run ruff check src/smallbench tests/bench && uv run ruff format --check src/smallbench tests/bench
    expect: exit_code 0
  - expect: manual "The night script refuses on each listed condition in the listed order; R12, R13, R14 and R16 are implemented word for word, including the 50 W or P0/P1 counting rule, the single-ramp-sample exception, the 20-sample minimum, the attempt-level hard-cap check, the strict 15-hour pilot limit and the 50-hour projection; the sampler starts before the campaign; blocks never split across nights; the campaign is resumable and never starts a block it cannot finish before the deadline."
evidence: docs/bench/runbook.md, tests/bench/test_campaign.py, scripts/bench-campaign.sh
estimate: 300m
decision_rights:
  - may: module internals; log file names; the wording of refusal messages
  - must_escalate: any clause of R12, R13, R14, R16, R17 or D13 that cannot be implemented as written; any need to change a Step 0 script; any need for sudo

### T-112 — Start the admission job
id: T-112
title: Start the admission job
phase: P1
depends_on: T-109
lane: 1
resources: light
files_read: docs/bench/admission.md, docs/bench/dsh-agent.md, data/bench/sources/candidates.json, scripts/run-detached.sh
files_write: data/bench/admission/records.jsonl, data/bench/images/index.json, docs/recon/admission-job.txt, docs/progress-log.md
gates: none
review: none
preconditions:
  - cmd: uv run python -m smallbench admit status | grep -qE '^ADMISSION (NOT-STARTED|STOPPED) '
    expect: exit_code 0
  - cmd: test "$(df --output=avail -BG /mnt/data | tail -n 1 | tr -dc '0-9')" -ge 60 && mountpoint -q /mnt/hdd
    expect: exit_code 0
steps:
  - S1: Start `uv run python -m smallbench admit run` detached through scripts/run-detached.sh. Write the job id, its log path and the start time to docs/recon/admission-job.txt. (not redo-safe)
  - S2: Wait 20 minutes, then check `admit status` and the job log once. Pass if the status is RUNNING or COMPLETE and the log's last heartbeat is at most 3 minutes old; a first image still downloading is a pass. If the job has stopped, record the stop and its cause from the last 40 log lines in docs/recon/admission-job.txt and do nothing else about it: T-113 applies the restart policy. If the job is running but its heartbeat is older than 3 minutes, escalate. Commit docs/recon/admission-job.txt and append the progress-log entry. Do not wait for the job to finish: T-113 waits for it. (redo-safe)
acceptance:
  - cmd: test -s docs/recon/admission-job.txt
    expect: exit_code 0
  - cmd: uv run python -m smallbench admit status | grep -qE '^ADMISSION (RUNNING|COMPLETE|STOPPED) '
    expect: exit_code 0
evidence: docs/recon/admission-job.txt
estimate: 30m
decision_rights:
  - may: nothing beyond starting and checking the job as written
  - must_escalate: a running job whose heartbeat is older than 3 minutes; less than 40 GB free on /mnt/data

### T-113 — Admission result and the campaign plan
id: T-113
title: Admission result and the campaign plan
phase: P2
depends_on: T-110, T-111, T-112
lane: 1
resources: light
files_read: docs/bench/admission.md, docs/bench/runbook.md, docs/recon/admission-job.txt, docs/recon/T-102-kit-fixes.md, docs/bench/statistics.md, data/bench/admission/, data/bench/sources/candidates.json, configs/bench/
files_write: data/bench/admission/records.jsonl, data/bench/images/index.json, data/bench/sets/dev.json, data/bench/sets/milestone.json, data/bench/sets/reserved.json, data/bench/runs/milestone/plan.json, docs/bench/admission-result.md, docs/progress-log.md
gates: The admission job checks tasks and downloads images in the background; you can use the PC normally while it runs, which may take a day or more. Run `cd /mnt/data/local-ai-research && uv run python -m smallbench admit status`. When it prints a line starting ADMISSION COMPLETE, reply go. If it prints ADMISSION STOPPED, reply go as well and say so; this session will look at why.
review: none
preconditions:
  - cmd: test -s docs/recon/admission-job.txt
    expect: exit_code 0
steps:
  - S1: Run `uv run python -m smallbench admit status`. If it says RUNNING, the go came too early: complete no step, re-open this card's gate the way the kit opens a gate (`bash scripts/wf.sh gate-wait`, arguments as docs/WORKFLOW.md gives them) with the same gate text, tell Zack the status line, and end the session. If it says STOPPED, read the job log: a rate limit escalates with the R17 instruction; any other transient cause restarts the job once through scripts/run-detached.sh, records the restart in docs/recon/admission-job.txt, re-opens the gate and ends the session; a second stop escalates. If it says COMPLETE, run `admit verify`. (redo-safe)
  - S2: Write docs/bench/admission-result.md with a sources line: candidates processed, admitted, dev and milestone counts, rejections by each R15 check, minutes per task, the download total and the SSD and archive space used. Escalate if fewer than 10 dev or fewer than 30 milestone tasks were admitted, or if check (e) rejected more than a quarter of the processed tasks. (redo-safe)
  - S3: Run `sets write`, then `sets verify data/bench/sets/dev.json data/bench/sets/milestone.json data/bench/sets/reserved.json`, then `campaign plan milestone`. (redo-safe)
  - S4: Commit the records, the index, the three manifests and the plan. Append progress-log entries for T-102, T-110 and T-113. (redo-safe)
acceptance:
  - cmd: uv run python -m smallbench admit verify
    expect: exit_code 0
  - cmd: uv run python -m smallbench sets verify data/bench/sets/dev.json data/bench/sets/milestone.json data/bench/sets/reserved.json
    expect: exit_code 0
  - cmd: uv run python -m smallbench campaign status milestone | grep -qE '^CAMPAIGN milestone NOT-STARTED tasks=0/8 '
    expect: exit_code 0
  - cmd: for t in T-102 T-110 T-113; do grep -q "$t" docs/progress-log.md || exit 1; done
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py docs/bench/admission-result.md
    expect: exit_code 0
evidence: docs/bench/admission-result.md, data/bench/sets/milestone.json, data/bench/runs/milestone/plan.json
estimate: 45m
decision_rights:
  - may: restarting the admission job once after a transient error
  - must_escalate: fewer than 10 dev or 30 milestone tasks admitted; check (e) rejecting more than a quarter of processed tasks; a second stop of the job; a rate limit; any change to the seed, the order or the set rules

### T-114 — Pilot nights and the scope decision
id: T-114
title: Pilot nights and the scope decision
phase: P2
depends_on: T-113
lane: 1
resources: light
files_read: docs/bench/runbook.md, docs/bench/statistics.md, data/bench/runs/milestone/, data/bench/gpu-ledger.jsonl, configs/bench/
files_write: data/bench/runs/milestone/, data/bench/env/nights/, data/bench/analysis/pilot.json, docs/bench/pilot-decision.md, docs/bench/pilot-conditions.md, docs/decisions.md, docs/progress-log.md
gates: Pilot nights (about 1 or 2 nights; the pilot stops by itself after 8 tasks or 15 GPU hours). Each evening: close every app except one terminal, keep the PC on mains power, and run `cd /mnt/data/local-ai-research && bash scripts/bench-campaign.sh milestone 10` (10 is the number of hours; any whole number up to 14). If it refuses, it prints why; docs/bench/runbook.md says what to do. Don't use the PC until `cd /mnt/data/local-ai-research && bash scripts/bench-campaign.sh milestone status` no longer says RUNNING. Repeat each evening until that status line says INTERIM, then reply go. If it ever says ESCALATE or BUDGET, reply go and say so.
review: post
preconditions:
  - cmd: test -f data/bench/runs/milestone/plan.json
    expect: exit_code 0
steps:
  - S1: Run `uv run python -m smallbench campaign status milestone`. If it says NOT-STARTED, RUNNING or STOPPED, the go came too early: complete no step, re-open this card's gate the way the kit opens a gate (`bash scripts/wf.sh gate-wait`, arguments as docs/WORKFLOW.md gives them) with the same gate text, tell Zack the status line, and end the session. If it says ESCALATE or BUDGET, escalate with the night's log excerpt and its R12, R13 or R16 evidence, and stop. (redo-safe)
  - S2: Run `pilot analyze milestone` and check docs/bench/pilot-decision.md with tools/check_doc_numbers.py. Write docs/bench/pilot-conditions.md with a sources line: each night's date, hours, commit, kernel, driver, executor model, blocks done, infrastructure errors and re-runs, the link summary and anything unusual. Commit the records, snapshots and the two documents. (redo-safe)
  - S3: Escalate (judgement: "pilot decision: time cap and task count"). The brief contains docs/bench/pilot-decision.md in full, the ledger total, the planned options (for each cap: N_c, projected total hours, the assumed-variance illustration) and the recommendation (or "inconclusive"), and no per-arm pilot figure, and asks for a DECISION giving the cap (20, 30 or 45 minutes), the number of milestone tasks N, and, if that choice projects beyond 45 GPU hours, an explicit yes or no to exceeding the soft target. Stop. (not redo-safe)
  - S4: After the DECISION, run exactly `campaign set-scope milestone --tasks N --cap-minutes C --decision E-NNN` with its values, adding `--over-soft-approved` only if the decision says explicitly that the soft target may be exceeded, append to docs/decisions.md the line `- Pilot scope: cap C minutes, N tasks (E-NNN)` with its values, commit, and append the progress-log entry. (not redo-safe)
acceptance:
  - cmd: python3 -c "import json,re; s=json.load(open('data/bench/runs/milestone/scope.json')); assert s['cap_minutes'] in (20,30,45) and 8 <= s['tasks'] <= 60 and re.fullmatch(r'E-[0-9]+', s['decision'])"
    expect: exit_code 0
  - cmd: grep -qE '^- Pilot scope: cap (20|30|45) minutes, [0-9]+ tasks \(E-[0-9]+\)$' docs/decisions.md
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py docs/bench/pilot-decision.md && uv run python tools/check_doc_numbers.py docs/bench/pilot-conditions.md
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- data/bench/runs data/bench/env docs/bench)"
    expect: exit_code 0
  - expect: manual "The pilot decision document and the brief follow D13 exactly, contain no per-arm pilot figure, and label every pilot rate as not a result; the recommendation follows the stated rule; the scope written is exactly the decision's; no code changed after the first night (R14)."
evidence: docs/bench/pilot-decision.md, docs/bench/pilot-conditions.md, data/bench/analysis/pilot.json
estimate: 60m
decision_rights:
  - may: the layout of the conditions log
  - must_escalate: the scope decision (always); an ESCALATE or BUDGET status; any review finding that would change code (R14) rather than a document; any wish to change the cap candidates, the pilot rule or a set

### T-115 — Measured nights, report and criteria
id: T-115
title: Measured nights, report and criteria
phase: P3
depends_on: T-123
lane: 1
resources: light
files_read: docs/bench/runbook.md, docs/bench/statistics.md, docs/bench/pilot-decision.md, data/bench/runs/milestone/, data/bench/gpu-ledger.jsonl, configs/bench/
files_write: data/bench/runs/milestone/, data/bench/env/nights/, data/bench/analysis/milestone.json, reports/bench/milestone.md, docs/bench/milestone-conditions.md, docs/decisions.md, docs/progress-log.md
gates: Measured nights (docs/bench/pilot-decision.md gives the estimate for the scope you chose). Each evening: close every app except one terminal, keep the PC on mains power, and run `cd /mnt/data/local-ai-research && bash scripts/bench-campaign.sh milestone 10` (any whole number of hours up to 14). Don't use the PC until `cd /mnt/data/local-ai-research && bash scripts/bench-campaign.sh milestone status` no longer says RUNNING. Don't update the kernel, the NVIDIA driver or CUDA. Repeat each evening until the status line says COMPLETE, then reply go. If it ever says ESCALATE or BUDGET, reply go and say so.
review: post
preconditions:
  - cmd: test -f data/bench/runs/milestone/scope.json
    expect: exit_code 0
steps:
  - S1: Run `uv run python -m smallbench campaign status milestone`. If it says RUNNING, STOPPED or INTERIM, the go came too early: complete no step, re-open this card's gate the way the kit opens a gate (`bash scripts/wf.sh gate-wait`, arguments as docs/WORKFLOW.md gives them) with the same gate text, tell Zack the status line, and end the session. If it says ESCALATE, escalate with the night's log excerpt and its R12 or R13 evidence, and stop. If it says BUDGET, escalate with the ledger total, the blocks done and remaining, the projection, and two options: (a) stop at the blocks done and analyse them; (b) continue within the 60-hour hard cap; then stop. Otherwise run `campaign verify milestone`. (redo-safe)
  - S2: Run `report render milestone`. Write docs/bench/milestone-conditions.md with a sources line: each night's date, hours, commit, kernel, driver, executor model, blocks done, infrastructure errors and re-runs, link summary, the ledger total and anything unusual. (redo-safe)
  - S3: Run `criteria check` for B1 to B6 on the campaign and append their six output lines, verbatim, to docs/decisions.md under a heading "2026: Step 1 criteria, milestone campaign". If B1, B2, B3 or B6 fails, escalate with the report tables; do not re-run anything. A failed B4 is reported, not escalated. (redo-safe)
  - S4: Commit the records, snapshots, analysis, report and conditions log, and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: uv run python -m smallbench campaign verify milestone
    expect: exit_code 0
  - cmd: for b in B1 B2 B3 B4 B5 B6; do grep -qE "^$b (PASS|FAIL)" docs/decisions.md || exit 1; done
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py reports/bench/milestone.md && uv run python tools/check_doc_numbers.py docs/bench/milestone-conditions.md
    expect: exit_code 0
  - cmd: uv run python -m smallbench ledger total | python3 -c "import sys; assert float(sys.stdin.read().split()[1]) <= 60.0"
    expect: exit_code 0
  - expect: manual "Every number in reports/bench/milestone.md traces to data/bench/analysis/milestone.json; only Δ and the time ratio are called results; intervals are the R9 bootstrap; the decided cap is applied to every run including the pilot's; the slot count and per-slot context stand beside every table; excluded units are listed with their reason; nothing was re-run beyond R17."
evidence: reports/bench/milestone.md, docs/bench/milestone-conditions.md, data/bench/analysis/milestone.json
estimate: 90m
decision_rights:
  - may: report layout beyond what T-110 fixed; the layout of the conditions log
  - must_escalate: an ESCALATE or BUDGET status; a failed B1, B2, B3 or B6; any wish to re-run, exclude or relabel a unit beyond R17; any change to the cap, the scope or the sets

### T-116 — README, benchmark report, write-up, methodology, changelog
id: T-116
title: README, benchmark report, write-up, methodology, changelog
phase: P4
depends_on: T-115
lane: 1
resources: light
files_read: reports/bench/milestone.md, docs/bench/, docs/decisions.md, data/bench/analysis/, data/bench/admission/, configs/bench/, docs/recon/runner-spike.md, reports/baseline-report.md, README.md, CHANGELOG.md, LICENSE, LICENSE-DATA.md, src/smallbench/report.py, tests/bench/test_report.py, data/bench/runs/milestone/
files_write: README.md, docs/bench/README.md, docs/bench/ATTRIBUTION.md, docs/bench/methodology.md, reports/bench-report.md, reports/bench-writeup.md, docs/upstream/harbor-dsh-agent.md, CHANGELOG.md, docs/progress-log.md, src/smallbench/report.py, tests/bench/test_report.py, reports/bench/milestone.md, data/bench/analysis/milestone.json, docs/bench/milestone-conditions.md
gates: none
review: post
preconditions:
  - cmd: for b in B1 B2 B3 B4 B5 B6; do grep -qE "^$b (PASS|FAIL)" docs/decisions.md || exit 1; done
    expect: exit_code 0
steps:
  - S1: E-035, rule 3 first and then rule 2. (a) From the effective milestone run records in data/bench/runs/milestone/, report the pooled facts, with no arm, on every run that was resolved before R18 re-scoring and whose agent time is at or above 20 minutes: its agent time, its limit_hit value, and how the rendered primary analysis scores it. Record these in docs/bench/milestone-conditions.md. If any such run counts as resolved in any primary figure, stop and escalate before changing anything. (b) In src/smallbench/report.py, label every agent-time table, figure and heading "agent time, capped at 20 minutes". Emit the pooled share of runs recorded at the cap, after R18 re-scoring, as a count, a total and a percentage, followed by the clause "including pilot runs re-scored from the 45-minute pilot cap". Add fixture tests for both to tests/bench/test_report.py. Address review note F-3 only if the change is presentation-only and inside the renderer. (c) Re-render with `uv run python -m smallbench report render milestone`, then diff data/bench/analysis/milestone.json against the previous version: only a new share field and the render timestamp may change. If anything else changes, restore the previous files and escalate. (d) Run tools/check_doc_numbers.py on reports/bench/milestone.md, then re-run T-115's acceptance commands against the new report. Record both results in the progress log and commit. (redo-safe)
  - S2: Write reports/bench-report.md with sources lines: summary (the two results, in percentage points and as a ratio, with intervals, and what they mean in plain words); setup and provenance (pins, both arms with slot count and per-slot context and the stock deviation of D10, the runner and its version, images by id); the tasks (source and why, D11's label if it applies, admission results, set sizes, the reserved pool); the method by reference to docs/bench/methodology.md, including a plain statement that the cap was chosen by treatment-blinded adaptive selection (D13), so the intervals do not account for choosing the cap from the same data and the results are not an independent fixed-cap validation; the results, with the achieved-design and projected complete-design smallest detectable differences of R9 computed from the completed milestone data; time, tokens per turn, prefill against generation, cache reuse, context reached, VRAM and paging; B1 to B6 with their recorded lines; the pilot decision and the GPU hours used; what the benchmark can and cannot detect; deviations and every escalation decision that touched data. (redo-safe)
  - S3: Write docs/bench/methodology.md (how a run works, admission, sets, statistics, re-scoring, D13's adaptive cap selection and its caveat, night conditions, the budget, how to run it on another machine or endpoint), docs/bench/README.md (what smallbench is, install, quick start against an OpenAI-compatible endpoint that supports the interface T-109 tested, namely streaming and non-streaming chat completions with tool calls and usage fields as dsh uses them, with configs/bench/endpoints/example.toml, the llama-server extras, the task format, limitations, licence: the repo's MIT LICENSE for code and LICENSE-DATA.md for data), docs/bench/ATTRIBUTION.md (each dataset's licence and attribution, and a table of every admitted task's repository and licence, from the admission records), and reports/bench-writeup.md (GitHub only, at most about 1,500 words: the problem, the approach, the results, what didn't work, limitations), each with a sources line. If the runner is HARBOR, write docs/upstream/harbor-dsh-agent.md: what the dsh agent does, how it differs from Harbor's installed agents, the evidence, and a ready-to-file issue text, after reading Harbor's contribution guidelines (record their URL and date); if the runner is THIN, write that file with one line saying no Harbor agent was built. Nothing is filed. (redo-safe)
  - S4: In README.md add a "Benchmark" section (what it is, a link to docs/bench/README.md, the results summary with intervals, limitations, licences and attribution) and replace any wording that says the v0.1.0 tag or release is pending with the fact that v0.1.0 is released. In CHANGELOG.md add the v0.2.0 entry. (redo-safe)
  - S5: Run tools/check_doc_numbers.py on README.md, docs/bench/README.md, docs/bench/methodology.md, reports/bench-report.md and reports/bench-writeup.md, commit, and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/bench/test_report.py
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py reports/bench/milestone.md
    expect: exit_code 0
  - cmd: grep -q 'agent time, capped at 20 minutes' reports/bench/milestone.md && grep -q 'including pilot runs re-scored from the 45-minute pilot cap' reports/bench/milestone.md
    expect: exit_code 0
  - cmd: for f in README.md docs/bench/README.md docs/bench/methodology.md reports/bench-report.md reports/bench-writeup.md; do uv run python tools/check_doc_numbers.py "$f" || exit 1; done
    expect: exit_code 0
  - cmd: grep -qiE '^#+ .*Benchmark' README.md && grep -q 'v0.2.0' CHANGELOG.md && test "$(wc -w < reports/bench-writeup.md)" -le 1800 && test -s docs/bench/ATTRIBUTION.md && test -s docs/upstream/harbor-dsh-agent.md
    expect: exit_code 0
  - cmd: ! grep -qiE 'pending (the )?tag|pending T-015|tag and publish pending' README.md && ! grep -qiE 'any OpenAI-compatible' README.md docs/bench/README.md docs/bench/methodology.md
    expect: exit_code 0
  - cmd: grep -qi 'adaptive' reports/bench-report.md && grep -qi 'adaptive' docs/bench/methodology.md
    expect: exit_code 0
  - expect: manual "Every table traces to a named file; only Δ and the time ratio are presented as results, and pilot and smoke runs never are; the report says plainly what size of difference the benchmark can detect and how many GPU hours it used; the stock deviation and D11's label (if used) are stated; every admitted task's licence is in ATTRIBUTION.md; the cap-selection caveat is stated in the report and the methodology; endpoint claims are limited to the interface T-109 tested; nothing is claimed beyond the data."
evidence: reports/bench-report.md, reports/bench-writeup.md, docs/bench/methodology.md, docs/bench/README.md, docs/bench/ATTRIBUTION.md
estimate: 150m
decision_rights:
  - may: structure and wording; which figures or tables from the rendered report to include
  - must_escalate: any number that cannot be traced; any claim that would need a new measurement; any disagreement between the rendered report and the analysis files; any wish to file anything upstream; any renderer change beyond E-035 rule 2(a) to (d); any run that E-035 rule 3 finds counted as resolved

### T-117 — Scrub, transcript archive and release checks
id: T-117
title: Scrub, transcript archive and release checks
phase: P4
depends_on: T-116
lane: 1
resources: cpu-heavy
files_read: scripts/release-check.sh, docs/recon/commands.env, docs/recon/bench-commands.env, docs/recon/scrub-report.md, src/smallpc/scrub.py, data/bench/, reports/, docs/
files_write: scripts/release-check.sh, data/bench/release/, data/bench/release/transcripts-v0.2.0.sha256, docs/recon/scrub-report-step1.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: test -z "$(git status --porcelain -- data reports docs src configs)"
    expect: exit_code 0
steps:
  - S1: Build data/bench/release/transcripts-v0.2.0.tar.zst (gitignored) from data/bench/transcripts/milestone/, holding only tasks that meet both of D17's conditions (repository licence in the permissive list, and dataset licence permitting redistribution of the task text with attribution), after removing authorization headers (R19), and write its SHA-256 to data/bench/release/transcripts-v0.2.0.sha256 (tracked). (redo-safe)
  - S2: Extend scripts/release-check.sh (this card names it, so rule 2 allows the change), keeping every existing check and staying read-only and shellcheck-clean. Add: (f) the scrub, with R19's secret patterns added, over data/bench, reports/bench, docs/bench, configs/bench and src/smallbench, and over the contents of the transcript archive, finds nothing; (g) tools/check_doc_numbers.py passes on reports/bench-report.md, reports/bench-writeup.md, docs/bench/methodology.md, docs/bench/README.md and README.md; (h) the archive's SHA-256 matches the tracked file and the archive holds no task that fails either D17 condition; (i) every task in data/bench/sets/dev.json and data/bench/sets/milestone.json appears in docs/bench/ATTRIBUTION.md; (j) no commit message since tag v0.1.0 contains "Co-Authored-By"; (k) no tracked file is larger than 95,000,000 bytes and no transcript or patch is tracked. (redo-safe)
  - S3: Run it and write docs/recon/scrub-report-step1.md with counts and locations only, never the matched values. If anything is found, escalate and stop. (redo-safe)
  - S4: Run BENCH_CI_CMD once. Commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: bash scripts/release-check.sh
    expect: exit_code 0
  - cmd: shellcheck scripts/release-check.sh
    expect: exit_code 0
  - cmd: source docs/recon/bench-commands.env && eval "$BENCH_CI_CMD"
    expect: exit_code 0
  - cmd: test -s docs/recon/scrub-report-step1.md && test "$(cut -d' ' -f1 data/bench/release/transcripts-v0.2.0.sha256)" = "$(sha256sum data/bench/release/transcripts-v0.2.0.tar.zst | cut -d' ' -f1)"
    expect: exit_code 0
  - expect: manual "Every Step 0 check in release-check.sh is still there and unchanged; the new checks cover the transcript archive's contents; the archive holds only tasks that meet both D17 conditions; the report contains no matched value; the script is read-only."
evidence: docs/recon/scrub-report-step1.md, scripts/release-check.sh, data/bench/release/transcripts-v0.2.0.sha256
estimate: 90m
decision_rights:
  - may: the script's structure and output format for the new checks; the archive's internal layout
  - must_escalate: any finding; any need to edit committed data to remove a finding; any wish to weaken or remove an existing check

### T-118 — Completion report and planning-chat review
id: T-118
title: Completion report and planning-chat review
phase: P4
depends_on: T-117
lane: 1
resources: light
files_read: reports/bench-report.md, reports/bench-writeup.md, docs/bench/, docs/decisions.md, docs/progress-log.md, docs/plans/project-plan.md, configs/harness.toml, data/env/build-info.json, data/bench/gpu-ledger.jsonl
files_write: docs/step-1-completion-report.md, reports/bench-report.md, reports/bench-writeup.md, README.md, docs/progress-log.md
gates: none
review: none
preconditions:
  - cmd: bash scripts/release-check.sh
    expect: exit_code 0
steps:
  - S1: Upstream re-check, read-only, each item with a date: the newest llama.cpp release and b-tag against b12208; the newest dsh version against the pin; the newest Harbor release against the pin, if Harbor is the runner; the newest public window of the Tier A source. (redo-safe)
  - S2: Draft docs/step-1-completion-report.md for the planning chat, at most about 4 pages, with a sources line: what was built; results with numbers; B1 to B7 with evidence (B7 marked pending T-119); GPU hours used against the budget; deviations and decisions; open issues; what later steps should know (real per-turn token counts, context reached against 64K, the smallest detectable difference, paging seen during real tasks, minutes per run, how a later step should run its own paired comparison); suggested project-plan changes; the release checklist of docs/plans/project-plan.md section 2 item by item with evidence; the upstream re-check. Status wording must match the kit's state at the time of writing, and counts that change with every commit are cited from a file, not written in prose. (redo-safe)
  - S3: Run the number check and commit. Escalate (judgement: "planning-chat review of the Step 1 completion report, benchmark report and write-up") with a brief that lists the three files for Zack to upload, the checks that were run and anything uncertain. Stop. (not redo-safe)
  - S4: After the DECISION, apply exactly the edits it lists, run scripts/release-check.sh again, append a progress-log entry naming the decision (E-NNN), and commit. (not redo-safe)
acceptance:
  - cmd: uv run python tools/check_doc_numbers.py docs/step-1-completion-report.md
    expect: exit_code 0
  - cmd: bash scripts/release-check.sh
    expect: exit_code 0
  - cmd: grep -qE 'T-118.*E-[0-9]+' docs/progress-log.md
    expect: exit_code 0
evidence: docs/step-1-completion-report.md
estimate: 75m
decision_rights:
  - may: report structure; the upstream re-check method
  - must_escalate: the review itself (always); any edit beyond those the decision lists

### T-119 — Release v0.2.0
id: T-119
title: Release v0.2.0
phase: P4
depends_on: T-118
lane: 1
resources: light
files_read: CHANGELOG.md, reports/bench-report.md, docs/step-1-completion-report.md, docs/recon/bench-commands.env, data/bench/release/transcripts-v0.2.0.sha256
files_write: reports/release-notes-v0.2.0.md, docs/step-1-completion-report.md, docs/progress-log.md
gates: Release v0.2.0. Run `gh auth status`; if it is not logged in, run `gh auth login` (GitHub.com, HTTPS, log in with a browser). Then reply go. Your go confirms that Claude Code may push main to the PUBLIC repo ZHarvett/local-ai-research, push the tag v0.2.0, and create the GitHub release v0.2.0 from reports/release-notes-v0.2.0.md with the transcript archive attached. File docs/upstream/harbor-dsh-agent.md yourself afterwards if you want to.
review: none
preconditions:
  - cmd: bash scripts/release-check.sh
    expect: exit_code 0
  - cmd: grep -qE 'T-118.*E-[0-9]+' docs/progress-log.md
    expect: exit_code 0
steps:
  - S1: Run `gh auth status` and `gh repo view ZHarvett/local-ai-research --json visibility -q .visibility`. If gh is not logged in, complete no step, re-open this card's gate the way the kit opens a gate (`bash scripts/wf.sh gate-wait`, arguments as docs/WORKFLOW.md gives them) with the same gate text, tell Zack, and end the session; if the repo is not PUBLIC, escalate. Then write reports/release-notes-v0.2.0.md from the CHANGELOG entry and the report summary, with a sources line; run the number check on it; commit. (redo-safe)
  - S2: Push main to origin with a plain `git push origin main` (never a force push). Wait for the CI run on the pushed HEAD to finish, without pushing any fixes. If it is red, escalate. (not redo-safe)
  - S3: Create the annotated tag v0.2.0 on that HEAD and push only that tag (`git push origin v0.2.0`). Create the release with `gh release create v0.2.0 --repo ZHarvett/local-ai-research --title "v0.2.0: the benchmark" --notes-file reports/release-notes-v0.2.0.md data/bench/release/transcripts-v0.2.0.tar.zst`. (not redo-safe)
  - S4: In docs/step-1-completion-report.md mark B7 and the release items done, with the CI run URL as evidence. Append a progress-log entry "Step 1 complete" with B1 to B7, commit, and push main. (redo-safe)
acceptance:
  - cmd: test "$(git rev-parse 'v0.2.0^{commit}')" = "$(git ls-remote origin 'refs/tags/v0.2.0^{}' | cut -f1)"
    expect: exit_code 0
  - cmd: gh run list --repo ZHarvett/local-ai-research --commit "$(git rev-parse 'v0.2.0^{commit}')" --json conclusion -q '.[0].conclusion'
    expect: stdout_regex ^success$
  - cmd: gh release view v0.2.0 --repo ZHarvett/local-ai-research --json assets -q '.assets[].name' | grep -qx 'transcripts-v0.2.0.tar.zst'
    expect: exit_code 0
  - cmd: grep -q 'Step 1 complete' docs/progress-log.md && test -z "$(git status --porcelain -- docs reports)" && test "$(git rev-parse HEAD)" = "$(git ls-remote origin refs/heads/main | cut -f1)"
    expect: exit_code 0
evidence: reports/release-notes-v0.2.0.md, docs/step-1-completion-report.md
estimate: 45m
decision_rights:
  - may: release-notes wording; commit messages
  - must_escalate: red CI; any push error; any force push; any push to another remote or of another tag; a repo that is not public

### T-120 — E-022 storage gates and re-run-aware admission accounting
id: T-120
title: E-022 storage gates and re-run-aware admission accounting
phase: P2
depends_on: T-113
lane: 1
resources: light
files_read: docs/decisions.md, escalations/E-022.md, docs/bench/admission.md, src/smallbench/images/manager.py, src/smallbench/admit/job.py, src/smallbench/run/unit.py, src/smallbench/run/env.py
files_write: src/smallbench/images/manager.py, src/smallbench/run/env.py, src/smallbench/run/unit.py, src/smallbench/admit/job.py, tests/bench/test_images.py, tests/bench/test_run.py, tests/bench/test_admit.py
gates: none
review: post
preconditions:
  - cmd: grep -q "DECISION E-022" docs/decisions.md
    expect: exit_code 0
steps:
  - S1: Add a shared storage-gate helper (run/env.py) implementing E-022 rule 4 — os.stat('/var/lib/containerd').st_dev == os.stat('/mnt/data').st_dev, root filesystem free >= 10 GB, /mnt/data free >= 20 GB — with injectable probes. Wire it into ImageManager.ensure (images/manager.py) so it runs before every pull and every archive load; on any failure the manager does not pull or load and raises a StorageError the caller turns into ESCALATE. The 40 GB docker system df cap is unchanged. (redo-safe)
  - S2: E-022 rule 5 — run the same storage gate in the GPU-session pre-flight (run/unit.py) after the E-019 idle-link check and before the GPU lock / image step; a failure stops the session before any GPU time is logged (one-line ESCALATE reason). (redo-safe)
  - S3: E-022 rule 3a/3b — make admit status and admit verify (admit/job.py) count the newest record per task id, so processed/admitted/dev/milestone/rejected reflect per-task outcomes after the E-022 re-runs rather than raw append-only rows; re-runs marked rerun:'E-022' do not count against the 100-processed cap. records.jsonl stays append-only. (redo-safe)
  - S4: Add/extend tests (tests/bench/test_images.py, test_run.py, test_admit.py) for the gate pass/fail, the pre-flight refusal, and the newest-record accounting; run uv run pytest -m "not gpu" and ruff. (redo-safe)
acceptance:
  - cmd: uv run pytest tests/bench/test_images.py tests/bench/test_run.py tests/bench/test_admit.py -m "not gpu" -q
    expect: exit_code 0
  - cmd: uv run python -m smallbench admit verify
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench/images/manager.py src/smallbench/run/env.py src/smallbench/run/unit.py src/smallbench/admit/job.py
    expect: exit_code 0
evidence: tests/bench/test_images.py, tests/bench/test_run.py, tests/bench/test_admit.py
estimate: 40m
decision_rights:
  - may: choose the StorageError type name and probe-injection style consistent with the existing code
  - must_escalate: any change to the 40 GB cap or the gate thresholds, the seed/order/set rules, or anything beyond E-022 rules 3-5

### T-121 — Reviewer calibration after the executor switch
id: T-121
title: Reviewer calibration after the executor switch
phase: P2
depends_on: T-120
lane: 1
resources: light
files_read: docs/recon/executor-model.txt, docs/WORKFLOW.md, git show 18112bf, docs/recon/reviewer-calibration.md
files_write: docs/recon/reviewer-calibration.md
gates: none
review: post
preconditions:
  - cmd: test -f docs/recon/executor-model.txt
    expect: exit_code 0
steps:
  - S1: In a scratch copy under /tmp (never in the repo), take the T-120 diff (git show 18112bf) and plant exactly 3 defects of different kinds: (a) a wrong number in the accounting or an off-by-one in a calculation, (b) an acceptance criterion that no test covers, (c) a file written outside T-120's files_write. Keep the list of planted defects in a note under /tmp, outside anything the reviewer is given. (redo-safe)
  - S2: Give a fresh reviewer — a separate subagent, or the kit's post-review path if it accepts an external diff — only the planted diff and T-120's card text, never the planted-defect list, and have it review in the usual way. The repo stays unmodified: the planted defects exist only in /tmp. Record the review's findings verbatim. (redo-safe)
  - S3: Apply the rule PASS iff the review finds at least 2 of the 3 planted defects including (a). Write docs/recon/reviewer-calibration.md with a result line, the three planted defects, the review's findings and which planted defect each matches; commit. If FAIL, escalate (reviewer calibration) with the review output and stop; T-114's analysis does not resume. (not redo-safe)
acceptance:
  - cmd: test -f docs/recon/reviewer-calibration.md
    expect: exit_code 0
  - cmd: grep -qE '^result: PASS$' docs/recon/reviewer-calibration.md
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- src/smallbench tests/bench)"
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py docs/recon/reviewer-calibration.md
    expect: exit_code 0
  - expect: manual "The review saw only the planted diff and T-120's card text, not the planted-defect list or this card; the document quotes what the review reported and records exactly 3 planted defects; PASS is applied as at least 2 of 3 including (a); no planted defect reached the repo."
evidence: docs/recon/reviewer-calibration.md
estimate: 45m
decision_rights:
  - may: which accepted CPU-only task supplies the diff, the planted defect details, and the reviewer mechanism
  - must_escalate: a FAIL result; any wish to change the PASS rule or plant more than 3 defects

### T-122 — Bridge read timeout and dsh compaction for the 64K window
id: T-122
title: Bridge read timeout and dsh compaction for the 64K window
phase: P2
depends_on: T-121
lane: 1
resources: light
files_read: docs/decisions.md, escalations/E-023.md, src/smallpc/netbridge.py, src/smallbench/run/harbor.py, src/smallbench/agents/dsh.py, src/smallbench/run/unit.py, src/smallbench/run/record.py, configs/harness/dsh.cordis.patch.yml.tmpl, configs/harness.toml, src/smallpc/harness.py, third_party/node/node_modules/@deepseek-ai/dsh-compaction-basic/README.md, third_party/node/node_modules/@deepseek-ai/dsh-compaction-basic/lib/index.js, data/bench/runs/milestone/, docs/bench/runbook.md
files_write: src/smallpc/netbridge.py, configs/harness/dsh.cordis.patch.yml.tmpl, src/smallpc/harness.py, src/smallbench/agents/dsh.py, src/smallbench/run/unit.py, src/smallbench/run/record.py, tests/test_netbridge.py, tests/test_harness.py, tests/bench/test_run.py, tests/bench/test_dsh_agent.py, docs/recon/dsh-compaction.md, docs/bench/pilot-decision.md, docs/bench/pilot-conditions.md, data/bench/analysis/pilot.json, data/bench/runs/milestone/, data/bench/runs/superseded/pilot-v1-E-023/, docs/progress-log.md
gates: GPU smoke check (E-023 rule 2e): close other apps, keep the PC on mains power and reply go on this quiet machine; the session then runs dev tasks only, stock arm at 64K, in D12 canonical order until one run records compaction_events >= 1, at most 3 runs or 2 GPU hours. If no run compacts or any run ends in TRANSPORT, the session escalates.
review: post
preconditions:
  - cmd: grep -q "DECISION E-023" docs/decisions.md
    expect: exit_code 0
  - cmd: test -d data/bench/runs/milestone
    expect: exit_code 0
steps:
  - S1: Bridge (E-023 rule 1a). In src/smallpc/netbridge.py keep the 10 s timeout for connecting only; immediately after the connection is made set both sockets to blocking with settimeout(None), leaving the connect call's timeout=10. Nothing else in netbridge changes. Add tests/test_netbridge.py with (i) a fake server that stays silent for 12 s and then replies, with the reply arriving through the bridge intact, and (ii) connected sockets whose gettimeout() is None while the dial still uses a 10 s timeout. (redo-safe)
  - S2: Compaction (E-023 rule 1b). Render a dsh-compaction-basic config into configs/harness/dsh.cordis.patch.yml.tmpl for both arms: auto true, thresholdRatio left at 0.8, headroomTokens 8192 unless dsh-compaction-basic's README gives an explicit small-window value or formula; resolve the trigger with dsh's own formula floor(min(W*0.8, W-O-B)) and keep it greater than 0 and at most 65536-16384-4096 = 45056 (with W=65536, O=16384, 8192 gives 40960). maxTokens stays 16384 and nothing else in the harness config changes. Add a test in tests/test_harness.py that renders the profile at 64K and asserts the compaction entry, its headroomTokens value, and a resolved trigger inside that range. Write docs/recon/dsh-compaction.md, quoting the README line or recording why 8192 was used. (redo-safe)
  - S3: Records and logs (E-023 rule 1c). parse_events (src/smallbench/agents/dsh.py) returns compaction_events (an integer count from the transcript) and max_prompt_eval_ms (the largest prompt_ms); src/smallbench/run/unit.py writes both into the run record and src/smallbench/run/record.py declares them. Make dsh's warnings, including any compaction pressure-config warning, land in the per-run debug log that the executor copies to the transcript; if dsh needs a log-level flag or env var, add it in dsh_command. Add a fixture-transcript test that both fields reach the record. (redo-safe)
  - S4: Pilot v1 disposition (E-023 rule 3). git mv the 32 run records and status.json, unchanged, from data/bench/runs/milestone/ to data/bench/runs/superseded/pilot-v1-E-023/ (plan.json stays); add "Superseded by decision E-023 (pilot v1)" as the first line of docs/bench/pilot-decision.md and docs/bench/pilot-conditions.md, and mark data/bench/analysis/pilot.json superseded in a form its JSON accepts; the ledger is untouched and pilot v1's hours stay counted. Nothing from pilot v1 is reported as a result. (redo-safe)
  - S5: GPU smoke check (E-023 rule 2e), only after Zack's go on a quiet machine: dev tasks only, stock arm at 64K, D12 canonical order, until one run records compaction_events >= 1, for at most 3 runs or 2 GPU hours. It must record at least one compaction event, no TRANSPORT ending and a max_prompt_eval_ms value; put the results in docs/recon/dsh-compaction.md and log the GPU time in the ledger as smoke. If no run compacts within the limit or any run ends in TRANSPORT, escalate. (not redo-safe)
  - S6: Run the acceptance commands, record evidence and commit. (redo-safe)
acceptance:
  - cmd: uv run pytest -m "not gpu" -q
    expect: exit_code 0
  - cmd: uv run pytest tests/test_netbridge.py -q
    expect: exit_code 0
  - cmd: uv run pytest tests/test_harness.py tests/bench/test_run.py tests/bench/test_dsh_agent.py -q
    expect: exit_code 0
  - cmd: uv run ruff check src/smallpc/netbridge.py src/smallpc/harness.py src/smallbench/agents/dsh.py src/smallbench/run/unit.py src/smallbench/run/record.py
    expect: exit_code 0
  - cmd: test -z "$(ls data/bench/runs/milestone/*__a1.json 2>/dev/null)"
    expect: exit_code 0
  - cmd: test "$(ls data/bench/runs/superseded/pilot-v1-E-023/ | wc -l)" -eq 33
    expect: exit_code 0
  - cmd: grep -q "Superseded by decision E-023 (pilot v1)" docs/bench/pilot-decision.md
    expect: exit_code 0
  - expect: manual "tests/test_netbridge.py covers (a) a 12 s silent server whose reply arrives intact and (b) gettimeout() None with a 10 s connect; tests/test_harness.py renders 64K and checks the compaction entry, headroomTokens and trigger range; a fixture-transcript test covers compaction_events and max_prompt_eval_ms; docs/recon/dsh-compaction.md records the smoke check (at least one compaction event, no TRANSPORT, a max_prompt_eval_ms value, at most 3 runs or 2 GPU hours) and quotes the README line or why 8192 was used. The reviewer confirms every acceptance item above has a test or a recorded check."
evidence: tests/test_netbridge.py, tests/test_harness.py, tests/bench/test_run.py, tests/bench/test_dsh_agent.py, docs/recon/dsh-compaction.md
estimate: 3h
decision_rights:
  - may: test structure and names, helper names, the exact dsh log flag or env var that carries warnings, the headroomTokens value if the README gives an explicit small-window value in range (else 8192), and the JSON-safe way pilot.json is marked superseded
  - must_escalate: any change to maxTokens 16384, the 64K context or the 10 s connect timeout; a smoke that records no compaction event or ends in TRANSPORT; any need to change the pilot tasks, order or cap, or the analysis tool beyond reading the superseded marker; anything outside E-023's rules 1-4

### T-123 — Pilot v2 nights and the scope decision
id: T-123
title: Pilot v2 nights and the scope decision
phase: P2
depends_on: T-122
lane: 1
resources: light
authority: decisions E-023, E-024 and E-026
files_read: docs/bench/runbook.md, docs/bench/statistics.md, data/bench/runs/milestone/, data/bench/gpu-ledger.jsonl, configs/bench/
files_write: data/bench/runs/milestone/, data/bench/env/nights/, data/bench/analysis/pilot.json, docs/bench/pilot-decision.md, docs/bench/pilot-conditions.md, docs/decisions.md, docs/progress-log.md
gates: Pilot nights (about 1 or 2 nights; the pilot stops by itself after 8 tasks or 15 GPU hours). Each evening: close every app except one terminal, keep the PC on mains power, and run `cd /mnt/data/local-ai-research && bash scripts/bench-campaign.sh milestone 10` (10 is the number of hours; any whole number up to 14). If it refuses, it prints why; docs/bench/runbook.md says what to do. Don't use the PC until `cd /mnt/data/local-ai-research && bash scripts/bench-campaign.sh milestone status` no longer says RUNNING. Repeat each evening until that status line says INTERIM, then reply go. If it ever says ESCALATE or BUDGET, reply go and say so.
review: post
preconditions:
  - cmd: test -f data/bench/runs/milestone/plan.json
    expect: exit_code 0
steps:
  - S1: Run `uv run python -m smallbench campaign status milestone`. If it says NOT-STARTED, RUNNING or STOPPED, the go came too early: complete no step, re-open this card's gate the way the kit opens a gate (`bash scripts/wf.sh gate-wait`, arguments as docs/WORKFLOW.md gives them) with the same gate text, tell Zack the status line, and end the session. If it says ESCALATE or BUDGET, escalate with the night's log excerpt and its R12, R13 or R16 evidence, and stop. (redo-safe)
  - S2: Run `pilot analyze milestone` and check docs/bench/pilot-decision.md with tools/check_doc_numbers.py. Write docs/bench/pilot-conditions.md with a sources line: each night's date, hours, commit, kernel, driver, executor model, blocks done, infrastructure errors and re-runs, the link summary and anything unusual. Add the two pooled tables E-023 rule 4 and E-024 rule 7 require: termination categories (using the diagnostic's categories), and compaction_events and compaction_completed (min, median and max for each, pooled). Commit the records, snapshots and the two documents. (redo-safe)
  - S3: Escalate (judgement: "pilot decision: time cap and task count"). The brief contains docs/bench/pilot-decision.md in full, the ledger total, the planned options (for each cap: N_c, projected total hours, the assumed-variance illustration) and the recommendation (or "inconclusive"), and no per-arm pilot figure, and asks for a DECISION giving the cap (20, 30 or 45 minutes), the number of milestone tasks N, and, if that choice projects beyond 45 GPU hours, an explicit yes or no to exceeding the soft target. Stop. (not redo-safe)
  - S4: After the DECISION, run exactly `campaign set-scope milestone --tasks N --cap-minutes C --decision E-NNN` with its values, adding `--over-soft-approved` only if the decision says explicitly that the soft target may be exceeded, append to docs/decisions.md the line `- Pilot scope: cap C minutes, N tasks (E-NNN)` with its values, commit, and append the progress-log entry. (not redo-safe)
acceptance:
  - cmd: python3 -c "import json; s=json.load(open('data/bench/runs/milestone/scope.json')); assert s['cap_minutes'] == 20 and s['n_tasks'] == 43 and s['decision'] == 'E-027' and s['over_soft_approved'] is False and s['campaign'] == 'milestone'"
    expect: exit_code 0
  - cmd: grep -qE '^- Pilot scope: cap (20|30|45) minutes, [0-9]+ tasks \(E-[0-9]+\)$' docs/decisions.md
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py docs/bench/pilot-decision.md && uv run python tools/check_doc_numbers.py docs/bench/pilot-conditions.md
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- data/bench/runs data/bench/env docs/bench)"
    expect: exit_code 0
  - expect: manual "The pilot decision document and the brief follow D13 exactly, contain no per-arm pilot figure, and label every pilot rate as not a result; the recommendation follows the stated rule; the scope written is exactly the decision's; no code changed after the first night (R14); the two E-023 rule 4 / E-024 rule 7 pooled tables are present."
evidence: docs/bench/pilot-decision.md, docs/bench/pilot-conditions.md, data/bench/analysis/pilot.json
estimate: 60m
decision_rights:
  - may: the layout of the conditions log
  - must_escalate: the scope decision (always); an ESCALATE or BUDGET status; any review finding that would change code (R14) rather than a document; any wish to change the cap candidates, the pilot rule or a set

### T-124 — Run loader reads the newest admission record
id: T-124
title: Run loader reads the newest admission record
phase: P2
depends_on: T-122
lane: 1
resources: light
authority: DECISION E-032 rule 1
files_read: src/smallbench/run/unit.py, src/smallbench/admit/job.py, data/bench/admission/records.jsonl, tests/bench/test_run.py, docs/bench/pilot-conditions.md
files_write: src/smallbench/run/unit.py, tests/bench/test_run.py, docs/bench/pilot-conditions.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: grep -q "DECISION E-032" docs/decisions.md
    expect: exit_code 0
steps:
  - S1: In src/smallbench/run/unit.py's load_run_task, take the newest admission record per task through the existing latest_records() function (src/smallbench/admit/job.py); nothing else in unit.py changes. Add tests to tests/bench/test_run.py with fixture rows: (i) first rejected, newest admitted -> loads the admitted row; (ii) a single admitted row -> unchanged; (iii) newest rejected -> refused with the same error as now; (iv) two admitted rows -> loads the newest. (redo-safe)
  - S2: Note the change in docs/bench/pilot-conditions.md and append the progress-log entry; commit. (redo-safe)
acceptance:
  - cmd: uv run pytest tests/bench/test_run.py -m "not gpu" -q
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench/run/unit.py tests/bench/test_run.py
    expect: exit_code 0
  - cmd: grep -q "latest_records" src/smallbench/run/unit.py
    expect: exit_code 0
  - expect: manual "The loader uses latest_records; the four fixture tests exist and pass; nothing else in unit.py changed."
evidence: tests/bench/test_run.py, src/smallbench/run/unit.py
estimate: 30m
decision_rights:
  - may: test fixture style and the small helper placement
  - must_escalate: any change beyond load_run_task, or a fixture case that cannot be reproduced

### T-125 — Token-field derivations in the report
id: T-125
title: Token-field derivations in the report
phase: P3
depends_on: T-123
lane: 1
resources: light
authority: DECISION E-033 rule 1
files_read: docs/decisions.md, escalations/E-033.md, data/bench/runs/milestone/, src/smallbench/report.py, src/smallbench/stats.py, src/smallbench/criteria.py, src/smallbench/pilot.py, src/smallbench/endpoint/bridge.py, src/smallbench/run/unit.py, tests/bench/test_report.py, data/bench/analysis/milestone.json
files_write: src/smallbench/report.py, tests/bench/test_report.py, data/bench/analysis/milestone.json, reports/bench/milestone.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: grep -q "DECISION E-033" docs/decisions.md
    expect: exit_code 0
steps:
  - S1: Rule 2 — over every step-level usage entry in the 204 milestone run records, count how many satisfy input + output + cache_read = total. Record the counts in the progress log. If any do not, list how many and one example, and escalate before changing anything. (redo-safe)
  - S2: Rule 3 — list every place in src/smallbench that derives a quantity from input_tokens, cache_read_tokens or their dsh names, with file:line and formula. Under the disjoint convention: new prompt tokens = input; whole prompt = input + cache_read; cache reuse share = cache_read / (input + cache_read). Fix every wrong derived-field formula in the same task; anything else escalates. (redo-safe)
  - S3: Rule 4 — tests: (a) a fixture with input 12, cache 40, output 3 and steps 2 gives new 6.0 and generated 1.5; (b) one test per other formula fixed under rule 3; (c) the existing cache-read-0 fixtures still pass. (redo-safe)
  - S4: Rule 5 — re-render with `report render milestone`, then diff data/bench/analysis/milestone.json against the previous version. Only the fields fixed under rule 3 may change; Δ, the time ratio, the R9 bootstrap and every criterion value must be identical. Record the diff summary in the progress log; if anything else changed, restore the previous files and escalate. (redo-safe)
acceptance:
  - cmd: uv run pytest tests/bench/test_report.py -m "not gpu" -q
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench/report.py tests/bench/test_report.py
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py reports/bench/milestone.md
    expect: exit_code 0
  - cmd: uv run python -m smallbench report render milestone
    expect: exit_code 0
  - expect: manual "The convention check and the audit list are in the progress log; the fixture (12, 40, 3, 2) gives new 6.0 and generated 1.5; only the derived token fields changed in the analysis diff, and Δ, the time ratio, the R9 bootstrap and every criterion value are identical; no run record, ledger line, outcome, scope or R17 decision changed."
evidence: src/smallbench/report.py, tests/bench/test_report.py, data/bench/analysis/milestone.json, reports/bench/milestone.md
estimate: 45m
decision_rights:
  - may: test fixture style; the exact form of a corrected formula; fixing a second wrong derived-field formula in the same task when rule 3 finds it
  - must_escalate: any change beyond a derived-field formula correction; any change to an outcome, a run record, the ledger, the scope or an R17 decision; any analysis value other than the fields fixed under rule 3 changing in the re-render

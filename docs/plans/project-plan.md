# Local AI on a Small PC: Project Plan

*Last updated: 8 December 2026 (Step 0 released as v0.1.0; Step 1 released as v0.2.0; Step 2 planned as PLAN.md v3.4, release v0.3.0). Companion docs in this Project: the Step 2 plan (`PLAN.md` v3.4, as imported into the repo, with a copy in this Project), `claude/step-2-research.md` (the research behind it), `claude/step-1-closeout.md` (what Step 1 did and decided), `claude/step-2-start.md` (how Step 2 was planned), `claude/workflow-guide.md` (how the planning chat, Claude Code and the kit work together), `step-0-closeout.md` and `step-0-completion-report.md`.*

## 1. Goal

Make local agentic coding fast and capable on an ordinary gaming PC, and release the tools as open source. The work should be useful to other people with 12–16 GB GPUs, contribute to upstream projects (llama.cpp, DeepSeek Harness and others), and produce measured results suitable for a portfolio.

**Success means** a clear before/after result on our coding benchmark (Step 1). Compared with a stock local setup, the finished system should complete more coding tasks, in less wall-clock time, at whatever context size proves best on this hardware. Every claim in this project is backed by measurements, not impressions.

## 2. Releasing as we go

Every main deliverable is released publicly, on its own, as soon as it is finished and measured, rather than waiting for the whole project. Each release meets a high standard:

- **Standalone and usable:** its own repository (or an upstream pull request, for engine work), with a clear install path, a permissive open-source license, and a tagged, versioned release with a changelog.
- **Well documented:** a README explaining the problem it solves, how it works, how to install, configure and use it, and its known limitations.
- **Backed by evidence:** results from the Step 1 benchmark, with confidence intervals, plus the exact hardware, configuration, commands and raw data needed to reproduce them. Nothing is claimed that hasn't been measured.
- **Tested:** automated tests (and continuous integration where practical) that pass before every release.
- **Written up:** a public write-up (post and/or video) covering the problem, the approach, the results, and what didn't work.
- **Good upstream citizenship:** contributions to llama.cpp, dsh and other projects follow each project's contribution guidelines, start from an issue or discussion where appropriate, and include benchmark evidence.

Exceptions: personal-repo tasks stay private; the benchmark's locked test set is held back by rule rather than kept secret (its task ids are public in the source datasets), so it is never used during development; and routing traces are published only from public tasks. A step isn't finished until its release is out.

## 3. Starting point

### Hardware

RTX 5060 Ti 16 GB, Ryzen 7 9700X (8 cores / 16 threads, Zen 5, AVX-512), 32 GB DDR5-6000 with EXPO enabled, CachyOS Linux.

- **PCIe link.** Negotiated Gen4 x8. It drops to Gen1 at idle, which is normal. Twice the link trained at Gen3 x8 for a whole boot (Step 0 run 1; Step 1 on 24 Nov). The fix both times was a cold power-off and a reseat, plus forcing the GPU slot to Gen4 in the BIOS (not Auto), as in E-019. Every GPU session now checks the link at idle (max must read "4, 8") and samples it under load.
- **Kernel, driver and CUDA.** These are frozen during each measurement step and recorded:
  - Step 0's Stage 3 ran on kernel 7.3.1-1-cachyos with driver 615.78.08; its re-measurement (run 2) ran on 7.3.4-1-cachyos with 620.70.06;
  - Step 1 ran on 7.3.6-1-cachyos with driver 620.73.04 (CUDA toolkit 13.4, driver CUDA 13.5).
  - The freeze ended with the v0.2.0 release. Zack updates the system once more before Step 2's recon card (T-202), which records the versions; they then stay frozen until the v0.3.0 release.
- **Storage.**
  - **256 GB NVMe at /mnt/data.** Holds the repo, the model, data, Docker's data root /mnt/data/docker, and containerd's image store /mnt/data/containerd. Docker 29 keeps image content in containerd's store, so /var/lib/containerd is bind-mounted from /mnt/data/containerd by an fstab line (E-022). Docker's working use is capped at 40 GB.
  - **OS NVMe (500 GB).** An 80 GB root partition plus /home.
  - **500 GB SATA HDD at /mnt/hdd.** Holds the compressed image archive (about 93 GB for Step 1's 64 images) and is the place for archived models. It has recorded SMART history (reallocated sectors), so it is only ever a cache of re-creatable files.
  - Free space at the end of Step 1 was about 113 GB on /mnt/data and about 348 GB on the HDD. That is enough for the foreseeable project, provided only the models in use stay on /mnt/data. In Step 2, Ornith's GGUF moves to the HDD once both of Step 2's gates have passed.
- **Swap.** zram with swappiness 150, so the kernel swaps cold llama-server pages even with RAM free. In Step 1, stock (with llama-server's default `--cache-ram 8192`) grew swap about 7 times as much as tuned.

### Model under test from Step 2: Qwen4-35B-A3B

Zack switched the model under test to Qwen4-35B-A3B for Step 2 (decision point 1), on his judgement and without a head-to-head; no public benchmark compares it with Ornith. The figures below are published figures or Zack's estimates, re-checked by Step 2's cards before use; none is measured on this PC yet.

- **Quant:** Unsloth's UD-Q4_K_XL GGUF (about 36 GB in two files), chosen for its published mean KLD of 0.0375, against 0.0586 for bartowski's Q4_K_M (the fallback). Zack's estimate of its resident memory is about 24.7 GB, which fits 16 GB of VRAM plus 32 GB of RAM.
- **MTP head:** built into the GGUF. Unsloth updated it on 7 December 2026 (its figures: about 1.51× speed-up, up from 1.31×; a separate Q8_0 head about 1.63×, on a B200). Step 2 uses a head only if a tensor comparison against Qwen's official weights shows it derives from them; third-party fine-tuned heads are excluded.
- **Engine support:** llama.cpp b12969 is the first release that loads it. Its per-layer embedding table is placed in host RAM.
- **Reasoning effort:** set per request (levels such as xhigh, high, low and off); Step 2's baseline uses high on every request. Sampling uses the model card's thinking-mode values (expected temperature 1.0, top_p 0.95, top_k 20, min_p 0).

### Base model for Steps 0 and 1: Ornith-1.5-35B-A3B (Step 2's fallback)

A fine-tune of the Qwen3.5/3.6 architecture. Its self-reported scores beat Qwen3.6-35B-A3B by a wide margin: SWE-bench Verified 79.0 vs 73.4, Terminal-Bench 2.1 67.8 vs 52.5. These are vendor numbers. On Step 1's own tasks (pre-release SWE-rebench Python tasks, Q4 on this PC, 20-minute cap, plain dsh), Ornith resolved 34.9% (stock server) and 40.7% (tuned) of runs. That is not comparable with the vendor figures, which come from full precision, other harnesses and no time cap.

| Property | Value |
|---|---|
| Layers | 40 (30 Gated DeltaNet + 10 full attention) |
| Experts | 256 per layer; 8 routed + 1 shared active per token |
| Active parameters | about 3B per token |
| License | MIT |
| Size at Q4 | about 21 GB (does not fit in VRAM alone; experts spill to RAM) |
| File | `Ornith-1.5-35B-Q4_K_M.gguf`, 21,713,463,040 bytes, pinned revision |
| Expert size at Q4 | 1,904,640 bytes each, measured (about 550 experts per GB of VRAM) |
| KV cache | 20,480 bytes per token at FP16, 10,880 at 8-bit (measured) |

Use the **officially retrained MTP head**. The head originally shipped with the model was effectively random, and older GGUF files may still contain it. The pinned GGUF embeds the retrained head (acceptance 0.771 at draft length 1, measured in Step 0). Its embedded chat template is used everywhere, for comparability.

### Engines

- **llama.cpp**, pinned at build **b12208** (commit `57d04820`, CUDA arch 120) for Steps 0 and 1. This includes the merged MoE expert cache (`--moe-cache-mib`) and `/slots` save/restore that works on hybrid models. As of 30 Nov 2026 upstream is at v1.1.0 (26 Nov) and build b12868, 660 builds past the pin. Re-pinning is a deliberate, measured step at a step boundary (decision point 5), never a drift. **Step 2 re-pins** to the newest b-tag at or after b12969 whose release is at least 7 days old on pin day (14 December 2026 at the earliest), built in its own tree; b12208 stays installed for the Ornith fallback.
- **Strata** (the engine built for Qwen3.8-Flash-Next) is **shelved for now**. With 32 GB of RAM only Flash-Next's pruned Coder variant runs, in a slow low-RAM mode, and a RAM upgrade isn't planned. See decision point 2.

### Harness

- **DeepSeek Harness (dsh)** `@deepseek-ai/dsh` **0.2.1-rc.5** is the research testbed, pinned under a 7-day rule, because everything in it is a plugin. Step 2 keeps this pin.
  - **The baseline harness from Step 1 on is "plain dsh":** dsh with no research tools, configured the way its own documentation says for this window.
  - **That configuration matters.** dsh's compaction is on by default, but its default reserve (headroomTokens 65,536) equals a 64K window, so its trigger is negative and compaction never fires. Step 1's pilot v1 lost a night to this (E-023).
  - **The fix (T-122):** headroomTokens 8,192, which gives a trigger of 40,960 tokens at a 64K window with a 16,384-token response limit (`maxTokens`). Re-check this arithmetic whenever the window or the dsh version changes.
  - **Upstream as of 30 Nov:** npm `latest` is 0.2.2-rc.5 (18 Nov); the newest pre-release is 0.2.3-alpha.3 (28 Nov).
- **OpenCode** `opencode-ai` 1.19.5 stays pinned in the repo as Step 0's control harness. It was not a Step 1 arm.
- **Harbor** 0.26.0 is the benchmark runner (Step 1, D15), kept in Step 2. Harbor creates the task container, and dsh runs inside it through a per-attempt unix-socket bridge. The newest stable Harbor as of 30 Nov is 0.27.0 (21 Nov).
- All three are installed repo-locally, never on PATH; the Node.js runtime is pinned at 26.13.0.

### Context window: a measured variable, not a fixed number

64K is the starting assumption, not a commitment. The best window depends on three trade-offs we can only settle by measuring:

1. **Larger windows cost VRAM.** At 8-bit KV, every 64K tokens of context costs about 0.7 GB, roughly 370 fewer cached experts.
2. **Longer prompts are slower to read** whenever they aren't cached, and model quality tends to drop as the context fills.
3. **Smaller windows force more compaction and handoffs.**

Qwen's guidance for this model family recommends at least 128K of context. We treat that as one candidate to test, not a requirement: a bigger window gives the model more room, but doesn't by itself make it reason better.

| Context | KV cache at 8-bit | Expert slots given up |
|---|---|---|
| 32K | about 0.36 GB | about 190 |
| 64K | about 0.71 GB | about 370 |
| 128K | about 1.4 GB | about 750 |
| 262K (model maximum) | about 2.9 GB | about 1,500 |

(The table is Ornith's; Qwen4's KV size is measured in Step 2.)

Step 0 measured speed at 32K, 64K and 128K: the tuned configuration was about 30% faster per turn than stock at all three, and MTP fitted only at 64K.

Step 1 ran every task at 64K. No run came within 10% of the window: the largest reached 54,371 tokens (stock) and 56,550 (tuned). That is because compaction (trigger 40,960 tokens) kept conversations below the window. So the window shaped the runs through compaction rather than by being reached, and whether a smaller or larger window would change solves is **untested**. A context comparison needs its own paired run before any default changes. 64K stays the working default; Step 2 also runs at 64K and records compaction counts for a later context step.

Every tool reads the actual window from the server (llama-server's `/props` endpoint) instead of hard-coding a number.

### Facts that shape this plan

1. **In real agent work, generation dominates server time. Prefill dominates only on long re-reads.** This is the most important correction Step 1 made to this plan.
   - **Step 0 timed a synthetic turn** of 3,000 new prompt tokens plus 400 generated. Tuned fresh prefill ran at about 2,500 tokens/s at 8K depth, falling to about 1,700 at 96K. Generation ran at about 63–98 tokens/s. Re-reading a 96K prefix takes about 58 s tuned and 145 s stock.
   - **Real Step 1 agent turns looked different.** They averaged 1,365.3 (stock) and 1,546.1 (tuned) new prompt tokens and 557.2 and 593.2 generated tokens per step.
   - **Generation took most of the time.** It was 79.0% (stock) and 85.1% (tuned) of the server's prefill-plus-generation time.
   - **The tuned server's prefill advantage was mostly offset by more generation.** Tuned spent 29.2% less time in prefill but 7.7% more in generation, so total server time was almost equal.
   - **What this means for priorities.** Output-side work (less output, thinking budgets, faster drafting) probably matters more for agent time than further prefill speed. Step 1's agent-time analysis put measured reasoning time at about 47% of agent time (a transcript-stream proxy, not a usage field) and cache-miss prefill at about 5.7%, so Step 2 is reasoning control and the prefix-cache doctor moved after it.
   - This is an interpretation of exploratory server totals, not a tested result.
2. **Hybrid models are fragile with prompt caching.** The DeltaNet layers' state cannot be rewound. Any change early in the prompt forces a re-read from the last saved checkpoint, or from scratch.
3. **The harness matters most when context is tight.** In one study, better management of old tool output raised fully solved tasks from 43 to 72 (out of 169) at a 20,480-token window, while wide-window results barely differed. Local hardware pushes us toward that tight regime.
4. **Memory is tight on 32 GB.** The model is memory-mapped; llama-server's default `--cache-ram 8192` pushed the machine into paging in Step 0, and 2048 fixed it. Anything that keeps state in host RAM (Step 5) competes for the same memory. Step 2 records the server's major page faults in every run.
5. **Upstream moves fast.** Before starting each step, re-check llama.cpp, ik_llama.cpp and dsh for new work, so we build on it rather than duplicate it.

## 4. Working principles

1. **Measure everything, with honest statistics.** Every change is scored on the benchmark (Step 1) on task success rate and wall-clock time. Agent benchmarks are noisy (one study found run-to-run variation about as large as a model upgrade), so:
   - **During development,** 1–3 runs on a small dev set are enough to see which direction a change moves things.
   - **For reported results,** setups are compared as *paired* runs on the same tasks, in the same period, with 95% confidence intervals (bootstrapped over tasks, then runs). Each step reports Δ (resolved rate, in percentage points, with the ratio) and the agent-time ratio, plus the smallest difference its design could detect.
   - **Choose the number of tasks (N) and runs per task before measuring,** from Step 1's measured variance components, and never from results.
     - Step 1 (43 tasks, 2 runs per arm) could detect about 14 percentage points on the resolved rate, or a time ratio of about 1.17.
     - About 86 tasks would be needed for 10 points, and about 119 for a 10% time ratio, both at 80% power with 2 runs per arm.
     - Step 1's between-task variance was small next to its run-to-run variance (v_task 0.0108 against w ≈ 0.10 per run). So more runs per task cost about as much as more tasks. For example, 4 runs per arm on about 48 tasks gives roughly the same 10-point sensitivity as 2 runs on 86. That matters because the admitted task pool is limited (see decision point 6).
     - These figures are derived from Step 1's variance components; re-derive them from the repo's analysis file before relying on them. Step 2's plan projects about 12.6 pp and a time ratio of about 1.152 for its 54 Tier A tasks at 2 runs per arm (Ornith's components; Qwen4's will differ).
   - **A GPU budget per step,** with a ledger and a hard cap. Step 1 used 47.81 GPU hours of a 60-hour cap (45-hour soft target). On this machine a block of four 20-minute-capped agent runs costs about 0.97 GPU hours. Every later step reruns its own baseline arm in the same period rather than comparing against old numbers. Step 2's budget is 80 counted GPU hours (soft target 65), with uncounted development work (recon, scouting, the probe, gates, dev runs) capped at 33.5 hours, so its worst case is 113.5.
   - **Choose any time cap blind to the comparison.** Base it on a pooled pilot, and run a pooled diagnostic of how runs ended before deciding scope; that diagnostic is what found Step 1's two configuration faults. Say plainly in the report that the cap was chosen adaptively.
   - **A locked test set** is never used while building or tuning tools, so the tools can't end up tuned to the very benchmark that is supposed to prove they work. It is drawn only for the project's final paired comparison (stock + plain dsh against the finished system), from tasks no step has ever run.
   - **Fixed seeds** are used where the engine supports them, but GPU arithmetic isn't perfectly deterministic, so repeated runs are still needed.
2. **Keep harness tools engine-agnostic.** The proxy, debloater, orchestrator and skill plugin only use standard OpenAI/Anthropic-compatible APIs. Token counting uses the engine's `/tokenize` endpoint as the authoritative source. Where an engine doesn't offer one, a local copy of the model's tokenizer is used only after it has been checked against `/tokenize` on a representative test set; any disagreement is reported, never silently ignored.
3. **Build on upstream instead of forking.** Engine improvements go to llama.cpp as pull requests.
4. **Be cache-safe by default.** Never rewrite conversation history. Compress tool output only when it first enters the context. Inject instructions at fixed positions. Keep the orchestrator's history append-only.
5. **Use public data only for traces.** MoE routing traces can reconstruct most of the original text, so published traces must come from public repos and prompts.
6. **Ship small.** Each step should be useful on its own and released to the standard in section 2 before moving on.
7. **Define each step's success metric before building it.** Every step, especially the experimental engine work, must have an independently measurable result, so we know whether it worked before moving on.
8. **Report progress as "x% better".** Each step reports its gain over the current best on the milestone set, honestly, including "not detectable". The project ends with one "y% better with everything" figure on the locked set.
   - Step 0: tuned is about 30% faster per synthetic turn.
   - Step 1: tuned against stock in real agent tasks showed **no detectable difference**: +5.81 percentage points solved [−5.81, 18.60], agent-time ratio 0.974 [0.863, 1.097].
   - The "current best" setup for later steps is the tuned server with plain dsh. It is no worse than stock, and it is faster per turn. From Step 2 the model is Qwen4-35B-A3B, so Step 2's baseline is the best stock configuration its probe finds for Qwen4, with plain dsh at effort high.
   - Step 2: effortctl against that baseline (to be measured; reported as "x% better" in agent time, or "not detectable").

## 5. The plan, in order

### Step 0: Baseline setup (done, released as v0.1.0)

**What was built.** A measured, reproducible stock-vs-tuned baseline of Ornith Q4_K_M on llama.cpp b12208 at 32K, 64K and 128K: six released server configs (`configs/server/{stock,tuned}-{32k,64k,128k}.toml`), a launch script, the sweep and analysis tooling (`smallpc`), raw per-request data, a baseline report with 95% intervals, and a write-up. Repo: github.com/ZHarvett/local-ai-research (public), tag v0.1.0.

**What the tuned configs are.** All experts in host RAM (`-cmoe`) with a probed, max-fit VRAM expert cache (11,520 / 9,472 / 8,704 MiB at 32K / 64K / 128K), batch and ubatch 4096, one slot, flash attention on, `--cache-ram 2048`; KV 8-bit at 32K and FP16 at 64K/128K; MTP draft length 1 at 64K only. Stock is llama-server's defaults.

**Results (quiet machine, 5 paired repetitions).** Tuned/stock time of a standardised 400-token turn: 0.705 [0.672, 0.739] at 32K, 0.690 [0.649, 0.734] at 64K, 0.706 [0.679, 0.735] at 128K, i.e. about 30% less time per turn. Fresh prefill about 2.3–2.9× faster, decode about 1.1–1.2× faster, prefix re-reads take about 0.38–0.42 of stock's time. A next-day re-measurement of the 64K cells passed 6 of 6 rows.

**Findings that later steps use.**
- `--cache-ram 8192` (the default) plus the memory-mapped model pushes a 32 GB machine into paging; 2048 fixed it.
- MTP helped about 2–5% per turn, costs 9–16% of prefill speed and 0.75–1.5 GiB of VRAM, and did not fit at 128K. Draft length 2 produces a deterministic repeated phrase and is excluded; an upstream issue draft exists but is not filed.
- MTP works with `-np 2` (both slots draft), so "second server slot" designs (Steps 4, 5) are not blocked.
- Decode-batch expert-cache hit rates were 97.0 / 94.3 / 93.9% (decode batches only; the server reports no prefill hit rate).
- About 170 MiB of VRAM on MTP cells is unexplained.

### Step 1: The benchmark (done, released as v0.2.0)

**What was built.** `smallbench`, a benchmark package beside Step 0's `smallpc` in the same repo. Its parts:
- Tier A sourcing and validation before admission;
- an image manager with an HDD archive;
- a Harbor 0.26.0 runner that drives dsh inside each task's container, with no network apart from a per-attempt unix-socket bridge to llama-server;
- overnight campaign scripts with a GPU-hours ledger, a PCIe link sampler, system-identity and frozen-code checks;
- single-task runs against any endpoint speaking the OpenAI chat-completions interface that dsh uses (tested against a stub);
- the statistics, the success-criteria checks and a report renderer.

Released as v0.2.0 on 30 Nov 2026 (github.com/ZHarvett/local-ai-research), with a scrubbed transcript archive attached.

**Tasks.** No source had Python tasks created after Ornith's release (20 Aug 2026), so decision E-018 approved the 215 SWE-rebench leaderboard tasks created between 1 Jan and 12 May 2026. Every table therefore carries the label "pre-release tasks, contamination not excluded". The paired difference between arms is unaffected by contamination; the absolute pass rates may be inflated.
- 100 candidates were processed in a public seeded order (seed 20261116), and 64 were admitted: 10 dev and 54 milestone. The checks were: tests fail before the fix and pass after it, stable over 3 reruns, the fix not in the task text, dsh starts in the image, image at most 10 GB, and the repo at its base commit.
- 115 candidates were never processed. They form the **reserved pool**, the source for the project's final locked set.

**Design.** Two arms with plain dsh at 64K per conversation, on the same model:
- **stock:** llama-server's defaults, which already gave 65,536 tokens per slot across 4 slots, so no override was needed;
- **tuned:** Step 0's tuned-64k config.

Each task got one block of four runs (two per arm, a-b-b-a order) and a fresh server per run. Runs were capped at 20 minutes of agent time or 200 requests. The 20-minute cap and N = 43 were chosen from a treatment-blinded pooled pilot (E-027).

**Results (43 tasks, 172 runs, 0 excluded, 47.81 GPU hours).**
- Tuned resolved 40.7% of runs and stock 34.9%. Δ = +5.81 pp, 95% CI [−5.81, 18.60]; ratio 1.167 [0.852, 1.684]. Agent-time ratio 0.974 [0.863, 1.097].
- **No detectable difference.** The design could detect about 14 pp or a time ratio of about 1.17.
- 32.0% of runs were recorded at the 20-minute cap, which pulls the time ratio towards 1.
- All seven success criteria (B1–B7) passed.

**What Step 1 taught the plan.**
- Generation, not prefill, dominates real agent turns (section 3, fact 1).
- dsh's default compaction cannot fire at 64K and must be configured.
- Stock pages heavily with the default `--cache-ram 8192`.
- 4 of the 28 pilot-v2 runs ended because one reply hit the 16,384-token response limit, probably runaway reasoning. Step 2 addresses this.
- Cache reuse was not reported, because the server request log has no `cache_n`. dsh's own usage records do carry cache-read tokens per step, so it can be computed from Step 1's data.
- Benchmark cost on this machine: about 1 GPU hour per four-run task block at a 20-minute cap.
- After the release, the agent-time analysis found that run records attach per-request usage to the wrong request in 166 of 172 runs (totals unaffected), and that tasks created in January and February 2026 resolved 67.2% pooled against 22.2% for March to May (a possible contamination signal). Step 2 fixes the first and publishes the pass-rate-by-creation-month table as an addendum with v0.3.0.

**Deferred, unchanged.**
- **Tier B (targeted synthetic tasks)** is generated when the step that needs it starts. Every synthetic task is built SWE-smith-style in a real repo with real tests. It must fail before the reference fix and pass after it, be stable over 3 reruns, not contain the fix in its text, and pass a seeded hand-check. Step 2 uses about 15 general Python tasks (bugs injected into dev and milestone repositories, with no git history and no other copy of the original code in the image). Later categories: noisy tools (Step 4), oversized (Step 5), edit-heavy (Step 7a); a Rust set is noted for a later step.
- **Tier C (personal repos)** is optional and never the main signal.
- **Comparisons of context size, OpenCode and quantization** happen only when a decision needs them.

**Goal (unchanged).** This is the scoreboard. Each later step compares its tool against the current best (tuned + plain dsh) on milestone tasks, paired, in the same period. The project's final claim is one paired run of stock + plain dsh against the finished system on the locked set.

### Step 2: reasoning control (effortctl)

*Planned 8 December 2026 as PLAN.md v3.4 (cards T-201 to T-228); release v0.3.0. Chosen by Zack over the prefix-cache doctor and leaner output, because Step 1's agent-time analysis gave reasoning by far the largest upper bound.*

**Problem.** Reasoning models think at length even on routine steps. At about 60–100 tokens/s, 5,000 thinking tokens is close to a minute of waiting. In Step 1, generation was 79–85% of server time, measured reasoning time was about 47% of agent time, and 4 of the 28 pilot-v2 runs ended because one reply hit the 16,384-token limit.

**Model switch.** Step 2 moves to Qwen4-35B-A3B (section 3) on a new llama.cpp pin. Ornith on b12208 stays the fallback until both gates pass.

**What we build.** effortctl (a working name; Zack chooses the final name at release), a localhost proxy between dsh and llama-server, in its own uv project inside the repo, split into its own public repository with its history at release.
- **Pass-through mode** forwards request and response bytes unchanged and logs every request in full, with the server's timings and usage and the times of the reasoning and answer phases of each reply.
- **Policy mode** may set only two stock request fields per request: the reasoning effort and the per-request reasoning budget. The policy is a deterministic table keyed by turn class (first turn, compaction, after an error, a repeated tool call, after a success, other), designed from dev tasks only and frozen before the pilot.
- An effort level is switched per request only if a 3-turn test shows the prompt cache survives the switch; otherwise effortctl keeps one level per conversation and uses the per-request budget.

**Design.**
- **Arms.** B: effort high on every request, proxy in pass-through mode. E: the frozen policy. Everything else is identical: model, server configuration (the best stock, vendor-documented settings a tuning probe finds, MTP included only after an output check and a soak), dsh 0.2.1-rc.5, the model card's sampling, a fresh server and proxy for every run.
- **Tasks.** Tier A: the 54 admitted milestone tasks (labelled "pre-release tasks, contamination not excluded"). Tier B: about 15 new tasks (section 5, Step 1, Tier B), reported separately, never pooled. The reserved pool stays untouched.
- **Blocks.** One block of 4 runs per task (2 per arm, a-b-b-a); Tier B drops to 1 run per arm if the projected budget exceeds 65 hours.
- **Pilot and cap.** The first 8 Tier A blocks at a 45-minute cap, pooled and blinded. The cap is the smallest of 20, 30 and 45 minutes that at most 25% of pilot runs exceed, otherwise 45. The quality gate pauses if the pooled pilot pass rate is below 25%.
- **Result.** Primary: the agent-time ratio E/B as "x% better" with a 95% CI (agent time truncated at the cap, with a censoring-aware check beside it). Guard: Δ resolved rate. Projected sensitivity: about 12.6 pp and a time ratio of about 1.152 on Tier A.
- **Gates and decision point.** A first-light speed reading right after the download; the speed gate at 32K depth (60 tok/s or more continues, 40–60 pauses, below 40 falls back to Ornith); after 10 dev smoke runs, reasoning control stays the step's tool only if reasoning is the largest share of agent time on Qwen4.
- **Budget.** 80 counted GPU hours (pilot and measured runs); uncounted development work capped at 33.5 hours; worst case 113.5.
- **Running.** Continuous series sessions that Zack starts with `scripts/step2-campaign.sh`, with a graceful stop (after the block, or after the current run), a read-only health check that never shows the arm, and a watchdog. They work from a Moonlight terminal, or over SSH if Zack sets that up.

**Also in Step 2.** The per-request usage re-match for Step 1's records, the creation-month addendum, the queued kit fixes, and a cross-conversation leak check of the prompt cache on the new build.

**Possible later extensions of effortctl.** Raising a budget when it proves too small for a hard problem, and stopping looping reasoning mid-stream. Both need streamed-reasoning control that Step 2's policy does not have.

**Goal.** Less time spent reasoning per task, with no detectable loss in success rate, reported honestly as "x% better" or "not detectable".

### Step 2b: Prefix-cache doctor + correctness check (moved after Step 2)

*Moved after Step 2 on 8 December 2026: Step 1's analysis put cache-miss prefill at about 5.7% of agent time, mostly re-reads after compaction. Step 2's records report cache reuse per request on Qwen4, which re-sizes this step before it is planned.*

**Problem.** When anything changes early in an agent's prompt, a hybrid model has to re-read the whole conversation. Common causes:
- chat template differences;
- timestamps or attribution headers;
- reasoning stripped from earlier turns;
- reordered tool definitions.

The waste can be large: one llama.cpp issue reports about 8 minutes per turn on a 15K-token chat. Cache-miss diagnosers exist for cloud APIs, but nothing works at the token level for llama-server. There is also a correctness risk: one engine build's hybrid checkpoint restore leaked part of another conversation into a reply.

**What we build:** an extension of the Step 2 proxy. The harness points at the proxy, and the proxy forwards requests (including streaming) to the engine.

**How.**

1. **Render the exact prompt.** For each request, turn the messages, including tool definitions and any template options, into the exact prompt string the engine will see, using llama-server's `/apply-template` endpoint.
2. **Tokenize it** with `/tokenize` (with `with_pieces` on, so each token maps back to its text). Keep the token array for each conversation.
3. **Check the rendering is faithful.** After the engine responds, the rendered token count must equal what the engine actually processed (`timings.prompt_n` + `timings.cache_n`). A mismatch means the rendering is missing something, such as tool definitions or a template option, and is flagged, because every later diagnosis depends on it.
4. **Find the first difference.** Compute the longest common prefix with the previous request in the same conversation, map the first differing token back to the message and field it came from, and classify the cause with clear rule IDs. Example rules: template changed, timestamp or UUID detected, reasoning removed, tool schema reordered (compared as normalized JSON), system prompt edited.
5. **Separate harness misses from engine misses.** Compare the expected reuse with what the engine reports (`timings.cache_n`):
   - if the engine reused about as much as the common prefix, the miss came from the harness;
   - if it reused much less, the engine had no usable checkpoint near the divergence point, and a **checkpoint advisor** recommends values for `--ctx-checkpoints`, `--checkpoint-min-step` and `--cache-ram` based on where divergences actually happen (within the 32 GB memory limit from Step 0).
6. **Normalize (optional).** Order tools deterministically, move volatile lines to the end, and keep reasoning handling consistent. Every rewrite is logged.
7. **Run the correctness check.** After cache restores, and every N requests, generate the first K output tokens twice with identical settings (temperature 0, fixed seed): once using the cache, and once from a genuinely fresh context (`cache_prompt: false`). Compare the generated token IDs and their probabilities (`n_probs` reports probabilities for generated tokens, not prompt tokens). Small probability differences are expected, because cached and fresh runs split the computation differently. A different chosen token, or a probability gap beyond a set tolerance, raises an alert.
8. **Test for cross-conversation leaks.** A dedicated test runs two conversations, A and B, each containing unique "canary" facts. It saves and restores their states and interleaves their requests, then checks that neither conversation ever reveals, or is influenced by, the other's canaries. This targets exactly the bug class already seen in a hybrid checkpoint restore. (Step 2 runs a first version of this check on its pinned build.)
9. **Report:** a live log plus a session report (cache reuse %, wasted prefill seconds, top causes).

**Goal.** Every cache miss it catches turns a re-read of tens of thousands of tokens (tens of seconds to minutes here) into a few seconds. How much wall-clock time that saves depends on how often misses happen in real runs, which Step 1's and Step 2's data answer. Reproducible bug reports and a possible upstream improvement (checkpoints placed at message boundaries) are bonus outputs.

### Step 3: Quick wins

#### 3a. A Ponytail-style skill for dsh and open-weight models

**Problem.** Models over-build: extra abstractions, unrequested features, padding. Locally, every output token costs real time.

**How.**
1. **Research exactly how Ponytail works:**
   - its rules and decision "ladder";
   - its intensity levels;
   - how its plugin injects the active mode before every turn (a skill left for the model to trigger on its own rarely activated in an independent test);
   - its review/audit skills;
   - how its benchmark is built.
2. **Rebuild it as a dsh plugin** based on that design. Inject the rules at a fixed position every turn so the prompt cache isn't broken, and tune the wording for open-weight models: shorter, more explicit, with examples.
3. **Measure it on the benchmark:** lines of code, wall-clock time, success rate, and whether validation and error handling survive.

**Prior art.** Ponytail supports Claude Code, Codex, OpenCode and several other hosts, but not dsh. Its headline numbers are from Claude models. An independent JetBrains test (80 tasks) found 15% less code and 10.3% lower cost, with no detectable quality loss.

**Goal.** Less unnecessary output per task, so tasks finish faster, without lower quality.

#### 3b. Starter upstream contributions

These are for learning the codebases and building a track record:
- **llama.cpp #28619** (MTP draft context not saved with slots) was fixed upstream (closed 2026-10-15, PR #30574); Step 0 also saw the draft state survive save/restore on b12208. Instead, file the Step 0 draft about draft length 2's repeated phrase, after re-checking it on a current build.
- **Upstream drafts from Step 0, Step 1 and Step 2:** the Step 0 issue drafts not yet filed, Step 1's ready-to-file Harbor issue for a dsh agent (`docs/upstream/harbor-dsh-agent.md`; filing is Zack's decision), and any drafts Step 2 writes (for example about effort switching and the prompt cache). Possibly also a dsh documentation note that the default compaction headroom cannot fire at a 64K window.
- **moe-expert-grading fork:** upstream its CPU repack fix for expert tensors.

### Step 4: Evidence-linked, cache-safe context debloater

**Problem.** Tool output stays in the context word for word, and models don't trim it. In a tight window, a few large logs force lossy compaction, and every extra token costs prefill time. Many compression tools exist (Compressor Reflex, sqz, context-mode, Headroom and others). None of them ties its summaries to checkable evidence, and some rewrite history, which breaks prompt caches.

**What we build:** an MCP server exposing `run_and_ask(command, question)`.

**How.**
1. **Run and save.** Run the command, save the full output with line numbers to a log file, and count its tokens with the tokenizer.
2. **Clean deterministically:**
   - strip colour codes and carriage-return progress bars;
   - collapse repeated lines ("[repeated 312×]");
   - pull out errors from known formats (pytest, cargo, tsc, npm).
3. **Return small outputs unchanged.** Below a token threshold, return the cleaned output as is.
4. **Ask a summarizer model about large outputs.** Send the question plus the numbered output (in chunks if needed). The model must reply in JSON as a list of short claims, **each with its own supporting line numbers and exact quoted lines**. A claim without evidence is dropped.
5. **Check every quote** by exact string match against the saved log, and drop claims whose quotes fail. If too little survives, fall back to the first and last lines plus a grep for error patterns.
6. **Optionally check that the evidence supports the claim.** A quote can be real while the explanation built on it is wrong, for example quoting a genuine error but misdiagnosing its cause. An optional second pass asks whether each claim actually follows from its quoted lines. Because it costs an extra model call, it is run as an experiment and kept only if it improves task success enough to pay for its time.
7. **Return** the claims with their quoted evidence, the log path, and stats. The agent always sees the evidence lines, not just the summary, and the full log stays available as the source of truth.
8. **Redact secrets** (keys, tokens, `KEY=value` pairs, high-entropy strings) before anything is sent to a cloud service.
9. **Compress only on the way in.** Output is compressed only when it first enters the context. Earlier messages are never edited.

**Summarizer model.** Local by default, so nothing leaves the PC. Two candidate setups: a small model on the CPU, or a second llama-server slot on the main model (MTP works with two slots, Step 0), though that competes with the main model for the GPU. For testing, we also plan to try a free or very inexpensive cloud model. Groq's free tier is one example (as of late October 2026, about 8K tokens per minute on its larger models), but the provider and model will be researched and decided when we reach this step.

**Goal.** Fewer tokens in context, less prefill time, and likely better answers in a tight window, with every summary claim linked to checkable evidence. The output is an *evidence-linked* summary, not a fully verified one. It will be measured on tokens saved, prefill seconds saved, quote-check pass rate, claim-support rate, and task success.

### Step 5: Orchestrator + subagents with tree memory

**Problem.** A limited context window can't hold a big task. A single agent either compacts repeatedly, losing information, or fails.

**What we build.** An "orchestrate" mode, implemented as a dsh plugin (dsh already supports subagents with per-subagent presets). It triggers automatically when a task's estimated size exceeds the context budget.

**How.**

1. **Measure exact token costs.** The orchestrator has a `measure(paths)` tool that returns the token count of each file from the engine's `/tokenize` endpoint, or from a local tokenizer that has passed the consistency check in the working principles. Counts are cached by file hash.
   - **Brief size:** each draft brief is rendered through `/apply-template` and tokenized, so its exact size is known.
   - **Window size:** read from `/props`.
2. **Budget each subtask** with explicit arithmetic: a subtask's files + brief + expected tool output + thinking allowance must fit within about 50–60% of the window, after subtracting the shared system prompt. Work is split along natural seams (module, function, test), with interfaces written first.
3. **Brief each subagent tightly.** A subagent starts with a fresh context containing the goal, the relevant files and interfaces, the constraints, and a "done" test. The system prompt and tool list are identical across all agents, so that cached prefix is reused.
4. **Hand off early.** The plugin tracks each subagent's context use from the server's `timings`. At about 80% full, it tells the subagent to write a handoff note (done, remaining, current state) and return. The orchestrator then splits the remainder.
5. **Verify, don't trust.** After each subtask the orchestrator runs the tests, reads `git diff --stat`, and runs linters, rather than believing reports.
6. **Park the orchestrator's state** while a subagent runs, then restore it. Two options are measured against each other:
   - **Slot files:** start llama-server with `--slot-save-path`, save via `POST /slots/{id}?action=save` and restore via `?action=restore`. This writes the state to files, so the path should point at a RAM-backed filesystem (tmpfs, e.g. `/dev/shm`) for RAM speed.
   - **Host-RAM prompt cache:** rely on llama-server's automatic `--cache-ram` cache to keep and restore the orchestrator's prompt.

   Either way, the orchestrator's history stays append-only so the restore is cheap, and Step 2b's correctness and leak tests guard against a bad restore.

   **MTP caveat:** llama.cpp #28619 (draft context not saved with slots) is fixed upstream; still measure draft acceptance after a restore on the pinned build. **Memory caveat:** on 32 GB, host-RAM parking (tmpfs files or a larger `--cache-ram`) competes with the memory-mapped model; Step 0 measured paging at the default `--cache-ram 8192`, so the design must fit within the memory Step 0 found safe.
7. **Keep durable memory.**
   - **Files:** the plan, decisions and progress are kept in files, so the orchestrator itself can be restarted.
   - **Conversation:** an OptChat summary tree (Victor Taelin's design: recent turns verbatim, older turns as progressively coarser one-line summaries, with "zoom" to expand any line back to the original). We adapt an existing local llama.cpp implementation, abdou-rgd/optchat, which already does cache-aware lazy compaction, runs its summarizer in a second server slot, and uses grammar-constrained summaries.
   - **Fitting it in:** the view is shrunk to fit our window, and compaction runs in batches so the prompt stays stable between compactions.

**Goal.** Complete tasks larger than the context window. Each handoff costs roughly 30–60 seconds, mostly the orchestrator writing the next brief (Step 2's reasoning control reduces this). On large tasks we expect similar or better total time than a single agent with compaction, and a higher success rate. It will be measured on the oversized tasks (Tier B, generated at the start of this step): orchestrated versus single agent.

### Step 6: Routing-trace logger + cache simulator + public dataset

**Problem.** llama.cpp now has an expert cache, but nobody knows which caching policy works best for agentic coding at a given VRAM budget. Caching also nearly breaks down for multi-token batches: one tester measured about 85–95% hit rates when processing up to 8 tokens at a time, but only about 18% on larger batches, which is exactly what speculative decoding produces. (Step 0 measured 94–97% on decode batches with MTP draft length 1; prefill hit rates aren't reported.)

**How.**

1. **Capture traces.** For every layer, log which experts were chosen for each token, plus the batch size and whether it was prefill or generation. Use the `--moe-cache-audit` JSONL format from llama.cpp PR #30594 if it has merged (still open as of mid-November 2026). Otherwise, hook the router's top-k selection using llama.cpp's graph evaluation callback (the mechanism `llama-eval-callback` and imatrix use).
2. **Record sessions.** Run Tier A and public Tier B benchmark tasks through dsh with the model under test.
3. **Build the simulator.** Replay each layer's expert requests through caching policies at cache sizes expressed in expert slots (Ornith's experts are 1,904,640 bytes each at Q4; Qwen4's are measured when this step starts). Cache sizes are based on the VRAM actually left over after the non-expert weights, KV cache and compute buffers at each tested context size (Step 0's probed max-fit caches were 8.7–11.5 GiB), not on the card's total. Policies to compare:
   - SLRU, the policy llama.cpp's cache actually ships with (a probationary and a protected segment);
   - plain LRU;
   - profile pre-filling;
   - LFU;
   - a static coding profile plus an adaptive region;
   - verification-aware admission.
4. **Report and predict.** For each batch-size category (single tokens, small speculative batches, prefill), report the hit rate, the fraction of layers where all 8 experts were cached, and the bytes moved over PCIe or computed on the CPU. A cost model calibrated on Step 0's numbers turns these into predicted tokens/s.
5. **Validate against reality.** Hit rate alone doesn't determine speed: the cost of a miss depends on transfer size, PCIe contention, CPU work, batch size, and whether transfers overlap with computation. So for each policy and batch-size category, predicted speed is reported next to speed measured in real runs with `--moe-cache-mib`. A simulated improvement is never reported as a speed-up until real runs confirm it.
6. **Publish** the traces from public tasks with a privacy note, plus the simulator.

**Goal.** Data-driven cache settings for this PC, a public dataset, and the evidence base for the engine pull requests in Step 7. This is the original "expert caching" idea, redirected to where it adds new value now that a basic cache has been merged.

### Step 7: Engine contributions

#### 7a. Suffix decoding in mainline llama.cpp

**Problem.** Coding agents copy a lot of existing text (rewriting files, repeating code). Suffix decoding exploits this to draft many tokens cheaply, and its paper reports large speedups on agentic benchmarks. ik_llama.cpp has it; mainline llama.cpp does not.

**How.** Port ik_llama.cpp's suffix-tree drafter into mainline's speculative-decoding framework (`common/speculative`) as a new `--spec-type`. Benchmark it on edit-heavy tasks, alone and combined with MTP.

#### 7b. Expert cache that works during speculative decoding

**Problem.** MTP and suffix drafting verify several tokens at once, which touches more distinct experts than a single token. The current cache is bypassed or ineffective on these batches.

**How.** Use Step 6's simulator to design an admission rule for verification batches (for example, admitting experts used by the drafted tokens, or reserving slots), then implement it as a pull request against llama.cpp's MoE cache.

#### 7c. Faster prefill over narrow PCIe

**Problem.** During prompt processing, experts kept in RAM are streamed across the PCIe x8 link.

**How.** Use a larger batch and whole-layer expert placement during prefill only (the "UBBoost" idea, which claims up to 2x in its proposal), then switch back to the expert cache for generation.

**Goal.** Faster generation on edit-heavy turns (7a, 7b) and a shorter time-to-first-token (7c), contributed upstream so everyone benefits.

### Step 8: Stretch goals

- **Per-expert mixed precision.** Keep heavily used experts at higher precision and rarely used ones at lower precision. A fork (moe-expert-grading) already splits each layer into hot/warm/cold tiers stored with different quant types. We would evaluate it on real coding tasks rather than only perplexity, and compare tiers built from coding traces (Step 6) against generic calibration data, since a coding-specific profile may hurt other tasks. The prize is better quality per GB, or fitting a bigger model.
- **Model upgrades.** Evaluate Qwen4-27B when released, and any new model in this size class.
- **Third-party fine-tuned MTP heads for Qwen4.** Excluded from Step 2 by rule; worth a measured comparison against the official head in a later step.
- **A Rust Tier B set,** so later steps can test beyond Python.

## 6. Decision points

1. **The model.**
   - **Decided 7–8 December 2026:** Step 2 switches the model under test from Ornith to Qwen4-35B-A3B on Zack's judgement, without a head-to-head (no public benchmark compares the two). Ornith on b12208 stays the fallback until Step 2's speed and quality gates pass; then its GGUF moves to the HDD.
   - **When Qwen4-27B weights are released:** run it through the benchmark within a day. It is a dense model, about 16–17 GB at Q4, so it will partly spill to RAM at long contexts. Switch base models only if it clearly wins on our tasks.
2. **Qwen3.8-Flash-Next and Strata (shelved):** revisit only if the PC gets 64 GB of RAM, a future model in that family runs well in 32 GB, or Strata turns out to run the model under test faster than llama.cpp.
3. **Context size and cache settings:** set from Step 0, Step 1, Step 2 and Step 6 data, not guesses. Step 1 found that no run came near the 64K window, because compaction held conversations under it, so window size is untested. A context comparison needs its own paired run.
4. **If dsh's breaking changes block progress:** pin an older version or fall back to the control harness. The harness tools are engine- and harness-agnostic by design.
5. **Re-pinning llama.cpp, dsh or Harbor:** only at a step boundary, as a gated task with a canary re-check, and only if the new version is needed or clearly better. Each step reruns its own baseline anyway, so re-pinning at the start of a step costs a rebuild, a canary check and possibly a re-probe of the tuned settings, but no lost comparisons. **Decided for Step 2:** llama.cpp is re-pinned (needed for Qwen4); dsh 0.2.1-rc.5 and Harbor 0.26.0 stay. Any later dsh re-pin must re-check the compaction trigger arithmetic.
6. **The task pool:**
   - 215 tasks were approved (E-018), and 100 of them were processed.
   - 64 were admitted: 10 dev and 54 milestone, of which 43 were run in Step 1; Step 2 runs all 54.
   - 115 are reserved and never processed; they are the locked-set source.
   - A later step that needs more than the 54 milestone tasks must either use more runs per task (cheap here, because between-task variance is small), or admit more tasks. Admitting more would eat into the reserved pool, which must keep enough tasks for the final locked set: decide a floor, for example 40, before admitting any.
   - Before the final comparison, re-check SWE-rebench for a window with Python tasks created on or after 20 Aug 2026 (E-018 rule 5). As of 30 Nov 2026 none exists; the newest window is June–July 2026. Tasks created after Qwen4's release would also be needed for an uncontaminated check of Qwen4.
7. **Each step's time cap, N and runs per task:** chosen before measuring, from Step 1's variance components and a pooled, treatment-blinded pilot, within that step's GPU budget. If too few tasks fit, the work pauses for a decision rather than shrinking silently.

## 7. Summary

| Step | Work | Depends on | Main benefit |
|---|---|---|---|
| 0 | Baseline setup (done, v0.1.0) | — | Fixed, documented starting point; tuned is ~30% faster per synthetic turn |
| 1 | Benchmark (done, v0.2.0) | 0 | Measures everything; tuned vs stock showed no detectable task-level difference; generation dominates real turns |
| 2 | Reasoning control (effortctl) on Qwen4 (planned, v0.3.0) | 1 | Less time spent reasoning per task, measured as "x% better" |
| 2b | Prefix-cache doctor + correctness check | 2 | Removes unnecessary prompt re-reading; guards against cache leaks |
| 3 | Ponytail-style dsh skill + starter PRs | 1 | Less unnecessary output; upstream track record |
| 4 | Evidence-linked debloater | 1, 2 | Leaner context, faster prefill, summaries tied to evidence |
| 5 | Orchestrator + tree memory | 1, 2, 4 | Tasks larger than the context window |
| 6 | Trace simulator + dataset | 1 | Best cache policy; public dataset |
| 7 | Engine PRs (suffix, cache, prefill) | 6 | Faster generation and time-to-first-token |
| 8 | Stretch goals | 6, 7 | Quality per GB; bigger models |

## 8. Ideas considered and dropped

These were researched and set aside. They are recorded here so they don't get re-investigated.

- **Qwen3.8-Flash-Next via Strata (shelved, not dropped).** With 32 GB of RAM only the pruned Coder variant runs, in a slow low-RAM mode, and a RAM upgrade isn't planned. Revisit under decision point 2.
- **Writing our own MoE expert cache.** llama.cpp merged one (`--moe-cache-mib`), and ik_llama.cpp and Strata have their own. We build on these instead (Steps 6–7).
- **Building our own engine to beat Strata on Qwen3.8-Flash-Next.** Strata already implements the same ideas, tuned for that model. Use it and contribute to it instead.
- **Running Flash-Next at true Q4 (needs about 96 GB of RAM).** IQ3_S matches the full model on Strata's published tests and is faster; not worth the extra RAM.
- **A static, coding-only expert profile on its own.** Evidence shows adaptive caching wins, so static profiles are only tested as one part of a hybrid policy in the simulator.
- **Adding an Engram-style n-gram lookup table to an existing model.** The table is learned during pretraining and can't be bolted on. Only a possible learning experiment with tiny models.
- **"GPU unlock" firmware mods.** They don't support RTX 50-series cards, and only speed up prefill.
- **TensorRT-LLM and NInfer.** Both need the whole model in VRAM, and NInfer officially targets the RTX 5090. Our models must offload experts to RAM.
- **"Thinking in numbers" (latent reasoning, "neuralese").** It requires specially trained models and isn't available in open models. The practical substitute is Step 2's reasoning control.
- **Using only the personal git history as the benchmark.** Too few well-tested tasks, so it is kept only as optional Tier C.
- **A standalone thinking-budget tool.** Folded into Step 2's proxy, effortctl.
- **A large multi-arm Step 1 (OpenCode arms, context arms, a reproducibility block, a locked run now).** Estimated at roughly 230–390 GPU hours; cut to two arms within 60 hours, because each later step reruns its own paired baseline anyway and the locked set only means something as one paired run at the end.
- **A difficulty screen choosing tasks by a model's results.** It biases the comparison; tasks are drawn at random and the pass-rate window is reported honestly.
- **Rootless podman for task containers.** Not confirmed to work with Harbor; Docker Engine is used instead.
- **Swapping the desktop's NVMe data drive for a SATA SSD (Nov 2026).** It wasn't needed for space, and NVMe matters only for models that overflow RAM. The laptop keeps its own 1 TB drive. Revisit only if /mnt/data falls below about 50 GB free; then add a 1–2 TB NVMe.
- **A head-to-head of Qwen4 against Ornith before switching (Dec 2026).** Skipped on Zack's judgement; Step 2 compares arms on one model, never across models.

---

## Appendix A: Research notes

Background that explains the choices above. Facts are as of early November 2026 unless dated otherwise; re-check before relying on them.

**Models**
- **Ornith-1.5-35B-A3B** (DeepReinforce/ornith-ai) was released 19 Aug 2026 under the MIT license. Its scores are self-reported, averaged over five runs.
  - **Chat template:** Ornith adjusted the Qwen chat template to match how the model was trained, so use the template shipped with Ornith.
  - **Relation to Qwen3.6:** its language model differs from Qwen3.6-35B-A3B's by only about 0.2–1%, which is why Qwen3.6 tools and MTP heads transfer to it.
  - **MTP head history:** the shipped head was random. Community fixes appeared first (shisa-ai's head reached about 69% acceptance on code), then the official retrained head. Older GGUFs, including some popular re-uploads, carried the bad head.
- **Other Ornith releases:** Ornith-1.5-122B-A10B (20–21 Oct) has 3× the active parameters, so it is much slower with offload and only realistic with 64 GB+ of RAM. Tiel-Coder-35B-A3B is a re-quantization of Ornith, not a new model.
- **Qwen3.8-Flash-Next (shelved; notes kept for reference):** 125B total and 6B active parameters, plus a 51.2B-parameter n-gram embedding table (DeepSeek Engram-style). The table's addresses depend only on the input tokens, so it can live on the SSD and be prefetched. RAM needed with Strata:

  | RAM | What runs |
  |---|---|
  | 32 GB | Coder only (low-RAM mode) |
  | 48 GB | Q2_0, IQ2_XS |
  | 64 GB | All native sizes (IQ3_S is tight) |
  | about 88 GB+ | Unsloth Q4 fully in RAM |

  On Strata's numbers, IQ3_S agrees with the near-lossless 8-bit model's top token 87.7% of the time, against 93.1% for Q4. The "Swift 1.5" fine-tune thinks much shorter at similar quality.
- **Qwen4:** the lineup (Max, Flash, Plus, 27B) was shown on 29 Oct. By early December 2026 Qwen4-35B-A3B weights and GGUFs were available; llama.cpp first loads it in b12969, and Unsloth updated its GGUF's MTP head on 7 December 2026. Qwen3.8-Flash-Next was described as a preview of the Qwen4 architecture. Zack's quant comparison and the sources are in `claude/step-2-research.md`.
- **Self-reported benchmarks:** treat them with caution. On fresh, decontaminated tasks (SWE-rebench), several models score noticeably lower than on older static benchmarks.

**Engines and upstream status**
- **Merged in llama.cpp:**
  - #29887, the MoE GPU expert cache (`--moe-cache-mib`). It uses an SLRU replacement policy and only handles batches of up to 32 tokens; the author measured 1.57–2.20× faster generation on Flash-Next.
  - #30112, multi-GPU support for that cache.
  - #26004, which keeps context checkpoints across `/slots` save/restore.
  - #30574, which fixed #28619 (draft context not saved with slots), closed 15 Oct 2026.
- **Releases:** llama.cpp v1.0.0 (build b12359, 13 Nov) and v1.1.0 (26 Nov); build b12868 on 30 Nov 2026. Steps 0 and 1 used b12208; Step 2 re-pins (decision point 5).
- **Open in llama.cpp:**
  - #30594: profile pre-filling, CPU computing cache misses, and the `--moe-cache-audit` trace output (still open mid-November).
  - #30664: shared prompt prefixes across sessions.
  - #23262: "UBBoost" prefill.
  - #26448: zero-copy reads of experts from host RAM.
  - #20697: checkpoints saved to disk.
  - #22384: checkpoint restore for hybrid models.
- **ik_llama.cpp:** has its own expert cache, a `suffix` speculative type, and chained drafters.
- **Strata techniques:**
  - CPU and GPU compute experts concurrently;
  - experts are pinned in RAM;
  - the next layer's experts are prefetched;
  - MTP and DFlash2 drafting;
  - the n-gram table lives on the SSD;
  - a calibrate mode tunes settings per PC;
  - an "effort at end" prompt layout keeps the cached prefix stable.

  Version 0.2.10 (2 Nov) made DFlash2 the default drafter. Since 0.1.45, Strata also runs Qwen3.6-35B-A3B with several concurrent requests.
- **Speculative decoding with offloading:** one study on an RTX 3090 found no llama.cpp speculative mode faster than baseline on Qwen3.6-35B-A3B. With all experts resident (on a Strix Halo machine), MTP plus n-gram drafting gave +73%. On this PC, MTP at draft length 1 gave a small net gain at 64K (Step 0).
- **Correctness hazard:** a hybrid checkpoint rollback bug leaked another conversation into a reply (ik_llama.cpp #2433, llama.cpp #27148). This is why Step 2 runs a leak check on its pinned build and Step 2b includes a correctness check.

**Harness research**
- **"Same Model, Different Harness"** (arXiv 2608.26218): shortening older tool results and reacting to stalled work raised fully solved tasks from 43 to 72 of 169 at a 20,480-token window. Wide-window Qwen3.6 results were close.
- **"Identical Runs, Different Results"** (arXiv 2609.33812): run-to-run noise in agent benchmarks is about as large as a model upgrade.
- **Harness swaps alone matter less for Ornith:** its scores with Terminus-2 and Claude Code differ by under a point. Context management is where harness gains come from.
- **OpenCode overhead:** a system prompt of about 9–15K tokens, 20–25K tokens per orchestrator turn, and the skill list sent twice.
- **dsh:** MIT, released 13 Aug 2026, everything is a plugin. v0.2.1-rc.2 added AGENTS.md, compaction in minimal mode, and per-subagent presets. v0.2.2-alpha added experimental delegation to other CLIs and a Claude Code compatibility layer. On 30 Nov 2026, npm `latest` is 0.2.2-rc.5 and the newest pre-release is 0.2.3-alpha.3. Still a developer preview. Its compaction plugin's default headroom (65,536 tokens) makes compaction impossible at a 64K window unless it is configured (Step 1, E-023).

**Context, memory and debloating**
- **Debloater competitors:** Compressor Reflex MCP, sqz-mcp, context-mode, Headroom, token-optimizer-mcp, Open330/context-compress. Paritok-4B is an extractive compressor; its "share of identifiers found in the input" metric (96.2% on SWE-bench Lite) is a good fidelity metric for Step 4.
- **Anthropic's context editing** invalidates the cached prompt prefix when it clears content, which is exactly the cost Step 4 avoids by compressing only on the way in.
- **OptChat implementations:** Hermes, Pi, OMP, Claude Code, and a local llama.cpp version (abdou-rgd/optchat).
  - The default view is 64–128 KB per turn, about 16–32K tokens, so it must shrink for us.
  - One audit found 4 invented causes in 42 summary lines; zoom is the safety net.
- **Groq free tier** (late October 2026): about 30 requests/min, 1,000 requests/day, 8K tokens/min and 200K tokens/day for its larger models. Cached tokens don't count toward the limits.

**Benchmarks**
- **SWE-rebench:** a continuously updated, decontaminated benchmark built from fresh GitHub tasks. Its Hugging Face leaderboard dataset (CC BY 4.0) has 860 curated Python tasks with pre-built Docker images, in monthly splits that stop at 2026_03 on Hugging Face; newer windows (including a July 2026 split) are published through Harbor Hub. In mid-November 2026 the live leaderboard showed one window (15 May to 1 July 2026, 111 tasks), with Qwen3.6-35B-A3B at about 24.7% resolved and Ornith not listed. V2 is language-agnostic (32,079 tasks in 20 languages, with images); Harbor Hub's swe-rebench-v2 corpus (an RL-training set) was not publicly readable in Nov 2026. Step 1 found **no** Python task created on or after 20 Aug 2026 in SWE-rebench or SWE-bench-Live. SWE-bench-Live's Python collection stopped at 2 Sep 2025. On 30 Nov 2026, SWE-rebench's newest window is still June–July 2026 (newest task 24 Jul 2026).
- **Harbor framework:** runs agents in task containers on local Docker; OpenCode is a built-in agent; no dsh agent existed in November 2026. Step 1 drove dsh inside a Harbor-created container itself, and wrote an issue text proposing a dsh agent (not filed). Pinned 0.26.0; 0.27.0 released 21 Nov 2026.
- **Statistics for agent benchmarks:** for a fixed budget, add tasks before adding runs; compare arms paired by task; single-run pass@1 can move several points between runs.
- **SWE-smith:** generates tasks inside real repos by breaking existing tests. SWE-Gym, R2E and SWE-Bench++ are related task generators. Step 2 uses its procedural bug generators if they run offline on our images, otherwise a small built-in mutator of the same kinds.

**MoE routing**
- **Privacy:** routing traces alone let a decoder recover about 91% of the original tokens (arXiv 2602.04105).
- **Not all models suit expert offloading** (arXiv 2505.16056): shared experts can reduce routing locality.
- **Static versus adaptive caching:** a static hot list learned on half of a workload covered only about 10% of the other half, and generic profiles covered about a third of a live session's hits. Adaptive caching wins.
- **Per-expert mixed precision:** the moe-expert-grading fork reached a perplexity of 1.5030 at 17.26 GiB on Qwen3.6-35B-A3B. The Colla-Q paper warns that expert usage frequency reflects the calibration data's domain.

## Appendix B: llama-server endpoints we rely on

Verify these against the current llama.cpp server documentation when building, since the API changes over time.

| Endpoint / field | Used for |
|---|---|
| `POST /tokenize` (`with_pieces`) | Authoritative token counts; mapping tokens back to text (Steps 2, 2b, 4, 5) |
| `POST /apply-template` | Rendering chat messages (with tools) into the prompt string; checked against `timings.prompt_n` + `cache_n` (Steps 2, 2b, 5) |
| `GET /props` | Reading the context size and chat template (all harness tools) |
| `POST /slots/{id}?action=save` / `restore` (needs `--slot-save-path`) | Parking and restoring the orchestrator's state as files; put the path on tmpfs for RAM speed (Step 5) |
| `--cache-ram`, `--ctx-checkpoints`, `--checkpoint-min-step` | Host-RAM prompt cache and hybrid-model checkpoints (Steps 2b, 5) |
| Response `timings`: `prompt_n`, `cache_n`, `predicted_n` and their times | Measuring cache reuse and prefill vs generation time (Steps 1, 2, 2b, 5) |
| Request `cache_prompt: false`, `n_probs` (probabilities of generated tokens) | Speed measurements without cache reuse (Step 2); correctness check comparing cached and fresh contexts (Step 2b) |
| Request reasoning effort and per-request reasoning budget | Reasoning control (Step 2) |
| `--metrics` (`/metrics`) | Prometheus metrics for long runs (Step 1) |

If an engine doesn't expose `/tokenize`, the tools fall back to a local copy of the model's tokenizer and chat template, but only after checking it against llama-server's `/tokenize` on a representative test set. Any disagreement is reported, never ignored.

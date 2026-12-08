# Step 2: reasoning control for Qwen4 (effortctl, Tier B tasks, release v0.3.0)
*Version 3.4 · 8 December 2026 (frozen for import after the import test: 28 cards, T-201 to T-228; T-228 is the early first-light reading and sits in P1)*

## Shared rules

Context: Step 2 of "Local AI on a Small PC". Project plan: docs/plans/project-plan.md (synced from the planning chat's local-ai-plan.md in the import commit). Step 1 reference: docs/step-1-completion-report.md, reports/bench-report.md, docs/bench/design.md (Step 1's D10 to D20, R8 to R19 and B1 to B7, verbatim) and the Step 1 agent-time analysis that A55 locates. The Step 1 plan is archived at docs/plans/archive/step-1-PLAN-v2.2.md and docs/plans/archive/step-1-PLAN-ADDED.md, and at the local tag step-1-final. Decisions: docs/decisions.md. The repo ZHarvett/local-ai-research is PUBLIC, so every push is public. The planning chat cannot see the repo, so every escalation brief must be self-contained. Step 2 switches the model under test to Qwen4-35B-A3B (D21), re-pins llama.cpp (D22), builds effortctl, a reasoning-control proxy (working name, D31), and measures it against a baseline on the 54 Tier A milestone tasks and about 15 new Tier B tasks (D24, D25), inside a counted GPU budget of at most 80 hours (D26). Numbering continues Step 1's: decisions D21 to D35, rules R20 to R34, criteria B8 to B16, assumptions A40 to A61. Step 1's rules apply only where R20 says so. Known residue that is out of scope unless a card names it: Step 0's R3 wording, the telemetry thread warning at src/smallpc/telemetry.py:333, the two sandbox tests CI skips when the repo is not under /home, and the unfiled drafts in docs/upstream/.

1. Evidence, not memory. Every number written anywhere is copied from a named repo file. Docs carry a `<!-- sources: path, path -->` line (files only, never directories) for tools/check_doc_numbers.py, and derived numbers are marked `<!-- derived: how -->` on their line. Commands come from docs/recon/bench-commands.env (Step 2 cards add STEP2_* variables to it, each with a one-line comment saying where it came from) or from docs/recon/commands.env, never from memory. Numbers this plan sets (budgets, caps, thresholds, seeds) are rules, not measurements. Numbers it quotes from research or from Step 1 are re-checked against a repo file or a recorded source before they are written into any document; on a mismatch the session escalates rather than substituting.
2. Frozen files.
   - Step 0: no change to any existing file under src/smallpc/, configs/server/, configs/sweeps/, configs/harness/, configs/workloads/, configs/model/, data/raw/, data/analysis/, reports/stage1/ to reports/stage4-run2/, to configs/model.toml, configs/harness.toml, configs/machine.toml, configs/quiet-check.toml, data/env/build-info.json, or to any existing script under scripts/, unless a card names the file in files_write.
   - Step 1's measurement record and configuration never change: the existing directories under data/bench/runs/, data/bench/analysis/milestone.json, data/bench/analysis/pilot.json, data/bench/gpu-ledger.jsonl, data/bench/admission/records.jsonl, data/bench/env/baseline.json, data/bench/env/nights/, data/bench/sets/dev.json, data/bench/sets/milestone.json, data/bench/sets/reserved.json, the existing files configs/bench/*.toml and configs/bench/server/, reports/bench/, reports/bench-report.md, reports/bench-writeup.md and docs/bench/design.md. Step 2's configuration lives in configs/bench/step2/.
   - Step 1 code (existing files under src/smallbench/, and scripts/bench-campaign.sh) changes only in cards that name the file. Every card that changes an existing Step 1 file runs Step 1's tests in tests/bench and they pass. No card edits a test file that existed at step-1-final; new tests go in new files, and every card that writes tests proves it with `git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench)`. T-209, and every card numbered after it that changes an existing Step 1 file, also runs `uv run python -m smallbench step2 render-check` (T-209), which proves that the milestone report still renders to the committed data/bench/analysis/milestone.json except for the keys T-209 recorded as render times. Adding new files under src/smallbench/ is not a change to Step 1 code. Step 1's src/smallbench/cli.py loads every module in src/smallbench/commands/ that defines `register(subparsers)` (Step 1 plan T-105 S1; A61 confirms it), so a new command group is a new file there and no card edits cli.py. New shared test fixtures go only in new files (a new helper module that new tests import, or a conftest.py in a new test directory); no existing conftest.py changes.
   - Kit scripts (scripts/wf*.sh, scripts/_wf.py, workflow-kit/) change only in T-203.
   - pyproject.toml, uv.lock and .github/workflows/ci.yml change only in cards that name them, and only lane 1 cards name pyproject.toml or uv.lock. Only T-201 changes .gitignore.
3. Append-only data: data/raw/, data/bench/runs/, every admission records file, both GPU ledgers (data/bench/gpu-ledger.jsonl and data/bench/gpu-ledger-step2.jsonl) and data/bench/env/ are append-only and never edited by hand. New results go to new files. A superseded run is marked superseded and moved aside under data/bench/runs/superseded/, never deleted. A re-measurement beyond R17's single automatic re-run happens only after an approved escalation. data/bench/cache/ is gitignored operational state (the series runner's live state of D35, the Tier B job's working files, downloads and tool caches), not data, and is not append-only.
4. Safety (the umbrella's rules in CLAUDE.md win):
   - no sudo (propose the commands instead) and no --allow-dirty;
   - llama-server only through scripts/launch-server.sh, or through scripts/launch-server-step2.sh if T-205 creates it, with an explicit port and absolute paths; GPU work only under the GPU lock (taken as A50 records), after the E-019 idle link check and the E-022 storage gate;
   - anything over about 8 minutes runs detached: through scripts/run-detached.sh (this includes builds, downloads, the Tier B job, `step2 run-unit` and the probe tools when a card runs them; the card polls until they end), or, for series sessions, through scripts/step2-campaign.sh, which only Zack starts;
   - while a series session runs (`pgrep -f 'smallbench step2 series run'` finds a process), no session starts and no other heavy command runs; the session's own image loads, containers and evaluations are part of it;
   - containers are started only by the smallbench tools or by the exact commands a card gives;
   - nothing outside the repo is deleted or modified by a session except /tmp and /dev/shm/local-ai-research-*. Docker's data root and containerd's store change only through docker itself, and the image archive /mnt/hdd/local-ai-docker-archive only through the smallbench image manager while `mountpoint -q /mnt/hdd` succeeds (the Step 1 arrangements). The Qwen4 model files go to models/qwen4/ inside the repo (gitignored, on /mnt/data). Ornith's GGUF is moved to the HDD only by a script that Zack runs himself (T-222, T-223's gate);
   - large downloads and tool caches (Hugging Face, any `uv tool run`) use gitignored directories under data/bench/cache/ on /mnt/data, never the home directory's caches on the root partition;
   - large gitignored files (model files, llama.cpp trees, caches, the Tier B job and its code copy, the series runner's state) live only in the main checkout, /mnt/data/local-ai-research, never in a lane worktree: a card running in a lane worktree writes them there by absolute path, and every config records their paths relative to the main checkout, which code finds as the parent of `git rev-parse --path-format=absolute --git-common-dir` (this works from a lane worktree and from any directory inside the main checkout). The one exception is the `binary` and `model` keys of the server configs under configs/bench/step2/server/, which hold absolute paths under /mnt/data/local-ai-research (not a home path), because the launch script takes them as given;
   - never modify existing installs, system services, ~/.config/opencode, ~/.dsh or ~/.claude;
   - never write the Linux account name, the hostname, home paths, or any Tailscale address or machine name; use <account-name> and ~.
5. Nothing is pushed, tagged on a remote, created on GitHub or released outside T-227.
6. Each task ends with a commit and a docs/progress-log.md entry (docs/plans/step-0-baseline.md §12.5) that includes the line `executor model: <the one line in docs/recon/executor-model.txt>`. Lane 2 and lane 3 tasks (T-203, T-204, T-206, T-208, T-210, T-211, T-212, T-222) don't touch the progress log. The last step of every lane 1 task also appends an entry for each lane 2 or lane 3 task that is done or accepted and has no entry yet, summarised from that task's commits. Commit messages have the form `T-xxx: <summary>` and carry no Co-Authored-By line and no AI attribution of any kind (H1).
7. Escalate instead of working around a surprise, a failed precondition or an assumption mismatch. A gate answered too early is re-opened the way the kit opens a gate (`bash scripts/wf.sh gate-wait`, arguments as docs/WORKFLOW.md gives them) with the same gate text, Zack is told the status line, and the session ends.
8. Carry these corrections into any text:
   - the three Step 0 corrections and H1 still hold (docs/plans/archive/step-1-PLAN-v2.2.md, rule 8);
   - Step 1 measured Ornith-1.5-35B-A3B on llama.cpp b12208 with plain dsh 0.2.1-rc.5; Step 2 measures Qwen4-35B-A3B on the D22 build; no Step 2 figure is compared with a Step 1 figure (D21);
   - Step 1's "runaway reasoning" is a hypothesis (4 of the 28 pilot-v2 runs ended when one reply hit the 16,384-token limit), not a finding;
   - Step 1's reasoning share of agent time is a transcript-stream proxy, not a dsh usage field;
   - cache reuse was not reported in the Step 1 release.
9. Standing delegation to the driver (the /drive command). The driver may decide an open escalation itself, without the planning chat, only if ALL of these hold: (a) the brief names a recommended option and states high confidence; (b) that option is reversible and is one of: a docs, wording or typo fix that changes no number or claim; bookkeeping or kit tooling that an approved task already covers; a test-only fix; a missing test for existing behaviour; a formatting change proved formatting-only by identical ASTs; (c) it does not touch measurement data or how it is read, a decision to re-measure or re-run, the time cap, N, the task sets or the reserved pool, the GPU budget or either ledger, the arms (D23), the effortctl policy (R28), decisions D21 to D35 (including the shared interfaces and schemas of D35), rules R20 to R34 or how they are read, criteria B8 to B16 or their wording, the plan's cards, dependencies or gates, the scrub, release or publish steps, anything outside the repo, git history, secrets, the code freeze (R24) or the frozen files of rule 2; (d) no option in the brief is described as irreversible or costly to undo. At most 3 such decisions per /drive run and 1 per task. The driver records the decision with the words "Decided by driver under rule 9" in its Reason and lists every one in its report. Anything else goes to the planning chat. The planning chat may overrule any such decision later; that is a new decision, never a rewrite.
10. Lessons carried from Steps 0 and 1, and where this plan applies them:
    - every component's default is checked at the settings actually used: dsh's reasoning and sampling settings, maxTokens and compaction (A51, T-209), every timeout on the request path (A52, T-207), llama-server's own limits and global reasoning budget (T-209, T-215);
    - find where every tool really writes: the model and cache directories (rule 4, T-206), build trees (D22), containerd's store (A46);
    - the newest record wins in every reader of an append-only file (T-208, T-209, T-220);
    - leftover per-run directories are refused in every pre-flight (T-209, T-210);
    - every acceptance command uses the exact output format its card defines; evidence entries are files; sources lines name files, never directories; files are hashed with sha256sum, never read whole into memory;
    - every Python card runs `ruff format --check` on its files; report code is tested with realistic fixtures that have non-zero cache reads (T-211);
    - commands that cross cards (the step2 command group) and files read by more than one card (D35) have one defined interface;
    - a pooled diagnostic of how runs ended comes before every scope setting (R26);
    - measurement cards commit their own data first, before any other step (T-218, T-219, T-221, T-223);
    - a pilot or check that has to be redone gets a new card, never a rewound one or a re-opened gate with new text;
    - hardware and system state are checked before every GPU use (R23, T-210);
    - CI runs once with no git identity before any push (T-225, T-227);
    - status wording in released documents is checked against the kit state, and counts that change with every commit stay out of prose (T-226).

**Step 2 decisions (planning chat, 8 December 2026, before any Step 2 data)**

- D21 Model. The model under test is Qwen4-35B-A3B in Unsloth's UD-Q4_K_XL GGUF from the Hugging Face repo unsloth/Qwen4-35B-A3B-GGUF, with its built-in MTP head. It is pinned by repo, revision, file names, byte sizes and SHA-256 in configs/bench/step2/model.toml; configs/model.toml stays Ornith's and frozen.
  - Head rule (Zack, 8 December 2026: use the newest, fastest head when it is Qwen's, and check thoroughly before skipping it). T-206 downloads the newest revision's UD-Q4_K_XL files and the separate head MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf, then establishes for each head (the built-in one and the separate one) whether it derives from Qwen's official weights, using all of: the repo's commit history and messages; its model card; Unsloth's public notes on the 7 December 2026 update; the discussion pages of the Unsloth repo and of Qwen's official repository (the base model the model card names); that official repository's own commit history; and a direct tensor comparison. For the comparison, the MTP layer's non-expert tensors (for example its input projection, norms and attention weights) are read from the official safetensors with HTTP range requests (at most 1 GB in total) and compared with the same tensors dequantized from the GGUF head with gguf-py, by a match criterion that T-206 writes down and commits before comparing (cosine similarity and relative error, with the error expected from each tensor's GGUF type). The comparison follows the newest llama.cpp tree's convert_hf_to_gguf.py for this architecture (tensor renames, dimension order, fused or split projections, any offset added to norm weights), and before either head is judged it must pass a positive control: the same method applied to a non-MTP tensor that is certainly official (for example one attention projection of layer 0 of the main file) must show a match. If the control fails, both heads are INCONCLUSIVE.
    - A head shown to be official is used: the newest revision is pinned, and the separate head enters the tuning probe (R33).
    - A head shown not to be official (a clear mismatch, or its publisher states it was trained or fine-tuned separately) is excluded under Zack's rule against third-party fine-tuned heads: for the built-in head, the newest revision committed before 7 December 2026 is pinned instead (the newer revision's main files are removed first, to keep free space above the E-022 minimum, and the older revision is downloaded once and checked the same way); the separate head is left out of the probe.
    - If the evidence is inconclusive for either head, T-206 escalates with it; no head is skipped without a decision.
  - T-214 re-checks the repo on pin day and, if a pinned file changed, re-downloads it once and applies the head rule again: an OFFICIAL head replaces the pinned revision, a NOT-OFFICIAL one is discarded and the pinned revision kept, and an INCONCLUSIVE one escalates.
  - Fallback, only by an approved escalation: bartowski's Q4_K_M of the same model. Third-party fine-tuned MTP heads are excluded; they are noted in docs/plans/project-plan.md as an idea for a later step.
  - Sampling: the model card's recommended thinking-mode values as T-206 records them (expected temperature 1.0, top_p 0.95, top_k 20, min_p 0), including any presence or repetition penalty the card lists, set as llama-server defaults in the shared server config of both arms. A difference from the expected values is applied, not escalated.
  - No head-to-head with Ornith is run: the switch is Zack's judgement (decision point 1), recorded by T-201 with the fact that no public benchmark compares the two models. Ornith with b12208 stays installed as the fallback until both gates of D33 pass; then Zack moves its GGUF to the HDD with T-222's script.
- D22 llama.cpp pin. The pinned build is a b-tag at or after b12969 (the first release that loads Qwen4). Pin day is the later of 14 December 2026 and the day every card the pinned GPU work needs is done or accepted (T-201, T-202, T-205, T-206, T-207, T-209, T-213 and T-228). T-203, T-204, T-208, T-210, T-211 and T-212 are built in parallel and gate only the cards that use them. On pin day, T-214 pins the newest b-tag whose GitHub release was published at least 7 days earlier (7 × 24 hours before the moment T-214 reads the list). It is built by scripts/build-llama-pinned.sh (T-205) into its own tree third_party/llama.cpp-<tag>/ (source and build together), with Step 0's CMake flags, and its build information is written to data/env/step2/build-info-<tag>.json. b12208 (third_party/llama.cpp and data/env/build-info.json) is never touched. T-228 builds the newest tag of its day into third_party/llama.cpp-scout-<tag>/ for first light and scouting; nothing measured on a scout build is evidence. Every build is compiled with the nvcc that A44 recorded.
- D23 Arms. Both arms use: the D21 model; the pinned llama-server with the configuration T-216 selects, in configs/bench/step2/server/qwen4-64k.toml (one slot, 65,536 tokens per slot, no global --reasoning-budget); plain dsh 0.2.1-rc.5 rendered by the Step 2 template configs/bench/step2/harness/dsh.cordis.patch.yml.tmpl, which differs from Step 0's template only where T-209 records; and the effortctl proxy in the request path, started fresh for every run.
  - The baseline effort level is high, Zack's choice of 8 December 2026, written to arms.toml as `effort_level`. dsh asks for it on every main and compaction request in both arms; in arm E the proxy may then change the level and set a budget as the frozen policy allows. T-206 records the model card's recommended effort for agentic coding, if it gives one, and T-215 the template's default level; the report states both beside the result.
  - Arm B (baseline): the proxy in pass-through mode. Arm E (effortctl): the proxy in policy mode with the frozen policy (R28). The proxy's mode is the only difference between the arms.
  - Pre-decided fallbacks, applied identically in both arms with no escalation: if T-213 or T-215 finds that dsh cannot ask for the level on every main and compaction request, the proxy sets it (arms.toml `enforce_effort = true`); if dsh's requests carry sampling fields that differ from D21's, the Step 2 template sets D21's values if it can, and otherwise the proxy removes those fields so the server defaults apply (arms.toml `strip_sampling = true`). These, with R30's re-attachment, are the only things the proxy may change in pass-through mode.
- D24 Tasks. Tier A is the 54 admitted milestone tasks of data/bench/sets/milestone.json, in that file's order (43 were run in Step 1, 11 were not). No new Tier A task is admitted. The 10 dev tasks of data/bench/sets/dev.json are used only for scouting, recon, the probe, the dev smoke runs and policy work. The reserved pool stays untouched (D12). Tier B is about 15 new tasks (D25), reported separately and never pooled with Tier A. Every Tier A table carries the label "pre-release tasks, contamination not excluded"; every Tier B table carries "synthetic tasks created after both models' release". A pass-rate-by-creation-month table for Tier A is declared now as exploratory (R20).
- D25 Tier B generation. About 15 Python tasks, built SWE-smith-style: each injects one bug into the code of a repository from the dev or milestone set, at that task's admitted base commit, inside that task's admitted image. No new image is downloaded and the reserved pool is never used. Only repositories whose licence is in D17's permissive list are used, at most 2 Tier B tasks per repository. Candidates are taken in an order fixed by a shuffle with the public seed 20261208.
  - Bug injection uses SWE-smith's procedural modifications if T-208 finds SWE-smith usable as an isolated tool (permissive licence, a release at least 7 days old, runs offline on our images, needs no API key); otherwise a small built-in AST mutator with the same kinds of change (operator swap, off-by-one, removed condition, swapped arguments, wrong default, removed statement).
  - The task image's repository has no history: a single orphan root commit holds the bugged tree, every other ref (branches, tags, remote-tracking refs, stash) is deleted, the reflog is expired and unreachable objects are pruned. The repository's __pycache__ directories are removed, and no other copy of the unmutated code may remain anywhere in the image (R31 (h)). The report states that Tier B repositories have no history, unlike Tier A's.
  - FAIL_TO_PASS is the set of tests that fail with the bug and pass with the reference fix (the reverse of the injection); PASS_TO_PASS is the set of tests in the same test files that pass in both states.
  - Three separate contexts: the generation job chooses and validates the bug; a fresh subagent writes the problem statement from the failing tests' names and assertion output only (traceback frames in changed files removed), as a user's bug report (what happens, what was expected, how to reproduce), naming no file or line of the fix and containing no code from the fix; a second fresh subagent reviews each task (R31 (i)).
  - The generation job (T-208) validates up to 20 candidates, stopping at 20 validated or 60 candidates processed; T-220 writes statements, reviews and admits them in the seed order until 15 are admitted. Admission follows R31.
- D26 GPU budget. Step 2 has its own ledger, data/bench/gpu-ledger-step2.jsonl, in which every line carries a kind.
  - Counted kinds are pilot, milestone and tierb: hard cap 80.0 GPU hours. The soft target of 65.0 is the threshold above which Tier B drops to 1 run per arm (R26); a projection between 65.0 and the pause threshold of R25 proceeds without a decision (Zack, 8 December 2026).
  - Uncounted kinds are logged and reported but do not count towards the budget (Zack listed recon, scouting, the probe, gate runs, dev smoke runs and daytime setup, and on 8 December 2026 confirmed the single policy check as uncounted, with the step's worst case below 114 GPU hours). Each has a cap; reaching it stops the work and escalates: recon 4.0 (T-202, T-215), scouting 4.0 (T-228, T-213), gate 1.0 (T-214, T-217), probe 6.0 (T-216), devsmoke 9.0 (T-218), policy 9.0 (T-219), setup 0.5 (any other GPU use a card names). The uncounted caps add up to 33.5 hours, so the step's worst case is 113.5 GPU hours; the planning chat's estimate of the uncounted use is about 20 hours (an estimate, not a measurement). The caps live in configs/bench/step2/budget.toml.
- D27 Executor model and reviews. Claude Code's model stays deepseek-v4.1-flash-1017 (docs/recon/executor-model.txt; only Zack changes it, with the command the planning chat gives); it never takes part in a benchmark run. Reviews are post-only, at most 2 cycles, from a fresh session that did not do the work. Because Step 1's reviewer calibration missed an acceptance criterion with no test, every code card's manual acceptance item includes "every acceptance item has a test or a recorded check", and the reviewer checks it.
- D28 Downloads. Approved by this plan: the D21 main model files and the separate Q8_0 MTP head (downloaded for D21's head check, and used only if it is official), each downloaded at most twice (a head-rule replacement or a pin-day refresh; a third download escalates), written directly to models/qwen4/<revision>/ in the main checkout with no second copy in a cache; HTTP range reads of Qwen's official safetensors for D21's head check, at most 1 GB in total; llama.cpp sources by git for the scout tag and the pinned tag; effortctl's Python dependencies (aiohttp and what it requires), each release at least 7 days old when locked and under a permissive licence; SWE-smith and what it requires, only as an isolated tool if T-208 adopts it, at most 1 GB in total. No Docker image is pulled; Tier B images are built locally. Anything else over 1 GB escalates.
- D29 Publication and licences. effortctl's code is MIT; data and write-ups are CC BY 4.0; write-ups are for GitHub only.
  - Public in the repo: code, configs, run records (no transcript, no patch, no request body), analysis, reports, the Step 2 ledger, Tier B task metadata (ids, repositories, licences, test lists), their problem statements and bug patches (every Tier B repository's licence is permissive, D25).
  - Proxy logs are transcripts: they stay out of git (data/bench/transcripts/, gitignored) and are published at release only under D17's rules for Tier A and the permissive-licence rule for Tier B, after the scrub, in an archive under GitHub's 2 GiB asset limit.
  - effortctl is built in this repo as a self-contained uv project in effortctl/ under its working name, defined in one place, with a tested rename script. At release it is split into its own public repository with its history (T-227) and renamed there to the name Zack gives at the release gate. The umbrella repo keeps effortctl/ under its working name, so v0.3.0's records, hashes and commands stay valid; effortctl/README.md points to the new repository.
  - The Step 1 addendum (the creation-month table, E-018 rule 4) is published with v0.3.0 as reports/bench-addendum-months.md.
- D30 Running. GPU work that takes hours runs as series sessions that Zack starts with scripts/step2-campaign.sh and that run continuously until a stop condition (R27). There is one command for a graceful stop, one for a read-only health check, and a watchdog inside the runner (T-210). Zack reaches the PC directly or through a Moonlight terminal; the health check and the stop commands also work as plain one-line commands over SSH, which Zack may set up himself as a fallback (the plan never enables sshd). Shorter uncounted GPU work (first light, scouting, recon, probe, gates) runs inside its card's session after Zack's go. Zack does not update the kernel, the NVIDIA driver, CUDA, Docker or the BIOS from T-202 until T-227 is done (R23).
- D31 effortctl. A localhost HTTP proxy in its own uv project effortctl/ (a workspace member of the repo). It forwards every method and path to llama-server, streaming and non-streaming, and logs every request and response in full (Authorization headers removed) as JSONL per run, compressed by the runner with `zstd --long=27` after the run. For each streamed reply it logs the times of the first reasoning delta, the first non-reasoning delta and the last delta. Its upstream client uses a 10-second connect timeout and no read or total timeout. It has two modes:
  - pass-through: request and response bytes are forwarded unchanged, except what D23's fallbacks and R30 allow, identically in both arms;
  - policy: per request it may also set two stock request fields, the reasoning effort (one of the template-valid levels) and the per-request reasoning budget (the field the pinned llama-server accepts, recorded by T-215); nothing else in a request or a response is changed.
  The policy's inputs are the request body (messages, roles, tools, tool calls and tool results, earlier assistant replies and their reasoning) and the proxy's own record of earlier requests in the same run; never the task id, the arm, tests, repository files or anything else. The policy is deterministic. It is a table in effortctl/policies/<name>.toml that maps turn classes to a level and a budget, plus fixed code rules, and its SHA-256 is recorded in every run record. Turn classes: first (no assistant message yet); compaction (matches the compaction classifier T-215 records); error (the last message is a tool result matching the policy file's error patterns); repeat (the last assistant tool call has the same name and arguments as the one before it); success (the last message is any other tool result); other. Budgets are chosen from {none, 1024, 2048, 4096, 8192, 12288} tokens; levels only from the template-valid set, and only if R29 found switching cache-safe.
- D32 Decision point. After T-218's dev smoke runs, T-218 computes these shares of pooled agent time from R22's per-request fields (requests run one at a time, so their times add up):
  - reasoning: for each main request, the time from the reply's first reasoning delta to its first non-reasoning delta (or its last delta if there is none);
  - output: for each main request, predicted_ms minus its reasoning time;
  - cache-miss prefill: prompt_ms of main requests whose cache_n is smaller than the whole prompt (prompt_n + cache_n) of the previous main request in the same run;
  - other prefill: prompt_ms of the other main requests;
  - compaction: prompt_ms + predicted_ms of compaction requests and any other auxiliary requests (for example titles);
  - non-server: agent time minus the sum of prompt_ms + predicted_ms over all requests.
  Reasoning control stays the step's tool if the reasoning share is at least every other share and at least 15.0% of agent time. Otherwise T-218 escalates with the shares; the planning chat and Zack decide whether the step changes. The Step 1 analysis's definitions (A55) are quoted beside these for context only.
- D33 Gates (Zack's, 7 and 8 December 2026).
  - Speed gate (R32), at 32K depth with the best working configuration: a median of at least 60.0 tok/s continues; from 40.0 up to 60.0 pauses and escalates; below 40.0 escalates with the recommendation to fall back to Ornith on b12208 (a re-plan). T-228's first-light reading, which is not evidence, escalates early if its median is below 40.0.
  - Quality gate (R26): a pooled pilot pass rate below 25% pauses and escalates.
  - After both pass, Zack moves Ornith's GGUF to the HDD with T-222's script.
- D34 Machine use during sessions. Sunshine and light desktop use are allowed during series sessions; heavy use (compiling, games) adds timing noise. Every run record carries the mean and 95th percentile of CPU use by processes outside the run (sampled every 30 seconds). Runs are never excluded for it; the report lists runs whose mean exceeds 25% (exploratory). A session start refuses if CPU use outside the run averages above 50% over 60 seconds; scripts/step2-campaign.sh implements this check itself from configs/bench/step2/quiet-check.toml (no Step 0 script changes). Each session snapshot records whether Sunshine is running, whether it holds UDP sockets in ports 47998 to 48010 (a likely active stream), and whether any Sunshine process appears on the RTX card (`nvidia-smi pmon`, sampled every 30 seconds through the session, so an active stream is seen); one that does makes the health check show WARNING.
- D35 Shared interfaces.
  - Series runner state: the live state of each series (status.json with the status, reason word and counters; the heartbeat; the stop request; the runner lock and pid) lives in data/bench/cache/step2-series/<series>/ in the main checkout (gitignored; rule 3). The runner, `step2 series status`, scripts/step2-campaign.sh and scripts/step2-health.py all use that directory. Every session also writes two new files to data/bench/env/step2-sessions/: <series>-<start UTC>-start.json (the snapshot) and <series>-<start UTC>-summary.txt, whose first line is the series' status line at the session's end; "the newest session summary" means the newest such file for that series.
  - Tier B job state: /mnt/data/local-ai-research/data/bench/cache/tierb-job/ (gitignored, in the main checkout) holds the job's code copy (code/), status.txt with its one status line, heartbeat.txt, its log, its records file and one directory per candidate (T-208). Cards in the main checkout read status.txt directly or through `smallbench tierb status`. Although the job runs from its code copy, it uses the main checkout's shared locks (.locks/gpu.lock, the image manager's lock and any other lock A50 found) and the image manager's shared state, found by the git-common-dir method of rule 4, so its image loads and evictions are serialised with GPU work; it writes no tracked file of the main checkout.
  - GPU-busy flag: every Step 2 GPU tool (`step2 run-unit` and the probe tools) and every hand-started server in a card writes data/bench/cache/gpu-busy in the main checkout, holding an expiry time 20 minutes ahead, when it starts and again when it ends; the Tier B job does not start an operation while an unexpired flag exists. So the job stays asleep through the short gaps between one card's GPU uses, and a flag left by a crash expires by itself.
  - Command group: T-209 creates `smallbench step2` in src/smallbench/commands/step2.py. It discovers every module src/smallbench/step2/cli_*.py that defines `register_step2(step2_subparsers)`. Later cards add subcommands only through such modules (T-210: cli_series.py; T-211: cli_analysis.py; T-212: cli_probe.py) and never edit step2.py.
  - configs/bench/step2/arms.toml: top-level keys `effort_level` (string, "high"), `reattach_reasoning` (bool, R30), `enforce_effort` (bool, D23), `strip_sampling` (bool, D23), `effort_field` and `budget_field` (strings, set by T-215); one table per arm, `[arms.B]` and `[arms.E]`, each with `server_config`, `harness` ("dsh"), `harness_version` ("0.2.1-rc.5"), `proxy_mode` ("passthrough" or "policy") and `policy` (a path under effortctl/policies/).
  - configs/bench/step2/limits.toml holds run, cap and watchdog limits only (pilot_cap_minutes, cap_candidates, smoke_cap_minutes, devsmoke_cap_minutes, max_requests, runs_per_arm, overhead_minutes, watchdog_no_progress_minutes, watchdog_grace_minutes, root_min_free_gb, data_min_free_gb). Step 1 code keeps reading configs/bench/limits.toml for its storage and image limits.
  - data/bench/runs/s2-measured/scope-reduced.json (written once, only under a decision): `campaign`, `decision` ("E-NNN"), `blocks` (the ids of the complete blocks the scope is reduced to, per campaign), `set_utc`; when it exists it replaces scope.json's block count for status, verify, the criteria and the reports, which state that the scope was reduced by that decision.
  - data/bench/runs/s2-measured/scope.json (written once; set-scope refuses if it exists): `campaign` ("s2-measured"), `cap_minutes` (number), `tierb_runs_per_arm` (1 or 2), `rule` ("R26" or null), `decision` ("E-NNN" or null), `set_utc`. Every check compares numbers as numbers, never as text.
  - data/bench/analysis/s2-pilot.json: `verdict` ("SET" or "PAUSE"), `cap_minutes`, `tierb_runs_per_arm`, `reasons` (list of words), `valid_runs`, `pass_rate_pilot_cap`, `margin_hours`, and `per_cap`, keyed "20", "30" and "45", each with `exceed_share`, `pooled_rate`, `block_hours`, `projected_total_tierb2` and `projected_total_tierb1`.

**Step 2 measurement rules (declared 8 December 2026, before any Step 2 data)**

- R20 Declared comparison and "x% better". Step 1's R8 (outcome), R9 (statistics), R11 (run protocol, with the clauses R22 replaces), R12 (link, per session instead of per night, with R27's short-session rule), R15 (Tier A admission), R17 (infrastructure errors, extended by R27), R18 (re-scoring) and R19 (secrets) apply as written in docs/bench/design.md, with arms B and E in place of S and T: Δ = R_E − R_B, and the time ratio is exp(mean over included tasks of (m_iE − m_iB)). R10, R13, R14, R16, D13 and D14 are replaced by R20, R23, R24, R25, R26 and R27. Then:
  - The primary result is the agent-time ratio E/B on Tier A. Its headline is "effortctl changed agent time by x% (95% CI a% to b%)", with x = 100 × (1 − ratio) and the interval limits mapped the same way; a positive x means faster. The verdict is FASTER if the ratio's 95% upper limit is below 1, SLOWER if its lower limit is above 1, and NOT DETECTABLE otherwise.
  - The guard is Δ, with its interval, the ratio R_E / R_B under R9's rule, and the achieved-design smallest detectable difference. The guard statement is "solved rate fell" if Δ's upper limit is below 0, "solved rate rose" if its lower limit is above 0, and otherwise "no detectable change in solved rate; the design could detect a drop of <SDD> pp".
  - The headline sentence is the verdict, the time result and the guard statement together. Tier B gets the same metrics in its own section, labelled secondary; if Tier B runs 1 run per arm, its within-task variances are taken from Tier A and labelled so.
  - Exploratory, never results: the Tier A pass-rate-by-creation-month table (pooled and per arm, after COMPLETE); per-arm shares of agent time (D32's definitions); reasoning tokens per run; cache reuse; replies at the response limit; compaction events; the effort and budget distribution in E; proxy overhead; generation speed; CPU use outside the run. The censoring check of R21 is a declared check, not a result.
  - Pilot, smoke, first-light, scouting, recon, probe and dev runs are never results; pilot runs enter Tier A results only re-scored under R18.
  - Planned sensitivity, from Step 1's variance components (Ornith, so Qwen4's will differ) with SE_proj and 2.80 × SE: Tier A, 54 tasks at 2 runs per arm, about 12.6 pp and a time ratio of about 1.152; Tier B, 15 tasks at 2 runs per arm, about 23.9 pp and about 1.308. <!-- derived: Step 1 v_task/w components from docs/step-1-closeout-snapshot.md §5, SE_proj(N) = sqrt((v_task + (w_S + w_T)/2)/N), SDD = 2.80 x SE, planning chat 2026-12-08 -->
- R21 Censoring. A run stopped by the time cap has t = the cap in R9, so the primary estimand is agent time truncated at the cap; the report says so beside every time result and gives the pooled share of runs at the cap. A censoring-aware check is computed only after the series is COMPLETE:
  - (a) the share of runs at the cap per arm and its paired difference E − B, with an interval from R9's two-level bootstrap;
  - (b) a log-normal accelerated-failure-time model fitted by maximum likelihood to ln t of the valid Tier A runs, right-censored at the cap for runs stopped by the time cap, with task fixed effects and one arm effect, giving the time ratio exp(arm effect). Tasks whose runs are all censored are left out of the fit (under fixed effects they carry no information about the arm effect), and their number is reported. Its 95% interval comes from 2,000 resamples of R9's two-level bootstrap, refitting each; resamples that fail to converge are counted, and if more than 5% fail, the check reports "not estimable".
  - The report shows (b) beside the primary ratio, and flags "censoring may matter" if (b)'s point estimate lies outside the primary's 95% interval or (a)'s interval excludes 0. The flag changes no result.
  - The fit uses only packages already in uv.lock (A53); if none provides an optimiser, an EM fit with numpy or the standard library; a new dependency escalates.
- R22 Run protocol (changes to R11). R22 replaces R11's clauses on the Step 0 dsh template (Step 2 uses its own template, D23) and on scripts/launch-server.sh (STEP2_LAUNCH_CMD, T-205).
  - A fresh llama-server and a fresh effortctl proxy are started for every run, and stopped after it (proxy first). The proxy's upstream is the server; the container's unix-socket bridge connects to the proxy, never directly to the server. /props, read directly from the server, must report a per-slot context of 65,536 tokens, otherwise the run is not started and the series status becomes ESCALATE. The proxy's health endpoint must answer before the agent starts.
  - Per request, the run record keeps, from the proxy log and paired exactly by request id: the request kind (main, compaction or other); the server's `timings` (prompt_n, cache_n, predicted_n, prompt_ms, predicted_ms); the server response's OpenAI-style `usage` fields (prompt_tokens, completion_tokens, total_tokens, and prompt_tokens_details.cached_tokens if present); the reasoning effort and budget fields as sent upstream; the turn class (computed in both arms); the three delta times of D31; the HTTP status and its R27 class; and the reasoning token count, obtained after agent end and before the server stops by sending each reply's reasoning text to the server's /tokenize. T-215 records which identity between usage and timings holds on the pinned build (expected prompt_tokens = prompt_n + cache_n) and checks it on every request from then on. dsh's own per-step usage events are kept in the record as a separate list, never attached to requests. This replaces Step 1's order-based attachment (the bug T-204 documents).
  - The run record also keeps: the proxy mode, the policy file and its SHA-256, the arms.toml flags in force, the MTP setting, the model and server SHA-256s, the chat template's SHA-256 from /props, the server's start time (start to healthy), the server process's major page faults and swap growth, minimum free VRAM from 2 Hz telemetry, the proxy log's SHA-256, the mean and 95th percentile of CPU use outside the run, and the ledger kind.
- R23 System identity (replaces R13). data/bench/env/step2-baseline.json (written by T-220) records: the kernel; the NVIDIA driver and its CUDA version; nvcc's version; the Docker version; the libcudart that llama-server loads and its SHA-256; the pinned llama-server's SHA-256; the SHA-256 and the size, mtime and inode of every model file in use; the dsh lockfile's SHA-256 and a SHA-256 over the installed dsh tree; the Node.js runtime's SHA-256; a SHA-256 over effortctl/src and effortctl/policies; the SHA-256 of docs/recon/bench-commands.env; and a SHA-256 over configs/bench/step2/. Every series session compares all of them when it starts (hashing the model files in full only there) and, before every block, compares every value except the model files' SHA-256, for which it compares size, mtime and inode. On any difference it refuses or stops and sets ESCALATE. Measurement resumes only after an approved decision that names how the change is checked.
- R24 Frozen code (replaces R14). The first session of series s2-measured records its commit. Every later session and every block start only if there is no uncommitted change and no committed change since that commit under src/, effortctl/, scripts/, configs/, pyproject.toml, uv.lock or docs/recon/bench-commands.env. Data, docs, reports and workflow bookkeeping may change. The effortctl policy is frozen from that commit too (R28). A code change after the first session needs an approved decision. The plan lands every code change before that session: T-222 is written before T-220, and T-220 S1 checks that every earlier card is accepted.
- R25 Budget (replaces R16). Ledger lines follow R16: a `start` line is written and flushed before the server starts and an `end` line after it stops; a `start` with no `end` is counted as its reservation (cap + O) unless the run's own record gives its real end.
  - Hard cap: 80.0 counted GPU hours. A block, or the rest of a partial block, starts only if the counted total plus its attempts still to run × (cap + O) is at most 80.0; if it does not fit, the series stops with the status BUDGET. A re-run starts only if the counted total plus (1 + the block's units not yet run) × (cap + O) is at most 80.0; otherwise that unit is excluded instead.
  - Pause threshold: 80.0 minus the margin m = 4 × (cap + O) − the projected block hours, both in hours. The margin keeps room for the last block's worst-case reservation, so a scope that fits its projection can finish.
  - After the pilot, at every block boundary, the series projects the counted total as: counted so far + the remaining Tier A blocks × block hours + the remaining Tier B blocks × block hours × (Tier B runs per arm / 2). Block hours are R26's projected block hours at the decided cap until 3 post-pilot Tier A blocks exist, then the mean actual hours of post-pilot Tier A blocks. If the projection exceeds the pause threshold, the series stops with the status BUDGET and starts nothing more until an approved decision.
  - Reservations: a run reserves cap + O. Every other GPU use writes one ledger start/end pair per server start, reserving 1.5 × its expected server lifetime, at most 30 minutes: each probe tool states its expected lifetime in docs/bench/step2/probe-tools.md, and a canary or a hand-started server reserves 15 minutes unless its card states otherwise.
  - Uncounted kinds: a GPU use of an uncounted kind starts only if that kind's total plus its reservation is within its D26 cap; otherwise the work stops and escalates with the reason "uncounted cap".
- R26 Pilot, cap and scope (replaces D13).
  - The first 8 blocks of campaign s2-milestone are the pilot, run with the pilot cap of 45 minutes. The pilot ends after 8 complete blocks, or earlier if the next block could take the counted total past 20.0 GPU hours (the worst-case check of R25, so 20.0 is a strict limit); the series then stops with the status INTERIM (a stop Zack asked for).
  - T-221 renders docs/bench/step2/pilot-decision.md and data/bench/analysis/s2-pilot.json, blind to the comparison (R34), from valid pilot runs only. For each cap c in {20, 30, 45} they give: the share of valid pilot runs whose agent time exceeds c (a run stopped at the 45-minute cap exceeds every c); the pooled resolved rate re-scored at c, labelled "pilot, not a result"; the projected block hours at c = 4 × (the mean measured non-agent server time per attempt + the mean over valid pilot runs of min(agent time, c)); and the projected counted total = the counted hours so far + (54 − completed pilot blocks) × block hours at c + the number of admitted Tier B tasks in data/bench/sets/tierb.json × block hours at c × (Tier B runs per arm / 2), for Tier B runs per arm of 2 and of 1.
  - Cap rule (Zack's): the smallest c whose exceed share is at most 25%; if no candidate meets that, 45, and the share is reported. Tier B runs per arm: 2 if the projected total at the chosen cap with Tier B at 2 runs per arm is at most 65.0, otherwise 1. N is 54 Tier A tasks and every admitted Tier B task; it is not chosen.
  - The document includes the pooled diagnostic of how pilot runs ended, by category: resolved; failing patch; empty patch; time cap; request cap; a reply at the response limit ended the run; transport or other infrastructure error; configuration error (R27); other. It also gives compaction events and replies at the response limit per run (minimum, median, maximum).
  - T-221 pauses and escalates instead of setting the scope if any of these holds: fewer than 24 valid pilot runs; a pooled pass rate at the pilot cap below 25% (the quality gate of D33) or above 80%; a projected counted total at the chosen cap above R25's pause threshold even with Tier B at 1 run per arm; any configuration error (R27) in a pilot run; more than 10% of pilot runs ended by a reply at the response limit; more than 5% of pilot units excluded as infrastructure errors. Otherwise T-221 sets the scope by this rule, with no decision needed, and records it.
  - This is treatment-blinded adaptive cap selection from pooled data that also enter the results; the methodology and the report say that the intervals do not account for choosing the cap from the same data, and never present the results as an independent fixed-cap validation.
- R27 Sessions, blocks, stops, upstream errors and the watchdog (replaces D14's whole-block-per-night rule; extends R17).
  - Every Tier A task gets one block of 4 runs, 2 per arm, in the order (a, b, b, a); every Tier B task gets the same, or, at 1 run per arm, (a, b). (a, b) is (B, E) if `random.Random(20261208 + p).randrange(2)` is 0 and (E, B) if it is 1, where p is the task's 0-based position in its campaign's plan. The order actually run is recorded.
  - Every run stops at its time cap (agent time, R11) or at 200 completion requests; a run that hits either limit is unresolved. Every attempt's server lifetime is limited to the cap plus the overhead reservation O by the server watchdog of D14. O is 6 minutes until T-215 sets it by D14's rule (the larger of 5 minutes and 1.5 × the longest non-agent server time, now including the proxy's start and stop and the reasoning tokenization, rounded up to a whole minute).
  - A session runs units in plan order until one of: the series is COMPLETE; the pilot ends (INTERIM); BUDGET; ESCALATE (R12, R23, R24, a configuration error, an uncounted cap); a stop request; the watchdog. `stop` finishes the current block and then stops; `stop-soon` finishes the current run and then stops, and the next start resumes the partial block first, its remaining units in their planned order (the records mark block_interrupted). Both clean up containers, the proxy and the server and write a session summary.
  - R12 per session: a session with at least 15 minutes of GPU load and fewer than 20 counted link samples is "link unverified" and ends with ESCALATE; a shorter session is recorded as "short, link unverified" without ESCALATE. Counted samples other than "4, 8" are judged as R12 says.
  - Upstream responses on the request path are classed: a connection failure or a 5xx is an infrastructure error of the attempt; a 400 whose body says the prompt exceeds the context is `context_overflow`, recorded, and the run continues or ends as dsh handles it (an outcome, not an error); a 400 that names a reasoning or template field on a main or compaction request is a configuration error, which ends the session with ESCALATE; any other 4xx on a request of kind other (for example a title request) is recorded and not an error. B11 counts main and compaction requests only.
  - Watchdog triggers: outside agent time (server start until agent start, and agent end until evaluation end), no progress (no new token from the server, no log or file growth and no CPU use by the run's processes) for W minutes; agent time past the cap plus G minutes (a cap that failed to end the run); the server or proxy process dying; free space below the E-022 minimums (root 10 GB, /mnt/data 20 GB). Stalls inside agent time are left to the run's own time cap. W is 10 and G is 2 until T-215 sets them from recon data (W at least 10).
  - Watchdog actions: a clear infrastructure failure of the current attempt (server or proxy died; a CUDA error or out-of-memory in the server log; the container failed; an image load failed after its retries; the harness failed to start; a transport ending; a 5xx) makes the attempt an infrastructure error, and its unit gets R17's single automatic re-run in the same block, subject to R25's check. Any other trigger, a second infrastructure error in the same unit, or 3 consecutive attempts ending in infrastructure errors stops the session cleanly with the reason recorded (health shows STOPPED), and the next step goes through the planning chat.
  - Crash recovery: if the runner dies (crash, reboot or kill), its status is left RUNNING with no live process; health reports STOPPED with the reason STALE, and `start` refuses. `reset-stale` works only when no runner, llama-server, effortctl proxy or smallbench container is running and the GPU lock is free; it marks the interrupted attempt as an infrastructure error of kind `interrupted` (R17's re-run then applies at the next start) and sets the status to STOPPED with the reason word interrupted. No decision is needed: Zack runs start again.
- R28 Policy tuning. The effortctl policy (effortctl/policies/ and the code that applies it) is designed only from dev tasks: T-218's dev smoke records. T-219 checks it on dev tasks. No milestone or Tier B task, and no Step 1 milestone transcript, is read to design or tune it. The policy is frozen at T-219's commit, and R24 holds it from the first s2-measured session.
- R29 Effort switching and the prompt cache. T-213 (scouting) and then T-215 (officially) find where Qwen4's template writes the effort level (quoting the template lines) and run the 3-turn test: conversation X with levels high, low and high on turns 1 to 3, and conversation Y with high on all three, with the same messages, recording prompt_n and cache_n per turn. Switching is cache-safe if, on turns 2 and 3, X's cache_n is at least 0.95 × Y's. If it is cache-safe, the policy may change the level per request. If not, effortctl keeps the D23 level for the whole conversation (as in B) and controls reasoning only through the per-request budget, provided T-215 shows that the budget field changes neither the rendered prompt (/apply-template output identical with and without it) nor the cache (cache_n at least 0.95 × the control's). If the budget field fails that check too, escalate. Whichever way switching goes, budgets other than none are used only if the budget field passed that check; otherwise arms.toml's budget_field is "none" and every budget in the policy is none.
- R30 Reasoning re-attachment. T-215 checks whether dsh resends earlier reasoning in the form the template expects (reasoning_content on assistant messages). If it does, the proxy never changes messages. If it does not, T-215 runs 2 dev tasks in the B configuration, each once with and once without proxy re-attachment (the proxy keeps each reply's reasoning and puts it back into later requests' assistant messages that lack it), at a 20-minute cap. Re-attachment is adopted, in both arms identically, if pooled cache reuse rises by at least 10 percentage points and no configuration error occurs; otherwise messages stay untouched. The outcome is written to configs/bench/step2/arms.toml and fixed from then on.
- R31 Tier B admission. A Tier B task is admitted only if, in its built image:
  - R15 (a) to (c), (e) and (f) hold, with (e) printing 0.2.1-rc.5 (checked by the generation job);
  - (g) the repository is at its single root commit with a clean working tree;
  - (h) `git rev-list --all --count` prints 1; `git cat-file -e <the original base commit>` fails; `git reflog` and `git stash list` print nothing; there is no ORIG_HEAD; `git fsck --unreachable` reports nothing; HEAD's branch is the only ref; the repository holds no __pycache__ directory; and, searching the whole container filesystem except /proc, /sys and /dev, no file other than the mutated file has the same content as the original (unmutated) version of the mutated file (compared by SHA-256 among files of equal size), and no file that is not a tracked file of the task repository (so site-packages, build/, *.egg-info and untracked files) contains any restored block, a restored block being a line restored by the reference fix together with the lines just before and after it in the original file, compared with surrounding whitespace stripped, and counted only if it holds at least 20 non-whitespace characters (this catches non-editable installs and build copies without rejecting common idioms that also appear elsewhere) (checked by the generation job);
  - (d) no line of the reference fix of 20 or more characters appears in the problem statement, and the statement names no path of a changed file (checked by T-220 after the statement is written);
  - (i) a fresh review subagent, not the generation job and not the statement writer, reads each candidate's statement, injected diff and FAIL_TO_PASS, in the order of the seed-20261208 shuffle, and confirms that the statement describes a real, observable failure, does not give the fix away, and is solvable from the statement and the repository; a candidate it rejects is rejected (T-220).
  Records go to data/bench/admission/tierb-records.jsonl (append-only, the newest record per task wins), with the repository licence.
- R32 Speed gate measurement. On the T-216 configuration, with MTP as T-216 selected, after one warm-up request: 5 requests, each the fixed prompt in docs/recon/step2/speed-prompt.json (built by T-215: the first 32,768 tokens, by the server's /tokenize, of the source files of the first dev task's repository in sorted path order, followed by a fixed instruction asking for a code change), reasoning effort high, the D21 sampling, max_tokens 1,024, and `cache_prompt: false` in each request so no earlier prompt is reused. The speed of each request is timings.predicted_per_second; the gate uses the median of the 5. Recorded in docs/recon/step2/speed-gate.md.
- R33 MTP output check and soak. For each candidate (draft depth 1, 2 or 3; the built-in head and, if D21 allows it, the separate Q8_0 head):
  - Output check: the 20 fixed prompts in docs/recon/step2/mtp-prompts.jsonl (built by T-215 from dev-task problem statements and code-continuation snippets), reasoning effort high, temperature 0, top_k 1, 256 tokens, MTP on against MTP off. It passes if at least 18 of the 20 outputs are identical, and every divergent output first diverges after its 32nd token at a position where the MTP-off top-2 log-probability gap is below 0.5 nats.
  - Soak, for the depth-2-or-3 candidate with the highest decode speed among those that pass the output check (and, if it fails the soak, the next one, and so on): 10 generations of 2,048 tokens on the speed-gate prompt and 2 dev-task runs at a 20-minute cap, with no server crash and no CUDA error or illegal-memory-access message in the server log.
  - Depth 2 or 3 is allowed only if both pass; depth 1 needs only the output check. If even depth 1 fails, MTP is off, and the speed gate is judged on the best working configuration.
- R34 Blinding. No per-arm figure (outcome, time, tokens, effort or budget) of campaign s2-milestone or s2-tierb is computed, printed or reported by any session, tool, health check or brief before series s2-measured is COMPLETE; the campaign's own bookkeeping keeps such values internal. The health check shows the task and run index, never the arm or the proxy mode. Proxy logs carry the mode, and before COMPLETE they are read only by the runner's own checks, which report pooled counts. Dev runs (T-218, T-219) are not blinded.

**Step 2 success criteria (fixed 8 December 2026, before building)**

- B8 Completeness. Every block in the decided scope, in Tier A and Tier B, has for each of its units an effective result or an R17 exclusion, and at most 5% of all units are excluded as infrastructure errors.
- B9 Validity. Every Tier A task has an admission record that passes R15, and every Tier B task one that passes R31.
- B10 Context. Every run record of both arms shows a per-slot context of 65,536 tokens from /props.
- B11 Request integrity. In every run of s2-measured, every main and compaction request reached llama-server with a template-valid reasoning effort (in B, the D23 level on every request; in E, only levels and budgets the frozen policy allows), and no main or compaction request met a configuration error (R27).
- B12 Window. Arm B's resolved rate on Tier A lies between 20% and 80% inclusive. Arm E is reported and flagged if outside.
- B13 Sensitivity. The report states the measured variance components and, for Δ and for the time ratio, both the achieved-design and the projected complete-design smallest detectable difference of R9 at the achieved N, for Tier A and for Tier B. There is no detection target.
- B14 Budget. The counted total in data/bench/gpu-ledger-step2.jsonl is at most 80.0 GPU hours, and every uncounted kind is within its D26 cap.
- B15 Proxy neutrality. Tests prove that pass-through mode forwards request and response bytes unchanged except for what D23's fallbacks and R30 allow, and T-215 recorded the proxy's measured overhead per request.
- B16 Release. The release checklist of T-226 is complete; v0.3.0 is published with green CI on the tagged commit; and the tool's own public repository is published with its history, licence, README, changelog, green CI and a tagged release.

## Assumption register

- A40: the repo is on main with a clean tree; origin is github.com/ZHarvett/local-ai-research and is public; tags v0.1.0 and v0.2.0 exist locally and on origin and step-1-final exists locally; HEAD contains the Step 2 import commit; the number of local commits not on origin is recorded; no llama-server is running; .locks/gpu.lock is free — checked by T-202
- A41: `bash scripts/wf.sh status` lists only T-201 to T-228; `bash scripts/wf.sh open-escalations` prints nothing; the next escalation id is E-041; PLAN-ADDED.md holds no card — checked by T-202
- A42: `git log --all --format=%B | grep -ciE 'co-authored-by'` prints 0 — checked by T-202
- A43: the Step 1 pins are intact: data/env/build-info.json names b12208 and the b12208 llama-server matches its recorded SHA-256; Ornith's GGUF matches configs/model.toml; DSH_CMD prints 0.2.1-rc.5; the Node.js runtime under NODE_RUNTIME_DIR matches the SHA-256 in data/bench/env/baseline.json — checked by T-202
- A44: the system after Zack's last update before the step: the kernel, the NVIDIA driver and the CUDA version it reports (nvidia-smi), nvcc's version and the Docker version are recorded, and these readings are the step's frozen system (D30), compared again by T-214 and T-220; nvidia-smi works; nvcc's CUDA version is not newer than the driver's; the readings equal Zack's reading of 8 December 2026 after his update (kernel 7.3.8-1-cachyos, NVIDIA driver 620.85.02 with CUDA 13.5, nvcc release 13.5 V13.5.79, Docker 29.10.1), so a difference is a FAIL; the idle link maximum reads "4, 8" — checked by T-202
- A45: GPU canary: the fallback works on the new driver: the b12208 llama-server with configs/bench/server/tuned-64k.toml and Ornith starts through scripts/launch-server.sh, /health answers, /props reports a per-slot context of 65,536 tokens, and one 64-token completion succeeds — checked by T-202
- A46: disks by mount point, never by device name: `findmnt -no SOURCE,UUID` for /, /mnt/data and /mnt/hdd; /var/lib/containerd is on the same filesystem as /mnt/data (E-022, by st_dev); free space: / at least 10 GB, /mnt/data at least 90 GB, /mnt/hdd at least 100 GB available — checked by T-202
- A47: INFO: total RAM and swap or zram configuration, the GPU model and its VRAM, the CPU model and core count — checked by T-202
- A48: where Ornith's GGUF lives (absolute path, written with ~ for home), which filesystem holds it, and the exact method and command Step 0 used to download it — checked by T-202
- A49: scripts/build-llama.sh always checks out the newest b-tag, uses one source tree and one build directory, and writes data/env/build-info.json (file:line for each), and its CMake flags and build targets — checked by T-202
- A50: how scripts/launch-server.sh chooses the llama-server binary and the model path (file:line), whether a server TOML can name both without changing a Step 0 file, and how Step 0 and Step 1 tools take the GPU lock — checked by T-202
- A51: INFO: the dsh template and render path (smallpc.harness, HARNESS_RENDER_CMD), maxTokens 16,384 and compaction headroom 8,192 (trigger 40,960); and, from the installed dsh 0.2.1-rc.5 and its llm-pi-ai and pi-ai sources: the config keys that set reasoning for a custom model (for example reasoning, thinkingLevelMap or reasoningEffortMap, compat.supportsReasoningEffort), the reasoning effort value dsh sends by default, the sampling fields dsh sends and their values, whether assistant messages resend reasoning_content, which other requests dsh sends (for example titles), and how a compaction request can be recognised (file:line for each) — checked by T-202
- A52: INFO: every timeout on the request path: dsh's and pi-ai's HTTP client timeouts, the bridge (a 10-second connect timeout only, E-023), and llama-server's --timeout default at b12208 (file:line for each) — checked by T-202
- A53: INFO: the Python version, and which numerical and HTTP packages uv.lock already holds (numpy, scipy, aiohttp, httpx) — checked by T-202
- A54: INFO: what scripts/check-quiet.sh and configs/quiet-check.toml test, whether a config path can be passed to the script, and whether a running Sunshine process fails it — checked by T-202
- A55: INFO: the Step 1 agent-time analysis: its document's path, the code or commands that produced it (path and how to run), its commit, and whether that commit is on origin — checked by T-202
- A56: every dev and milestone image named in data/bench/images/index.json has its archive file in /mnt/hdd/local-ai-docker-archive with the recorded size (existence and size only; the image manager verifies SHA-256 on load) — checked by T-202
- A57: docs/recon/executor-model.txt exists and holds exactly one non-empty line, deepseek-v4.1-flash-1017 — checked by T-202
- A58: Zack's setup script has patched his home files for Step 2: `grep -c 'Step 2 (plan v3' ~/.claude/commands/drive.md` prints at least 1; ~/Downloads/PLAN.md does not exist — checked by T-202
- A59: INFO: upstream, read-only over the network: the llama.cpp b-tags from b12969 on, with their GitHub release publish times; the unsloth/Qwen4-35B-A3B-GGUF repo's newest revision, its UD-Q4_K_XL files and MTP/ folder with sizes, and the commits that touched them with dates and messages; the npm dist-tags of @deepseek-ai/dsh — checked by T-202
- A60: INFO: `systemctl is-active sshd`, `systemctl is-enabled sshd`, and whether `tailscale status` exits 0, recorded as words only, never with names or addresses — checked by T-202
- A61: `uv run python -m smallbench --help` and the --help of every Step 1 subcommand a Step 2 card uses (report render, run unit, run check-record, images status, admit verify, sets verify, ledger add, ledger start, ledger end, ledger total, campaign status) all exit 0; their usage lines are recorded, and src/smallbench/cli.py loads every module in src/smallbench/commands/ that defines register(subparsers) (file:line) — checked by T-202

## Phases

- P0: Setup: T-201 (housekeeping), T-202 (recon), T-203 (kit fixes, lane 2), T-204 (Step 1 re-derivations, lane 2), T-205 (pinned builds), T-206 (model download, lane 3)
- P1: Build before pin day: T-228 (first light), T-207 (effortctl skeleton), T-208 (Tier B generation job, lane 3), T-209 (Step 2 run executor), T-210 (continuous sessions, lane 2), T-211 (statistics and reports, lane 3), T-212 (probe tools, lane 2), T-222 (Ornith archive script, lane 2), T-213 (scouting)
- P2: Pin and tune: T-214 (pin day), T-215 (official recon), T-216 (tuning probe), T-217 (speed gate)
- P3: Decide and freeze: T-218 (dev smoke, decision point and policy v1), T-219 (policy check and freeze), T-220 (Tier B admission, campaign plans, identity and freeze readiness)
- P4: Measure: T-221 (pilot and scope), T-223 (Ornith archive by Zack, measured campaign, report and criteria)
- P5: Release: T-224 (docs and write-up), T-225 (scrub, release checks, split rehearsal), T-226 (completion report and review), T-227 (release v0.3.0 and the tool's repository)

## Task cards

### T-201 — Housekeeping after the Step 2 import
id: T-201
title: Housekeeping after the Step 2 import
phase: P0
depends_on: none
lane: 1
resources: light
files_read: PLAN.md, PLAN-ADDED.md, docs/plans/project-plan.md, docs/plans/archive/step-1-PLAN-v2.2.md, docs/plans/archive/step-1-PLAN-ADDED.md, CLAUDE.md, .gitignore, docs/decisions.md, docs/progress-log.md, docs/step-1-closeout-snapshot.md
files_write: CLAUDE.md, .gitignore, docs/decisions.md, docs/progress-log.md
gates: none
review: none
preconditions:
  - cmd: test -f docs/plans/archive/step-1-PLAN-v2.2.md && test -f docs/plans/archive/step-1-PLAN-ADDED.md
    expect: exit_code 0
steps:
  - S1: Check the import commit's housekeeping, read-only: docs/plans/archive/step-1-PLAN-v2.2.md is byte-identical to `git show step-1-final:PLAN.md`, and docs/plans/archive/step-1-PLAN-ADDED.md to `git show step-1-final:PLAN-ADDED.md`; PLAN-ADDED.md has no line starting `### T-`; docs/plans/project-plan.md contains the line `### Step 2: reasoning control (effortctl)`. If any check fails, escalate (assumption-mismatch) with the command output. (redo-safe)
  - S2: Append to docs/decisions.md a section headed exactly `## Step 2 planning decisions (planning chat, 8 December 2026)` with exactly these four lines under it: `- Decision point 1 (model): the model under test switches from Ornith-1.5-35B-A3B to Qwen4-35B-A3B on Zack's judgement, without a head-to-head; no public benchmark compares the two models. Ornith with llama.cpp b12208 stays the fallback until both Step 2 gates pass (PLAN.md D33).`, then `- Step 2 is reasoning control (effortctl, working name), chosen over the prefix-cache doctor and leaner output from Step 1's agent-time upper bounds; an in-step decision point (PLAN.md D32) re-checks the choice on Qwen4.`, then `- Import: clean break by amend to plan v3 (cards T-201 to T-228); Step 1's PLAN.md and PLAN-ADDED.md are archived under docs/plans/archive/; T-126's kit record is dropped, while its code, tests and progress-log entry remain.`, then `- Step 1 addendum: the pass-rate-by-creation-month table of E-018 rule 4 is published with Step 2's release (T-204, T-224).` (redo-safe)
  - S3: Add every Step 2 ignore pattern to .gitignore, in one block headed `# Step 2`: `third_party/llama.cpp-b*/`, `third_party/llama.cpp-scout-*/`, `models/qwen4/`, `data/bench/cache/hf/`, `data/bench/cache/uv-tools/`, `data/bench/cache/tierb-job/`, `data/bench/cache/step2-series/`, `data/bench/release/*.tar.zst`. Add each exact line unless that exact line is already present: a broader existing pattern (for example `models/`, `third_party/` or `data/bench/cache/`) does not count, because these lines document Step 2's paths. (redo-safe)
  - S4: In CLAUDE.md, change only lines that name the current step, the model under test or the pinned versions, so that they agree with D21, D22 and the unchanged dsh pin 0.2.1-rc.5; list every changed line, before and after, in the progress-log entry. If no such line exists, change nothing and say so. If a hard rule's wording would change, escalate instead. (redo-safe)
  - S5: Commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: grep -qx '## Step 2 planning decisions (planning chat, 8 December 2026)' docs/decisions.md && grep -q '^- Decision point 1 (model): ' docs/decisions.md
    expect: exit_code 0
  - cmd: ! grep -q '^### T-' PLAN-ADDED.md && cmp -s docs/plans/archive/step-1-PLAN-v2.2.md <(git show step-1-final:PLAN.md) && cmp -s docs/plans/archive/step-1-PLAN-ADDED.md <(git show step-1-final:PLAN-ADDED.md)
    expect: exit_code 0
  - cmd: for p in 'third_party/llama.cpp-b*/' 'third_party/llama.cpp-scout-*/' 'models/qwen4/' 'data/bench/cache/hf/' 'data/bench/cache/uv-tools/' 'data/bench/cache/tierb-job/' 'data/bench/cache/step2-series/'; do grep -qxF "$p" .gitignore || exit 1; done
    expect: exit_code 0
  - cmd: grep -q 'T-201' docs/progress-log.md && test -z "$(git status --porcelain -- CLAUDE.md docs .gitignore)"
    expect: exit_code 0
evidence: docs/decisions.md, docs/progress-log.md, .gitignore
estimate: 25m
decision_rights:
  - may: the wording of the CLAUDE.md lines it updates
  - must_escalate: a failed S1 check; any change to a hard rule in CLAUDE.md

### T-202 — Recon (read-only, plus the fallback canary)
id: T-202
title: Recon (read-only, plus the fallback canary)
phase: P0
depends_on: T-201
lane: 1
resources: gpu
files_read: PROGRESS.md, PLAN.md, .claude/settings.json, CLAUDE.md, ~/.claude/commands/drive.md, docs/decisions.md, docs/recon/commands.env, docs/recon/bench-commands.env, docs/recon/executor-model.txt, docs/step-1-completion-report.md, docs/step-1-closeout-snapshot.md, data/env/build-info.json, data/bench/env/baseline.json, data/bench/images/index.json, configs/, scripts/, src/smallpc/, src/smallbench/, third_party/node-runtime/, pyproject.toml, uv.lock
files_write: docs/recon/T-202.md, docs/progress-log.md
gates: Recon, with a 2-minute GPU check that loads Ornith once. Reply go when the PC isn't running a game or a big compile.
review: none
preconditions:
  - cmd: test -f docs/recon/bench-commands.env && test -z "$(git status --porcelain -- src configs scripts data tests)"
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server
    expect: exit_code 0
steps:
  - S1: Record in docs/recon/T-202.md section 1 the output of `git rev-parse HEAD`, `git log --oneline -8`, `git remote -v`, `git tag --list`, `git rev-list --count origin/main..main`, `bash scripts/wf.sh status`, `bash scripts/wf.sh open-escalations` and `cat docs/recon/executor-model.txt`. (redo-safe)
  - S2: Check A40 to A61 one by one, with evidence (command plus output excerpt, or file:line) for each. Change no file outside files_write and start no container. A45 is the only GPU use: first the E-019 idle check (`nvidia-smi --query-gpu=pcie.link.gen.max,pcie.link.width.max --format=csv,noheader` must print "4, 8"), then, under the GPU lock, start the b12208 server with configs/bench/server/tuned-64k.toml and Ornith through scripts/launch-server.sh on an explicit port with its logs under /tmp, check /health and /props, request one 64-token completion, stop the server, and record the line `canary_seconds=<whole seconds from server start to stop>` (T-209 writes it to the Step 2 ledger). For A46 use findmnt by mount point and `os.stat(...).st_dev`, never device names. For A56 check existence and size only. A59 is read-only network access with curl or the Python standard library (GitHub releases API, the Hugging Face model API and its commit list, the npm registry). A47, A51, A52, A53, A54, A55, A59 and A60 are INFO items: record what is found. For A60 record words only (active or inactive, enabled or disabled, exit 0 or not), never a name or address. Never write the account name, the hostname or a home path; use <account-name> and ~. (redo-safe)
  - S3: End docs/recon/T-202.md with a table of one row per assumption, formatted `| A<n> | PASS or FAIL or INFO | evidence |`, then a line `Result: all assumptions PASS` (INFO rows count as PASS) or `Result: FAIL <ids>`. Commit and append the progress-log entry. (redo-safe)
  - S4: If any assumption FAILs, escalate once (assumption-mismatch) listing every failure. After the DECISION, append `Resolved by decision E-NNN: <one line>` to docs/recon/T-202.md and commit. (not redo-safe)
acceptance:
  - expect: file_exists docs/recon/T-202.md
  - cmd: grep -cE '^\| A(4[0-9]|5[0-9]|6[01]) \| (PASS|FAIL|INFO) \|' docs/recon/T-202.md
    expect: stdout_regex ^22$
  - cmd: grep -qE '^canary_seconds=[0-9]+$' docs/recon/T-202.md
    expect: exit_code 0
  - cmd: grep -qE '^Result: all assumptions PASS|^Resolved by decision E-[0-9]+' docs/recon/T-202.md
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- src configs scripts data tests)" && ! pgrep -x llama-server
    expect: exit_code 0
evidence: docs/recon/T-202.md
estimate: 90m
decision_rights:
  - may: how evidence is gathered and laid out beyond the required table; the wording of INFO rows
  - must_escalate: any FAIL; any pin that does not match (A43); an nvcc newer than the driver's CUDA version, or a link that does not read "4, 8" (A44); a failed canary (A45); a Step 1 subcommand missing (A61); any need to change a file outside files_write

### T-203 — Kit fixes queued after Step 1
id: T-203
title: Kit fixes queued after Step 1
phase: P0
depends_on: none
lane: 2
lane_reason: It changes only kit scripts, kit tests and kit docs in the lane-2 worktree, needs no GPU and no container, and writes no shared log, so it can run beside lane 1's housekeeping and recon.
resources: light
files_read: scripts/_wf.py, scripts/wf.sh, scripts/wf-loop.sh, scripts/wf-plan-import.sh, scripts/wf-decision.sh, scripts/wf-escalate.sh, scripts/wf-guard.sh, workflow-kit/, tests/test_wf_step1_fixes.py, tests/test_wf_loop.py, docs/WORKFLOW.md, docs/decisions.md, docs/recon/T-102-kit-fixes.md, .workflow/config.toml, .claude/
files_write: scripts/_wf.py, scripts/wf.sh, scripts/wf-loop.sh, scripts/wf-plan-import.sh, scripts/wf-decision.sh, scripts/wf-escalate.sh, scripts/wf-guard.sh, workflow-kit/, tests/test_wf_step2_fixes.py, docs/WORKFLOW.md, docs/recon/T-203-start.txt, docs/recon/T-203-kit-fixes.md, .claude/commands/
gates: none
review: post
preconditions:
  - cmd: test -f scripts/_wf.py && test -f scripts/wf-loop.sh && test -f scripts/wf-guard.sh
    expect: exit_code 0
steps:
  - S1: Write `git rev-parse HEAD` to docs/recon/T-203-start.txt and commit. Then write docs/recon/T-203-kit-fixes.md: for each problem below, the file:line evidence in the current code (re-read the code; do not trust line numbers from older documents) and a failing test that reproduces it on a temporary state copy. Problems: (1) `plan-import --amend` deletes from the state a card that was added with `add-task` and is missing from the new PLAN.md (E-030); (2) a card re-issued in PLAN.md keeps its stale stored hash from PLAN-ADDED.md (E-031); (3) a task in blocked-decision cannot return to todo (E-030); (4) there is no command to reset a task's steps from a named step on (E-026); (5) wf-loop cannot select a changes-requested task for /address-review, or an in-review task at the maximum cycle count for its last /review; (6) the stranded-task scan takes the lowest id first, so a task whose next step is not redo-safe blocks a resumable one; (7) the executor-model file has no shape check (exactly one line, no "=", no spaces at either end) (E-025); (8) supersede does not re-point the replaced task's dependents to the replacement (E-030); (9) a task-less decision fails on its event note (E-031); (10) review commands don't commit their own artifacts (Step 0 follow-up). (redo-safe)
  - S2: Fix (1) and (2): on amend, a card that the state records as added with add-task and that is missing from PLAN.md is kept unchanged, with a `plan-added-kept` event, unless a new repeatable flag `--drop T-NNN` names it; a card present in PLAN.md takes its stored hash from PLAN.md's text. Fix (3): `bash scripts/wf.sh unblock-to-todo T-NNN --decision E-NNN` moves a blocked-decision task to todo with an event naming the decision. Fix (4): `bash scripts/wf.sh step-reset T-NNN S<n> --decision E-NNN` removes S<n> and every later step from steps_done of a task that is in-progress or blocked-decision, with an event. Both new commands appear in the usage text wf.sh prints for an unknown command. Add tests for each. (redo-safe)
  - S3: Fix (5), (6), (7) and (8), each with a test: wf-loop starts the one outstanding /address-review or /review session for those tasks; the stranded-task scan prefers a task whose next step is redo-safe; scripts/wf-guard.sh fails with a clear message when docs/recon/executor-model.txt breaks the shape rule; superseding a task with a replacement card (one added with add-task under a decision) re-points every task that depended on the replaced one to the replacement, with an event per task, so a card can be redone under a decision without re-issuing the plan (rule 10; T-219 relies on it). (redo-safe)
  - S4: Fixes (9) and (10), each with a test, in the smallest way that fits the code. If one would need more than about 60 changed lines, would change behaviour this card does not describe, or, for (10), lives outside the repo (under ~/.claude), leave it out and record it in docs/recon/T-203-kit-fixes.md as deferred with the reason: a deferral is not an escalation. (redo-safe)
  - S5: If workflow-kit/ holds a copy of a changed script, apply the identical change there. Update docs/WORKFLOW.md for every new command and flag. Put every new test in tests/test_wf_step2_fixes.py, using temporary state copies only, never the live .workflow/, and with the dummy git identity of E-039 in its fixture environment. Run the kit's whole test set (and workflow-kit/'s own tests, if any), CI_CMD from docs/recon/commands.env, ruff check and ruff format --check on the changed Python files, and shellcheck on every changed shell script, and commit. Write no progress-log entry (rule 6). Do not run plan-import, merge-lanes or any state-changing command against the live state. (redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/test_wf_step2_fixes.py tests/test_wf_step1_fixes.py && { [ ! -d workflow-kit/tests ] || uv run pytest -q workflow-kit/tests; }
    expect: exit_code 0
  - cmd: source docs/recon/commands.env && eval "$CI_CMD"
    expect: exit_code 0
  - cmd: shellcheck scripts/wf.sh scripts/wf-loop.sh scripts/wf-escalate.sh scripts/wf-decision.sh scripts/wf-plan-import.sh scripts/wf-guard.sh && uv run ruff check scripts/_wf.py tests/test_wf_step2_fixes.py && uv run ruff format --check tests/test_wf_step2_fixes.py
    expect: exit_code 0
  - cmd: S=$(cat docs/recon/T-203-start.txt) && for f in _wf.py wf.sh wf-loop.sh wf-escalate.sh wf-decision.sh wf-plan-import.sh wf-guard.sh; do for c in $(git ls-files workflow-kit | grep "/$f\$"); do if [ "$(git rev-parse "$S:scripts/$f")" = "$(git rev-parse "$S:$c")" ]; then cmp -s "scripts/$f" "$c" || exit 1; fi; done; done
    expect: exit_code 0
  - cmd: grep -q 'plan-added-kept' scripts/_wf.py && grep -q 'step-reset' scripts/wf.sh scripts/_wf.py && grep -q 'unblock-to-todo' scripts/wf.sh scripts/_wf.py && test -s docs/recon/T-203-kit-fixes.md
    expect: exit_code 0
  - expect: manual "Fixes 1 to 8 are present, each with a test that failed before the fix; fixes 9 and 10 are present or recorded as deferred with a reason; only the files in files_write changed; no existing state transition became illegal; the live .workflow/ state was not touched; every acceptance item has a test or a recorded check."
evidence: docs/recon/T-203-kit-fixes.md, tests/test_wf_step2_fixes.py
estimate: 270m
decision_rights:
  - may: option names and message wording other than those this card fixes; how the tests build temporary state; deferring fix 9 or 10 under S4
  - must_escalate: any change beyond files_write; any need to touch the live .workflow/ state; more than about 450 changed lines in total; any doubt that a change keeps the existing transitions legal; deferring any of fixes 1 to 8

### T-204 — Step 1 re-derivations: per-request usage and the creation-month table
id: T-204
title: Step 1 re-derivations: per-request usage and the creation-month table
phase: P0
depends_on: none
lane: 2
lane_reason: It reads Step 1's committed records, writes only new modules, tests and new data and report files, needs no GPU and no container, and touches no file another lane writes, so it can run beside lanes 1 and 3 (it sits in lane 2 so that lane 3 can start the model download as soon as recon passes).
resources: light
files_read: data/bench/runs/milestone/, data/bench/sources/pool-2026.json, data/bench/sources/candidates.json, data/bench/analysis/milestone.json, reports/bench-report.md, src/smallbench/, docs/bench/run-record.md, docs/step-1-closeout-snapshot.md
files_write: src/smallbench/usage_match.py, src/smallbench/months.py, src/smallbench/commands/step1extra.py, tests/bench/test_usage_match.py, tests/bench/test_months.py, data/bench/analysis/step1-usage-rematched.jsonl, data/bench/analysis/step1-months.json, reports/bench-addendum-months.md, docs/recon/usage-attachment.md
gates: none
review: post
preconditions:
  - cmd: test -d data/bench/runs/milestone && test -f data/bench/analysis/milestone.json
    expect: exit_code 0
steps:
  - S1: Find, by reading the code (file:line), where Step 1's run records attach dsh's per-step usage to server requests, and reproduce the bug with the Step 1 agent-time analysis's definition (A55): over the effective milestone run records, count the runs in which the usage attached to any request, of any kind, disagrees with that request's (prompt_n, predicted_n). Record the count, the number of effective runs and one example in docs/recon/usage-attachment.md, with a sources line. docs/step-1-closeout-snapshot.md records 166 of 172; if the recomputed count differs, record both, with the definition used, and escalate before changing anything. (redo-safe)
  - S2: Write src/smallbench/usage_match.py and the command group src/smallbench/commands/step1extra.py with `uv run python -m smallbench step1extra rematch`, which pairs each request with the dsh step usage whose (inputTokens, outputTokens) equals its (prompt_n, predicted_n), marks pairs that are unmatched or ambiguous (more than one candidate) as such, and writes one line per request to data/bench/analysis/step1-usage-rematched.jsonl (record file, request index, request kind, pair status, usage). Nothing in data/bench/runs/ changes. Tests in tests/bench/test_usage_match.py with realistic fixtures (non-zero cache reads, a duplicate key, a missing usage, a compaction request in between). Record the matched, unmatched and ambiguous counts in docs/recon/usage-attachment.md. (redo-safe)
  - S3: Write src/smallbench/months.py and the command `uv run python -m smallbench step1extra months`, which joins each measured milestone task with its creation month from data/bench/sources/pool-2026.json and writes data/bench/analysis/step1-months.json and reports/bench-addendum-months.md (with a sources line and derived markers): per month, tasks, and per arm and pooled the runs, resolved runs and run-level resolved rate, using the effective runs re-scored at the decided 20-minute cap (R18), labelled "exploratory; pre-release tasks, contamination not excluded". The totals must reproduce R_S and R_T of reports/bench-report.md (every task has 2 runs per arm, so the run-level rate equals R9's task mean); if they do not, escalate. Add a second, clearly labelled table with the same counts before re-scoring, which must reproduce the month table of the Step 1 agent-time analysis (A55); if it does not, escalate. Tests in tests/bench/test_months.py. (redo-safe)
  - S4: Run the tests, ruff check and ruff format --check, the test-file check of rule 2, and tools/check_doc_numbers.py on reports/bench-addendum-months.md and docs/recon/usage-attachment.md, and commit. Write no progress-log entry (rule 6). (redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/bench/test_usage_match.py tests/bench/test_months.py
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench/usage_match.py src/smallbench/months.py src/smallbench/commands/step1extra.py tests/bench/test_usage_match.py tests/bench/test_months.py && uv run ruff format --check src/smallbench/usage_match.py src/smallbench/months.py src/smallbench/commands/step1extra.py tests/bench/test_usage_match.py tests/bench/test_months.py
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py reports/bench-addendum-months.md && uv run python tools/check_doc_numbers.py docs/recon/usage-attachment.md
    expect: exit_code 0
  - cmd: test -s data/bench/analysis/step1-usage-rematched.jsonl && test -s data/bench/analysis/step1-months.json && test -z "$(git status --porcelain -- data/bench/runs data/bench/analysis/milestone.json)" && git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench)
    expect: exit_code 0
  - expect: manual "No Step 1 record, analysis file or test file changed; the re-match and the month table follow the card's definitions; the re-scored totals reproduce R_S and R_T and the un-re-scored table reproduces the analysis's month table; fixtures have non-zero cache reads; every acceptance item has a test or a recorded check."
evidence: docs/recon/usage-attachment.md, reports/bench-addendum-months.md, tests/bench/test_usage_match.py, tests/bench/test_months.py
estimate: 120m
decision_rights:
  - may: module layout; output field names beyond those named; the layout of the addendum
  - must_escalate: a recomputed bug count other than 166 of 172; totals that do not reproduce R_S and R_T, or the analysis's month table; any change to a Step 1 record, analysis file, report or test

### T-205 — Pinned llama.cpp builds beside b12208
id: T-205
title: Pinned llama.cpp builds beside b12208
phase: P0
depends_on: T-202
lane: 1
resources: light
files_read: docs/recon/T-202.md, scripts/build-llama.sh, scripts/launch-server.sh, scripts/run-detached.sh, src/smallpc/render.py, configs/server/tuned-64k.toml, data/env/build-info.json
files_write: scripts/build-llama-pinned.sh, scripts/launch-server-step2.sh, tests/test_build_llama_pinned.py, tests/test_launch_server_step2.py, docs/recon/step2/build.md, docs/recon/bench-commands.env, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: grep -qE '^Result: all assumptions PASS|^Resolved by decision E-[0-9]+' docs/recon/T-202.md
    expect: exit_code 0
steps:
  - S1: Write scripts/build-llama-pinned.sh, bash and shellcheck-clean: `bash scripts/build-llama-pinned.sh TAG [--scout] [--dry-run]`. TAG must match ^b[0-9]+$ and be at least b12969. The target is third_party/llama.cpp-TAG/, or third_party/llama.cpp-scout-TAG/ with --scout; the script refuses if the target exists. It clones the upstream llama.cpp repository (the same URL as third_party/llama.cpp's origin) with `--reference third_party/llama.cpp --dissociate`, checks out TAG detached, builds with exactly Step 0's CMake flags and targets (A49) into TARGET/build, with 6 parallel jobs falling back to 4 on an out-of-memory failure, and writes data/env/step2/build-info-TAG.json, or build-info-scout-TAG.json (tag, commit, build start and end time, nvcc and gcc versions, build seconds, the llama-server SHA-256 from sha256sum). It never writes to third_party/llama.cpp/ or data/env/build-info.json. --dry-run prints every command and writes nothing. (redo-safe)
  - S2: Binary selection. If A50 found that a server TOML can name the binary and model path without a Step 0 change, record how in docs/recon/step2/build.md and do not create scripts/launch-server-step2.sh. Otherwise write scripts/launch-server-step2.sh, a copy of scripts/launch-server.sh whose only differences are that the llama-server binary and the model path come from the server TOML (keys `binary` and `model`, absolute paths), and record `diff -u scripts/launch-server.sh scripts/launch-server-step2.sh` in docs/recon/step2/build.md; Step 0's script stays unchanged. Add STEP2_LAUNCH_CMD (the launch command with $CONFIG and $PORT) and STEP2_BUILD_CMD to docs/recon/bench-commands.env. (redo-safe)
  - S3: Tests: tests/test_build_llama_pinned.py runs the script with --dry-run and checks the clone, checkout, CMake flags and targets, the target directory and the build-info path; refusals for a malformed tag, a tag below b12969 and an existing target; that no command writes to third_party/llama.cpp/ or data/env/build-info.json. If scripts/launch-server-step2.sh exists, tests/test_launch_server_step2.py checks with a fake binary that it starts the binary and model the TOML names, keeps every refusal of the Step 0 script (missing binary, busy port, held GPU lock, slot-save path), and that its diff from the Step 0 script is limited to the binary and model lines. Run shellcheck and the tests, commit, and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: shellcheck scripts/build-llama-pinned.sh && { [ ! -f scripts/launch-server-step2.sh ] || shellcheck scripts/launch-server-step2.sh; }
    expect: exit_code 0
  - cmd: uv run pytest -q tests/test_build_llama_pinned.py && { [ ! -f scripts/launch-server-step2.sh ] || uv run pytest -q tests/test_launch_server_step2.py; }
    expect: exit_code 0
  - cmd: uv run ruff check tests/test_build_llama_pinned.py && uv run ruff format --check tests/test_build_llama_pinned.py && { [ ! -f tests/test_launch_server_step2.py ] || { uv run ruff check tests/test_launch_server_step2.py && uv run ruff format --check tests/test_launch_server_step2.py; }; }
    expect: exit_code 0
  - cmd: bash scripts/build-llama-pinned.sh b12999 --dry-run | grep -q 'third_party/llama.cpp-b12999' && test -z "$(git status --porcelain -- scripts/launch-server.sh scripts/build-llama.sh data/env/build-info.json third_party)"
    expect: exit_code 0
  - expect: manual "The script can never write to the b12208 tree or data/env/build-info.json; Step 0's CMake flags are reused exactly; binary selection needs no Step 0 change; every acceptance item has a test or a recorded check."
evidence: docs/recon/step2/build.md, tests/test_build_llama_pinned.py
estimate: 90m
decision_rights:
  - may: script internals; whether scripts/launch-server-step2.sh is needed, under S2
  - must_escalate: any change to a Step 0 script or config; a binary selection that needs more than the two keys of S2

### T-206 — Download Qwen4-35B-A3B, check its MTP heads and record its pin
id: T-206
title: Download Qwen4-35B-A3B, check its MTP heads and record its pin
phase: P0
depends_on: T-202
lane: 3
lane_reason: It writes its large files only into the main checkout by absolute path (rule 4) and, in its worktree, only its own config and docs; it needs no GPU and no container, and touches no file another lane writes.
resources: light
files_read: docs/recon/T-202.md, configs/model.toml, scripts/run-detached.sh, PLAN.md
files_write: configs/bench/step2/model.toml, docs/recon/step2/model.md, docs/recon/step2/head-check.md, docs/recon/step2/model-download.txt
gates: none
review: none
preconditions:
  - cmd: grep -qE '^Result: all assumptions PASS|^Resolved by decision E-[0-9]+' docs/recon/T-202.md && git check-ignore -q models/qwen4/x && test -d /mnt/data/local-ai-research/.git
    expect: exit_code 0
steps:
  - S1: Read-only, over the network: for unsloth/Qwen4-35B-A3B-GGUF record the newest revision (commit id, date, message), the UD-Q4_K_XL file names with byte sizes and LFS SHA-256, the same for MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf, every commit that changed those files (id, date, message), and the model card's lines about the MTP head update and its origin, about recommended sampling in thinking mode (including any presence or repetition penalty), and about the recommended reasoning effort for agentic coding, if any. Record the D21 head evidence that needs no download: Unsloth's public notes on the 7 December 2026 update; the discussion pages of the Unsloth repo and of Qwen's official repository (the base model the model card names); that official repository's commit history, noting any change to its MTP weights; and its safetensors index, listing the MTP layer's tensor names. Record Unsloth's published mean-KLD figures for UD-Q4_K_XL, UD-IQ4_XS and UD-Q5_K_M if the page gives them, and bartowski's Q4_K_M figure if its page gives it, each with its URL and date. (redo-safe)
  - S2: Check that free space on /mnt/data is at least the chosen files' total plus 20 GB. Download the newest revision's UD-Q4_K_XL files and the separate head, pinned to that revision, directly into /mnt/data/local-ai-research/models/qwen4/<revision>/ (the main checkout, rule 4; local-directory mode, no symlinks into a cache), with HF_HOME and every other cache directory set to /mnt/data/local-ai-research/data/bench/cache/hf/, detached through scripts/run-detached.sh; write the job id and log path to docs/recon/step2/model-download.txt and poll until it ends. Then check that the cache directory holds less than 1 GB (no second copy) and verify each file with sha256sum against its LFS value. (not redo-safe)
  - S3: Read the tensor names of the downloaded main file and of the separate head with gguf-py, read-only (from the b12208 source tree, third_party/llama.cpp/gguf-py; if it cannot read the files, from a gguf-py checkout of the newest llama.cpp tag under data/bench/cache/ in the main checkout), and record: the MTP head tensors in the main file, identified as the tensor-name stems the separate head file also contains; and the per-layer-embedding (PLE) tensor names, which T-228, T-209 and T-216 use for `-ot`. If no MTP head tensors are found in the main file, escalate. (redo-safe)
  - S4: Head check (D21). First write into docs/recon/step2/head-check.md, and commit, the method and the match criterion: the tensor mapping and transformations taken from the newest llama.cpp tag's convert_hf_to_gguf.py for this architecture (read from a gguf-py and converter checkout under data/bench/cache/ in the main checkout), and the cosine-similarity and relative-error thresholds, with the error expected from each tensor's GGUF type. Then read from the official safetensors with HTTP range requests (at most 1 GB in total, kept under the main checkout's data/bench/cache/hf/) one non-MTP control tensor (an attention projection of layer 0) and the MTP layer's non-expert tensors, and dequantize the same tensors from the GGUF files with gguf-py. Positive control first: the control tensor from the main file must match by the criterion, and its line `CONTROL <PASS|FAIL> cos=<x.xxxx> relerr=<x.xxxx>` is recorded; if it fails, both heads are INCONCLUSIVE. Then record per MTP tensor its name, GGUF type, cosine similarity, relative error and the criterion's verdict for the built-in head and for the separate head. Judge each head from these numbers together with the S1 evidence, and record the lines `HEAD builtin <OFFICIAL|NOT-OFFICIAL|INCONCLUSIVE>` and `HEAD q8 <OFFICIAL|NOT-OFFICIAL|INCONCLUSIVE>`, each with its reasons above it. If either is INCONCLUSIVE, escalate (judgement: "MTP head origin inconclusive") with the document; after the DECISION, append `Resolved by decision E-NNN: <one line>` and apply it. If the built-in head is NOT-OFFICIAL: remove the newer revision's main files first (keeping free space above the E-022 minimum), then download the newest revision committed before 7 December 2026 the same way as S2, verify it, run S3 and this head check on it (with its own positive control), and record `HEAD builtin-pre <OFFICIAL|NOT-OFFICIAL|INCONCLUSIVE>`; anything but OFFICIAL escalates. If the separate head is NOT-OFFICIAL, remove its file. Commit. (not redo-safe)
  - S5: Write configs/bench/step2/model.toml (keys `repo`, `revision`, `files` (a list of tables with `name`, `bytes`, `sha256` and `path`, the path relative to the main checkout), and, only if the separate head is OFFICIAL, the table `mtp_head` with the same fields; `ple_tensors` (the names S3 found); the sampling values with the card's source line quoted; the card's recommended effort for agentic coding or "none given"; the date) and docs/recon/step2/model.md with a sources line (the S1 to S4 evidence, the head rule's outcome, the KLD figures with their sources, and the note "the quant was chosen by Zack on 8 December 2026"). Commit. Write no progress-log entry (rule 6). (redo-safe)
acceptance:
  - cmd: python3 -c "import tomllib; m=tomllib.load(open('configs/bench/step2/model.toml','rb')); assert m['repo']=='unsloth/Qwen4-35B-A3B-GGUF' and m['revision'] and m['files'] and m['ple_tensors']"
    expect: exit_code 0
  - cmd: R=$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)") && python3 -c "import tomllib; m=tomllib.load(open('configs/bench/step2/model.toml','rb')); fs=m['files']+([m['mtp_head']] if 'mtp_head' in m else []); print('\n'.join(f['sha256']+'  '+f['path'] for f in fs))" | (cd "$R" && sha256sum -c --quiet)
    expect: exit_code 0
  - cmd: F=docs/recon/step2/head-check.md && grep -qE '^CONTROL (PASS|FAIL) ' $F && grep -qE '^HEAD builtin (OFFICIAL|NOT-OFFICIAL|INCONCLUSIVE)$' $F && grep -qE '^HEAD q8 (OFFICIAL|NOT-OFFICIAL|INCONCLUSIVE)$' $F && { ! grep -qE '^HEAD builtin NOT-OFFICIAL$' $F || grep -qE '^HEAD builtin-pre OFFICIAL$' $F || grep -qE '^Resolved by decision E-[0-9]+' $F; } && { ! grep -qE '^(CONTROL FAIL|HEAD .*INCONCLUSIVE$)' $F || grep -qE '^Resolved by decision E-[0-9]+' $F; }
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py docs/recon/step2/model.md && uv run python tools/check_doc_numbers.py docs/recon/step2/head-check.md && test -z "$(git status --porcelain -- models)"
    expect: exit_code 0
evidence: docs/recon/step2/model.md, docs/recon/step2/head-check.md, configs/bench/step2/model.toml
estimate: 150m
decision_rights:
  - may: the download tool among those A48 found; how the range reads are made; the layout of model.toml beyond the named keys; which gguf-py copy reads the files
  - must_escalate: no MTP tensors in the main file (S3); a failed positive control; an INCONCLUSIVE head; a pre-update head that is not OFFICIAL; a SHA-256 mismatch; less free space than S2 needs; a second copy left in the cache; more than 1 GB of range reads; a third download of any file; total files over 45 GB

### T-228 — First light: Qwen4 on the newest build (not evidence)
id: T-228
title: First light: Qwen4 on the newest build (not evidence)
phase: P1
depends_on: T-205, T-206
lane: 1
resources: gpu
files_read: docs/recon/T-202.md, docs/recon/step2/build.md, docs/recon/step2/model.md, docs/recon/step2/head-check.md, configs/bench/step2/model.toml, configs/bench/server/tuned-64k.toml, scripts/build-llama-pinned.sh
files_write: docs/recon/step2/first-light.md, data/env/step2/, docs/progress-log.md
gates: First light: Qwen4's first run on this PC (about 30 minutes of GPU use after a 10-minute build; nothing measured here is evidence). Light use of the PC and Sunshine are fine; avoid games and big compiles. Reply go when the PC can be used this way.
review: none
preconditions:
  - cmd: test -f configs/bench/step2/model.toml && ! pgrep -x llama-server
    expect: exit_code 0
steps:
  - S1: Find the newest b-tag at or after b12969 and build it with `bash scripts/build-llama-pinned.sh TAG --scout`, detached through scripts/run-detached.sh; poll until it ends. (redo-safe)
  - S2: Write a provisional server config in data/bench/cache/scratch/ in the main checkout (gitignored; the repo's permission rules block file edits under /tmp): the scout binary, the D21 model, context 65,536, one slot, all experts on the CPU, the expert cache of configs/bench/server/tuned-64k.toml (Step 1's tuned value for Ornith, a starting point only), batch and ubatch 4,096, f16 KV, flash attention on, cache-ram 2,048 MiB, the per-layer embedding tensors that configs/bench/step2/model.toml lists placed on the CPU with `-ot`, the build's lazy-mode flag for them on if its --help lists one, MTP draft depth 1 with the built-in head, --jinja, the D21 sampling as server defaults, no --reasoning-budget. With the E-019 idle check, the storage gate and the GPU lock (A50), start it through STEP2_LAUNCH_CMD; if it fails for lack of VRAM, lower the expert cache in 1,024 MiB steps until it starts, and record each attempt. (redo-safe)
  - S3: Record: the server's start time; /props (per-slot context, template capabilities, listed effort levels); whether the load log shows the MTP head and drafting; peak VRAM and minimum free VRAM; the server's resident memory; then 3 requests of a prompt built from the scout tree's own source files in sorted path order, cut to 32,768 tokens by /tokenize, plus a fixed instruction, at reasoning effort high and max_tokens 1,024, with `cache_prompt: false`, recording each request's timings.predicted_per_second and the server's major page faults and swap growth during generation. Stop the server. Write docs/recon/step2/first-light.md, headed "First light on an unpinned build; not evidence", with a sources line, the median decode speed and the D33 band it would fall in (labelled as a forecast, not a gate result) as the line `FIRST-LIGHT median_tps=<x.x> band=<CONTINUE|PAUSE|FALLBACK>`, and every recorded value. (redo-safe)
  - S4: Record the line `first_light_seconds=<whole seconds of server lifetime, summed over every start in S2 and S3>` in docs/recon/step2/first-light.md (the Step 2 ledger does not exist yet; T-209 backfills it as kind scouting). Commit and append the progress-log entry. If the median is below 40.0, escalate (judgement: "first light below 40 tok/s") with the document, so the step can be re-planned before most of the build is spent. (redo-safe)
acceptance:
  - cmd: head -n 1 docs/recon/step2/first-light.md | grep -q 'not evidence' && grep -qE '^FIRST-LIGHT median_tps=[0-9]+\.[0-9] band=(CONTINUE|PAUSE|FALLBACK)$' docs/recon/step2/first-light.md
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py docs/recon/step2/first-light.md && grep -qE '^first_light_seconds=[0-9]+$' docs/recon/step2/first-light.md && ! pgrep -x llama-server
    expect: exit_code 0
evidence: docs/recon/step2/first-light.md
estimate: 60m
decision_rights:
  - may: the order of the S3 measurements; lowering the expert cache under S2
  - must_escalate: a median below 40.0; a server that does not start at any expert-cache size

### T-207 — effortctl skeleton: the pass-through proxy with full logging
id: T-207
title: effortctl skeleton: the pass-through proxy with full logging
phase: P1
depends_on: T-202
lane: 1
resources: light
files_read: docs/recon/T-202.md, pyproject.toml, uv.lock, .github/workflows/ci.yml, docs/recon/bench-commands.env, LICENSE, PLAN.md
files_write: effortctl/, pyproject.toml, uv.lock, .github/workflows/ci.yml, docs/recon/bench-commands.env, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: test -f pyproject.toml && test -f uv.lock
    expect: exit_code 0
steps:
  - S1: Create effortctl/ as a self-contained uv project and a workspace member of the repo: effortctl/pyproject.toml (project name effortctl, the repo's requires-python, one runtime dependency aiohttp at its newest release at least 7 days old whose requires-python the repo's Python satisfies), effortctl/src/effortctl/, effortctl/tests/, effortctl/policies/, effortctl/docs/, effortctl/README.md, effortctl/CHANGELOG.md, effortctl/LICENSE (a copy of the repo's MIT LICENSE) and effortctl/.github/workflows/ci.yml (inert inside this repo; it becomes the tool repo's CI at the split). Record in effortctl/docs/dependencies.md every package the lock gained, with its version, upload date and licence; a package younger than 7 days with no older version that satisfies the lock, or a non-permissive licence, escalates. The project name and the command name are defined only in effortctl/pyproject.toml and the package directory name (the import package name is the project name with hyphens replaced by underscores). Write effortctl/scripts/rename.sh NEWNAME, which renames the package directory, the project and command names, imports and every mention in effortctl/, and refuses a name that is not ^[a-z][a-z0-9-]{1,38}$. (redo-safe)
  - S2: Write the proxy: `effortctl serve --listen 127.0.0.1:PORT --upstream http://127.0.0.1:PORT --mode passthrough|policy --policy FILE --log FILE [--reattach-reasoning] [--enforce-effort LEVEL --effort-field NAME] [--strip-sampling]`. It forwards every method and path; streams server-sent events chunk by chunk; uses a 10-second connect timeout and no read or total timeout on the upstream side (aiohttp's default total timeout is replaced explicitly); accepts request bodies up to 64 MiB; answers GET /effortctl/health with {"ok": true}; and logs one JSON line per request to FILE: request id, receive time, upstream send time, upstream first-byte time, downstream first-byte time, end time, method, path, the request body, the upstream status, and the response body (for streams, the data lines in order); for chat completions also the request kind (main, compaction or other), the parsed usage and `timings`, the reasoning effort and budget fields as sent upstream, the turn class of D31, and the times of the first reasoning delta, the first non-reasoning delta and the last delta. Request headers are not logged, and Authorization is never logged. In pass-through mode the forwarded request bytes equal the received bytes unless --reattach-reasoning, --enforce-effort or --strip-sampling is set. (redo-safe)
  - S3: Policy plumbing: the policy file format (TOML: a header with the effort field, budget field, switching outcome and compaction classifier, filled later from T-215's findings; the error patterns; and a table from each D31 turn class to a level and a budget), a loader that refuses unknown classes, levels or budgets outside D31's sets, and the application of a policy that changes only the effort and budget fields. Ship effortctl/policies/passthrough.toml (no change) and effortctl/policies/example.toml (tests only). Implement --reattach-reasoning as R30 describes, --enforce-effort as D23 describes (the named field set to the level on every main and compaction request), and --strip-sampling (removes temperature, top_p, top_k, min_p, presence_penalty, frequency_penalty and repeat_penalty from requests). (redo-safe)
  - S4: Tests in effortctl/tests/ against a stub upstream: byte-identical forwarding of non-streaming and streaming responses and of request bodies in pass-through mode with no flag set; an upstream that stays silent for 6 minutes (simulated clock or a real 360-second wait in a test marked slow, run once) and then replies arrives intact (the timeout lesson); two concurrent requests; Authorization never appears in the log; the log schema including the three delta times; usage and timings parsing with non-zero cache reads; the turn classifier on hand-written dsh-shaped requests (no task content); a policy changes only the two fields; loader refusals; re-attachment inserts only reasoning_content into assistant messages that lack it; enforce-effort and strip-sampling change only their fields; rename.sh run on a temporary copy, after which that copy's tests pass. Measure the median added latency against the stub (100 requests, no GPU) and record it in effortctl/docs/design.md, which also documents the modes, the flags, the log schema and the policy format. (redo-safe)
  - S5: Add effortctl to the repo as a uv workspace member, and change BENCH_CI_CMD in docs/recon/bench-commands.env and .github/workflows/ci.yml only as needed to install effortctl and run its tests and ruff on it; record the change in effortctl/docs/design.md. Run BENCH_CI_CMD, commit, and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: source docs/recon/bench-commands.env && eval "$BENCH_CI_CMD"
    expect: exit_code 0
  - cmd: uv run --package effortctl pytest -q effortctl/tests
    expect: exit_code 0
  - cmd: uv run ruff check effortctl && uv run ruff format --check effortctl
    expect: exit_code 0
  - cmd: uv run --package effortctl effortctl serve --help | grep -q -- '--reattach-reasoning' && uv run --package effortctl effortctl serve --help | grep -q -- '--strip-sampling' && test -x effortctl/scripts/rename.sh && test -s effortctl/docs/dependencies.md
    expect: exit_code 0
  - expect: manual "Pass-through forwarding is byte-identical in tests for both streaming and non-streaming replies when no flag is set; there is no read or total timeout upstream; Authorization is never logged; the policy can change only the effort and budget fields; the three flags change only what D23 and R30 allow; the rename script works on a copy; the project and command names are defined in one place; every new dependency is at least 7 days old and permissively licensed; every acceptance item has a test or a recorded check."
evidence: effortctl/docs/design.md, effortctl/docs/dependencies.md
estimate: 300m
decision_rights:
  - may: module layout inside effortctl/; log field names beyond those named; test structure
  - must_escalate: any runtime dependency other than aiohttp and what it requires; a dependency younger than 7 days or with a non-permissive licence; any proxy behaviour that changes a request or response beyond D31, D23 and R30

### T-208 — Tier B: the generation job
id: T-208
title: Tier B: the generation job
phase: P1
depends_on: T-202
lane: 3
lane_reason: It writes only Tier B modules, its command file, the image manager's new build function and new tests, then starts a detached job from a fixed copy of its own code; the job writes only to a gitignored cache directory of the main checkout, needs no GPU, holds no kit lock, and sleeps whenever GPU work runs.
resources: light
files_read: docs/recon/T-202.md, data/bench/sets/dev.json, data/bench/sets/milestone.json, data/bench/admission/records.jsonl, data/bench/images/index.json, docs/bench/ATTRIBUTION.md, src/smallbench/admit/, src/smallbench/images/, src/smallbench/tasks/, docs/bench/admission.md, scripts/run-detached.sh
files_write: src/smallbench/tierb/, src/smallbench/commands/tierb.py, src/smallbench/images/, tests/bench/test_tierb.py, tests/bench/test_tierb_images.py, docs/recon/step2/swe-smith.md, docs/recon/step2/tierb-job.txt, docs/bench/step2/tierb-method.md
gates: none
review: post
preconditions:
  - cmd: uv run python -m smallbench images status | grep -qE '^IMAGES ssd_gb=[0-9.]+ archive_gb=[0-9.]+ archived=[0-9]+$' && mountpoint -q /mnt/hdd && git check-ignore -q data/bench/cache/tierb-job/x && test -d /mnt/data/local-ai-research/.git
    expect: exit_code 0
steps:
  - S1: Adopt or build (D25): read SWE-smith's repository, licence, newest release and its date, and whether its procedural bug generators run offline against a local checkout without its own Docker images or an API key. Write docs/recon/step2/swe-smith.md with the evidence and one line, `Result: ADOPT` (run only as an isolated tool, `uv tool run` with every cache under data/bench/cache/uv-tools/ in the main checkout, never added to pyproject.toml) or `Result: BUILD` (a standard-library AST mutator in src/smallbench/tierb/mutate.py with D25's change kinds). Any doubt means BUILD. (redo-safe)
  - S2: Write the job, `uv run python -m smallbench tierb run` (command group src/smallbench/commands/tierb.py), whose every output goes under the absolute path /mnt/data/local-ai-research/data/bench/cache/tierb-job/ (gitignored, in the main checkout). Candidates: the repositories of data/bench/sets/dev.json and milestone.json whose licence is in D17's permissive list, in the order of a shuffle with seed 20261208. For each, in its admitted image (loaded through the image manager), at its base commit, with no network, `--cpus 2 --cpu-shares 256`, the container label `smallbench.tierb-job` and tests under `nice -n 10`: list the passing tests with the task's own test command, then try mutations one at a time in functions those tests cover. Keep a candidate if at least 1 and at most 50 tests fail and the same tests fail in each of 3 reruns; at most 2 per repository. Every test-suite run and every container or image operation is limited to 10 minutes (a candidate whose operation times out is rejected), and before each of them the job checks whether the GPU lock is held, an unexpired GPU-busy flag exists (D35), or llama-server, an effortctl proxy or a series session runs, and if so sleeps until none is; so GPU work never waits more than 10 minutes for the job. The job finds the main checkout by rule 4's git-common-dir method and uses its shared locks and the image manager's shared state, never the copies inside its code copy (D35). For each kept candidate: build its image through a new image-manager function, build_tierb in src/smallbench/images/ (from the admitted image id: apply the bug, replace the repository's history with a single orphan root commit holding the bugged tree, delete every other ref, expire the reflog, `git gc --prune=now`, remove the repository's __pycache__ directories; smallbench label), with the index entry written to the job directory, not to data/bench/images/index.json; save it once to the archive; run R31 (a) to (c), (e), (f), (g) and (h), including (h)'s filesystem search; and write the candidate's directory (bug patch, reference fix, FAIL_TO_PASS, PASS_TO_PASS, the failing tests' names and assertion output with traceback frames in changed files removed, source task, original base commit, licence, generation date, check results) and one line to the job's records file. Stop at 20 validated candidates or 60 processed. (redo-safe)
  - S3: The job writes its status line atomically to status.txt in its directory whenever it changes and on exit, and the current time to heartbeat.txt every 60 seconds, also while asleep. The line is `TIERB <NOT-STARTED|RUNNING|STOPPED|COMPLETE> processed=<n> validated=<n> rejected=<n> reason=<word>`: COMPLETE with reason `target` (20 validated) or `candidate-limit` (60 processed and at least 10 validated); STOPPED with reason `too-few` (60 processed and fewer than 10 validated) or the word naming another stop. `uv run python -m smallbench tierb status` prints that line and exits 0; it prints `TIERB NOT-STARTED processed=0 validated=0 rejected=0 reason=none` if status.txt does not exist, and the line with STOPPED and reason `stale` if status.txt says RUNNING while heartbeat.txt is more than 10 minutes old and no job process runs. The job is resumable and holds no kit lock. (redo-safe)
  - S4: Tests in the new files tests/bench/test_tierb.py and tests/bench/test_tierb_images.py with fake docker and fake containers: each of R31 (a) to (c) and (e) to (h) rejects a candidate built to fail it, including a repository where the original base commit is still reachable through a branch, a tag, a remote-tracking ref or a parent commit, one with a non-empty reflog, one with a __pycache__ directory, and images holding an unmutated copy of the file in site-packages or in build/; the repository limit; the seed order; resume; the 10-minute limits and the check for GPU work before every test-suite run; a job started from a code copy inside a temporary main checkout sees a GPU lock, an image lock and a GPU-busy flag held in that main checkout, and ignores an expired flag; every status line and reason, including stale; the job writes nothing outside its directory; the newest record wins. Write docs/bench/step2/tierb-method.md with a sources line (the method, the checks, and that Tier B repositories have no history). Run the new tests, Step 1's tests in tests/bench, the test-file check of rule 2, ruff and ruff format --check, and commit. (redo-safe)
  - S5: Export the commit S4 made with `git archive` (a plain copy, not another git worktree beside the kit's lanes; data/raw/ and data/bench/runs/ may be left out) into /mnt/data/local-ai-research/data/bench/cache/tierb-job/code/, replacing any copy left by an earlier attempt of this step, and start the job from that copy, detached through scripts/run-detached.sh, as `uv run --directory /mnt/data/local-ai-research/data/bench/cache/tierb-job/code python -m smallbench tierb run`, so later code changes cannot reach the running job. Write to docs/recon/step2/tierb-job.txt the line `commit <the 40-character commit id>`, the job id, its log path and the start time. Wait 20 minutes, then check `uv run python -m smallbench tierb status` and the job log once: pass if the status is RUNNING or COMPLETE and heartbeat.txt is at most 3 minutes old. Commit docs/recon/step2/tierb-job.txt. Write no progress-log entry (rule 6). Do not wait for the job to finish: T-214 records its status and T-220 finishes Tier B. (not redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/bench/test_tierb.py tests/bench/test_tierb_images.py tests/bench -m "not gpu and not docker"
    expect: exit_code 0
  - cmd: uv run python -m smallbench tierb status | grep -cE '^TIERB (RUNNING|COMPLETE) processed=[0-9]+ validated=[0-9]+ rejected=[0-9]+ reason=[A-Za-z0-9_-]+$'
    expect: stdout_regex ^1$
  - cmd: uv run ruff check src/smallbench tests/bench && uv run ruff format --check src/smallbench tests/bench && uv run python tools/check_doc_numbers.py docs/bench/step2/tierb-method.md && git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench)
    expect: exit_code 0
  - cmd: grep -qE '^commit [0-9a-f]{40}$' docs/recon/step2/tierb-job.txt && test -z "$(git status --porcelain -- data)"
    expect: exit_code 0
  - expect: manual "Only dev and milestone images are used and the reserved pool is never read; every Tier B image has a single-commit repository with no other ref and no other copy of the unmutated code; every R31 check the job applies has a test with a candidate built to fail it; the job runs from a fixed copy of its code, writes only to its gitignored directory, bounds every operation to 10 minutes and checks for GPU work before each; no Step 1 test file changed; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/tierb-method.md, docs/recon/step2/swe-smith.md, docs/recon/step2/tierb-job.txt, tests/bench/test_tierb.py
estimate: 360m
decision_rights:
  - may: ADOPT or BUILD under S1; the mutation search inside D25's kinds; module layout
  - must_escalate: any need for a new image download or a dependency in pyproject.toml; any use of a reserved-pool task; an R31 check that cannot be implemented as written; a heartbeat older than 3 minutes at S5's check

### T-209 — Step 2 run executor: arms B and E with the proxy in the path
id: T-209
title: Step 2 run executor: arms B and E with the proxy in the path
phase: P1
depends_on: T-206, T-207, T-228
lane: 1
resources: light
files_read: docs/recon/T-202.md, docs/recon/step2/build.md, docs/recon/step2/first-light.md, configs/bench/step2/model.toml, src/smallbench/, src/smallpc/harness.py, src/smallpc/netbridge.py, configs/harness/dsh.cordis.patch.yml.tmpl, configs/bench/server/tuned-64k.toml, configs/bench/limits.toml, docs/bench/run-record.md, docs/bench/dsh-agent.md, effortctl/docs/design.md
files_write: src/smallbench/step2/, src/smallbench/commands/step2.py, src/smallbench/ledger.py, src/smallbench/commands/ledger.py, src/smallbench/report.py, src/smallbench/commands/report.py, src/smallbench/run/, src/smallbench/agents/, configs/bench/step2/, tests/bench/test_step2_run.py, tests/bench/test_step2_ledger.py, tests/bench/test_step2_render.py, data/bench/gpu-ledger-step2.jsonl, docs/bench/step2/run-protocol.md, docs/bench/step2/render-ignore-keys.txt, docs/recon/bench-commands.env, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: test -f configs/bench/step2/model.toml && grep -qE '^first_light_seconds=[0-9]+$' docs/recon/step2/first-light.md && uv run --package effortctl effortctl serve --help >/dev/null
    expect: exit_code 0
steps:
  - S1: Render check. Add `--out-dir DIR` to `report render` (writing there instead of the default paths). Render the milestone report once into a fresh directory under /tmp, compare it with data/bench/analysis/milestone.json, and write every top-level or nested key that differs to docs/bench/step2/render-ignore-keys.txt, one dotted path per line; if any differing key holds anything other than a time of rendering, escalate. Add `smallbench step2 render-check`, which renders into a fresh /tmp directory and prints `RENDER-CHECK identical ignored=<n>` and exits 0 if the files agree except for the listed keys, otherwise `RENDER-CHECK different <dotted paths>` and exits 1. Create the `step2` command group as D35 says (cli.py discovers src/smallbench/commands/step2.py by itself, rule 2). (redo-safe)
  - S2: Ledger: add `--ledger PATH` and `--kind KIND` to `ledger add`, `ledger start` and `ledger total`; `ledger total --ledger PATH --counted` prints exactly `GPU_HOURS <hours with 2 decimals>` over the counted kinds of configs/bench/step2/budget.toml; a new `ledger kinds --ledger PATH` prints one line per kind, `KIND <kind> hours=<x.xx> cap=<x.xx|none>`. Without --ledger every command behaves exactly as in Step 1. Create data/bench/gpu-ledger-step2.jsonl with backfill lines: kind recon, what "T-202 canary (backfilled)", seconds from the canary_seconds line of docs/recon/T-202.md; and kind scouting, what "T-228 first light (backfilled)", seconds from the first_light_seconds line of docs/recon/step2/first-light.md. (redo-safe)
  - S3: Configs in configs/bench/step2/, with the schemas of D35: arms.toml (effort_level "high"; reattach_reasoning, enforce_effort and strip_sampling false; effort_field and budget_field empty until T-215; B with proxy_mode passthrough and policy effortctl/policies/passthrough.toml; E with proxy_mode policy and policy empty until T-218); limits.toml (pilot_cap_minutes 45, cap_candidates [20, 30, 45], smoke_cap_minutes 20, devsmoke_cap_minutes 45, max_requests 200, runs_per_arm 2, overhead_minutes 6, watchdog_no_progress_minutes 10, watchdog_grace_minutes 2, root_min_free_gb 10, data_min_free_gb 20, each provisional value commented with the card that sets it); budget.toml (hard_cap_hours 80.0, soft_target_hours 65.0, pilot_max_hours 20.0, counted kinds and the uncounted caps of D26); server/qwen4-64k.toml (provisional: the binary and model keys, absolute paths that T-214 fills (rule 4), context 65,536, one slot, experts on the CPU, the expert cache with which T-228's server started, the per-layer embedding tensors of model.toml's `ple_tensors` on the CPU with `-ot` and the lazy-mode flag as T-228 used them, batch and ubatch 4,096, f16 KV, flash attention on, cache-ram 2,048 MiB, MTP draft-mtp depth 1, the D21 sampling as server defaults, --jinja, no --reasoning-budget; each value commented "provisional, T-216 selects"); harness/dsh.cordis.patch.yml.tmpl (Step 0's template with the endpoint the bridge maps to the proxy, the reasoning setting A51 found makes dsh ask for the level, and, if A51 found that dsh sends sampling fields, D21's values; record `diff -u` against Step 0's template in docs/bench/step2/run-protocol.md; if A51 found no reasoning setting, leave it unset and say that T-213 and T-215 decide under D23). (redo-safe)
  - S4: `step2 run-unit --campaign C --task T --arm A --index K [--cap-minutes M] [--block-position P] [--arms FILE] --kind KIND` (--arms defaults to configs/bench/step2/arms.toml): one attempt under R8, R11 with R22's changes, R17 and R25, reusing Step 1's executor code by import and changing it only where needed (each change named in the progress log): the idle link and storage checks; refuse leftover run directories; GPU lock; the GPU-busy flag of D35; then wait up to 10 minutes for any running Tier B job container (found by its label) to finish, refusing if one is still running (this pre-flight, with the flag written again at the end, is one shared function that every Step 2 GPU tool uses); image; ledger start line with the kind and the reservation cap + O; server through STEP2_LAUNCH_CMD with the D14 watchdog; /props 65,536; the proxy (mode, policy and flags from the arms file, log in the run directory) and its health; the bridge to the proxy; the agent; the caps; after agent end, the reasoning token counts via /tokenize; stop the proxy, then the server; evaluation in a fresh container; ledger end line; compress the proxy log with `zstd --long=27` into data/bench/transcripts/<campaign>/; one record file per attempt in data/bench/runs/<campaign>/ with every R22 field, per-request fields paired by request id from the proxy log and R27's upstream class per request. The task loader reads the campaign's set manifest and the records file it names (default data/bench/admission/records.jsonl), the newest record per task winning. A proxy that fails to start or dies is an infrastructure error of kind `proxy`. `step2 check-record DIR` exits 0 only if every record in DIR matches the Step 2 schema. (redo-safe)
  - S5: Tests in the new files tests/bench/test_step2_run.py, tests/bench/test_step2_ledger.py and tests/bench/test_step2_render.py with a fake server, fake proxy, fake harness and fake container (no GPU, no Docker): the proxy starts after the server and before the agent and stops before the server; the bridge targets the proxy port; /props below 65,536 stops the run; exact pairing when requests and usages interleave (three requests, a compaction request and a title request between them, non-zero cache reads); every R22 field present; each R27 upstream class; ledger kind and reservation; an uncounted kind over its cap refuses; Tier B manifest loading with the newest record winning; a leftover run directory is refused; a proxy failure gives an infrastructure error; kinds and the counted total; Step 1's ledger behaviour without --ledger; render-check on an altered copy reports the altered key. Write docs/bench/step2/run-protocol.md (how a Step 2 run works, the record fields, the template diff) with a sources line. Add STEP2_RUN_CMD and STEP2_LEDGER to docs/recon/bench-commands.env. Run BENCH_CI_CMD, Step 1's tests, render-check, the test-file check of rule 2, ruff and ruff format --check, commit, and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/bench/test_step2_run.py tests/bench/test_step2_ledger.py tests/bench/test_step2_render.py tests/bench -m "not gpu and not docker"
    expect: exit_code 0
  - cmd: uv run python -m smallbench ledger total --ledger data/bench/gpu-ledger-step2.jsonl --counted
    expect: stdout_regex ^GPU_HOURS 0\.00$
  - cmd: uv run python -m smallbench ledger kinds --ledger data/bench/gpu-ledger-step2.jsonl | grep -qE '^KIND recon hours=[0-9]+\.[0-9]{2} cap=4\.00$'
    expect: exit_code 0
  - cmd: uv run python -m smallbench step2 render-check
    expect: stdout_regex ^RENDER-CHECK identical ignored=[0-9]+$
  - cmd: uv run ruff check src/smallbench tests/bench && uv run ruff format --check src/smallbench tests/bench && git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench) && source docs/recon/bench-commands.env && eval "$BENCH_CI_CMD"
    expect: exit_code 0
  - expect: manual "Per-request fields are paired by request id, never by order; the proxy is in the path in both arms and the bridge never reaches the server directly; the step2 group discovers cli_*.py modules as D35 says; Step 1's commands and the milestone render are unchanged; every R22 field is written; no Step 1 test file changed; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/run-protocol.md, docs/bench/step2/render-ignore-keys.txt, tests/bench/test_step2_run.py, configs/bench/step2/arms.toml
estimate: 360m
decision_rights:
  - may: module layout under src/smallbench/step2/; how Step 1 code is reused, provided its behaviour is unchanged; record field names beyond R22's
  - must_escalate: any change to a Step 0 file; any change to Step 1 behaviour that a Step 1 test or the render check detects; a differing render key that is not a render time; a dsh template change beyond the endpoint, the reasoning setting and D21's sampling

### T-210 — Continuous sessions: start, graceful stop, health check and watchdog
id: T-210
title: Continuous sessions: start, graceful stop, health check and watchdog
phase: P1
depends_on: T-209
lane: 2
lane_reason: It writes only the series runner modules, the session script, the health script, their configs and new tests, needs no GPU and no container, and touches no file lanes 1 and 3 write after T-209.
resources: light
files_read: docs/recon/T-202.md, docs/bench/runbook.md, docs/bench/step2/run-protocol.md, src/smallbench/campaign/, src/smallbench/step2/, scripts/bench-campaign.sh, scripts/check-quiet.sh, configs/bench/step2/
files_write: src/smallbench/step2/series.py, src/smallbench/step2/watchdog.py, src/smallbench/step2/sessions.py, src/smallbench/step2/cli_series.py, scripts/step2-campaign.sh, scripts/step2-health.py, configs/bench/step2/series.toml, configs/bench/step2/quiet-check.toml, tests/bench/test_step2_series.py, tests/bench/test_step2_health.py, docs/bench/step2/runbook.md
gates: none
review: post
preconditions:
  - cmd: uv run python -m smallbench step2 check-record --help >/dev/null && uv run python -m smallbench ledger kinds --ledger data/bench/gpu-ledger-step2.jsonl >/dev/null
    expect: exit_code 0
steps:
  - S1: configs/bench/step2/series.toml defines series s2-devsmoke (the 10 dev tasks, arm B, 1 run each, cap devsmoke_cap_minutes, kind devsmoke), s2-devpolicy (the 10 dev tasks, arm E, 1 run each, the same cap, kind policy) and s2-measured (campaign s2-milestone, then campaign s2-tierb, R27 blocks, the first 8 s2-milestone blocks the pilot at the pilot cap, kinds pilot, milestone and tierb). Write `step2 series plan|run|status|set-scope|verify SERIES` in cli_series.py. `status` prints exactly one line, `STEP2 <SERIES> <NOT-STARTED|RUNNING|STOPPED|INTERIM|COMPLETE|ESCALATE|BUDGET> blocks=<done>/<scope> runs=<n> excluded=<n> counted_hours=<x.xx> uncounted_hours=<x.xx> reason=<word>`, and exits 0 (an unknown series exits 1). In a dev series every task is a block of one run, so its scope is 10; in s2-measured, before a scope is set, the scope is the pilot's 8 blocks. The reason word is `none` while NOT-STARTED or RUNNING; otherwise it names the cause of the last stop: complete, interim, budget, stop-request, interrupted (after reset-stale), infra-errors, watchdog-<trigger>, or escalate-<cause> (for example escalate-link, escalate-identity, escalate-frozen, escalate-config, escalate-uncounted-cap). set-scope keeps the reason word. `set-scope s2-measured --cap-minutes C --tierb-runs-per-arm R (--rule R26 | --decision E-NNN)` writes data/bench/runs/s2-measured/scope.json (D35) and moves INTERIM to STOPPED; it refuses unless C is a candidate and R is 1 or 2, and, with --rule R26, unless data/bench/analysis/s2-pilot.json says SET with the same values (compared as numbers); --decision needs an id of the form E-NNN. `set-scope s2-measured --reduce-to-done --decision E-NNN` is the only way to shrink a scope: allowed only when the status is BUDGET or STOPPED, it writes data/bench/runs/s2-measured/scope-reduced.json (D35) listing the complete blocks, marks the units of any partial block as excluded under that decision, and sets the status to COMPLETE. `verify` is read-only and exits 0 only if the status is COMPLETE and every block in scope (the reduced scope, if one exists) has a valid record or an R17 exclusion for each unit. (redo-safe)
  - S2: `step2 series run SERIES` implements R25 (including the pause threshold and BUDGET when a block cannot fit), R26 (the pilot's end and its strict limit), R27 (order, stop requests at both levels, partial blocks, R12's per-session rule, upstream classes, watchdog triggers and actions, crash recovery), R23 (full model hashes at start; size, mtime and inode before every block) and R24 at start and before every block, the pre-flight of every GPU session (idle link, storage gate, no leftover run directories, no other session or admission job, no llama-server or proxy, T-209's wait for a Tier B job container), and per-run CPU use outside the run (D34). It keeps its live state in D35's state directory (status.json, a heartbeat every 30 seconds, the stop request, the runner lock and pid), writes the session's start snapshot to data/bench/env/step2-sessions/ (R23 values, commit, executor model line, CPU use outside the run, and the Sunshine facts of D34), and on every exit sets a final status and reason word (STOPPED if no other status applies) and writes the session summary file of D35, whose first line is the status line; the R12 sampler is started and seen writing before the first unit and stopped on every exit path. (redo-safe)
  - S3: scripts/step2-campaign.sh, bash and shellcheck-clean, with these subcommands. `start SERIES` checks, in this order, and refuses with one clear line if any fails: no other session, admission job, llama-server or proxy; no running Tier B job container (it waits up to 10 minutes for the current one to finish; the job starts no new one while a session runs); `mountpoint -q /mnt/hdd`; the Docker daemon answers; R24; R23; the step 2 quiet check, implemented in this script from configs/bench/step2/quiet-check.toml (Docker idle and Sunshine allowed; CPU use outside the run at most 50% averaged over 60 seconds); every arm the series uses is fully configured in arms.toml (a server config, a mode, and a policy file that exists); the status allows running. It then starts `smallbench step2 series run SERIES` detached under systemd-inhibit with its log under /tmp, prints the log path and the line `STARTED <SERIES>`, and returns. `stop SERIES [--wait]` and `stop-soon SERIES [--wait]` write the stop request and print `STOP REQUESTED level=<block|run> series=<SERIES>`; with --wait they wait for the runner to exit and print the newest session summary. `status SERIES` prints the status line. `health` runs scripts/step2-health.py. `reset-stale SERIES` does exactly what R27's crash recovery says and refuses otherwise. `start` finds uv with `command -v uv`, falling back to `$HOME/.local/bin/uv`, and records which. `status`, `stop`, `stop-soon`, `health` and `reset-stale` need only bash, coreutils, procps and the system python3, so they work as one-line commands over a non-interactive SSH session with PATH=/usr/bin:/bin. (redo-safe)
  - S4: scripts/step2-health.py (standard library only, read-only, safe at any time) prints: whether the runner process is alive and its heartbeat's age; the series, the current task and run index, and elapsed agent time against the cap; llama-server's /health, the time since its last generated token, and recent tokens per second; whether a GPU process is present, and minimum free VRAM in the current run; free space on /, /mnt/data and the containerd store; RAM, swap use, and the server's major page-fault rate over the last 5 minutes; the last 5 error lines from the session log; counted and uncounted GPU hours used and remaining, and an ETA from R25's projection; and as its last line exactly one of `HEALTH OK`, `HEALTH WARNING <reason>`, `HEALTH STALLED <reason>` or `HEALTH STOPPED <reason>` (reason: letters, digits and _:.-). STOPPED when no runner is alive (reason: the series' status and reason word joined by a colon, for example INTERIM:interim; STALE if the status says RUNNING; no-series if no series has ever run); STALLED when the heartbeat is older than 3 minutes; WARNING when free space is below twice an E-022 minimum, swap grew by more than 1 GiB in the session, the major page-fault rate is above 10 times the rate T-216 recorded for the final configuration, minimum free VRAM is below 256 MiB, a Sunshine process was seen on the RTX card in this session (D34), an error line appeared in the last 10 minutes, or recent tokens per second are below half of the speed gate's median (once T-217 records it); OK otherwise. It never prints an arm letter, the proxy mode, or a per-arm figure (R34). (redo-safe)
  - S5: Tests in the new files, with a fake clock, fake executor and fake processes: every stop condition of R27 and its reason word; stop against stop-soon; resuming a partial block first and in its planned order; R25's hard-cap, re-run, pause-threshold and BUDGET checks, and an uncounted cap; INTERIM after 8 pilot blocks and before a block that could pass 20.0 counted hours; R12's short-session rule; each upstream class; each watchdog trigger (none fires for a stall inside agent time) and action, including the single re-run, the stop on a unit's second infrastructure error and on 3 consecutive ones; R23's light per-block check catches a changed model mtime; reset-stale's preconditions and the `interrupted` marking; the sampler stopped on every exit path; a final status always written; the status line format; set-scope's refusals, scope.json's schema, and --reduce-to-done (allowed states, scope-reduced.json, partial-block exclusions, the COMPLETE status and verify under a reduced scope); health run as a subprocess under `env -i PATH=/usr/bin:/bin HOME=$HOME` gives each verdict in a constructed situation; health output contains neither the arm names nor the words passthrough and policy. Run shellcheck, ruff and ruff format --check. (redo-safe)
  - S6: Write docs/bench/step2/runbook.md with a sources line: the commands Zack uses (start, status, health, stop, stop-soon, reset-stale), each written out in full; what each status word and health verdict means and what to do; that a Moonlight terminal is the main way to run them remotely, and that, if Zack has set up SSH himself, each also works as a one-line ssh command through a host alias he creates on the other computer (Tailscale address, not MagicDNS; the alias and address never go into the repo); and that Sunshine and light use are fine during a session. Commit. Write no progress-log entry (rule 6). (redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/bench/test_step2_series.py tests/bench/test_step2_health.py -m "not gpu and not docker"
    expect: exit_code 0
  - cmd: shellcheck scripts/step2-campaign.sh && uv run ruff check src/smallbench scripts/step2-health.py tests/bench && uv run ruff format --check src/smallbench scripts/step2-health.py tests/bench && git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench)
    expect: exit_code 0
  - cmd: uv run python -m smallbench step2 series status s2-devsmoke | grep -cE '^STEP2 s2-devsmoke NOT-STARTED blocks=0/10 runs=0 excluded=0 counted_hours=[0-9]+\.[0-9]{2} uncounted_hours=[0-9]+\.[0-9]{2} reason=none$'
    expect: stdout_regex ^1$
  - cmd: env -i PATH=/usr/bin:/bin HOME="$HOME" bash scripts/step2-campaign.sh health | tail -n 1 | grep -qE '^HEALTH (OK|WARNING [A-Za-z0-9_:.-]+|STALLED [A-Za-z0-9_:.-]+|STOPPED [A-Za-z0-9_:.-]+)$'
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py docs/bench/step2/runbook.md
    expect: exit_code 0
  - expect: manual "R12's per-session rule, R23 to R27 and R34 are implemented word for word, including both stop levels, partial-block resumption, the pause threshold, the upstream classes, the watchdog's triggers and actions and crash recovery; the sampler stops on every exit path; health works with a minimal PATH and never reveals the arm; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/runbook.md, tests/bench/test_step2_series.py, tests/bench/test_step2_health.py, scripts/step2-campaign.sh
estimate: 360m
decision_rights:
  - may: module internals; log file names; the wording of refusal messages and health detail lines
  - must_escalate: any clause of R12, R23 to R27 or R34 that cannot be implemented as written; any need to change Step 1's night script or a Step 0 script; any need for sudo

### T-211 — Step 2 statistics, pilot rule, shares, report and criteria
id: T-211
title: Step 2 statistics, pilot rule, shares, report and criteria
phase: P1
depends_on: T-209
lane: 3
lane_reason: It is pure Python with synthetic test data, writes only its own modules, new tests and one doc, needs no GPU and no container, and touches no file lanes 1 and 2 write.
resources: light
files_read: docs/bench/design.md, docs/bench/statistics.md, docs/bench/step2/run-protocol.md, src/smallbench/stats.py, src/smallbench/report.py, src/smallbench/criteria.py, src/smallbench/pilot.py, configs/bench/step2/, uv.lock, PLAN.md
files_write: src/smallbench/stats.py, src/smallbench/step2/stats.py, src/smallbench/step2/censoring.py, src/smallbench/step2/pilot.py, src/smallbench/step2/shares.py, src/smallbench/step2/report.py, src/smallbench/step2/criteria.py, src/smallbench/step2/devcheck.py, src/smallbench/step2/cli_analysis.py, tests/bench/test_step2_stats.py, tests/bench/test_step2_censoring.py, tests/bench/test_step2_pilot.py, tests/bench/test_step2_report.py, docs/bench/step2/statistics.md
gates: none
review: post
preconditions:
  - cmd: uv run python -m smallbench step2 check-record --help >/dev/null && uv run python -m smallbench step2 render-check >/dev/null
    expect: exit_code 0
steps:
  - S1: Statistics: R9 and R18 for arms B and E by importing Step 1's functions (parametrised by arm names in src/smallbench/stats.py if needed, with Step 1's results unchanged, which render-check proves), plus R20's headline, verdict and guard statement, and Tier B's variance borrowing. R21: (a), and (b) with the all-censored tasks left out and counted and 2,000 bootstrap refits, using the optimiser A53 found or an EM fit. Tests with synthetic data and known answers: identical arms give a ratio of exactly 1 and Δ of 0; a planted 20% time reduction is recovered; each verdict and guard wording; the borrowing label; the censored fit recovers a planted ratio within a stated tolerance over 200 replications when 30% of runs are censored, where the truncated estimate is biased towards 1; tasks with every run censored are dropped and counted; the non-convergence count and the "not estimable" rule. (redo-safe)
  - S2: `step2 pilot-analyze SERIES` (used as `step2 pilot-analyze s2-measured`) writes data/bench/analysis/s2-pilot.json (D35) and docs/bench/step2/pilot-decision.md exactly as R26 says, blind (R34), with R25's margin, and prints exactly `PILOT-RULE <SET|PAUSE> cap=<20|30|45> tierb_runs_per_arm=<1|2> reasons=<comma-separated reason words, or ->`. Tests: the cap rule and its denominator; a run stopped at 45 exceeds every candidate; the Tier B rule at 65.0; the pause threshold with its margin; every pause condition; fewer than 24 valid runs; both outputs identical when arm labels are shuffled within each task; no per-arm figure in either output. (redo-safe)
  - S3: `step2 shares SERIES` computes D32's six shares exactly as D32 defines them, writes data/bench/analysis/<SERIES>-shares.json, and prints exactly `SHARES reasoning=<x.x> output=<x.x> cache_miss_prefill=<x.x> other_prefill=<x.x> compaction=<x.x> non_server=<x.x> verdict=<KEEP|ESCALATE>` (percent of pooled agent time). `step2 devcheck s2-devsmoke s2-devpolicy` computes T-219's checks exactly as T-219 S2 defines them and prints exactly `DEVCHECK config_errors=<n> policy_mismatches=<n> classes_reduced=<k>/<m> classes_insufficient=<n> limit_replies_B=<n> limit_replies_E=<n> solved_B=<n> solved_E=<n> time_ratio=<x.xxx> verdict=<PASS|FAIL>`. Tests with fixtures that have non-zero cache reads, compaction and title requests, streamed and non-streamed replies, a limited class with fewer than 10 replies in one arm (insufficient, left out of m), a policy row with a budget but the B level (limited), and m = 0 (FAIL). (redo-safe)
  - S4: `step2 report render CAMPAIGN [--out-dir DIR]` writes data/bench/analysis/<campaign>.json and reports/step2/<campaign>.md with a sources line: R20's headline, verdict and guard; R9's tables; R21's check and flag; the exploratory tables of R20, each labelled; excluded units with reasons; the label of D24 beside every table; the cap label and the pooled at-cap share; the B level and, beside it, the model card's recommendation and the template's default (D23). `step2 criteria check B<n> --series s2-measured` for B8 to B14 prints one line, `B<n> PASS` or `B<n> FAIL <reason>`, and exits 0 or 1. Tests with realistic fixtures (non-zero cache reads, compaction requests, censored runs, one excluded unit, one context_overflow). (redo-safe)
  - S5: Write docs/bench/step2/statistics.md: every formula, the censoring check, the pilot rule and its margin, D32's shares (with the Step 1 analysis's definitions beside them for context), the dev check, and the planned sensitivity of R20 marked as derived, with a sources line. Run the tests, Step 1's tests, render-check, the test-file check of rule 2, ruff and ruff format --check, and commit. Write no progress-log entry (rule 6). (redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/bench/test_step2_stats.py tests/bench/test_step2_censoring.py tests/bench/test_step2_pilot.py tests/bench/test_step2_report.py tests/bench -m "not gpu and not docker"
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench tests/bench && uv run ruff format --check src/smallbench tests/bench && git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench)
    expect: exit_code 0
  - cmd: uv run python -m smallbench step2 render-check
    expect: stdout_regex ^RENDER-CHECK identical ignored=[0-9]+$
  - cmd: uv run python tools/check_doc_numbers.py docs/bench/step2/statistics.md && test -z "$(git status --porcelain -- pyproject.toml uv.lock src/smallpc)"
    expect: exit_code 0
  - cmd: uv run python -m smallbench step2 pilot-analyze --help | grep -qi 'series' && uv run python -m smallbench step2 criteria check --help | grep -q 'B11' && uv run python -m smallbench step2 devcheck --help >/dev/null
    expect: exit_code 0
  - expect: manual "R9, R18, R20, R21, R25's margin, R26, R34 and D32 are implemented word for word with known-answer tests; the pilot outputs are blind; only the time ratio and Δ are called results; fixtures are realistic; no new dependency; Step 1's render and tests are unchanged; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/statistics.md, tests/bench/test_step2_stats.py, tests/bench/test_step2_censoring.py, tests/bench/test_step2_pilot.py
estimate: 330m
decision_rights:
  - may: module internals; report layout; extra descriptive tables labelled exploratory
  - must_escalate: any formula in R9, R18, R20, R21, R25, R26 or D32 that is ambiguous or cannot be implemented as written; any new dependency

### T-212 — Probe tools: speed, MTP check, switching, leak and overhead tests
id: T-212
title: Probe tools: speed, MTP check, switching, leak and overhead tests
phase: P1
depends_on: T-209
lane: 2
lane_reason: It writes only measurement-tool modules and new tests, tested against a stub server with no GPU and no container, and touches no file lanes 1 and 3 write.
resources: light
files_read: docs/bench/step2/run-protocol.md, effortctl/docs/design.md, src/smallbench/step2/, configs/bench/step2/, docs/recon/step2/model.md, PLAN.md
files_write: src/smallbench/step2/probe/, src/smallbench/step2/cli_probe.py, configs/bench/step2/probe-plan.toml, tests/bench/test_step2_probe.py, docs/bench/step2/probe-tools.md
gates: none
review: post
preconditions:
  - cmd: uv run python -m smallbench step2 check-record --help >/dev/null
    expect: exit_code 0
steps:
  - S1: Each tool starts its own server through STEP2_LAUNCH_CMD under the GPU lock with the pre-flight of every GPU session, writes ledger lines with the kind it is given and the reservation R25 sets (its expected lifetime stated in docs/bench/step2/probe-tools.md), keeps raw results under data/bench/probe/step2/, and prints exactly one result line: `step2 speed --server-config F --prompt P --repeats 5 --kind K` prints `SPEED median_tps=<x.x> n=<5>` (R32); `step2 mtp-check --server-config F --prompts P --depth D --head builtin|q8 --kind K` prints `MTP-CHECK depth=<d> head=<h> identical=<n>/20 divergences_ok=<yes|no> verdict=<PASS|FAIL>` (R33); `step2 soak --server-config F --depth D --head H --kind K` prints `SOAK depth=<d> head=<h> generations=<n> errors=<n> verdict=<PASS|FAIL>` (the generation part of R33; the dev runs are run by the card); `step2 switch-test --server-config F --kind K` prints `SWITCH verdict=<SAFE|UNSAFE> turn2=<x.xx> turn3=<x.xx>` and `BUDGET-FIELD name=<field or none> prompt_identical=<yes|no> cache_ratio=<x.xx> verdict=<OK|FAIL>` (R29); `step2 leak-check --server-config F --kind K` prints `LEAK alternations=5 leaks=<n> restores_reused=<n>/<m> verdict=<PASS|FAIL>` (two conversations with distinct canary strings alternated 5 times with the RAM prompt cache on; PASS iff no reply contains the other conversation's canary and every restore reuses cache); `step2 overhead --server-config F --kind K` prints `OVERHEAD median_ms=<x.x> p95_ms=<x.x> n=20` (20 identical short requests direct and through a pass-through proxy). (redo-safe)
  - S2: `step2 probe --plan configs/bench/step2/probe-plan.toml --kind probe --out F` runs T-216's knobs in the plan's order, each chosen by its stated metric with ties within 2% going to the setting closer to llama-server's default, measuring for each candidate: decode tokens per second on the speed-gate prompt; prefill tokens per second for 8,192 new tokens at 24K depth; peak VRAM and minimum free VRAM at a full 64K context; and, for the paging check, decode speed, swap growth and the server's major page faults while two task containers run their test suites. It prints `PROBE <knob> chosen=<value>` per knob and writes the chosen configuration to F. Write configs/bench/step2/probe-plan.toml with the knobs and candidates of T-216, the knob for the per-layer embeddings naming the `-ot` pattern from model.toml's `ple_tensors` and leaving the lazy-mode flag's name for T-216 to fill from the pinned build's --help (the knob drops its lazy-mode candidates if there is no such flag). (redo-safe)
  - S3: Tests in the new file, against a stub server that imitates llama-server's endpoints, timings, /apply-template, /tokenize and the slot cache: every result line's format; the speed median; the output-check rule including the 32-token and 0.5-nat conditions; the switch and budget-field rules of R29 on constructed cache counts; the leak rule; the probe's tie rule, order and the re-check of VRAM headroom after the MTP choice; every tool writes its ledger kind. Write docs/bench/step2/probe-tools.md with a sources line. Run the tests, ruff and ruff format --check, and commit. Write no progress-log entry (rule 6). (redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/bench/test_step2_probe.py -m "not gpu and not docker"
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench tests/bench && uv run ruff format --check src/smallbench tests/bench && uv run python tools/check_doc_numbers.py docs/bench/step2/probe-tools.md
    expect: exit_code 0
  - cmd: python3 -c "import tomllib; p=tomllib.load(open('configs/bench/step2/probe-plan.toml','rb')); assert p['knobs']"
    expect: exit_code 0
  - expect: manual "R29, R32 and R33 are implemented word for word; every tool takes the GPU lock and writes its ledger kind; the leak check would catch a cross-conversation leak in the stub; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/probe-tools.md, tests/bench/test_step2_probe.py
estimate: 240m
decision_rights:
  - may: module internals; the stub's internals; extra diagnostic output before the result line
  - must_escalate: any rule of R29, R32 or R33 that cannot be implemented as written; any new dependency

### T-222 — Ornith archive script
id: T-222
title: Ornith archive script
phase: P1
depends_on: T-202
lane: 2
lane_reason: It writes only one new script and its test, needs no GPU and no container, and touches no file another lane writes, so it is done in the slack before pin day instead of after the speed gate.
resources: light
files_read: configs/model.toml, docs/recon/T-202.md, docs/decisions.md, docs/recon/step2/speed-gate.md
files_write: scripts/step2-archive-ornith.sh, tests/test_step2_archive_ornith.py
gates: none
review: none
preconditions:
  - cmd: test -f configs/model.toml && grep -qE '^Result: all assumptions PASS|^Resolved by decision E-[0-9]+' docs/recon/T-202.md
    expect: exit_code 0
steps:
  - S1: Write scripts/step2-archive-ornith.sh, bash and shellcheck-clean, for Zack to run himself at T-223's gate (CLAUDE.md: sessions never delete outside the repo). It is written early, long before the code freeze, so that no code is committed after the first s2-measured session (R24); its own checks decide when it may run. With the source path A48 recorded and the SHA-256 and revision from configs/model.toml written into it (home written as $HOME), it refuses unless: both D33 gates have passed (docs/recon/step2/speed-gate.md has the line `Result: speed CONTINUE` or a `Resolved by decision E-NNN` line, and docs/decisions.md has a line starting `- Step 2 quality gate: passed` or `- Step 2 quality gate: waived by E-`); `mountpoint -q /mnt/hdd` succeeds; no series session or llama-server runs; and the HDD has room. It copies the GGUF to /mnt/hdd/local-ai-model-archive/ornith/<revision>/ under its own name; checks the copy with sha256sum against configs/model.toml; only if that matches, removes the SSD copy; writes docs/recon/step2/ornith-archive.txt (source and archive paths with ~ for home, size, both checks, revision, free space before and after, how to restore: copy back and verify, or re-download the pinned revision; the archive copy is re-creatable, D16); and prints as its last line `ARCHIVE OK <sha256>`, or `ARCHIVE FAILED <reason>` with nothing removed. `--dry-run` prints the result of every check and every command it would run, changes nothing and exits 0. (redo-safe)
  - S2: tests/test_step2_archive_ornith.py runs the script against a small fake file under /tmp (paths overridden by environment variables that only the test sets) and checks: a matching copy removes the source; a corrupted copy leaves the source and prints ARCHIVE FAILED; every refusal, including a missing quality-gate line and a missing speed-gate line; --dry-run changes nothing. Run shellcheck, the test, ruff and ruff format --check, and commit. Write no progress-log entry (rule 6). (redo-safe)
acceptance:
  - cmd: shellcheck scripts/step2-archive-ornith.sh && uv run pytest -q tests/test_step2_archive_ornith.py && uv run ruff check tests/test_step2_archive_ornith.py && uv run ruff format --check tests/test_step2_archive_ornith.py
    expect: exit_code 0
  - cmd: bash scripts/step2-archive-ornith.sh --dry-run | grep -q 'local-ai-model-archive/ornith/'
    expect: exit_code 0
evidence: tests/test_step2_archive_ornith.py
estimate: 40m
decision_rights:
  - may: script internals; the test-only override variables
  - must_escalate: any need for a session to run the script for real

### T-213 — Scouting with dsh on the newest build (daytime; never evidence)
id: T-213
title: Scouting with dsh on the newest build (daytime; never evidence)
phase: P1
depends_on: T-209, T-228
lane: 1
resources: gpu
files_read: docs/recon/T-202.md, docs/recon/step2/first-light.md, docs/recon/step2/model.md, docs/bench/step2/run-protocol.md, configs/bench/step2/, effortctl/docs/design.md
files_write: docs/recon/step2/scouting.md, data/bench/runs/s2-scout/, data/bench/transcripts/s2-scout/, data/bench/gpu-ledger-step2.jsonl, docs/progress-log.md
gates: Scouting with dsh on the newest llama.cpp build (daytime, about 2 to 3 hours of GPU use; nothing measured here is evidence). Light use of the PC and Sunshine are fine; avoid games and big compiles. Reply go when the PC can be used this way.
review: none
preconditions:
  - cmd: test -f configs/bench/step2/server/qwen4-64k.toml && test -f docs/recon/step2/first-light.md && ! pgrep -x llama-server
    expect: exit_code 0
steps:
  - S1: Make a scouting copy of the provisional server config that points at T-228's scout binary, and a scouting arms file, both in data/bench/cache/scratch/ in the main checkout. With them (every GPU use with the pre-flight checks and ledger kind scouting): one request at each of high, low, xhigh, off and medium, recording the HTTP status; which per-request budget field name the server accepts; with the separate Q8_0 head (if D21 included it), the flag that loads it and whether it drafts; the acceptance rate at depths 1 and 2. Run these by hand with curl or short scripts, recording each command and output. (redo-safe)
  - S2: Run R29's 3-turn switching test and the budget-field check by hand, quoting the template lines that place the level. (redo-safe)
  - S3: Run 2 dev tasks (the first two of data/bench/sets/dev.json) once each in the B configuration with `step2 run-unit --campaign s2-scout --kind scouting --cap-minutes 20 --arms <the scouting arms file>`. From the proxy logs record: the reasoning and sampling fields dsh sends on main, compaction and other requests (and any chat_template_kwargs); whether assistant messages resend reasoning_content; cache reuse per request; the length of each reply and how many reached 16,384 tokens; compaction events; every HTTP status other than 200 with its body; timeouts; tool-call parse errors; how compaction and title requests can be recognised. (redo-safe)
  - S4: Write docs/recon/step2/scouting.md, headed "Scouting on an unpinned build; not evidence", with a sources line and one section per finding, including which of D23's fallbacks (enforce_effort, strip_sampling) the findings point to, and a final section headed `## Needs a planning-chat decision before pin day` listing any finding that does (the heading stays, with "none" under it, if nothing does): switching is unsafe and no budget field works; a head does not load or draft; a 400 that names a reasoning or template field on a request dsh sends; anything else that would change D21 to D35. Commit and append the progress-log entry. If that section is not empty, escalate (judgement) with it. (redo-safe)
acceptance:
  - cmd: head -n 1 docs/recon/step2/scouting.md | grep -q 'not evidence' && uv run python tools/check_doc_numbers.py docs/recon/step2/scouting.md
    expect: exit_code 0
  - cmd: uv run python -m smallbench ledger kinds --ledger data/bench/gpu-ledger-step2.jsonl | grep -qE '^KIND scouting hours=([0-3]\.[0-9]{2}|4\.00) cap=4\.00$' && ! pgrep -x llama-server
    expect: exit_code 0
  - cmd: grep -q '^## Needs a planning-chat decision before pin day' docs/recon/step2/scouting.md
    expect: exit_code 0
evidence: docs/recon/step2/scouting.md
estimate: 210m
decision_rights:
  - may: which hand-run commands answer each question; the order of S1 to S3
  - must_escalate: a non-empty decision section; the scouting cap reached before S3 ends

### T-214 — Pin day: llama.cpp tag, model re-check and canary
id: T-214
title: Pin day: llama.cpp tag, model re-check and canary
phase: P2
depends_on: T-213
lane: 1
resources: gpu
files_read: docs/recon/T-202.md, docs/recon/step2/scouting.md, docs/recon/step2/model.md, docs/recon/step2/head-check.md, configs/bench/step2/model.toml, configs/bench/step2/server/qwen4-64k.toml, scripts/build-llama-pinned.sh
files_write: data/env/step2/, configs/bench/step2/llama.toml, configs/bench/step2/model.toml, configs/bench/step2/server/qwen4-64k.toml, docs/recon/step2/pin.md, docs/recon/step2/model.md, docs/recon/step2/head-check.md, data/bench/gpu-ledger-step2.jsonl, docs/progress-log.md
gates: Pin day. On or after 14 December 2026, reply go. The session then picks the newest llama.cpp build that is at least 7 days old, builds it (about 5 to 10 minutes), re-checks the model files, and runs a short GPU check.
review: none
preconditions:
  - cmd: ! pgrep -x llama-server
    expect: exit_code 0
steps:
  - S1: If `date -u +%Y%m%d` prints a date before 20261214, the go came too early: re-open the gate (rule 7) and end the session (lanes 2 and 3 go on meanwhile). Otherwise, read-only: list llama.cpp's b-tags from b12969 on with their GitHub release publish times; choose the newest whose publish time is at least 7 × 24 hours before now; record the list, the time of reading and the choice in docs/recon/step2/pin.md, together with the state of issues #33673 and #33682 and any open issue that names Qwen4 and the chosen tag. Re-read the model repo: if a pinned file changed since configs/bench/step2/model.toml's revision, re-download it once into the main checkout and apply D21's head rule to it again (as T-206 S2 to S4 did): if its head is OFFICIAL, it replaces the pinned revision (update model.toml, docs/recon/step2/model.md and docs/recon/step2/head-check.md, then remove the older files); if NOT-OFFICIAL, remove the new download and keep the pinned revision; record either outcome. Check that the kernel, the driver, nvcc and Docker report the versions docs/recon/T-202.md recorded (D30's freeze); a difference escalates. Record in pin.md the Tier B job's status line, read from /mnt/data/local-ai-research/data/bench/cache/tierb-job/status.txt (or `TIERB NOT-STARTED processed=0 validated=0 rejected=0 reason=none` if the file does not exist), and the age in minutes of heartbeat.txt beside it. (not redo-safe)
  - S2: Build the chosen tag with `bash scripts/build-llama-pinned.sh TAG`, detached; poll until it ends. Write configs/bench/step2/llama.toml (keys `tag`, `commit`, `binary` (path relative to the repo), `build_info` and `llama_server_sha256`) and fill the binary and model keys of configs/bench/step2/server/qwen4-64k.toml with absolute paths under /mnt/data/local-ai-research (rule 4). (redo-safe)
  - S3: Canary, with the pre-flight checks and ledger kind gate (reservation 15 minutes, R25): start the pinned server with configs/bench/step2/server/qwen4-64k.toml; /health; /props per-slot 65,536; one 256-token completion at reasoning effort high; the server log shows MTP drafting at depth 1; stop the server. Record each check in docs/recon/step2/pin.md and end it with exactly one line, `Result: canary PASS` if all passed, otherwise `Result: canary FAIL <checks>` and escalate. (redo-safe)
  - S4: Commit and append the progress-log entry (with any lane 2 or lane 3 entries rule 6 requires). If S1's Tier B status line says STOPPED, or says RUNNING with a heartbeat older than 10 minutes, escalate (judgement: "Tier B job stopped") with the line and the job log's last 40 lines; GPU work goes on meanwhile. (redo-safe)
acceptance:
  - cmd: python3 -c "import tomllib; l=tomllib.load(open('configs/bench/step2/llama.toml','rb')); assert int(l['tag'][1:]) >= 12969; print(l['llama_server_sha256']+'  '+l['binary'])" | tail -n 1 | sha256sum -c --quiet
    expect: exit_code 0
  - cmd: grep -qE '^Result: canary PASS$' docs/recon/step2/pin.md && test -z "$(git status --porcelain -- third_party/llama.cpp data/env/build-info.json)"
    expect: exit_code 0
  - cmd: grep -qE '^TIERB (NOT-STARTED|RUNNING|COMPLETE|STOPPED) ' docs/recon/step2/pin.md && grep -q 'T-214' docs/progress-log.md
    expect: exit_code 0
evidence: docs/recon/step2/pin.md, configs/bench/step2/llama.toml
estimate: 60m
decision_rights:
  - may: nothing beyond applying D22 and D21 as written
  - must_escalate: no tag satisfies D22; a failed build or canary; a system version different from T-202's record; model files that changed again after a re-download; a re-download whose head is INCONCLUSIVE; a STOPPED or stale Tier B job

### T-215 — Official recon on the pinned build
id: T-215
title: Official recon on the pinned build
phase: P2
depends_on: T-214, T-212
lane: 1
resources: gpu
files_read: docs/recon/step2/scouting.md, docs/recon/step2/pin.md, docs/recon/step2/first-light.md, docs/bench/step2/probe-tools.md, configs/bench/step2/, effortctl/policies/, data/bench/sets/dev.json, data/bench/runs/s2-scout/
files_write: docs/recon/step2/recon.md, docs/recon/step2/speed-prompt.json, docs/recon/step2/mtp-prompts.jsonl, configs/bench/step2/limits.toml, configs/bench/step2/arms.toml, effortctl/policies/passthrough.toml, effortctl/policies/example.toml, data/bench/runs/s2-recon/, data/bench/transcripts/s2-recon/, data/bench/probe/step2/, data/bench/gpu-ledger-step2.jsonl, docs/progress-log.md
gates: Official recon on the pinned build (daytime, about 2 to 3 hours of GPU use). Light use of the PC and Sunshine are fine; avoid games and big compiles. Reply go when the PC can be used this way.
review: post
preconditions:
  - cmd: grep -qE '^Result: canary PASS$' docs/recon/step2/pin.md && ! pgrep -x llama-server
    expect: exit_code 0
steps:
  - S1: Build docs/recon/step2/speed-prompt.json (R32) and docs/recon/step2/mtp-prompts.jsonl (R33) from the first dev task's repository and the dev tasks' problem statements, and record their SHA-256. (redo-safe)
  - S2: With the pinned build and ledger kind recon: the HTTP status for each effort level (high, low, xhigh, off, medium) with hand-built requests, and again with requests copied from the s2-scout proxy logs (main, compaction and title requests, including any chat_template_kwargs dsh sends); the accepted per-request budget field; the template's default level (the /apply-template output with no effort field); that the server loads no multimodal projector; a crafted request whose correct answer is two parallel tool calls returns two parsed tool calls; `step2 switch-test` (R29); `step2 leak-check` (must PASS); `step2 overhead`; the server's start time. Record each result line. (Whether Sunshine uses the RTX card is recorded through every series session instead, D34.) (redo-safe)
  - S3: Before any run, set in arms.toml the D23 fallbacks that docs/recon/step2/scouting.md points to (enforce_effort with the effort_field, strip_sampling, or a template fix for sampling). Run 2 dev tasks (the first two of data/bench/sets/dev.json) once each, arm B, with `step2 run-unit --campaign s2-recon --kind recon --cap-minutes 20`. From the proxy logs record: whether dsh's requests reached the server with the D23 level on every main and compaction request, and with D21's sampling unchanged. If either still fails, set every fallback still needed together, as D23 pre-decides, and run the 2 tasks once more; this re-run pair happens at most once, and a failure after it escalates. Record also: whether assistant messages resend reasoning_content; which identity between usage and timings holds on every request (expected prompt_tokens = prompt_n + cache_n); the share of main replies at 16,384 tokens; tool-call parse errors; compaction events; how compaction and title requests are recognised. If more than 5% of main replies reached 16,384 tokens, escalate with the counts and the compaction-trigger arithmetic for a larger limit. (redo-safe)
  - S4: R30: if dsh did not resend reasoning, run the same 2 dev tasks once more each with re-attachment on (an arms file in data/bench/cache/scratch/), compare pooled cache reuse with S3's, apply R30's rule, and write `reattach_reasoning = true` or `false` to configs/bench/step2/arms.toml. (redo-safe)
  - S5: Write the findings into arms.toml (effort_field; budget_field, which is the field name if the BUDGET-FIELD line says OK, and otherwise "none", allowed only when switching is SAFE, R29) and into the headers of effortctl/policies/passthrough.toml and example.toml (the budget field, the compaction classifier and, from R29, `switching = "safe"` or `"one-level"`). Set O by D14's rule from the non-agent server times of S3 and S4 (including the proxy and the reasoning tokenization), and W as twice the longest gap without progress seen outside agent time in S3 and S4, at least 10, in configs/bench/step2/limits.toml; record both derivations. (redo-safe)
  - S6: Write docs/recon/step2/recon.md with a sources line, one section per check, and a table `| check | PASS or FAIL or INFO | evidence |` ending with `Result: recon PASS` or `Result: recon FAIL <checks>`. Commit and append the progress-log entry. On FAIL, escalate with the table. (redo-safe)
acceptance:
  - cmd: grep -qE '^Result: recon PASS$|^Resolved by decision E-[0-9]+' docs/recon/step2/recon.md && uv run python tools/check_doc_numbers.py docs/recon/step2/recon.md
    expect: exit_code 0
  - cmd: python3 -c "import tomllib; a=tomllib.load(open('configs/bench/step2/arms.toml','rb')); assert all(isinstance(a[k], bool) for k in ('reattach_reasoning','enforce_effort','strip_sampling')) and a['budget_field'] and (a['budget_field']!='none' or 'SWITCH verdict=SAFE' in open('docs/recon/step2/recon.md').read()); l=tomllib.load(open('configs/bench/step2/limits.toml','rb')); assert l['overhead_minutes']>=5 and l['watchdog_no_progress_minutes']>=10"
    expect: exit_code 0
  - cmd: grep -qE '^LEAK alternations=5 leaks=0 restores_reused=([0-9]+)/\1 verdict=PASS$' docs/recon/step2/recon.md && grep -qE '^SWITCH verdict=(SAFE|UNSAFE) ' docs/recon/step2/recon.md && grep -qE '^OVERHEAD median_ms=' docs/recon/step2/recon.md
    expect: exit_code 0
  - cmd: uv run python -m smallbench step2 check-record data/bench/runs/s2-recon && ! pgrep -x llama-server
    expect: exit_code 0
  - expect: manual "These checks are recorded with evidence: the chat template with --jinja and tool-call parsing; reasoning separated from content, and whether earlier reasoning is resent or re-attached; the effort level passed through on every main and compaction request; multi-turn and parallel tool calls; usage and cache fields and their identity; the 16,384-token reply limit at the B level; the compaction trigger arithmetic; text-only with no multimodal projector; the template's default level. R29's and R30's outcomes follow their rules; D23's fallbacks were set from scouting and re-run at most once, only as D23 pre-decides; O and W follow their derivations."
evidence: docs/recon/step2/recon.md, docs/recon/step2/speed-prompt.json, docs/recon/step2/mtp-prompts.jsonl
estimate: 240m
decision_rights:
  - may: the order of the checks; extra diagnostic checks inside the recon cap; applying D23's pre-decided fallbacks
  - must_escalate: a leak; switching UNSAFE with the budget field failing as well (R29); more than 5% of main replies at the limit; a 400 naming a reasoning or template field that D23's fallbacks do not remove; a level or sampling failure after the one re-run pair; the recon cap reached; any FAIL

### T-216 — Tuning probe: stock, vendor-recommended features only
id: T-216
title: Tuning probe: stock, vendor-recommended features only
phase: P2
depends_on: T-215
lane: 1
resources: gpu
files_read: docs/recon/step2/recon.md, docs/bench/step2/probe-tools.md, configs/bench/step2/probe-plan.toml, configs/bench/step2/server/qwen4-64k.toml, configs/bench/step2/model.toml, docs/recon/step2/model.md
files_write: configs/bench/step2/server/qwen4-64k.toml, configs/bench/step2/probe-plan.toml, docs/recon/step2/probe.md, data/bench/probe/step2/, data/bench/runs/s2-probe/, data/bench/transcripts/s2-probe/, data/bench/gpu-ledger-step2.jsonl, docs/progress-log.md
gates: Tuning probe (daytime, up to 6 hours of GPU use, with two task containers running at times). Please keep the PC quiet: no games or big compiles; Sunshine is fine. Reply go when it can run.
review: post
preconditions:
  - cmd: grep -qE '^Result: recon PASS$|^Resolved by decision E-[0-9]+' docs/recon/step2/recon.md && ! pgrep -x llama-server
    expect: exit_code 0
steps:
  - S1: Run `step2 probe --plan configs/bench/step2/probe-plan.toml --kind probe --out /tmp/s2-probe.toml` with these knobs in this order, only stock, vendor-documented settings, 64K context and one slot: (1) the per-layer embedding (PLE) table's placement: the pinned build's lazy-mode flag (on, auto or off, named exactly as the build's --help gives it), each with `-ot` placing the PLE tensors of model.toml's `ple_tensors` on the CPU, against the build's default placement; if the build has no lazy-mode flag, `-ot` CPU placement against the default only (metric: decode speed in the paging check); (2) KV cache f16 or q8_0 (metric: decode speed at 32K depth); (3) the expert cache: the largest value in 256 MiB steps that leaves at least 512 MiB of VRAM free at a full 64K context (metric: fit, then decode speed); (4) batch and ubatch 4096/4096, 2048/2048 or 4096/1024 (metric: prefill speed); (5) flash attention on (off is tried only if on fails); (6) cache-ram 2048, 4096 or 8192 MiB (metric: the largest whose decode speed in the paging check is within 2% of the best and whose swap growth is at most 256 MiB). Major page faults and swap growth are recorded for every candidate. (not redo-safe)
  - S2: MTP last (R33): for each candidate (depth 1, 2 and 3; the built-in head and, if D21 included it, the separate Q8_0 head), `step2 mtp-check` and its decode speed at 32K depth; then, for the depth-2-or-3 candidate with the highest decode speed among those that passed (and the next one if it fails), `step2 soak` and 2 dev-task runs at a 20-minute cap with `step2 run-unit --campaign s2-probe --kind probe`, checking the server logs for crashes, CUDA errors and illegal-memory-access messages. Choose the fastest candidate R33 allows; MTP off if none is. Then re-check the expert cache's headroom at a full 64K context with the chosen MTP setting, lowering the expert cache in 256 MiB steps until at least 512 MiB of VRAM stays free. (not redo-safe)
  - S3: Write the chosen configuration to configs/bench/step2/server/qwen4-64k.toml, each value commented with its probe result; confirm it sets no --reasoning-budget. Write docs/recon/step2/probe.md with a sources line: every PROBE, MTP-CHECK and SOAK result line verbatim, every candidate measured (decode and prefill speed, VRAM, swap growth and major page faults), every choice and the rule that made it, the MTP table, the final configuration's per-turn speeds and its major page-fault rate (which the health check's WARNING rule uses). If the probe cap would be reached before S2 finishes, stop at the best configuration so far and escalate. Commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: grep -cE '^PROBE [a-z_-]+ chosen=' docs/recon/step2/probe.md | grep -qE '^([6-9]|1[0-9])$'
    expect: exit_code 0
  - cmd: grep -qE '^MTP-CHECK depth=1 head=builtin identical=[0-9]+/20 divergences_ok=(yes|no) verdict=(PASS|FAIL)$' docs/recon/step2/probe.md && uv run python tools/check_doc_numbers.py docs/recon/step2/probe.md && ! grep -q 'reasoning-budget' configs/bench/step2/server/qwen4-64k.toml
    expect: exit_code 0
  - cmd: uv run python -m smallbench ledger kinds --ledger data/bench/gpu-ledger-step2.jsonl | grep -qE '^KIND probe hours=([0-5]\.[0-9]{2}|6\.00) cap=6\.00$' && ! pgrep -x llama-server
    expect: exit_code 0
  - expect: manual "Only stock, vendor-documented settings were tried; every choice follows its stated metric and the tie rule; depth 2 or 3 was chosen only after both the output check and the soak passed; the expert cache's headroom was re-checked after the MTP choice; every measurement is recorded."
evidence: docs/recon/step2/probe.md, configs/bench/step2/server/qwen4-64k.toml
estimate: 360m
decision_rights:
  - may: the binary-search steps inside a knob's range; repeating a measurement that a recorded system disturbance spoiled, inside the cap
  - must_escalate: a setting outside stock, vendor-documented features; the probe cap reached before S2 ends; a configuration that does not fit 64K with one slot

### T-217 — Speed gate
id: T-217
title: Speed gate
phase: P2
depends_on: T-216
lane: 1
resources: gpu
files_read: docs/recon/step2/probe.md, configs/bench/step2/server/qwen4-64k.toml, docs/recon/step2/speed-prompt.json
files_write: docs/recon/step2/speed-gate.md, data/bench/probe/step2/, data/bench/gpu-ledger-step2.jsonl, docs/progress-log.md
gates: Speed gate (about 15 minutes of GPU use). Please keep the PC quiet: no games or big compiles; Sunshine is fine. Reply go when it can run.
review: none
preconditions:
  - cmd: ! pgrep -x llama-server && test -f docs/recon/step2/probe.md
    expect: exit_code 0
steps:
  - S1: Run `step2 speed --server-config configs/bench/step2/server/qwen4-64k.toml --prompt docs/recon/step2/speed-prompt.json --repeats 5 --kind gate` (R32). Write docs/recon/step2/speed-gate.md with a sources line, the SPEED line, the five speeds and the configuration's SHA-256, ending with exactly one line: `Result: speed CONTINUE` (median at least 60.0), `Result: speed PAUSE` (at least 40.0 and below 60.0) or `Result: speed FALLBACK` (below 40.0). Commit and append the progress-log entry. (redo-safe)
  - S2: On PAUSE, escalate (judgement: "speed gate between 40 and 60 tok/s") with the probe and gate results; on FALLBACK, escalate (judgement: "speed gate below 40 tok/s") recommending the fallback to Ornith on b12208, which is a re-plan. After the DECISION, append `Resolved by decision E-NNN: <one line>` and commit. (not redo-safe)
acceptance:
  - cmd: grep -qE '^Result: speed CONTINUE$|^Resolved by decision E-[0-9]+' docs/recon/step2/speed-gate.md
    expect: exit_code 0
  - cmd: grep -qE '^SPEED median_tps=[0-9]+\.[0-9] n=5$' docs/recon/step2/speed-gate.md && uv run python tools/check_doc_numbers.py docs/recon/step2/speed-gate.md
    expect: exit_code 0
evidence: docs/recon/step2/speed-gate.md
estimate: 30m
decision_rights:
  - may: nothing beyond R32 and D33 as written
  - must_escalate: PAUSE or FALLBACK (always); the gate cap reached

### T-218 — Dev smoke runs, the decision point and policy v1
id: T-218
title: Dev smoke runs, the decision point and policy v1
phase: P3
depends_on: T-217, T-210, T-211, T-203
lane: 1
resources: light
files_read: docs/bench/step2/runbook.md, docs/bench/step2/statistics.md, docs/recon/step2/recon.md, configs/bench/step2/, data/bench/gpu-ledger-step2.jsonl, effortctl/
files_write: data/bench/runs/s2-devsmoke/, data/bench/env/step2-sessions/, data/bench/analysis/s2-devsmoke-shares.json, docs/bench/step2/decision-point.md, effortctl/policies/v1.toml, effortctl/tests/, effortctl/docs/policy.md, configs/bench/step2/arms.toml, docs/progress-log.md
gates: Dev smoke runs: 10 dev tasks on the baseline, up to about 8.5 hours of GPU use; light use of the PC and Sunshine are fine. Start it with `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh start s2-devsmoke`. Check it with `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh status s2-devsmoke`. When the status line no longer says RUNNING, reply go and paste that line.
review: post
preconditions:
  - cmd: grep -qE '^Result: speed CONTINUE$|^Resolved by decision E-[0-9]+' docs/recon/step2/speed-gate.md
    expect: exit_code 0
steps:
  - S1: Commit any uncommitted data under data/bench/runs/s2-devsmoke/ and data/bench/env/step2-sessions/ first (message `T-218: dev smoke records`). Then run `uv run python -m smallbench step2 series status s2-devsmoke`. If it says NOT-STARTED or RUNNING, or STOPPED with reason stop-request or interrupted, the go came too early: re-open the gate (rule 7), adding to Zack's message that the start command resumes the series, and end the session. If it says ESCALATE or BUDGET, or STOPPED with any other reason, escalate with the status line, the newest session summary and the log excerpt, and stop. (redo-safe)
  - S2: Run `step2 check-record data/bench/runs/s2-devsmoke` and `step2 shares s2-devsmoke`. Write docs/bench/step2/decision-point.md with a sources line: the SHARES line verbatim, the shares table with D32's definitions, the dev pass count (descriptive only), replies at the response limit, compaction events and the compaction share, cache reuse, and D32's verdict. Commit and append the progress-log entry. If the verdict is ESCALATE, escalate (judgement: "decision point: reasoning is not the largest share") with the shares, and stop; after a DECISION that keeps reasoning control, append `Resolved by decision E-NNN: <one line>` to the document, commit, and go on to S3 (a decision that changes the step's tool is carried out by a re-plan, not by this card). (not redo-safe)
  - S3: Only with a KEEP verdict (or a decision that keeps reasoning control): design policy v1 from the dev smoke proxy logs only (R28), inside D31's family and R29's outcome (effortctl/policies/passthrough.toml's header records it); if arms.toml's budget_field is "none", every budget in the policy is none. Write effortctl/docs/policy.md with a sources line: what the dev data show per turn class (requests, reasoning tokens, time, replies at the limit, outcomes), the rule chosen for each class and why. Write effortctl/policies/v1.toml and tests that it loads and maps each class as documented; set arm E's policy to it in configs/bench/step2/arms.toml. Run the effortctl tests, ruff and ruff format --check, commit, and add to the progress-log entry. (redo-safe)
acceptance:
  - cmd: uv run python -m smallbench step2 series status s2-devsmoke | grep -qE '^STEP2 s2-devsmoke COMPLETE '
    expect: exit_code 0
  - cmd: grep -qE '^SHARES reasoning=[0-9.]+ output=[0-9.]+ cache_miss_prefill=[0-9.]+ other_prefill=[0-9.]+ compaction=[0-9.]+ non_server=[0-9.]+ verdict=(KEEP|ESCALATE)$' docs/bench/step2/decision-point.md
    expect: exit_code 0
  - cmd: { grep -q 'verdict=KEEP$' docs/bench/step2/decision-point.md || grep -qE '^Resolved by decision E-[0-9]+' docs/bench/step2/decision-point.md; } && uv run python tools/check_doc_numbers.py docs/bench/step2/decision-point.md
    expect: exit_code 0
  - cmd: test -f effortctl/policies/v1.toml && grep -q 'effortctl/policies/v1.toml' configs/bench/step2/arms.toml && uv run --package effortctl pytest -q effortctl/tests && uv run ruff check effortctl && uv run ruff format --check effortctl && uv run python tools/check_doc_numbers.py effortctl/docs/policy.md
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- data/bench/runs data/bench/env docs/bench effortctl configs)"
    expect: exit_code 0
  - expect: manual "The shares follow D32's definitions; policy v1 was designed from dev smoke data only (R28), stays inside D31's family and R29's outcome, and its tests check every class mapping; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/decision-point.md, data/bench/analysis/s2-devsmoke-shares.json, effortctl/docs/policy.md
estimate: 150m
decision_rights:
  - may: the layout of the decision-point document; the policy's rules inside D31's family, from dev data only
  - must_escalate: an ESCALATE verdict; an ESCALATE or BUDGET status; the devsmoke cap reached; any rule outside D31's family; any wish to read a milestone or Tier B task

### T-219 — Policy check on dev tasks, and freeze
id: T-219
title: Policy check on dev tasks, and freeze
phase: P3
depends_on: T-218
lane: 1
resources: light
files_read: docs/bench/step2/decision-point.md, effortctl/docs/policy.md, effortctl/policies/v1.toml, data/bench/runs/s2-devsmoke/, data/bench/runs/s2-devpolicy/, configs/bench/step2/
files_write: data/bench/runs/s2-devpolicy/, data/bench/env/step2-sessions/, docs/bench/step2/policy-check.md, docs/progress-log.md
gates: Policy check: the 10 dev tasks with effortctl on, up to about 8.5 hours of GPU use; light use of the PC and Sunshine are fine. Start it with `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh start s2-devpolicy`. Check it with `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh status s2-devpolicy`. When the status line no longer says RUNNING, reply go and paste that line.
review: post
preconditions:
  - cmd: test -f effortctl/policies/v1.toml && grep -q 'effortctl/policies/v1.toml' configs/bench/step2/arms.toml
    expect: exit_code 0
steps:
  - S1: Commit any uncommitted data under data/bench/runs/s2-devpolicy/ and data/bench/env/step2-sessions/ first. Check `step2 series status s2-devpolicy` as T-218 S1 does. (redo-safe)
  - S2: Run `step2 devcheck s2-devsmoke s2-devpolicy`. A turn class is limited if the policy gives it a lower level than arms.toml's effort_level or any budget other than none. A limited class is judged if it has at least 10 main replies in each arm, and it is reduced if E's mean reasoning tokens per main reply is below B's; limited classes with fewer replies are counted as insufficient and left out of m. The check PASSes only if all of these hold: no configuration error (R27) on a main or compaction request; every request's level and budget exactly as the policy file prescribes for its class; m is at least 1 and every judged class is reduced (k = m); no more replies at the response limit in E than in B; solved_E at least solved_B − 2. The time ratio (E over B, summed agent time) is descriptive only: with 10 single runs per arm it is too noisy to judge the policy. Record the DEVCHECK line verbatim in docs/bench/step2/policy-check.md, with a sources line and the per-class reasoning table (insufficient classes marked). On FAIL, escalate (judgement: "policy check failed: <checks>") with the document. A revision is then done by a replacement card that the decision adds with add-task and that supersedes this one; T-203's fix 8 re-points T-220's dependency to it, so the plan is not re-issued. (not redo-safe)
  - S3: On PASS, freeze: record the policy file's SHA-256 in docs/bench/step2/policy-check.md, ending with the line `Result: policy FROZEN <file> <sha256>`. Commit and append the progress-log entry. From here on the code and the policy change only by an approved decision (R24 takes over at the first s2-measured session). (redo-safe)
acceptance:
  - cmd: grep -qE '^DEVCHECK config_errors=0 policy_mismatches=0 classes_reduced=([1-9][0-9]*)/\1 classes_insufficient=[0-9]+ limit_replies_B=[0-9]+ limit_replies_E=[0-9]+ solved_B=[0-9]+ solved_E=[0-9]+ time_ratio=[0-9]+\.[0-9]{3} verdict=PASS$' docs/bench/step2/policy-check.md
    expect: exit_code 0
  - cmd: F=$(grep -E '^Result: policy FROZEN ' docs/bench/step2/policy-check.md | awk '{print $4}') && S=$(grep -E '^Result: policy FROZEN ' docs/bench/step2/policy-check.md | awk '{print $5}') && echo "$S  $F" | sha256sum -c --quiet && grep -q "$F" configs/bench/step2/arms.toml
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py docs/bench/step2/policy-check.md && test -z "$(git status --porcelain -- data/bench/runs data/bench/env effortctl configs)"
    expect: exit_code 0
evidence: docs/bench/step2/policy-check.md
estimate: 60m
decision_rights:
  - may: the layout of the policy-check document
  - must_escalate: a FAIL; an ESCALATE or BUDGET status; the policy cap reached; any change to the policy

### T-220 — Tier B admission, campaign plans, identity baseline and pre-measurement checks
id: T-220
title: Tier B admission, campaign plans, identity baseline and pre-measurement checks
phase: P3
depends_on: T-219, T-208, T-204, T-222
lane: 1
resources: light
files_read: docs/recon/T-202.md, configs/bench/step2/, data/bench/cache/tierb-job/, data/bench/sets/dev.json, data/bench/sets/milestone.json, data/bench/images/index.json, docs/bench/step2/tierb-method.md, docs/bench/step2/runbook.md, PROGRESS.md
files_write: data/bench/tierb/, data/bench/admission/tierb-records.jsonl, data/bench/sets/tierb.json, data/bench/images/index.json, docs/bench/step2/tierb.md, docs/bench/step2/tierb-review.md, data/bench/runs/s2-milestone/plan.json, data/bench/runs/s2-tierb/plan.json, data/bench/env/step2-baseline.json, docs/bench/step2/pre-measurement.md, docs/progress-log.md
gates: Tier B admission and the code freeze. Wait until the Tier B generation job is no longer running: `cat /mnt/data/local-ai-research/data/bench/cache/tierb-job/status.txt` prints a line that does not start with `TIERB RUNNING`. Then reply go and paste that line.
review: post
preconditions:
  - cmd: grep -qE '^Result: policy FROZEN ' docs/bench/step2/policy-check.md
    expect: exit_code 0
steps:
  - S1: Code-freeze readiness (R24). Read `bash scripts/wf.sh status`: every card numbered below T-220, and T-222 and T-228, must be accepted (or done, if its review is none), because a review cycle that changed code after the first s2-measured session would stop the campaign. A card that is done with a review still owed, in-review or changes-requested is not ready yet: re-open the gate (rule 7), telling Zack that the reviews are still running and /drive will finish them, and end the session. A card in any other state, or a system whose kernel, driver, nvcc or Docker version differs from docs/recon/T-202.md's record (D30), escalates (judgement: "not ready for the code freeze") with the list, and stop. (redo-safe)
  - S2: Run `uv run python -m smallbench tierb status`. If it says COMPLETE, continue. If it says RUNNING (its heartbeat is then fresh), the go came too early: re-open the gate (rule 7) and end the session. If it says STOPPED (including reason stale), escalate (judgement: "Tier B job stopped") with the line and the job log's last 40 lines, and stop. (redo-safe)
  - S3: Tier B admission, in the seed-20261208 order over the validated candidates, until 15 are admitted or the candidates run out: a fresh statement-writer subagent receives only the candidate's failing test names and its edited assertion output and writes the problem statement under D25; this session checks R31 (d); a second fresh review subagent receives only the R31 (i) checklist and the candidate's statement, bug patch and FAIL_TO_PASS, and gives a verdict, recorded verbatim in docs/bench/step2/tierb-review.md. For each candidate append one record to data/bench/admission/tierb-records.jsonl (every R31 check, the verdict, the image id, the licence); for each admitted task write data/bench/tierb/<id>/ (statement, bug patch, reference fix, FAIL_TO_PASS, PASS_TO_PASS, source task, licence, generation date) and merge its image entry from the job directory into data/bench/images/index.json. `uv run python -m smallbench tierb sets` writes data/bench/sets/tierb.json (a `tasks` list of objects with id, repository, image_id, licence and source_task, a `records_file` key naming data/bench/admission/tierb-records.jsonl, and a `sha256` over the list); `uv run python -m smallbench tierb verify` must exit 0. Write docs/bench/step2/tierb.md with a sources line (candidates processed, validated, admitted, rejected by each check, the images and archive space used). If fewer than 10 are admitted, escalate. (redo-safe)
  - S4: Run `step2 series plan s2-measured`: data/bench/runs/s2-milestone/plan.json (54 blocks in data/bench/sets/milestone.json's order, the first 8 marked pilot at the pilot cap, each with its R27 arm order) and data/bench/runs/s2-tierb/plan.json (one block per admitted Tier B task in data/bench/sets/tierb.json's order, runs per arm to be set with the scope). (redo-safe)
  - S5: Write data/bench/env/step2-baseline.json with every R23 value. Check that every image in both plans is in the archive with its recorded size (the image manager verifies SHA-256 on load), and that free space meets the E-022 minimums. (redo-safe)
  - S6: Run BENCH_CI_CMD once in an environment with no git identity (GIT_CONFIG_GLOBAL=/dev/null, GIT_CONFIG_NOSYSTEM=1, identity variables unset). Write docs/bench/step2/pre-measurement.md with a sources line: the Tier B result, the plans' block counts and arm orders, the baseline values, the image check, the CI result, and Zack's commands for the measured series from docs/bench/step2/runbook.md. Commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: uv run python -m smallbench tierb verify && uv run python -m smallbench step2 series status s2-measured | grep -qE '^STEP2 s2-measured NOT-STARTED blocks=0/8 '
    expect: exit_code 0
  - cmd: python3 -c "import json; d=json.load(open('data/bench/env/step2-baseline.json')); s=json.dumps(d); assert all(k in s for k in ('kernel','driver','llama','effortctl','model'))"
    expect: exit_code 0
  - cmd: env -u EMAIL -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 bash -c 'source docs/recon/bench-commands.env && eval "$BENCH_CI_CMD"'
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py docs/bench/step2/pre-measurement.md && uv run python tools/check_doc_numbers.py docs/bench/step2/tierb.md
    expect: exit_code 0
  - expect: manual "Every earlier card was accepted before the freeze and the system matched T-202's record; each statement was written by a fresh subagent that saw only test names and edited output; each review was by a second fresh subagent that saw only the checklist and the task; R31 (d) was checked on every statement; records are append-only and the newest record wins; the plans and the baseline follow R23 and R27."
evidence: docs/bench/step2/tierb.md, docs/bench/step2/tierb-review.md, data/bench/sets/tierb.json, docs/bench/step2/pre-measurement.md, data/bench/env/step2-baseline.json
estimate: 150m
decision_rights:
  - may: the layout of the Tier B and pre-measurement documents
  - must_escalate: an earlier card not accepted, or a system version different from T-202's record; a Tier B job that is not COMPLETE; fewer than 10 admitted Tier B tasks; a missing or mismatched image; a red CI run; free space below the minimums

### T-221 — Pilot, quality gate and scope
id: T-221
title: Pilot, quality gate and scope
phase: P4
depends_on: T-220
lane: 1
resources: light
files_read: docs/bench/step2/runbook.md, docs/bench/step2/statistics.md, data/bench/runs/s2-milestone/, data/bench/gpu-ledger-step2.jsonl, configs/bench/step2/
files_write: data/bench/runs/s2-milestone/, data/bench/runs/s2-measured/, data/bench/env/step2-sessions/, data/bench/analysis/s2-pilot.json, docs/bench/step2/pilot-decision.md, docs/bench/step2/pilot-conditions.md, docs/decisions.md, docs/progress-log.md
gates: Pilot: the first 8 Tier A tasks with both arms, up to 20 counted GPU hours; it stops by itself when the pilot ends. Light use of the PC and Sunshine are fine; don't update the system. Start it with `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh start s2-measured`. Check it with `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh status s2-measured`. To pause it after the current block, run `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh stop s2-measured`; to resume, run `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh start s2-measured` again. When the status line no longer says RUNNING and you haven't paused it, reply go and paste that line.
review: post
preconditions:
  - cmd: test -f data/bench/runs/s2-milestone/plan.json && test -f data/bench/env/step2-baseline.json
    expect: exit_code 0
steps:
  - S1: Commit any uncommitted data under data/bench/runs/s2-milestone/, data/bench/runs/s2-measured/ and data/bench/env/step2-sessions/ first. Then run `uv run python -m smallbench step2 series status s2-measured`. If it says NOT-STARTED or RUNNING, or STOPPED with reason stop-request or interrupted, the go came too early: re-open the gate (rule 7), adding that the start command resumes the series, and end the session. If it says ESCALATE or BUDGET, or STOPPED with any other reason, escalate with the status line, the newest session summary, the log excerpt and its R12, R23, R24, R25 or R27 evidence, and stop. Only INTERIM goes on to S2. (redo-safe)
  - S2: Run `step2 check-record data/bench/runs/s2-milestone` and `step2 pilot-analyze s2-measured`, and check docs/bench/step2/pilot-decision.md with tools/check_doc_numbers.py. Write docs/bench/step2/pilot-conditions.md with a sources line: each session's dates, hours, commit, kernel, driver, executor model, blocks done, infrastructure errors and re-runs, watchdog events, the link summary, CPU use outside the runs, Sunshine, and anything unusual. Commit. (redo-safe)
  - S3: If the PILOT-RULE line says PAUSE, escalate (judgement: "pilot rule paused: <reasons>") with docs/bench/step2/pilot-decision.md in full and no per-arm figure, and stop. If it says SET, run exactly `uv run python -m smallbench step2 series set-scope s2-measured --cap-minutes C --tierb-runs-per-arm R --rule R26` with its values, append to docs/decisions.md the line `- Step 2 scope: cap C minutes, Tier B R runs per arm (rule R26)` with its values and the line `- Step 2 quality gate: passed (pooled pilot pass rate at least 25%)`, commit, and append the progress-log entry. (not redo-safe)
  - S4: Only after a DECISION on a pause: run `uv run python -m smallbench step2 series set-scope s2-measured --cap-minutes C --tierb-runs-per-arm R --decision E-NNN` with the decision's values, append to docs/decisions.md the lines `- Step 2 scope: cap C minutes, Tier B R runs per arm (E-NNN)` and either `- Step 2 quality gate: passed (pooled pilot pass rate at least 25%)` or, if the pause was the quality gate and the decision continues anyway, `- Step 2 quality gate: waived by E-NNN`, with its values; commit, and append the progress-log entry. (not redo-safe)
acceptance:
  - cmd: uv run python -m smallbench step2 series status s2-measured | grep -qE '^STEP2 s2-measured STOPPED '
    expect: exit_code 0
  - cmd: grep -qE '^- Step 2 scope: cap (20|30|45) minutes, Tier B (1|2) runs per arm \((rule R26|E-[0-9]+)\)$' docs/decisions.md && python3 -c "import json; s=json.load(open('data/bench/runs/s2-measured/scope.json')); assert float(s['cap_minutes']) in (20.0,30.0,45.0) and s['tierb_runs_per_arm'] in (1,2)"
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py docs/bench/step2/pilot-decision.md && uv run python tools/check_doc_numbers.py docs/bench/step2/pilot-conditions.md
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- data/bench/runs data/bench/env docs/bench)"
    expect: exit_code 0
  - expect: manual "The pilot documents follow R26 and R34 exactly and contain no per-arm figure; the scope is exactly the rule's (or the decision's, after a pause); no code changed after the first session (R24); the pooled diagnostic table is present."
evidence: docs/bench/step2/pilot-decision.md, docs/bench/step2/pilot-conditions.md, data/bench/analysis/s2-pilot.json
estimate: 60m
decision_rights:
  - may: the layout of the conditions log
  - must_escalate: a PAUSE; an ESCALATE or BUDGET status; any review finding that would change code (R24) rather than a document; any wish to change the cap candidates, the pilot rule or a set

### T-223 — Measured campaign, report and criteria
id: T-223
title: Measured campaign, report and criteria
phase: P4
depends_on: T-221
lane: 1
resources: light
files_read: docs/bench/step2/runbook.md, docs/bench/step2/statistics.md, docs/bench/step2/pilot-decision.md, data/bench/runs/s2-milestone/, data/bench/runs/s2-tierb/, data/bench/gpu-ledger-step2.jsonl, configs/bench/step2/, configs/model.toml
files_write: data/bench/runs/s2-milestone/, data/bench/runs/s2-tierb/, data/bench/runs/s2-measured/, data/bench/env/step2-sessions/, data/bench/analysis/s2-milestone.json, data/bench/analysis/s2-tierb.json, reports/step2/s2-milestone.md, reports/step2/s2-tierb.md, docs/recon/step2/ornith-archive.txt, docs/bench/step2/measured-conditions.md, docs/decisions.md, docs/progress-log.md
gates: Measured campaign. First move Ornith to the HDD (about 5 minutes) with `cd /mnt/data/local-ai-research && bash scripts/step2-archive-ornith.sh`. Then start the remaining Tier A tasks and the Tier B tasks with `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh start s2-measured` (docs/bench/step2/pilot-decision.md gives the time estimate). Check it with `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh status s2-measured`. To pause after the current block, run `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh stop s2-measured`; to pause after the current run, run `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh stop-soon s2-measured`; to resume, run the start command again. Light use and Sunshine are fine; don't update the system. When the status line no longer says RUNNING and you haven't paused it, reply go and paste that line and the archive script's last line.
review: post
preconditions:
  - cmd: test -f data/bench/runs/s2-measured/scope.json && test -f scripts/step2-archive-ornith.sh
    expect: exit_code 0
steps:
  - S1: Commit any uncommitted data under data/bench/runs/s2-milestone/, data/bench/runs/s2-tierb/, data/bench/runs/s2-measured/ and data/bench/env/step2-sessions/, and docs/recon/step2/ornith-archive.txt, first. Then run `uv run python -m smallbench step2 series status s2-measured`. If it says RUNNING, or STOPPED with reason stop-request, interrupted or interim, the go came too early: re-open the gate (rule 7), adding that the start command resumes the series, and end the session. If it says ESCALATE, or STOPPED with any other reason, escalate with the status line, the log excerpt and its R12, R23, R24 or R27 evidence, and stop. If it says BUDGET, escalate with the counted total, the blocks done and remaining, the projection, and two options: (a) stop at the blocks done and analyse them, carried out after the DECISION by running exactly `uv run python -m smallbench step2 series set-scope s2-measured --reduce-to-done --decision E-NNN` with its id, and then this step again; (b) continue within the 80-hour hard cap, which Zack does by starting the series again; then stop. Otherwise run `step2 series verify s2-measured`. Record whether docs/recon/step2/ornith-archive.txt ends with ARCHIVE OK; if not, note it in the conditions log (Ornith stays on the SSD; nothing else changes). (redo-safe)
  - S2: Run `step2 report render s2-milestone` and `step2 report render s2-tierb`. Write docs/bench/step2/measured-conditions.md with a sources line: each session's dates, hours, commit, kernel, driver, executor model, blocks done, infrastructure errors and re-runs, watchdog events, link summary, CPU use outside the runs, Sunshine, minimum free VRAM and major page faults, the counted and uncounted ledger totals by kind, the Ornith archive's result, and anything unusual. (redo-safe)
  - S3: Run `step2 criteria check` for B8 to B14 on s2-measured and append their seven output lines, verbatim, to docs/decisions.md under a heading `## Step 2 criteria, measured series`. If B8, B9, B10, B11 or B14 fails, escalate with the report tables; do not re-run anything. A failed B12 is reported, not escalated. (redo-safe)
  - S4: Commit the records, snapshots, analysis, reports and conditions log, and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: uv run python -m smallbench step2 series verify s2-measured
    expect: exit_code 0
  - cmd: for b in B8 B9 B10 B11 B12 B13 B14; do grep -qE "^$b (PASS|FAIL)" docs/decisions.md || exit 1; done
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py reports/step2/s2-milestone.md && uv run python tools/check_doc_numbers.py reports/step2/s2-tierb.md && uv run python tools/check_doc_numbers.py docs/bench/step2/measured-conditions.md
    expect: exit_code 0
  - cmd: uv run python -m smallbench ledger total --ledger data/bench/gpu-ledger-step2.jsonl --counted | python3 -c "import sys; assert float(sys.stdin.read().split()[1]) <= 80.0"
    expect: exit_code 0
  - expect: manual "Every number in the two reports traces to the analysis files; only the time ratio (primary) and Δ (guard) are called results; the censoring check and its flag are shown; the decided cap is applied to every run including the pilot's; the D24 labels stand beside every table; excluded units are listed with reasons; nothing was re-run beyond R17."
evidence: reports/step2/s2-milestone.md, reports/step2/s2-tierb.md, docs/bench/step2/measured-conditions.md, data/bench/analysis/s2-milestone.json
estimate: 90m
decision_rights:
  - may: report layout beyond what T-211 fixed; the layout of the conditions log
  - must_escalate: an ESCALATE or BUDGET status; a failed B8, B9, B10, B11 or B14; any wish to re-run, exclude or relabel a unit beyond R17; any change to the cap, the scope or the sets

### T-224 — README, Step 2 report, write-up, effortctl docs, addendum, changelog
id: T-224
title: README, Step 2 report, write-up, effortctl docs, addendum, changelog
phase: P5
depends_on: T-223, T-204
lane: 1
resources: light
files_read: reports/step2/s2-milestone.md, reports/step2/s2-tierb.md, docs/bench/step2/, docs/recon/step2/, docs/decisions.md, data/bench/analysis/, reports/bench-addendum-months.md, effortctl/, README.md, CHANGELOG.md, LICENSE, LICENSE-DATA.md, docs/bench/ATTRIBUTION.md
files_write: README.md, CHANGELOG.md, reports/step2-report.md, reports/step2-writeup.md, docs/bench/step2/methodology.md, docs/bench/ATTRIBUTION.md, effortctl/README.md, effortctl/CHANGELOG.md, effortctl/docs/, docs/upstream/, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: for b in B8 B9 B10 B11 B12 B13 B14; do grep -qE "^$b (PASS|FAIL)" docs/decisions.md || exit 1; done
    expect: exit_code 0
steps:
  - S1: Write reports/step2-report.md with sources lines: the headline sentence of R20 for Tier A, then Tier B's; the setup and provenance (the model, its pin and the head rule's outcome, the llama.cpp pin, the server configuration and how the probe chose it, the first-light and speed-gate readings, both arms, the B level with the card's recommendation and the template's default beside it, the proxy and its overhead, dsh, the runner); the decision point; the tasks (Tier A with D24's label; Tier B, how it was built and checked, and that its repositories have no history); the method by reference to docs/bench/step2/methodology.md, including the adaptive-cap caveat of R26 and the plain statement that agent time is truncated at the cap (R21); the results with both smallest detectable differences; the censoring check; the exploratory tables, labelled; B8 to B14 with their recorded lines; GPU hours counted and uncounted by kind; what the design can and cannot detect; deviations and every escalation decision that touched data; and the statement that no comparison with Ornith was run and none is public. (redo-safe)
  - S2: Write docs/bench/step2/methodology.md; effortctl/README.md (what it is, install, configure, the modes and flags, the policy format, logs, limits, how it was measured with a link to the umbrella report, licence MIT) and update effortctl/CHANGELOG.md for its first release v0.1.0; reports/step2-writeup.md (GitHub only, at most about 1,500 words: the problem, the approach, the result as "x% better" or "not detectable", what didn't work, limitations); add Tier B's repositories and licences to docs/bench/ATTRIBUTION.md. Write upstream drafts in docs/upstream/ for any finding worth reporting (for example to llama.cpp about effort switching and the cache, or to dsh about reasoning settings or resending reasoning), each with its evidence and the project's contribution guidelines read and dated; nothing is filed. (redo-safe)
  - S3: In README.md add a "Step 2: effortctl" section (what it is, the headline result with its interval, limitations, a link to the report and to effortctl/README.md, licences), and a link to reports/bench-addendum-months.md under the Step 1 section as "Addendum (v0.3.0): pass rate by creation month". In CHANGELOG.md add the v0.3.0 entry. (redo-safe)
  - S4: Run tools/check_doc_numbers.py on README.md, reports/step2-report.md, reports/step2-writeup.md, docs/bench/step2/methodology.md, effortctl/README.md and reports/bench-addendum-months.md, commit, and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: for f in README.md reports/step2-report.md reports/step2-writeup.md docs/bench/step2/methodology.md effortctl/README.md reports/bench-addendum-months.md; do uv run python tools/check_doc_numbers.py "$f" || exit 1; done
    expect: exit_code 0
  - cmd: grep -qiE '^#+ .*Step 2: effortctl' README.md && grep -q 'v0.3.0' CHANGELOG.md && grep -q 'bench-addendum-months.md' README.md && test "$(wc -w < reports/step2-writeup.md)" -le 1800
    expect: exit_code 0
  - cmd: grep -qi 'adaptive' reports/step2-report.md && grep -qi 'truncated at the cap' reports/step2-report.md && grep -qi 'no history' reports/step2-report.md && grep -qi 'adaptive' docs/bench/step2/methodology.md
    expect: exit_code 0
  - expect: manual "Every number traces to a named file; only the time ratio and Δ are presented as results, with R20's wording; Tier B is never pooled with Tier A; the adaptive-cap caveat, the truncation and the censoring check are stated; the B level is shown beside the card's recommendation and the template's default; the absence of an Ornith comparison is stated; nothing is claimed beyond the data; nothing upstream was filed."
evidence: reports/step2-report.md, reports/step2-writeup.md, docs/bench/step2/methodology.md, effortctl/README.md
estimate: 180m
decision_rights:
  - may: structure and wording; which tables from the rendered reports to include
  - must_escalate: any number that cannot be traced; any claim that would need a new measurement; any disagreement between a rendered report and its analysis file; any wish to file anything upstream

### T-225 — Scrub, release checks and a rehearsal of the tool's split
id: T-225
title: Scrub, release checks and a rehearsal of the tool's split
phase: P5
depends_on: T-224
lane: 1
resources: cpu-heavy
files_read: scripts/release-check.sh, docs/recon/commands.env, docs/recon/bench-commands.env, src/smallpc/scrub.py, data/bench/, reports/, docs/, effortctl/, uv.lock
files_write: scripts/release-check.sh, data/bench/release/, data/bench/release/transcripts-v0.3.0.sha256, docs/recon/scrub-report-step2.md, docs/recon/step2/split-rehearsal.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: test -z "$(git status --porcelain -- data reports docs src configs effortctl)"
    expect: exit_code 0
steps:
  - S1: Build data/bench/release/transcripts-v0.3.0.tar.zst (gitignored) from the proxy logs and transcripts of s2-milestone and s2-tierb, holding only Tier A tasks that meet both D17 conditions and Tier B tasks (permissive by D25), with authorization headers removed (R19), compressed with `zstd --long=27`. It must be smaller than 2,147,483,648 bytes (GitHub's asset limit); if it is not, escalate. Write its SHA-256 to data/bench/release/transcripts-v0.3.0.sha256 (tracked). (redo-safe)
  - S2: Extend scripts/release-check.sh, keeping every existing check, read-only and shellcheck-clean: (l) the scrub, with R19's patterns plus any address in 100.64.0.0/10 (Tailscale), over data/bench, reports, docs/bench, configs/bench, src/smallbench, effortctl and the contents of the v0.3.0 archive, finds nothing; (m) tools/check_doc_numbers.py passes on every file T-224 checked; (n) the archive's SHA-256 matches the tracked file, its size is under 2,147,483,648 bytes, and it holds only tasks allowed by S1; (o) every Tier B task appears in docs/bench/ATTRIBUTION.md; (p) no commit message since tag v0.2.0 has a line matching, case-insensitively, `^co-authored-by:`, `^claude-session:`, `noreply@anthropic\.com` or `generated with \[?claude code`; (q) no tracked file is larger than 95,000,000 bytes and no transcript, proxy log or Tier A patch is tracked. Run it and write docs/recon/scrub-report-step2.md with counts and locations only, never the matched values. If anything is found, escalate and stop. (redo-safe)
  - S3: Rehearse the split in a fresh clone under /tmp, never touching GitHub: `git subtree split --prefix=effortctl` to a branch, a new repository from it, then `bash scripts/rename.sh effortctl-rehearsal` there and a commit; generate a constraints file from the umbrella's uv.lock with the exact version of every package effortctl's lock needs, run `uv lock` with it, and record any version that differs from the umbrella's; then run that repository's tests, ruff and ruff format --check, all with no git identity (GIT_CONFIG_GLOBAL=/dev/null, GIT_CONFIG_NOSYSTEM=1, identity variables unset, commits made with a one-off `-c user.name=split-rehearsal -c user.email=split@example.invalid` that never reaches a pushed commit). Record each command, the history length, the version comparison, the test result and the rename result in docs/recon/step2/split-rehearsal.md, ending with `Result: split rehearsal PASS` if the history is non-empty, every version matches, the tests pass and the rename worked, otherwise `Result: split rehearsal FAIL <what>` and escalate. Delete the rehearsal clone. (redo-safe)
  - S4: Run BENCH_CI_CMD once with no git identity. Commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: bash scripts/release-check.sh && shellcheck scripts/release-check.sh
    expect: exit_code 0
  - cmd: env -u EMAIL -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 bash -c 'source docs/recon/bench-commands.env && eval "$BENCH_CI_CMD"'
    expect: exit_code 0
  - cmd: test -s docs/recon/scrub-report-step2.md && test "$(cut -d' ' -f1 data/bench/release/transcripts-v0.3.0.sha256)" = "$(sha256sum data/bench/release/transcripts-v0.3.0.tar.zst | cut -d' ' -f1)" && test "$(stat -c %s data/bench/release/transcripts-v0.3.0.tar.zst)" -lt 2147483648
    expect: exit_code 0
  - cmd: grep -qE '^Result: split rehearsal PASS$' docs/recon/step2/split-rehearsal.md
    expect: exit_code 0
  - expect: manual "Every earlier check in release-check.sh is still there and unchanged; the new checks cover the archive's contents, its size and Tailscale addresses; the attribution pattern matches only attribution lines; the report contains no matched value; the rehearsal touched no remote, pinned the measured versions and its clone is gone."
evidence: docs/recon/scrub-report-step2.md, docs/recon/step2/split-rehearsal.md, scripts/release-check.sh
estimate: 120m
decision_rights:
  - may: the script's structure and output format for the new checks; the archive's internal layout
  - must_escalate: any finding; any need to edit committed data to remove a finding; any wish to weaken or remove an existing check; an archive over the size limit; a failed rehearsal

### T-226 — Completion report and planning-chat review
id: T-226
title: Completion report and planning-chat review
phase: P5
depends_on: T-225
lane: 1
resources: light
files_read: reports/step2-report.md, reports/step2-writeup.md, docs/bench/step2/, docs/recon/step2/, docs/decisions.md, docs/progress-log.md, docs/plans/project-plan.md, configs/bench/step2/, data/bench/gpu-ledger-step2.jsonl
files_write: docs/step-2-completion-report.md, reports/step2-report.md, reports/step2-writeup.md, effortctl/README.md, README.md, docs/progress-log.md
gates: none
review: none
preconditions:
  - cmd: bash scripts/release-check.sh
    expect: exit_code 0
steps:
  - S1: Upstream re-check, read-only, each item with a date: the newest llama.cpp b-tag and release against the pin, and the state of #33673 and #33682; the newest dsh version against 0.2.1-rc.5; the newest Harbor release against 0.26.0; the newest revision of the model repo against the pin; any new public Python task window created after both models' release. (redo-safe)
  - S2: Draft docs/step-2-completion-report.md for the planning chat, at most about 5 pages, with a sources line: what was built; the result in R20's words for Tier A and Tier B; B8 to B16 with evidence (B16 marked pending T-227); GPU hours, counted against the budget and uncounted by kind against the caps; the gates, the first-light reading and the decision point; deviations and decisions; open issues; what later steps should know (Qwen4's real per-turn tokens and speed, the shares of agent time on Qwen4, cache behaviour with preserved reasoning, compaction counts and the dev-smoke compaction share for a later context-size step, the variance components, minutes per run, server start time); suggested project-plan changes; the release checklist of docs/plans/project-plan.md section 2, item by item with evidence; the upstream re-check. Status wording must match the kit's state at the time of writing, and counts that change with every commit are cited from a file, not written in prose. (redo-safe)
  - S3: Run the number check and commit. Escalate (judgement: "planning-chat review of the Step 2 completion report, report and write-up") with a brief that lists the files for Zack to upload, the checks that were run and anything uncertain. Stop. (not redo-safe)
  - S4: After the DECISION, apply exactly the edits it lists, run scripts/release-check.sh again, append a progress-log entry naming the decision (E-NNN), and commit. (not redo-safe)
acceptance:
  - cmd: uv run python tools/check_doc_numbers.py docs/step-2-completion-report.md
    expect: exit_code 0
  - cmd: bash scripts/release-check.sh
    expect: exit_code 0
  - cmd: grep -qE 'T-226.*E-[0-9]+' docs/progress-log.md
    expect: exit_code 0
evidence: docs/step-2-completion-report.md
estimate: 90m
decision_rights:
  - may: report structure; the upstream re-check method
  - must_escalate: the review itself (always); any edit beyond those the decision lists

### T-227 — Release v0.3.0 and the tool's own repository
id: T-227
title: Release v0.3.0 and the tool's own repository
phase: P5
depends_on: T-226
lane: 1
resources: light
files_read: CHANGELOG.md, reports/step2-report.md, docs/step-2-completion-report.md, docs/recon/step2/split-rehearsal.md, effortctl/, uv.lock, data/bench/release/transcripts-v0.3.0.sha256
files_write: reports/release-notes-v0.3.0.md, effortctl/README.md, README.md, docs/step-2-completion-report.md, docs/progress-log.md
gates: Release v0.3.0 and publish the tool's own repository. Choose the tool's final name (lowercase letters, digits and hyphens; it can stay effortctl). Run `gh auth status`; if it is not logged in, run `gh auth login` (GitHub.com, HTTPS, log in with a browser). Then reply go followed by the name, for example: go — name effortctl. Your go confirms that Claude Code may push main to the PUBLIC repo ZHarvett/local-ai-research, push the tag v0.3.0 and create its GitHub release with the transcript archive attached, and create the PUBLIC repo ZHarvett/<the name you gave>, push the tool's history to it, tag it v0.1.0 and create its release.
review: none
preconditions:
  - cmd: bash scripts/release-check.sh
    expect: exit_code 0
  - cmd: grep -qE 'T-226.*E-[0-9]+' docs/progress-log.md
    expect: exit_code 0
steps:
  - S1: Read the name from Zack's go and check it matches ^[a-z][a-z0-9-]{1,38}$ and that `gh repo view ZHarvett/<name>` fails (the repo must not exist); otherwise re-open the gate (rule 7) with the problem stated. Run `gh auth status` and `gh repo view ZHarvett/local-ai-research --json visibility -q .visibility`; if gh is not logged in, re-open the gate; if the repo is not PUBLIC, escalate. Write reports/release-notes-v0.3.0.md from the CHANGELOG entry and the report's headline, with a sources line; in effortctl/README.md and README.md add the line that the tool's home is github.com/ZHarvett/<name> (the umbrella keeps effortctl/ under its working name, D29); run the number check; commit. (redo-safe)
  - S2: The tool's repository, exactly as rehearsed in T-225: in a fresh clone under /tmp, `git subtree split --prefix=effortctl` at HEAD to a branch; a new repository from it; if the name is not effortctl, `bash scripts/rename.sh <name>` and a commit `Rename to <name>`; `uv lock` with the constraints file of the measured versions, then tests, ruff and ruff format --check with no git identity; `gh repo create ZHarvett/<name> --public --source . --push`; wait for its CI to pass without pushing fixes (red CI escalates); annotated tag v0.1.0, `git push origin v0.1.0`, and `gh release create v0.1.0 --repo ZHarvett/<name> --title "v0.1.0" --notes-file CHANGELOG.md`. Commits carry no AI attribution. (not redo-safe)
  - S3: The umbrella: run BENCH_CI_CMD with no git identity; push main with a plain `git push origin main` (never a force push) and wait for CI to pass without pushing fixes; red CI escalates. Create the annotated tag v0.3.0 on that HEAD, push only that tag, and run `gh release create v0.3.0 --repo ZHarvett/local-ai-research --title "v0.3.0: effortctl (Step 2)" --notes-file reports/release-notes-v0.3.0.md data/bench/release/transcripts-v0.3.0.tar.zst`. (not redo-safe)
  - S4: In docs/step-2-completion-report.md mark B16 and the release items done, with both CI run URLs and both release URLs as evidence. Append a progress-log entry "Step 2 complete" with B8 to B16, commit, and push main. (redo-safe)
acceptance:
  - cmd: test "$(git rev-parse 'v0.3.0^{commit}')" = "$(git ls-remote origin 'refs/tags/v0.3.0^{}' | cut -f1)"
    expect: exit_code 0
  - cmd: gh run list --repo ZHarvett/local-ai-research --commit "$(git rev-parse 'v0.3.0^{commit}')" --json conclusion -q '.[0].conclusion'
    expect: stdout_regex ^success$
  - cmd: gh release view v0.3.0 --repo ZHarvett/local-ai-research --json assets -q '.assets[].name' | grep -qx 'transcripts-v0.3.0.tar.zst'
    expect: exit_code 0
  - cmd: N=$(grep -oE 'github\.com/ZHarvett/[a-z][a-z0-9-]+' docs/step-2-completion-report.md | grep -v 'local-ai-research' | head -n 1 | cut -d/ -f3) && gh release view v0.1.0 --repo "ZHarvett/$N" >/dev/null && test "$(gh repo view "ZHarvett/$N" --json visibility -q .visibility)" = PUBLIC
    expect: exit_code 0
  - cmd: grep -q 'Step 2 complete' docs/progress-log.md && test -z "$(git status --porcelain -- docs reports)" && test "$(git rev-parse HEAD)" = "$(git ls-remote origin refs/heads/main | cut -f1)" && test -d effortctl
    expect: exit_code 0
evidence: reports/release-notes-v0.3.0.md, docs/step-2-completion-report.md
estimate: 90m
decision_rights:
  - may: release-notes wording; commit messages
  - must_escalate: red CI in either repo; any push error; any force push; any push to another remote or of another tag; a repo that is not public; a split that differs from the rehearsal

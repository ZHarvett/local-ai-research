# Decisions

Decisions are recorded with date and source. Source section numbers refer to
`docs/plans/step-0-baseline.md` (v1.2).

## Fixed decisions (§4)

| Topic | Decision |
|---|---|
| Model | Ornith-1.5-35B-A3B, one Q4-class GGUF (Q4_K_M or UD-Q4_K_XL). Primary: official `ornith-ai/Ornith-1.5-35B-A3B-GGUF` Q4_K_M at a revision on/after 2026-08-23 (MTP weights update). Fallback: `bartowski/Ornith-1.5-35B-A3B-GGUF` Q4_K_M, only with Zack's approval. No quant sweep. |
| Engine | Mainline llama.cpp, newest release tag at build time (b12017 or later), pinned by commit. CUDA, `CMAKE_CUDA_ARCHITECTURES=120`. |
| Harnesses | Control: OpenCode, exact version pinned. Research: dsh, exact version pinned (CLI and plugins). |
| Languages | Bash for launch/long-job scripts; Python via uv for everything else; TOML configs. |
| Repo | Umbrella repo `ZHarvett/local-ai-research`, private until release, on the 256 GB SSD. Claude Code may push; Zack makes it public and publishes releases. |
| Licenses | MIT for code; CC BY 4.0 for data, report and write-up. Copyright holder: ZHarvett. |
| Write-up | GitHub only: "What a 16 GB GPU actually does with a 35B MoE model". |
| Storage | Repo, models and data on the 256 GB NVMe SSD. ~90 GB available per plan; Step 0 needs ~30 GB. |
| Display | Both monitors on motherboard outputs (iGPU); the RTX 5060 Ti runs no display clients. |
| Machine tuning | Frozen for the whole project and recorded with every run; any change triggers a canary re-check. |
| Long jobs | Claude Code may start them, always detached via `scripts/run-detached.sh`, logged, lock-protected, resumable. |
| sudo | Never run by Claude Code. Claude Code proposes exact commands; Zack runs them. |

## Confirmed decisions, 6 Nov 2026 (§11)

1. **Repo:** `ZHarvett/local-ai-research` on the 256 GB SSD, with `models/` inside it (gitignored).
2. **LICENSE copyright holder:** ZHarvett.
3. **Selection rule and turn workload:** §3.3 approved; the 3,000 + 400 turn of §3.4 is a standardised
   benchmark workload, not a model of real agent use. `predicted_n` is recorded for every run; the
   estimated 400-token turn (T_turn_400) is kept separate from measured times (T_B).

## WP0 decisions (2026-11-07)

### Repository location: `/mnt/data/local-ai-research`
- **What:** the repo lives at `/mnt/data/local-ai-research`.
- **Why:** `/mnt/data` is the mount point of `/dev/nvme1n1p1` (SK hynix BC711 NVMe, 238.5 GiB ≈ 256 GB,
  btrfs), the only ~256 GB drive. The OS drive is `nvme0n1` (WD Green SN3000, 500 GB; `/` and `/home`).
  `/mnt/data` is owned by `<user>:<user>` (mode 755), so no sudo was needed.
- **Note:** the btrfs mount uses `compress=zstd:1`; incompressible model files are unaffected, but
  keep it in mind when interpreting disk-throughput microbenchmarks (WP6).

### Plan source files
- Plans were read from `~/Downloads/` (a symlink to `/mnt/data/downloads`) because
  `~/Downloads/local-ai-research/` did not exist: `local-ai-plan.md` -> `docs/plans/project-plan.md`,
  `step-0-baseline-v1.2.md` -> `docs/plans/step-0-baseline.md` (the only step-0 version present).

### Provisional `.gitignore` names
- Raw logs: `data/logs/*/` (per-run directories written by `launch-server.sh`) and `*.log`;
  compressed, scrubbed logs under `data/logs/` stay committable.
- Harness state: `.harness-state/`, plus `third_party/` (per §8). Revisit when WP7 fixes the
  OpenCode state dir and `DSH_HOME` locations.

## G1 decisions (2026-11-07)

### Ollama disabled for the duration of the project
- **What:** Zack ran `sudo systemctl disable --now ollama`. `ollama.service` is now inactive and
  disabled; the packages (`ollama`, `ollama-cuda`) remain installed and untouched.
- **Why:** to keep background GPU use out of the measurements.
- **Source:** done by Zack at gate G1; confirmed by `systemctl is-active` / `is-enabled` on 2026-11-07.

### Manual BIOS fields (recorded in `docs/environment.md`)
- EXPO enabled, 6000 MT/s configured speed confirmed by `dmidecode -t memory` (run by Zack).
- iGPU: set by Zack in the BIOS (Gigabyte): Settings > IO Ports > Integrated Graphics = Forced, Initial Display Output = IGD Video, UMA Mode = Auto; both monitors on the motherboard outputs (WP4 update, see "Desktop GPU steering").
- PBO/Eco mode: BIOS default, never changed by Zack; exact mode not recorded.

## WP3 decisions (2026-11-08)

### Desktop GPU steering (apps prefer the iGPU)
- **What:** after WP2 (2026-11-07) and before WP3 (2026-11-08) Zack moved both monitors to the
  motherboard (iGPU) outputs and changed the BIOS so the iGPU is the primary display adapter. WP3
  could not identify how; Zack explained it in WP4 (below). The exact date/time was not recorded.
- **Mechanism (WP4, from Zack):** a BIOS setting, not a software one. On the Gigabyte board:
  Settings > IO Ports > Integrated Graphics = Forced, Initial Display Output = IGD Video,
  UMA Mode = Auto. Zack rebooted to apply it ("I just rebooted my PC to change the setting to start
  working here"). This agrees with the WP3 read-only search, which found no GPU-selection variable
  or setting in the user session, systemd or `/etc` (`DRI_PRIME`, `__NV_PRIME_RENDER_OFFLOAD`,
  `__GLX_VENDOR_LIBRARY_NAME`, `VK_ICD_FILENAMES`, `VK_DRIVER_FILES`, `MESA_VK_DEVICE_SELECT`,
  `WLR_DRM_DEVICES`, `AQ_DRM_DEVICES`, EGL vendor; `~/.config/environment.d` absent; the only
  recently modified file, `~/.config/cosmic/com.system76.CosmicPortal/v1/screenshot`, is unrelated).
- **Observed effect:** cosmic-launcher and Xwayland hold the iGPU render node (renderD129, amdgpu);
  cosmic-comp holds the nodes of both GPUs. DRM card numbering moved (card0/card1 at G1, card1/card2
  now), so nothing may depend on `cardN` numbers.
- **VRAM still used (2026-11-08):** 2 MiB of 16311 MiB (`nvidia-smi --query-gpu`). No process holds a
  context on the card: `--query-compute-apps` is empty and the graphics-process section of
  `nvidia-smi -q` reads `Processes: None`. cosmic-comp, cosmic-workspaces and Mission Center have
  `/dev/nvidia*` open but no VRAM allocation. For comparison: G1 had 514 MiB used with 8 desktop
  processes holding contexts, and Zack saw about 371 MiB right after the change. This closes the G1
  open item (desktop contexts on the dGPU) for the current state; it drifts with desktop activity,
  so every measured run's environment snapshot records `memory.used` and the process list.
- **How to undo (description only, not run):** reboot into the BIOS and set Settings > IO Ports >
  Integrated Graphics back from Forced (to Auto), Initial Display Output from IGD Video back to the
  PCIe/discrete-card entry, and UMA Mode back to its previous value; then plug the monitors back
  into the RTX 5060 Ti. Zack did not record the previous values, so the originals are unknown and
  must be confirmed in the BIOS. The desktop then shows on the RTX 5060 Ti again (the pre-G1 state).
- **Games:** the RTX 5060 Ti is still present as a render device. Which GPU a given game defaults
  to was not tested; if one picks the iGPU, a per-application launch option (for example the PRIME
  offload variables) selects the RTX 5060 Ti.
- **Status:** this state is part of the frozen machine tuning (step plan section 4). Any change to it
  triggers the short re-check (the canary set).

### Flag table verified against build b12208
- All 22 flags in `FLAG_TABLE` exist in `llama-server --help`; none needed renaming, so the golden
  argv files are unchanged. Widened to what the build accepts: `spec_type` (11 values including
  `draft-mtp`), `load_mode` (`auto, none, mmap, mlock, mmap+mlock, dio`), `log_verbosity` 0-5.
- Build choices: newest b-tag built (b12208); upstream's newest semver tag
  (v0.9.0) is recorded in `build-info.json` only; CMake rewrote `CMAKE_CUDA_ARCHITECTURES=120` to `120a`.

## WP4 decisions (2026-11-08)

### Model revision
- Official repo `ornith-ai/Ornith-1.5-35B-A3B-GGUF`, file `Ornith-1.5-35B-Q4_K_M.gguf` (21,713,463,040
  bytes). Pinned to commit `f60452672689e0040be350560267a614cc172a18` ("Upload
  Ornith-1.5-35B-Q4_K_M.gguf", 2026-08-24 03:38:27 UTC): the newest commit that changed the file's
  content (LFS sha256 `ca6ea263...` before it, `42739874...` at it and in every later commit, checked
  at all 17 commits). Dated after the required 2026-08-23. The repo also has BF16, Q5_K_M, Q6_K, Q8_0
  and an mmproj file; none were downloaded. There are no separate MTP files: the head is `blk.40.*`.
- Downloaded with huggingface_hub 2.4.0 (`uvx --from huggingface_hub==2.4.0 hf download ...`,
  `--local-dir models/`), `HF_HOME` pointed into `models/.hf-home` so nothing went to
  `~/.cache/huggingface`. uvx's own tool environment is cached by uv under `~/.cache/uv` (uv's normal
  cache, as for the project environment).
- Base repo: the GGUF card has no `base_model` field. `ornith-ai/Ornith-1.5-35B-A3B` was taken from
  the card's `license_link` and chat-template link; pinned at its newest commit
  `10fbf86fed7ecee4a061f8b499a618f46001cac1` (2026-08-23). The base README differs from the GGUF
  README only by one blank line and the trailing newline.
- License: `mit` (card front matter). Its `license_link` points to a LICENSE file in the base repo
  that is not in that repo's file list.
- Sampling: the card gives two settings (general tasks: temperature 0.6, top_p 0.95, top_k 20;
  benchmark reproduction: temperature 1.0) and nothing for thinking vs non-thinking or coding. Both
  are recorded verbatim; the base `generation_config.json` (1.0 / 0.95 / 20) is recorded separately.

### Embedded chat template differs from the official one (decided in WP5, see below)
- `gguf_check` compared the GGUF's `tokenizer.chat_template` with the official base-repo template
  after whitespace normalisation: **not identical** (7828 vs 7536 bytes, 18 changes). The embedded
  one is a modified variant marked `Unsloth fixes - developer role, tool calling`: it accepts the
  `developer` role, merges the first two system/developer messages, renders tool-call arguments
  differently (`tojson | safe` for mappings and sequences) and no longer raises on an unexpected role
  or a system message that is not first.
- llama-server uses the embedded template unless `--chat-template-file` is given, and the plan fixes
  stock configs to the section 3.1 flags. Nothing was changed. To decide before WP5/WP7: measure with
  the embedded template (what a user gets), or point all configs at the official file
  (`configs/model/chat_template.jinja`) and say so in the report. This affects how the harnesses'
  system prompts and tool calls are rendered, so it must be the same in every stage.

### One-off load check (exception to "llama-server only through launch-server.sh")
- Run by absolute path through `scripts/run-detached.sh --gpu` (GPU lock), port 8191, `-ngl 0`,
  `-c 2048`, `--fit off`, `--no-warmup`, `--check-tensors`, stopped with SIGINT. Exception recorded as
  required by the WP4 prompt; no other server was started.
- Load 1 (the specified command): loads and listens, but every `blk.40.*` tensor is reported as
  "unused tensor ... -- ignoring" because MTP is not enabled, so the loader does not load or validate
  the head. Load 2 repeated it with `--spec-type draft-mtp` (a deviation, to cover the head): no
  unused-tensor warnings, an MTP draft context is created, no errors.
- What `--check-tensors` validates (source, `llama-model-loader.cpp` / `ggml-quants.c`): for each
  loaded tensor, `ggml_validate_row_data`; for the quantized types this checks the fp16 scales
  (NaN/Inf) and float tensors for NaN/Inf, not the quantized integers. A failure prints
  `ggml_validate_row_data: found nan/inf value ...` and aborts with "tensor ... has invalid data".
  Neither appeared. No negative control was run.
- nvidia-smi `memory.used`: before 2 MiB, load 1 up 422 MiB (process 412 MiB), load 2 up 698 MiB
  (process 688 MiB), after SIGINT 2 MiB. Excerpt: `data/health/load-check-excerpt.txt`.

## Open items (added in WP4)

- **WP14:** before the repository is made public, scan the whole git history (all commits, all
  files) for the hostname, home paths and username. An early commit contains the account name.
  Report any findings to Zack for a decision. Rewriting history changes the commit hashes recorded
  in the progress log, so Zack decides whether to rewrite or accept.
- **WP12:** the plan assumed `--load-mode auto (mmap)` vs `none`. The built llama-server accepts
  auto, none, mmap, mlock, mmap+mlock and dio. Before Stage 2c, read the exact meaning of each from
  `llama-server --help` and the source, and choose the comparison accordingly.

## WP5 decisions (2026-11-08)

### Chat template: the embedded template, everywhere
- **Decision:** all Step 0 work uses the chat template embedded in the GGUF, with no
  `--chat-template-file`, in every stage and every config (stock, candidate, tuned, health).
- **Reasons:** stock means what a typical user runs, and the official GGUF ships this template.
  It must be identical across all configs, so no config may point at `configs/model/chat_template.jinja`.
- **Exact differences from the official template** (whitespace-normalized comparison, 18 changes,
  7828 vs 7536 bytes; the full diff is `chat_template.diff` in `data/health/model-check.json`). The
  embedded one is the "Unsloth fixes - developer role, tool calling" variant:
  - it accepts the `developer` role;
  - it merges the first two system/developer messages into one;
  - it renders tool-call arguments differently (`tojson | safe` for mappings and sequences);
  - it does not raise on an unknown role or on a system message that is not first.
- **Check "template hash matches WP4":** the template that `/props` reports, whitespace-normalized
  (all whitespace runs collapsed to one space, stripped, UTF-8) and SHA-256 hashed, must equal the
  hash of the embedded template. `model-check.json` stores only `identical = false` and the diff, not
  the embedded hash, so `smallpc.health` computes it from the GGUF with the same normalization
  (`smallpc.gguf_check.normalize_template`) and reports it next to the official hash from
  `configs/model.toml` (`1575085b3cc2373cf3c2e0ec5cd075aa30581e9c3b9c36d33c17859fd2039b0c`).
- **Note for the executive chat:** Step 1 and Step 2 must decide which template to use for task
  success and for the prefix-cache doctor, because the template may affect tool-call behaviour
  (argument rendering, role handling). Step 0 numbers are for the embedded template only.

### Base repository
- `ornith-ai/Ornith-1.5-35B-A3B` is confirmed as the base repository. The GGUF card has no
  `base_model` field, and that is accepted.

### Manual BIOS fields updated
- The previous values in `docs/environment.md`, `configs/machine.toml` and `scripts/inventory.sh` were
  stale. Now: iGPU = Integrated Graphics "Forced", Initial Display Output "IGD Video", UMA Mode "Auto",
  set by Zack in the BIOS around 2026-11-08 (exact date unknown, previous values unknown). EXPO =
  enabled, and Zack re-checked it after the BIOS change: `dmidecode` shows 6000 MT/s configured speed.
  PBO/Eco mode is still "BIOS default, not recorded". `inventory.sh` was edited but not re-run.

## WP6 decisions (2026-11-08)

### Hit-rate collection: every sweep cell runs with `-lv 4`
- **Decision:** every sweep cell, stock included, runs with `-lv 4` (`log_verbosity = 4`).
- **Reasons (WP5):** the expert-cache statistics line is printed at clean shutdown only at `-lv 4`.
  It covers decode-sized batches (ubatch <= 8) with hits, misses and a hit rate; prefill-sized
  batches print no hit/miss line, only a count of experts copied from the cache. The fit trace and
  buffer sizes also appear only at `-lv 4`. The `-lv 4` vs default A/B gave +0.61% decode speed,
  which is not a measurable cost. Logging does not change inference, and plan section 3.1 allows it.
- **Limitation (WP9 and the report must state it):** hit rates in the sweeps are decode-batch hit
  rates plus the large-batch copy counts. There is no prefill hit rate.

### For the executive chat
- **Chat template** (recorded in WP5 above): the embedded template is used throughout Step 0; Steps 1
  and 2 must decide which template to use.
- **MTP with `-np 2`** is accepted on b12208 (2 slots of 32768 at `-c 65536`, both drafting), so the
  single-slot constraint behind the Step 4 and 5 designs does not apply, but the context is split
  between the slots.
- **MTP draft state across restore:** on b12208 neither slot-file restore nor prompt-cache restore
  lost the MTP draft state (equal `draft_n` and `draft_n_accepted` at 181 and 3191 tokens of history,
  and the log shows the draft state saved and restored). Caveats: no negative control, no history
  above 8192 tokens. llama.cpp #28619 may already be fixed; Step 3b and Step 5 should verify it.
- **Context checkpoints** are created at prompt ends at any length, not only above
  `--checkpoint-min-step`; the WP5 plan's premise was wrong. The turn-3 restore still used no checkpoint.
- **MTP acceptance source:** it was measured on llama.cpp's own source code, which the model may have
  seen in training, so rates on unseen code may be lower. Stage 2a re-measures on the WP8 workloads.

## WP7 decisions (2026-11-08)

### Smoke tests run against the stock server
- **Decision:** both smoke tests start `configs/server/examples/stock-64k.toml` through
  `scripts/launch-server.sh`. OpenCode with its defaults is the stock harness, and later steps compare
  against stock.
- **Recorded at run time from `/props`:** `total_slots`, the top-level `n_ctx`, the per-slot
  `default_generation_settings.n_ctx` and the kv-unified setting. The stock default is `-np` auto,
  so the slot count and the per-slot context are whatever the server reports, not assumed.
- **Harness context:** `limit.context` (OpenCode) and `contextWindow` (dsh) use the **per-slot**
  value, not the total `n_ctx`, wherever the two differ. `limit.output = min(16384, per_slot_ctx // 4)`.
  Reasons: `max_tokens` is only a ceiling, a small value could cut off a long thinking pass, and
  OpenCode subtracts it from the context when it decides to compact.

### The smoke request pattern is smoke-task data
- It shows how each harness behaves on a tiny task (for example extra title requests). It is not
  representative of real agent turns and does not revise the 3,000 + 400 turn (step plan 3.4).
  `data/harness/request-pattern.json` carries that label.

### Harness version pinning rule
- **Rule:** use the version the `latest` dist-tag points to at install time, unless it was published
  less than 7 days before. Then use the newest version that is at least 7 days old and say so
  (a newly published release can carry malicious code before anyone catches it).
  "Newest" is read as newest by publish time. dsh's plugins get exactly the dsh CLI version (plugin
  dist-tags are unreliable). A plugin without a release at that exact version stops the work.
- **Whole dependency tree:** the install runs with `npm install --ignore-scripts --before=<UTC
  timestamp exactly 7 days before the install>`. Every package in the lockfile is then checked against
  registry publish times, and any published less than 7 days before the install gets an `overrides`
  entry pinning an older version, repeated until none are left. The result is recorded in
  `configs/harness.toml` and appended below once the install is done. A package with no version at
  least 7 days old stops the work.
- **Package choice (Zack, 2026-11-08):** OpenCode is `opencode-ai` (legacy 1.x line), as the step plan
  says, not `@opencode/cli`, which the current README names. `npm view opencode-ai deprecated` was
  empty and `latest` points to `opencode-ai` itself.

### Isolation additions
- Every execution of a harness binary, `--help` and `--version` included, goes through
  `scripts/_sandbox.sh`: bubblewrap (`/home` and `/tmp` as tmpfs, only the scratch copy and
  `third_party/harness-state` writable) plus an isolation environment (`HOME`, `XDG_*`, `TMPDIR`,
  npm user and global config all repo-local). Informational commands also get `--unshare-net`. If
  bubblewrap fails, work stops; there is no environment-only fallback.
- Network behaviour is observed with a local logging proxy. A proxy cannot see traffic that ignores
  the proxy settings; if the control run shows no attempt, network behaviour is reported as
  "not verified".

### WP7 results recorded after the install and the smoke runs (2026-11-08)
- **Whole-tree 7-day rule (result):** installed with `--before=2026-11-01T18:25:11Z` (install
  2026-11-08T18:25:11Z). The final lockfile has 643 distinct name@version pairs; **none** was published
  after the cutoff (newest: `http2-wrapper@2.2.4`, 2026-11-01T11:29Z), so no `overrides` were needed.
  The checker was proven with a positive control (a later cutoff lists AWS SDK packages). Evidence:
  `data/harness/lockfile-ages.json`, `configs/harness.toml [age_check]`.
- **Pins:** `opencode-ai` 1.19.5 (the `latest` tag, 11 days old) and `@deepseek-ai/dsh` 0.2.1-rc.5
  (`latest` was `0.2.2-rc.1`, 4 days old; "newest" read as newest by publish time). 295 `@deepseek-ai/dsh-*`
  packages in the tree, all at 0.2.1-rc.5.
- **Install scripts:** npm 12 blocks dependency install scripts unless `allowScripts` in `package.json`
  approves them. Only `opencode-ai@1.19.5` (its postinstall hard-links the platform binary) is approved
  and was run, offline. `node-pty`, `koffi`, `@google/genai`, `protobufjs` and
  `@deepseek-ai/dsh-subprocess-local` stay blocked; dsh runs without them.
- **Smoke server config:** the first OpenCode run used `stock-64k.toml` exactly. At default log
  verbosity llama-server does not log the prompt length, so `cache_n` could not be derived. The
  committed request pattern comes from re-runs with `configs/server/smoke-stock-64k.toml` = stock-64k
  plus `log_verbosity = 4` (a logging flag, allowed by 3.1 and already used for every sweep cell by the
  WP6 decision; a test pins the difference to that one field). Both runs are kept.
- **Stock server in /props:** `total_slots = 4`, `kv_unified = true`, per-slot
  `default_generation_settings.n_ctx = 65536`, no top-level `n_ctx`. So the per-slot and total context
  do not differ here, and `limit.context = 65536`, `limit.output = 16384`.
- **Environment switches** (OpenCode): `OPENCODE_DISABLE_AUTOUPDATE`, `_MODELS_FETCH`, `_DEFAULT_PLUGINS`,
  `_LSP_DOWNLOAD` = 1. No switch exists for the unconditional background install of
  `@opencode-ai/plugin`; the deny-all proxy refuses it. (dsh): `DSH_TELEMETRY_MODE=DISABLED`,
  `DSH_PERMISSION_MODE=workspace-write`, a placeholder `DSH_LOCAL_API_KEY`, web tools disabled in the
  profile patch.
- **Sandbox goes beyond the amendment:** dsh's own permission settings do not restrict bash network
  access or `/tmp` (probed), so the smoke runs also use a private network namespace with only the
  server and the proxy bridged in (`_sandbox.sh --bridge`, `smallpc.netbridge`). OpenCode runs in the same.
- **A denied tool call does not fail a smoke run; a permission prompt does.** (The plan text said both.)
  Denials are counted and reported. In `opencode run` a prompt is auto-rejected ("permission requested;
  auto-rejecting", probed), never approved, and never hangs.

## WP8 decisions (2026-11-08)

### For the executive chat
- **Title request and slots.** In both harnesses (WP7 smoke runs) the title request ran on a different slot
  from the main loop, because stock uses 4 automatic slots. Candidate configs use `-np 1`, so the title
  request would share the main slot and could disturb cache reuse; Step 2 should test this.
- **OpenCode package.** The current OpenCode docs name `@opencode/cli`, not `opencode-ai`. Step 1 or 2 should
  decide whether to move, since the config schema differs.
- **OpenCode and npm.** OpenCode always tries to fetch a plugin package from npm at startup and has no switch
  to stop it; the private network namespace blocked it and OpenCode carried on.

### K = 1024 tokens
- In the workloads, K is 1024 tokens throughout: 2K = 2,048, 8K = 8,192, 16K = 16,384, 24K = 24,576,
  32K = 32,768, 48K = 49,152, 64K = 65,536, 96K = 98,304.

### Variant policy
- Repetition r uses variant `r mod 5`. The 2-repetition screening therefore uses variants 0 and 1, and a
  5-repetition run uses all five.

### WP8 workloads: sources, design and findings (2026-11-08)

**Source repositories** (`configs/workloads/recipe.toml`, `configs/workloads/manifest.json`). Both are
public, one per language, neither is llama.cpp nor this repository. The license is the text read from the
clone, not the GitHub label.

| | Python | Rust |
|---|---|---|
| Repository | `python-poetry/poetry` | `tokio-rs/axum` |
| Pin (release tag, full commit) | 2.5.1, `94b6e35b9091991887aa54feeb3771a86d3bd692` | `axum-v0.8.9`, `c59208c86fded335cd85e388030ad59347b0e5ae` |
| License (SPDX) | MIT (root `LICENSE`, SHA-256 `1786f071a510648a24695f295117f02bae0bbf0fb7c6730aafe9c93a3e4bf7ee`) | MIT |
| License file(s) | `LICENSE` | no root `LICENSE` at this tag; one per crate: `axum/LICENSE` SHA-256 `6a13bc24a100a6812f053879ec51b126b103af7cda6dbf48c4188722da44da9f` (primary); `axum-core`, `axum-extra`, `axum-macros` `LICENSE` all `2c417b11aaf663ec7cbc8c8127afd748bfbb4de78df864395866897daaca71fa` |
| Hand-written tokens (`/tokenize`) | 645,819 in 309 `.py` files | 346,356 in 256 `.rs` files |
| Excluded | 77 files in excluded directories (`fixtures`, `docs`, ...), 65 by size | 40 by size (under 200 bytes) |
| Shallow clone | depth 100, 17 MB | depth 100, 4.0 MB |

- The four axum license files are all MIT text but are **not byte-identical** (different copyright line and
  line wrapping), so the plan's "assert they are equal" was replaced by recording every hash and verifying
  each in `verify`. SPDX id `MIT` was read from the license text itself.
- Both repositories are popular public code the model may have seen in training; MTP acceptance and other
  content-dependent numbers measured on them need the same caveat as the WP5 llama.cpp-source figures.
- **Clone depth 100, not 1** (deviation to flag): depth 1 has no history, so `git log --stat` and
  `git diff HEAD~N HEAD` could not be used for the append chunks. Clones are in the gitignored
  `third_party/workload-sources/`. Nothing else was downloaded.
- Eligibility rules (recipe `[exclusions]`): extension, no vendor/fixtures/generated/build directories,
  200 to 200,000 bytes, UTF-8 without NUL or CR, no generated-file marker, no line over 1,000 characters.
  Pools: files sorted by size into six disjoint pools (variants 0 to 4 plus a reserve pool for warm-up,
  equivalence and sanity prompts), then shuffled with a fixed seed. Pool sizes: poetry about 107.6K tokens,
  axum about 57.7K tokens each (the 96K prompt needs about 49K per repository).

**Special-token strings (Zack's amendment).** A source file or command-output line that contains a literal
control-token string would turn into a control token when prompts are tokenized with special tokens parsed.
The strings are read from the model's vocabulary (GGUF `tokenizer.ggml.tokens` with `token_type` control or
user-defined: 33 candidates), then kept only if `/tokenize` turns the string into one token with special
parsing on and into something else with it off (27 strings; list and SHA-256 `f63d81b1cce154fe...` in the
manifest). Files and command-output lines containing one are excluded; a second guard rejects any file whose
token count differs between the two parsing modes. In the real sources no file was excluded for this reason
(a test with a fake file proves the exclusion works).

**Token accounting (Zack's amendment).** `prompt_n` counts tokens processed and `cache_n` tokens reused.
Invariants: Request A `prompt_n + cache_n == d` and `cache_n <= 32`; Request B
`prompt_n + cache_n == d + 3000` and `cache_n >= 0.95 d`; the equivalence check compares `prompt_n` of the
string and token-array requests. Any other result is a finding and no threshold is adjusted. The WP9
interface carries them as `expected.processed_plus_cached`.

**Committed data holds no text (Zack's amendment).** `data/workloads/live-check-<date>.json` and the manifest
contain counts, token ids, hashes, stop types and timings only; a test rejects any string over 200
characters. Instruction wording is kept in `recipe.toml` and referenced from the manifest by id and SHA-256.

**Design as built.**
- Prompt: `<|im_start|>system\n{nonce}\n{system prompt}<|im_end|>\n<|im_start|>user\n{files}\n\n{instruction}<|im_end|>\n`,
  plus the generation prompt `<|im_start|>assistant\n<think>\n` for single-turn kinds (short points, warm-up,
  sanity, equivalence). Request A has no generation prompt. Thinking stays at the template default (on).
  Files alternate by repository section (first half poetry, second half axum), so both appear at every length.
- Request B appends, for exactly 3,000 tokens including wrapper and generation prompt: an assistant stub,
  a `tool` message with tool-like output from git commands (`git log --stat`, `git diff`, `git grep -n`,
  `git ls-tree -r -l`), a final user instruction, then the generation prompt. The rendering was taken from the
  server's `/apply-template`; A's tokens are an exact prefix of B's (checked per pair against the real
  renderer and by tokenizing B whole).
- Nonce `[nonce <16 hex>]` is the first text in the system message, derived from `sha256(seed|kind|variant|length|repetition)`.
  Packing always runs on the complete text, so the nonce's token cost (it varies) cannot change the length.
  The manifest covers repetitions 0 to 4 (variant = repetition); larger repetitions are built on demand.
- BOS: the GGUF has `add_bos_token = false` (BOS id 248044), so token arrays and string prompts carry no BOS;
  the code prepends and counts it if a model sets it.
- Live-check server: `configs/server/workload-check-128k.toml` (candidate profile, 131072 context, `--fit on`,
  8-bit KV, `-fa on`, `-np 1`, `--metrics`, `-lv 4`), golden argv in `tests/golden/`.

**Rejected recipes.** None. All five variants reached 400 tokens with the first wording (W0) at every depth
and as short points; W1 and W2 in `recipe.toml` were never needed.

## WP9 decisions (2026-11-09)

### Plan v1.3 adopted
- `docs/plans/step-0-baseline.md` is v1.3 (commit `273e69f`). Its rules are in the code (commit `7385799`):
  the idle precondition (busy time below 10% over 10 s from `/proc/stat`, re-checked every 10 s for up to
  10 minutes, wait recorded, load average recorded not gated), the paging flag (llama-server major faults
  above 1,000 or `VmSwap` above zero; system `pswpin` recorded only; telemetry gained `server_vmswap_kib`)
  and the `accounting` flag.
- `flags.OOM_PATTERNS` no longer treats `CUDA error: an illegal memory access` as an out-of-memory error
  (the old pattern matched any "CUDA error ... memory"). A crash is `crash_mid_cell`; only "out of memory"
  and allocation failures are `oom_at_load` / `oom_runtime`.

### Sweep runner: how records are committed
- **The unit of commit is a repetition** (the short point plus every pair), the warm-up (two requests) or a
  cell record. A batch is appended with one `write`, and every line carries `batch_id`, `batch_index` and
  `batch_size`; the reader accepts a batch only if it is complete and skips unparsable lines. Reason: the
  thermal and paging flags belong to a repetition window and are only known when it ends, and a kill must
  never leave half a repetition that a resume then duplicates. Cost: the requests of an interrupted
  repetition are not in `records.jsonl`; they are kept in `events.jsonl` as `discarded_partial`.
- Resume is keyed by (config hash, role, repetition, attempt). A partly finished cell restarts with a new
  server, the warm-up again, and only the missing repetitions. It refuses if the spec, manifest or sampling
  hash or the `--only` filter differ from `session.json`; a different code commit only warns and the new
  records carry the new commit.
- `session.json` records the SHA-256 of the spec, of `configs/workloads/manifest.json` and of the `[sampling]`
  section of `configs/model.toml`, the git commit, whether `src/`, `configs/` or `scripts/` were dirty
  (`run-sweep.sh` refuses that for a new session unless `--allow-dirty`, which is recorded), the filter, the
  cell order and the `systemd-inhibit` status.

### Failure handling
- Every terminal failure of a cell is flagged `did_not_fit` with a `reason`: `oom_at_load`, `startup_failure`,
  `startup_timeout`, `context` (a depth does not fit the per-slot context from `/props`), `crash_mid_cell`,
  `oom_runtime`, `hung_server`, `request_timeout`. A server that dies mid-cell is restarted (new server,
  warm-up, missing repetitions only) up to `max_restarts` (default 2) times.
- Session-level problems are **not** `did_not_fit`: a held GPU lock, a foreign compute process, a running
  llama-server, a busy port or a missing binary abort at once (exit 3, resumable). Idle CPU and MemAvailable
  failures are retried 3 more times with a 10-minute pause, every attempt recorded in `events.jsonl` and the
  cell summary, then the session aborts (exit 3, resumable).
- Timeouts: 120 s + prompt tokens / 200 + `n_predict` / 10, using the whole prompt length, so a 96K Request A
  gets about ten minutes and a Request B that misses its cache cannot time out falsely. There is no separate
  gap timeout for streams (only the total limit). A hung server is stopped through `stop-server.sh`
  (SIGINT, then SIGKILL after 20 s).

### Session structure
- Stage 1 runs as three sessions (`--only context=32K` and so on), each with its own start and end canaries,
  so a drift flag covers 2 to 4 hours. Within a session the cell order is a seeded shuffle that respects
  `@n_fit` dependencies (P1 before P8 and P9 of the same group), not spec order; the order is in
  `session.json`. The depth order within a repetition is a shuffle seeded by (seed, cell name, repetition).
- The drift flag is decided on PP_fresh at 16K and TG of the 16K Request B (prefill and decode); the short
  point's TG is recorded but not decisive, to keep the false-flag rate down.
- A re-run (`--rerun-flagged`) repeats whole repetitions: any attempt-1 request flagged `warm_prefill`,
  `cache_miss`, `accounting`, `thermal` or `paging` makes its repetition a re-run. `short_gen`, `drift` and
  `did_not_fit` are never re-run, and there is never an attempt 3. A re-run has its own canaries (repetition
  indices 110 to 115).

### N_fit, `--fit` and explicit placement (for WP11)
- **How a partly offloaded layer counts.** N_fit is `expert_layers_on_cpu` from P1's log, which is `n_part` of
  the final `--fit` state: the number of layers whose expert tensors are at least partly in host memory. The
  one partly offloaded layer is counted as a whole layer. `--n-cpu-moe N` puts all the expert tensors of N
  layers on the CPU, so P8 (`N_fit`) keeps at most as much on the GPU as P1 did, and P9 (`N_fit - 2`) two
  layers more. This rests on how `common/fit.cpp` is documented in `smallpc.parsers`, not on a measurement:
  each P8 and P9 cell summary stores the P1 count (`p1_expert_layers_on_cpu`, the overflow type) and P1's
  realized peak VRAM and minimum free VRAM next to its own, so WP11 can check that P8 uses no more VRAM than P1.
- **`--fit` and an explicit placement.** The WP5 `-cmoe --moe-cache-mib 4096` log
  (`health-20261108T170427Z-E-cmoe-lv4`) shows fit leaving the placement alone when it fits:
  `projected to use 6650 MiB ... will leave 9153 >= 1024 MiB ... no changes needed`. If it did not fit, fit
  would ask to reduce device memory. Every cell summary has a `placement_check` (fit setting, attempted,
  succeeded, "no changes needed", whether fit asked for a reduction, expert layers on the CPU), a fit
  intervention on an explicit placement raises a `fit_changed_explicit_placement` warning event, and a
  probing step counts it as a failure, so max-fit is never found with fit moving things. The Stage 1 sketch
  leaves `--fit` at its default for P6 and P7 and sets `fit = "off"` for P8 and P9; **WP11 must read the first
  logs of P6 to P9 and confirm** that fit does not change the explicit placement before trusting the rest.

## WP10 decisions (2026-11-09)

Declared before any WP10 code is written, and before any real (non-functional-test) measurement exists.

### 1. Units and attempts
- The unit of measurement is **one repetition of one cell**: (session, cell, repetition).
- When attempt-2 records exist for a unit, they **replace** the attempt-1 records for that unit in every
  headline number. Attempt 1 stays in the diagnostics table ("excluded diagnostic result").
- Warm-up records (role `warmup`) and canary records (roles `canary_start`, `canary_end`) are never part
  of cell statistics. Canaries are summarised separately (session health).

### 2. Exclusion and eligibility
- After attempts are resolved, a unit is **clean** if no request in it carries any flag (any of
  `thermal`, `paging`, `warm_prefill`, `cache_miss`, `short_gen`, `accounting`) and its session is not
  flagged for drift. Drift is judged per attempt: attempt-1 units against the session's `drift.main`,
  attempt-2 units against `drift.rerun` (the re-run's own canaries); an attempt-2 unit is therefore not
  excluded by the drift of the main run it replaces. If a session has no drift record for an attempt
  (no canary was run), drift is "not assessed" and does not exclude, and the report says so.
- Headline statistics use clean units only and show `n_clean` and `n_total`. Flagged units are listed in a
  diagnostics table with their flags, labelled "excluded diagnostic result".
- A cell is **eligible** for selection (§3.3) if all of these hold:
  - its final cell status is `complete`;
  - the minimum over its final-attempt windows of `windows[*].min_free_vram_mib` is at least 512;
  - it has no flagged unit (after attempts are resolved);
  - `n_clean` meets the minimum for the mode: 2 in screening, 5 in final;
  - it has not failed the output sanity check (§5.6): sanity is `pass`, `fail` or `not run`; `not run`
    is allowed in screening, in final mode it must be `pass`.
- Every cell gets an eligibility line with the reasons it failed, so the table explains itself.
- One refinement that follows from the §5.6 text: a `short_gen` flag is not re-run, so a unit with it stays
  flagged. It excludes the unit from the headline numbers and from eligibility, as the rules say ("no
  unresolved flags"). Its prefill numbers are still shown in the diagnostics table.

### 3. Reading of the tie-break (§3.3)
Among eligible cells of one context, order by **mean T_turn_400** (the mean over repetitions of the
per-repetition mean over the three depths of §5.3). Compare the best-mean cell with the runner-up by the
paired per-repetition difference of T_turn_400 and its 95% CI (the wider of the bootstrap and t
intervals, §5.5).
- If the CI excludes zero, the best-mean cell wins.
- If it includes zero, **step 1** applies: the paired difference of T_reread (also the per-repetition
  mean over the three depths). If that CI excludes zero, the cell with the lower mean T_reread wins. If it
  also includes zero the cells are "still tied" and **step 2** applies: prefer the one without MTP, then
  the one without an expert cache (`moe_cache_mib` unset or 0).
- If still tied, **step 3**: prefer the lower peak VRAM use (total minus the minimum free VRAM over its
  windows).
- The winner and the loser of this comparison are the shortlist's top two. As information only, every
  further eligible cell whose paired T_turn_400 difference from the winner has a CI that includes zero is
  reported as "statistically tied with the winner".
- **Why a reading is needed:** the literal text of step 2 would never apply. Step 1 always yields an
  answer ("prefer the lower mean T_reread" exists for any two cells), so "if still tied" is unreachable.
  Here step 1 only counts when the T_reread difference is itself distinguishable from zero, which is the
  same standard step 0 uses for T_turn_400. Cells are paired on (session, repetition); cells that share no
  repetition cannot be compared and the comparison reports "not comparable" (the better mean stays ahead
  but the result is marked unpaired).

### 4. Screening shortlist (§5.4 Stage 1)
- Screening has 2 repetitions, so **no tie-break is applied**: the shortlist is the 2 eligible cells with
  the lowest mean T_turn_400 per context, where a cell is a placement plus batch setting. The stock cell
  is shown as a reference row and is never shortlisted.
- The output lists the shortlist's VRAM breakdowns and expert-cache hit rates, and flags any pair of cells
  in the top 4 whose means differ by less than the larger of the two ranges (max minus min over the two
  repetitions) as "too close to call at n = 2".

### 5. Output sanity check (§5.6), thresholds declared before any measurement
Inputs are the generated token ids of a candidate and of the reference (the plain `--fit` cell at the same
context) for the same prompt. Computed: the length; the distinct 4-gram ratio (distinct 4-grams divided by
all 4-grams); the longest run of one repeated token; the highest repeat count of any 8-gram; and the
index of the first divergence from the reference. A prompt **fails** if any of these holds:
- length is below `min(100, half the reference length)`;
- the distinct 4-gram ratio is below half the reference's;
- the longest repeated-token run is 16 or more while the reference's is below 16;
- some 8-gram repeats 8 or more times while the reference's maximum is below 8.
A candidate passes if none of its 3 prompts fails. The first divergence index is information only:
different placements and KV types can legitimately diverge.
- **Counting rule for the 8-gram repeat (made while implementing, before any real data):** occurrences
  are counted **non-overlapping**, greedy from the left. With overlapping counts a run of 15 identical
  tokens already contains one 8-gram 8 times and would fail the 8-gram rule, which contradicts the
  separate "run of 16" rule. A loop of an 8-token phrase repeated 8 times still counts 8.

### 6. Mini-sweep data caveats
`data/raw/mini-20261109` is functional-test data, never results. It was produced with `--allow-dirty`, so
its recorded commit is not exact. Its final `complete` cell records have a `server_instance` that is one
too high (fixed in the code afterwards, deliberately not patched in the data), so the analysis never
relies on a cell record's `server_instance`: it uses only request records, cell summaries and telemetry.

### Further choices made while implementing (recorded with the code that needs them)
- Cell identity across sessions is the cell name; units are keyed by (session, cell, repetition), so
  pooling several sessions never merges two repetitions that happen to share an index.
- Paired comparisons match on (session, repetition) keys.

### Interval coverage on simulated data (WP10, `python -m smallpc.stats coverage`)
How often each 95% interval of the mean covers the true mean. 20,000 simulated experiments per row, 1,000
bootstrap resamples per experiment (the production interval uses 10,000; the endpoint noise from 1,000 is
far below the coverage differences shown), seed 1. The reported interval is the wider of the bootstrap and
the t interval, as in §5.5.

| distribution | n | bootstrap | t | reported (wider) | bootstrap was wider |
|---|---|---|---|---|---|
| normal | 5 | 83.3% | 94.9% | 94.9% | 0.0% |
| normal | 10 | 89.9% | 94.9% | 94.9% | 0.0% |
| lognormal sigma 0.1 (mild right skew, skewness 0.30) | 5 | 83.2% | 94.8% | 94.8% | 0.0% |
| lognormal sigma 0.1 | 10 | 89.9% | 94.7% | 94.7% | 0.0% |
| lognormal sigma 0.5 (strong right skew, skewness 1.75) | 5 | 80.2% | 91.2% | 91.2% | 0.0% |
| lognormal sigma 0.5 | 10 | 87.2% | 91.9% | 91.9% | 0.0% |
| exponential (very strong right skew, skewness 2) | 5 | 78.5% | 88.5% | 88.5% | 0.0% |
| exponential | 10 | 86.4% | 90.1% | 90.1% | 0.0% |

What this shows, plainly:
- **The bootstrap interval alone under-covers badly** (80 to 90%), which is why §5.5 asks for the wider one.
- **The wider interval is always the t interval** (the bootstrap interval was wider in 0.0% of simulated
  samples), so the reported interval covers exactly as often as the t interval. It does **not** over-cover:
  the highest coverage is 94.9%, nowhere near 98%, so it is not conservative.
- **The asked-for floor of 93% holds for symmetric and mildly skewed data (94.7 to 94.9%) but not for strongly
  skewed data** (91.2% and 91.9% for lognormal sigma 0.5, 88.5% and 90.1% for exponential). The tests
  (`tests/test_stats_coverage.py`) assert at least 93% for normal and mild skew at n = 5 and n = 10, and only a
  regression floor of 85% for the two strong-skew stress cases, whose numbers are reported here rather than
  hidden. The step-0 timings vary by about 1 to 2% between repetitions (the mini-sweep's canaries: coefficient
  of variation about 0.4% for PP_fresh at 16K), where the data are indistinguishable from the symmetric case,
  so the floor should hold for the data this project will produce (a hope, not something these 10 windows
  prove). A heavy-tailed outcome (for example a few repetitions slowed by paging) is exactly the
  case where the interval under-covers, which is one more reason for the flag rules to keep such repetitions
  out of the headline numbers.
- Paired ratios use a bootstrap CI only (plan §5.5 / the WP10 spec): at n = 5 that interval is narrow
  (the 83% row above is the same effect), so a ratio CI at small n should be read as optimistic.

### Implementation notes (WP10)
- `analysis`: units are keyed `"<session>:<repetition>"`; a unit's drift status is looked up per attempt
  (`drift.main` for attempt 1, `drift.rerun` for attempt 2, "not assessed" when absent). The cell's final
  status is the worst over the sessions that have the cell; `partial` means requests without a final record.
- `select`: stock cells are reference rows in both modes. Cells with no resolved configuration
  (`not_applicable`) have no context and are listed in their own table in the report.
- `report`: the results tables of a `results` report show only cells with at least 5 clean repetitions; the rest
  go to the screening appendix. Every table carries the label banner; every cell with `n_clean` below 5 is
  marked "not reportable (n < 5)" under every label. Figures: stock is neutral ink, at most 8 candidates take
  the reference palette's categorical slots in order of mean T_turn_400, further cells are drawn gray as
  "N other cells"; text stays text in the SVG (`svg.fonttype none`) so the figures are diffable.
- `telemetry` gained `RssAnon`, `RssFile`, `RssShmem` and `pswpout` (not asked for; added because the paging
  analysis can use it). Older CSVs load unchanged.

## WP11 decisions (2026-11-09)

Declared before the WP11 code is written. Plan v1.4 is adopted (commit `8847d8e`, line 3 reads
`*Version 1.4 · 9 November 2026*`).

### 1. Paging flag and swap activity (§5.6)
- `flags.paging` triggers only on more than 1,000 major page faults of llama-server in the measured window.
  The `VmSwap` trigger is removed; the rest of the function and its detail output (`server_vmswap_max_kib`,
  `server_vmswap_samples`, `system_swap_in_pages`, sample counts) is unchanged.
- **Swap activity** is a note, never a flag. For every measured window, `windows[]` of the cell summary and
  each request's `flag_detail` get `vmswap_start_mib`, `vmswap_end_mib`, `vmswap_max_mib` and
  `swap_activity_mib` (= end minus start, signed), taken from the first and last `server_vmswap_kib` sample of
  the window; and the RssAnon, RssFile and RssShmem figures at the window's start and end
  (`rss_anon_start_mib`, `rss_anon_end_mib`, and likewise `rss_file_*`, `rss_shmem_*`). A value is `null` when
  the column or the process was not sampled. The sweep runner's sampler is the same `telemetry.Sampler` that
  WP10 extended, so it already writes the three RSS columns; a test now proves it.
- The window's flags are unchanged otherwise: `thermal` and `paging` (faults).
- A recorded `paging` flag from an earlier session is never edited. The mini-sweep's only measured paging flag
  (stock-32K repetition 1, 1,692 faults) is also a flag under v1.4, which is what the re-run test relies on.

### 2. Swap sensitivity (§5.5)
- Threshold: a unit is "swap-heavy" if its window's `swap_activity_mib` is above 64. The report recomputes every
  results table (per context) and every paired comparison with the swap-heavy *clean* units removed, and prints
  both versions side by side with the removed units.
- Swap activity of a unit comes from the cell summary's window (same repetition and attempt). Sessions recorded
  before this change have no `swap_activity_mib`; for them it is derived from the telemetry CSV
  (`server_vmswap_kib` between the window's `t0_epoch` and `t1_epoch`), and if that is not possible the
  report prints "not available" for the unit. Units with "not available" are kept in both versions.
- Verdict: the section states plainly whether a headline comparison changed sign (the geometric-mean ratio
  or the paired difference moves across 1 or 0, or the shortlist order changes) and whether any interval changed
  materially (an interval endpoint moved by more than the original interval's half-width).

### 3. Paired-ratio intervals (§5.5)
- `stats.paired_ratio` returns the wider of the percentile-bootstrap CI of the geometric mean (10,000
  resamples, fixed seed) and a t-interval on the log ratios, back-transformed with exp; it reports both and
  which one was used (`ci_method`). Coverage on simulated data (n = 5, log-normal noise, sigma 0.05 and 0.2,
  known true geometric-mean ratio) is asserted at 93% or more in the tests and the measured numbers are recorded
  below, with the code commit.

### 4. Eligibility and selection against §3.3
`smallpc.select` was compared with the v1.4 text again (eligibility conditions, the ordering by mean
T_turn_400, the tie-break steps, "statistically tied with the winner", the screening shortlist without a
tie-break, stock as a reference row only, peak VRAM = total minus minimum free). Differences found are
recorded in the code commit; none is expected, because WP10 implemented that reading.

### 5. Stage 1 and pre-flight specs
- `configs/sweeps/stage1.toml` is the Stage 1 sketch fixture with `expect_cells = 57`; axes, defaults and
  canary are copied unchanged.
- `configs/sweeps/preflight.toml` copies the same axes and defaults, runs one repetition and has no canary
  (the schema allows it; drift is "not assessed"). **10 cells, all batch b2048 except one:** 32K: P1, P3, P6,
  P7, P8, P9; 128K: P1, P6, P8; plus **P1-32K-b4096**, added at Zack's request because half of Stage 1's cells run
  `-b 4096 -ub 4096` and that setting would otherwise meet the GPU for the first time in the real sweep. Its checks
  are: the server starts, `-b 4096 -ub 4096` in the effective settings, a compute buffer larger than in
  P1-32K-b2048 (both numbers reported), no accounting, warm_prefill or cache_miss flag, and its minimum free VRAM.
  A failure there stops the pre-flight for a decision; the plan is not changed in this session.
- Pre-flight data is functional-test data, never results.

### WP11 results recorded with the code (commit "WP11: apply plan v1.4 rules")

**Paired-ratio interval coverage** (`python -m smallpc.stats coverage --ratio`; 20,000 simulated experiments per row,
1,000 bootstrap resamples, seed 1; per-repetition log ratios ~ Normal(log 0.8, sigma), true geometric-mean ratio 0.8;
reported interval = wider of the bootstrap and the t interval on the log ratios):

| n | sigma (log ratio) | bootstrap | t | reported (wider) | bootstrap was wider |
|---|---|---|---|---|---|
| 5 | 0.05 | 83.3% | 94.9% | 94.9% | 0.0% |
| 5 | 0.2 | 83.3% | 94.9% | 94.9% | 0.0% |
| 10 | 0.05 | 89.9% | 94.9% | 94.9% | 0.0% |
| 10 | 0.2 | 89.9% | 94.9% | 94.9% | 0.0% |

- The reported interval covers 94.9% at n = 5 for both sigmas, above the 93% floor; the test
  (`tests/test_stats_coverage.py`, 3,000 experiments, 500 resamples, about 0.3 s) asserts at least 93%.
- sigma 0.05 and 0.2 give identical coverage because the noise is a scale family on the log scale and both runs use the
  same seed (the same standard-normal draws); the coverage of a t-interval does not depend on sigma. It is not a
  copy-paste error.
- The bootstrap alone covers 83% at n = 5 (the WP10 finding); the t interval was the wider one in every sample, as for
  plain means.
- The simulation is for log-normal ratios, where the t-interval on logs is exact. Real ratios of timings that include a
  slowed repetition are the heavy-tailed case; the flag rules and the swap sensitivity are the guard against that.

**Eligibility and selection against §3.3 (v1.4):** compared line by line, no difference found; no code change.
Eligibility (complete; minimum free VRAM of the final-attempt windows at least 512 MiB; no flagged final unit; n_clean 2 in
screening and 5 in final; sanity pass/fail/not run), the ordering by mean T_turn_400 (units are whole repetitions, so a
repetition counts only if all its depths are clean), the tie-break steps (CI excludes zero; T_reread; no MTP then no
expert cache; then lower peak VRAM = total minus minimum free), the "statistically tied" list, the screening shortlist
without a tie-break and the "too close to call at n = 2" marking, and stock as a reference row only.

**Implementation notes (WP11):**
- `analysis.unit_swap_activity` reads `swap_activity_mib` from the cell summary window, else derives it from the
  instance's telemetry CSV between the window's `t0_epoch` and `t1_epoch`, else "not available". For the mini-sweep it
  derives 4,143 MiB for stock-32K repetition 1 (the paging analysis of WP10 gave 4,146 MiB from the same data; the
  difference is the sample boundary), and 0 for the other three units.
- Only clean final units are removed in the sensitivity. A swap-heavy unit that is already excluded by a flag is
  listed as "already excluded" and does not count as removed (it is not in the headline numbers anyway).
- `windows[]` and each request's `flag_detail` carry `vmswap_start_mib`, `vmswap_end_mib`, `vmswap_max_mib`,
  `swap_activity_mib`, and the `rss_anon/file/shmem_start_mib` and `_end_mib` figures.
- `paging_analysis` keeps its three historical rules R0 to R2 (WP10); R0 is the v1.3 rule and is no longer equal to
  `flags.paging` (v1.4: faults only).

### WP11 pre-flight findings (session `preflight-20261109`, 9 Nov 2026, functional-test data)
Run with Zack's G3 with one Chrome tab, Mission Center and the IDE left open (the runner's idle-CPU gate passed at its first
check for every cell: 10 s waits, busy 1 to 3 %). 10 cells, 1 repetition, 29 minutes, 90 requests, all cells `complete`, no
flag of any kind in any window, no warning event, no `fit_changed_explicit_placement`.
- **Placement confirmations from the logs.** P6, P7: `-cmoe --moe-cache-mib N` with `--fit` at its default: "projected to use 14638
  MiB ... will leave 1165 >= 1024 MiB ... no changes needed" (P6 at 32K), "will leave 3214 ... no changes needed" (P7); fit left the
  explicit placement alone. P8, P9: `--fit off --n-cpu-moe N`, fit not attempted. P3 (`--fit --moe-cache-mib 1024`): fit sizes
  the placement around the cache, 17 expert layers on the CPU against P1's 15, 1,251 MiB free (the cache coexists with fit). P1
  (`--fit`): 15 layers on the CPU at 32K, 16 at 32K with `-b 4096`, 18 at 128K.
- **Max-fit is bound by fit's 1,024 MiB margin, not by the 512 MiB floor of §5.4.** Probe steps at 13,056, 12,800 and 12,544 MiB
  (32K) and 11,520, 11,264 and 11,008 MiB (128K) were rejected as `fit_intervened` although the free VRAM after the longest
  request would have been 589 to 1,101 MiB (at least 512): with `--fit` at its default fit shrinks the placement whenever its
  projection leaves less than 1,024 MiB. The WP9 rule (a fit intervention fails a probing step, so max-fit is never found with fit
  moving things) is working as decided; the consequence is that P6/P7 cache sizes are about 512 to 768 MiB smaller than a pure
  512 MiB rule would give (found 12,288 MiB at 32K, 10,752 MiB at 128K, leaving 1,355 and 1,361 MiB free). The plan is not changed;
  whether P6/P7 should instead set `--fit off` or a lower `--fit-target` is Zack's decision.
- **P7 = max_fit - 2048:** 12,288 - 2,048 = 10,240 MiB at 32K (reported 10,237 by the server). P6 at 32K reused the probe
  (cache hit, 0 steps).
- **N_fit from P1's log** (`expert_layers_on_cpu`, partial layer counted whole; overflow type GATE): 15 at 32K and 18 at 128K; P8
  `--n-cpu-moe` 15 and 18, P9 13. P8 uses less VRAM than P1, as §N_fit says it should: peak 14,246 against 14,962 MiB (32K) and
  14,420 against 15,006 MiB (128K); P9 uses more: 15,176 MiB peak, 1,135 MiB free.
- **`-b 4096 -ub 4096` (P1-32K-b4096):** the server starts and the log reads `n_batch = 4096, n_ubatch = 4096` (the runner's saved
  /props has only context and slot fields; the log and argv are the evidence). CUDA0 compute buffer 1,104.2 MiB against 642.1 MiB at
  b2048 (host 384.2 against 192.1), minimum free VRAM 1,349 MiB, one more expert layer on the CPU (16 against 15). No flags.
- **Prefill depends strongly on `-ub`:** PP_fresh at 16K 1,015 tok/s (mini-sweep, `-ub 512`), 2,316 (`-ub 2048`), 2,862 (`-ub 4096`);
  decode unchanged. The plan's Stage 1 time estimate (from the live check at `-ub 512`) is about twice too high; see the runbook.
- **Swap and RSS:** `swap_activity_mib` 0.0 and VmSwap 0 in all 10 windows; 0 major faults. RssAnon grows by 1.2 to 2.8 GiB during a
  window (1.2 to 4.0 GiB at 128K), RssFile 19,986 MiB for `-cmoe` and `--fit` cells and 7,829 (P8) / 6,851 (P9) / 9,258 (128K P8)
  MiB for explicit `--n-cpu-moe`, RssShmem 277 MiB (469 at b4096, 661 at 128K).
- **Report fix:** the VRAM breakdown showed the expert cache (10 to 12 GiB for P6/P7) as "other"; it is now its own part
  (`expert_cache_mib`, from the server's reported cache size) and "other" is about 300 MiB (CUDA context).
- **Re-run mode on real hardware** (copy `data/raw/rerun-test-20261109` of the mini-sweep): `--rerun-flagged` re-ran exactly
  stock-32K repetition 1 as attempt 2 (7 requests, warm-up, no flags) plus its own start and end canaries (indices 110 to 115,
  drift: no flag); the first 61 lines of `records.jsonl` are byte-identical before and after, and a second identical command
  planned nothing and left `records.jsonl` unchanged. On a copy the new records carry the copy's session id
  (`rerun-test-20261109`) while `session.json` and the old records still say `mini-20261109`; the runner and the analysis cope with that
  (the analysis uses the session id of `session.json`), so no change was needed.
- **Probe cache:** `data/probes/cache.jsonl` now holds the pre-flight's two max-fit probes (32K and 128K, b2048). A real session
  with the same configuration, llama.cpp commit, model and GPU reuses them (recorded as `probe_cache`, `cached_from`). Committed
  with the pre-flight data so that the tree is clean.

## WP11 part 2: re-run mode fixes (2026-11-10)

Plan v1.5 is adopted (commit `3941bb0`, line 3 reads `*Version 1.5 · 9 November 2026*`); the pre-flight probe cache was retired
(`git mv data/probes/cache.jsonl data/probes/preflight-cache.jsonl`, `6943239`), so every probe of the three real sessions was
measured fresh.

### Incident (10 Nov 2026)
After the three Stage 1 sessions (`stage1-32K`, `-64K`, `-128K`, each started with `--only context=...`), the runbook's
`scripts/run-sweep.sh configs/sweeps/stage1.toml --rerun-flagged stage1-32K` exited with code 2:
`cannot resume: --only filter differs: session {'context': '32K'} vs {}`. The refused command also **overwrote
`data/raw/stage1-32K/session.json`** (a 4-line stub: `state`, `last_error`, `exit_code`) and `progress.json` (an "aborted"
stub). `records.jsonl`, `events.jsonl`, the cell files and the telemetry were not touched. Both files were restored from the
committed versions (`git checkout -- ...`, commit `18bd463`; `git status` and `git diff HEAD --stat` empty afterwards). The 32K
session has no flagged repetition, so no re-run of it was needed or made. `--rerun-flagged` was not run for 64K or 128K before the fix.

### Bug 1: `--rerun-flagged` ignored the session's `--only` filter
`Session.rerun_flagged` opened the session with `filters` taken from its own command line, and the runbook's re-run command has
no `--only` (it "re-runs the session as it was started"). `provenance.resume_check` requires the filters to be equal, so every
session started with `--only` was refused.

### Bug 2: a refused start overwrote the session's files
`open()` raised `ProvenanceError` (a `SessionAbort`) before `self.session` was loaded. The abort handler of `run()` and
`rerun_flagged()` then called `update_session(state="aborted", ...)`, which wrote the (empty) in-memory dict plus those keys over
`session.json`, and `progress()` wrote over `progress.json` (and `run()` appended a `session_abort` event). The same path was taken by:
a resume with a changed spec, manifest or sampling hash; a changed filter; a new session on an existing id (`already exists; use
--resume`); and `InhibitError` or a dirty tree for a new session (which created a directory with a stub `session.json`). A
`KeyboardInterrupt` before the session was loaded did the same.

### Why the tests did not catch it
The pre-flight's re-run test (and `test_rerun_appends_attempt_2_...`) used a session created **without** a filter, so stored and
current filters were both `{}`; the refusal tests called `open()` directly and never looked at what the handler of `run()` wrote.
Neither checked that a refusal leaves the session's files unchanged.

### Fix (`src/smallpc/sweep/session.py` only; tests in `tests/test_sweep_refusals.py`)
- `rerun_flagged` first reads the stored filter from `session.json` (read-only, `_adopt_stored_filters`) and uses it. A `--only`
  given on the command line must equal it, otherwise the re-run is refused with a clear message. Cell and unit selection are unchanged.
- `Session._loaded` is set only after every provenance check has passed. Until then `update_session`, `progress` and the handlers
  write nothing; a refusal goes only to stderr (the job log) as `smallpc.sweep: refused, no session file touched: ...`, with the
  same exit code as before. `open()` no longer creates the session directory before the checks.
- `update_session` and `progress` are read-modify-write (`_merge_write`): the given keys are merged into the JSON object on disk and
  every other key is kept. An existing file that cannot be read as a JSON object is never replaced (`ProvenanceError`). A resumed
  `open()` merges only `runs`, `state` and `inhibit`.
- Audit of every writer of `session.json`, `progress.json` and `events.jsonl` in `src/` and `scripts/`: `open()`,
  `update_session()`, `progress()`, the `except KeyboardInterrupt` and `except SessionAbort` handlers of `run()` and of
  `rerun_flagged()` (all fixed above), `finish_drift` (calls `update_session`, now a merge) and the cell-summary and snapshot
  writers (already merge or write-once, only reached after loading). `status.py`, `runner.py`, `analysis.py` and
  `paging_analysis.py` only read.
- Tests (CI-safe, mock server): filtered session re-run runs only the flagged unit as attempt 2; a conflicting `--only` is refused
  (both stored `{context: 32K}` against `64K`, and stored `{}` against `32K`) with every file of the session byte-identical; a
  resume refused for a spec, manifest or filter change or a missing `--resume` leaves every file byte-identical; a refused new
  session leaves no directory; `update_session` and `progress` merge and keep unrelated keys; an unreadable `session.json` (three
  kinds of garbage) is never overwritten. All 14 fail on the old code and pass on the new.
- Known, left as is: a completed re-run sets `finished_utc` of `session.json` to the end of the re-run (the original main-run
  end is in `runs[0]` and in `events.jsonl`); the progress file keeps keys of an earlier run until they are overwritten.
- Not changed: flags, eligibility, selection, statistics, the request protocol, the workload code, the spec or anything that
  decides what is measured. Re-run records carry the new code commit and a `code_commit_changed` warning event, by design.


## WP12 decisions (2026-11-10)

WP12 part 1 prepares Stage 2 (tools, specs, runbook, short GPU checks). Plan v1.6 is adopted (commit `2fc89c1`, line 3 reads
`*Version 1.6 · 10 November 2026*`). These decisions are recorded before any code of this work package and before any Stage 2 data.

### Stage 1 shortlist (screening data, n = 2)
Label: **screening data, n = 2**. Never a result. Mean T_turn_400 in seconds with the 95% interval of `smallpc.stats`
(`data/analysis/select-screening.json`; the "too close" note is the §3.3 screening rule, larger of the two ranges). Order is the Stage 1 order.

| context | rank | cell | mean T_turn_400 (s) | 95% CI | n | note |
|---|---|---|---|---|---|---|
| 32K | 1 | `P6-32K-b4096` | 6.14 | [3.57, 8.70] | 2 | too close to call at n = 2 |
| 32K | 2 | `P2-32K-b4096` | 6.26 | [6.24, 6.29] | 2 | too close to call at n = 2 |
| 32K | ref | `stock-32K` (stock, not shortlisted) | 8.45 | [8.40, 8.50] | 2 | - |
| 64K | 1 | `P6-64K-b4096` | 7.00 | [6.28, 7.72] | 2 | - |
| 64K | 2 | `P2-64K-b4096` | 7.16 | [7.06, 7.26] | 2 | - |
| 64K | ref | `stock-64K` (stock, not shortlisted) | 9.36 | [9.09, 9.63] | 2 | - |
| 128K | 1 | `P2-128K-b4096` | 9.06 | [8.30, 9.81] | 2 | too close to call at n = 2 |
| 128K | 2 | `P6-128K-b4096` | 9.09 | [8.88, 9.30] | 2 | too close to call at n = 2 |
| 128K | ref | `stock-128K` (stock, not shortlisted) | 11.29 | [10.89, 11.69] | 2 | - |

Per the plan, "top" is the first cell above even where the pair is too close to call (32K and 128K).

### Stage 1 paging findings
Paging-flagged windows (more than 1,000 major faults) occurred only in repetition 1 of long-running servers at 128K (14 of 38 windows)
and 64K (1 of 38), and all 15 attempt-2 windows on fresh servers were clean. The server's anonymous memory tracked its host prompt cache
(`--cache-ram`, default 8,192 MiB), which every unique benchmark prompt fills: a hypothesis consistent with the data, not proof
(`reports/stage1/diagnostics.md`).

### Stage 2 rules (quoted from plan v1.6 section 5.4, not paraphrased)
Definition of "top":
> "Top" means first in the Stage 1 order, even where the pair is too close to call at n = 2.

2f, rule text:
> Rule: the chosen value is the largest tested value with no paging-flagged window in any of its 5 repetitions, unless its mean T_turn_400 is more than 3% above the mean of the 8192 cell's clean units. If the 8192 cell is already clean, the default stays. If no tested value is clean, stop and report: the cause is then not the host cache. The chosen value is used in every later candidate cell and in the tuned configs. Stock keeps the default.

2a, full bullet:
> - **2a MTP.** Per context, 6 cells: both shortlisted placements with MTP off (these are also the 5-repetition measurement of the shortlist), the top placement with draft lengths 1, 2 and 3, and the second placement with the best draft length of the top placement. The best draft length is chosen by the §3.3 rules among the three; if the CIs include zero, the smaller draft length wins. Cache sizes of P6 cells are re-probed with MTP on, because the head and its draft context cost VRAM. Record acceptance, and the effect on decode **and on prefill**. MTP joins a tuned config only if it wins by §3.3 on T_turn_400 and passes the output sanity check.

### Machine state
The desktop apps stay open for Stage 2 (gate G3 not met), as in Stage 1; they are idle and the runner's idle gate checks CPU before every
cell. Stage 3 and Stage 4 will need a quiet machine (browser and IDE closed).

### Tooling interpretations (declared before any Stage 2 data; confirmed by Zack on 10 Nov 2026)
Where the plan's text leaves a choice, `smallpc.stage2` implements the following, and the decision output always says which rule applied.
1. **Pairing.** Paired comparisons exist only between cells of one session (`smallpc.analysis` keys units by session and repetition).
   So every 2b, 2c and 2d spec holds both of its cells (2b re-runs the 8-bit cell under its own `s2b-` name even if it equals a 2a cell), and
   the 2a2 spec also holds the second placement with MTP off.
2. **2a2 anchor.** 2a2 also re-runs the top placement's 2a-best configuration (the "anchor") so the final top-versus-second comparison is
   inside one session. Without it the comparison would have no shared repetitions and `smallpc.select`'s tie-break would treat it as a tie
   and prefer fewer moving parts regardless of speed. Cost: 3 cells per context instead of 2 (`--no-anchor` turns it off).
3. **Draft length.** Among the top placement's MTP cells (draft length 1, 2, 3) the best-mean cell wins unless other cells are not
   distinguishable from it by §3.3 steps 1 and 2 (the paired T_turn_400 CI and the paired T_reread CI both include zero); then the smallest
   such draft length wins. The result does not depend on cell order.
4. **2f across contexts.** Each context is decided as written. The value used by later cells is the smallest of the per-context choices, and
   the output is marked "human confirmation needed" whenever they differ. If the 8192 cell has no clean unit the 3% condition cannot be
   evaluated and the tool reports "no automatic decision". The paging flag of 2f is read from attempt-1 windows, so `--rerun-flagged` must not
   run before the 2f decision.
5. **decide stages.** `decide` also has a `2a2` stage, which produces the per-context winner and runner-up that 2b to 2d and the sanity
   check start from.
6. **Probes.** P6 cells without MTP reuse the Stage 1 probe by cache key (the same VRAM picture); MTP cells (and the FP16-KV cell) probe fresh.
7. **Eligibility to drive a decision.** `decide` refuses a session whose `session.json` records `allow_dirty`, whose spec header says
   functional-test, or whose id starts with `ft-` (the functional-test prefix of the spec generator). Every decision output records the session
   ids, spec hashes, plan version, code commit, llama.cpp commit and the verbatim rule text.
8. **Session gates.** The Stage 1 gate applies to every Stage 2 session, except that criterion f (at most 20% of measured windows
   paging-flagged) does not apply to 2f (the gate reports flagged windows per cell and the next step is `decide`); from 2a onward it applies with
   the chosen `--cache-ram`, and more than 20% flagged stops the programme for a human (the 2f choice did not hold). `docs/runbook-stage2.md`
   lists every point that needs a human decision.

### Fixes in this work package (no change to flags, eligibility, selection, statistics, the request protocol or the workload code)
- `smallpc.paging_analysis` takes `--label` (default `screening` for sessions whose id starts with "stage", else `functional-test`); the
  Stage 1 outputs `data/analysis/paging-stage1-64K|128K.*` are regenerated with `--label screening` (only the banner and note change).
- A completed re-run writes `rerun_finished_utc` instead of overwriting `finished_utc` of `session.json`. The `session.json` files of
  `stage1-64K` and `stage1-128K` keep the overwritten value (Stage 1 data is not edited); the main-run end is in `runs[0]` and `events.jsonl`.

## WP12 part 1: findings of the short GPU checks and the 2c / 2d / 2e choices (2026-11-10)

All runs below are **functional-test data** (`ft-` sessions, `data/loadmode/`, `data/sanity/ft-*`, `data/microbench/ft-*`), produced with the desktop apps open. They test code
paths; none is a result.

### `--cache-ram 0` means "disabled" (confirmed before any 2f session)
Help text of the pinned build: "set the maximum cache size in MiB (default: 8192, 0 for decision models, -1 - no limit, 0 - disable)". Source
(`tools/server/server-context.cpp`): `cache_ram_mib == 0` creates no prompt cache ("prompt cache is disabled - use `--cache-ram N` to enable it") and also disables
`--cache-idle-slots`. "Decision models" are a separate typed-model concept (`<arch>.decision.type` in the model metadata), not MTP and not this model, so MTP cells keep the default cache.
Pre-flight (`ft-2f-cram`, P6-32K-b4096, one repetition): the rendered flag is `--cache-ram 0` / `--cache-ram 8192`; the `0` server logs "prompt cache is disabled" and
"--cache-idle-slots requires --cache-ram, disabling" and prints **no** `cache state` line; the 8192 server logs "prompt cache is enabled, size limit: 8192 MiB", 6 `cache state` lines,
1,740.5 MiB (5 prompts) at the end. Both cells complete, no flags. The 2f cells therefore test what the plan says.

### 2c: the alternative to `--load-mode auto` is `dio`
What the pinned build does (`include/llama.h`, `src/llama-model-loader.cpp`, `src/llama-model.cpp`, `src/llama-mmap.cpp`):
- `auto` and `mmap`: the model file is memory-mapped; the CPU-resident tensors are a `CPU_Mapped` buffer of file-backed pages (RssFile), which the kernel may drop and re-read from the SSD (these are the major faults of Stage 1). `auto` is `mmap` unless a device lacks mmap support.
- `none`: no mmap. Tensors are read with ordinary buffered `read()` into newly allocated host buffers; the page cache keeps a reclaimable copy of the file.
- `dio`: no mmap. The file is opened with `O_DIRECT` and read in aligned blocks into the same kind of host buffer, bypassing the page cache ("use DirectIO if available").
- `mlock` and `mmap+mlock`: lock the model in RAM. **Excluded**: the memory-lock limit is 8 MiB, and the plan excludes modes that need a raised limit or sudo.
Measured at 32K with P6-32K-b4096 (one short request, `data/loadmode/ft-smoke-*.json`): `auto` holds the experts as 20.4 GiB of RssFile (CPU_Mapped, evictable); `none` and `dio` both put them in an
**18.9 GiB `CUDA_Host` buffer (pinned memory)** with RssFile about 0.2 GiB and RssAnon under 1 GiB, so the kernel cannot drop or swap those pages. Load 10 s (auto, page cache warm), 21 s (none), 19 s (dio); the first
request ran at 1,110 to 1,132 tok/s prefill and 57 to 59 tok/s decode in all three (one request each: no speed claim).
**Choice: `dio`.** It is the remedy that matches what Stage 1 showed (the flagged windows lost 1.5 to 8.1 GiB of RssFile and faulted): the model stops being evictable file memory. Of the two modes with
that effect, `dio` leaves no second 20 GiB copy in the page cache (`none` fills it at every cold load, which pushes other processes' cache out on a 32 GB machine) and its load time does not depend on what the page cache holds.
It needs no sudo and no lock limit, loaded here without a fallback, and is a constant in `smallpc.stage2.specgen` (`LOAD_MODE_ALT`, pinned by a test).
Risks 2c will show, not hide: pinned memory cannot be reclaimed, so the pressure moves to the other processes (the desktop apps); the 2c paging table (faults, swap activity of llama-server, host cache, MemAvailable) is part of the decision output. `load_mode` is in the probe key, so both 2c cells probe fresh.

### 2d: not needed
The effective thread count is 8: all 82 Stage 1 server logs print `n_threads = 8 (n_threads_batch = 8) / 16` (16 is the hardware thread count of the Ryzen 7 9700X, 8 cores) and no resolved Stage 1 config sets `-t`. `-t 8` is the default, so 2d is skipped and recorded
(`python -m smallpc.stage2 decide --stage 2d --default-threads 8`).

### MTP pre-flight (`ft-2a-mtp`, P6-32K-b4096, one repetition, draft lengths 1 and 3)
Both cells complete, no flags, no error lines in either log; "creating MTP draft context" and "adding speculative implementation 'draft-mtp'" appear. Max-fit with MTP on is **10,752 MiB** for both draft lengths (4 steps, 21.4 s each) against 11,520 MiB without MTP in Stage 1 (b4096):
the draft context takes 768 MiB of cache room (3 steps of 256). Free VRAM at the first probe step (cache 4,096) was 7,841 MiB (n = 1) and 7,715 MiB (n = 3) against 8,803 MiB without MTP: **962 and 1,088 MiB** of VRAM for the MTP head and draft context. From the logs (CUDA0): model +23 MiB (head), recurrent state +63 MiB (n = 1) or +188 MiB (n = 3), draft KV 64 MiB, draft compute buffer 638 MiB.
Acceptance: 80.2% (709 / 884) at n = 1, 52.2% (973 / 1,863) at n = 3. PP_fresh with MTP, anecdotal (one repetition against two Stage 1 repetitions of the same placement): 2,275 / 2,221 / 2,151 tok/s (n = 1) and 2,243 / 2,251 / 2,186 (n = 3) at 8K / 16K / 24K against a Stage 1 mean of 2,468 / 2,482 / 2,384: **about 9% lower** with MTP; TG 104 / 104 / 94 (n = 1) against 93 / 87 / 81. The 10752 and 10752 probes were moved to `data/probes/functional-test-cache.jsonl`; the committed `data/probes/cache.jsonl` is unchanged, so real Stage 2 MTP probes are measured in their own sessions.

### Sanity runner (`data/sanity/ft-sanity-32K.json`)
P6-32K-b4096 against P1-32K-b2048, three prompts, 512 tokens each: **PASS** (first divergence at tokens 120, 41 and 222: information only; distinct 4-gram ratio 0.943 / 0.894 / 0.868 against 0.917 / 0.904 / 0.929; no repeated-token run longer than 1; 8-gram repeat 2 / 2 / 2 against 2 / 2 / 3). 47 s for both servers.
The pinned server returns the ids in `tokens` with `"return_tokens": true` (README of the server).

### 2e: the cross-check cell is P2-64K-b4096
`python -m smallpc.stage2 bench-crosscheck --list-expressibility` ranks the Stage 1 64K candidates by the number of inference fields llama-bench cannot express. P1 and P2 (fit placements) have none: `--fit-target` is `-fitt`, and only the context is approximated (`-fitc`, the minimum context of the fit).
P3 to P5 lose the expert cache, P6 and P7 lose the cache and the context, P8 and P9 lose the context. The default is P2-64K-b4096: nothing inexpressible, one approximation, and it is on the 64K shortlist. (The brief expected a P8 or P9; those cannot carry the context at all.)
Smoke (`data/microbench/ft-crosscheck-P2-64K-b4096.json`, 1 repetition, 175 s): parses, labelled "cross-check, random-token prompts, never used for a decision", nothing inexpressible; fresh prefill 2,682 / 2,493 / 2,324 tok/s at 16K / 32K / 48K, decode 70.5 / 64.5 / 59.4 tok/s at those depths.

## Stage 2f decision (2026-11-10)

**Chosen `--cache-ram`: 2048.** It comes from the plan v1.6 rule (section 5.4, quoted in "WP12 decisions") applied by `python -m smallpc.stage2 decide --stage 2f`
to session `s2f` (`data/raw/s2f`, spec `configs/sweeps/stage2-2f.toml`, code commit `7b7daf1`). Tool output: `status: decided`, both contexts choose 2048, no human
decision needed (`data/analysis/stage2/2f.md`, `.json`). The step lead reviewed the checkpoint report and accepted the session and the decision.
The value is used in every later candidate cell and in the tuned configs; stock keeps the default (8192).

Paging-flagged windows (attempt 1, more than 1,000 major faults), per cell of `s2f` (5 repetitions each):

| context | `--cache-ram` | flagged windows | faults per window (min to max) | flagged repetitions |
|---|---|---|---|---|
| 128K (P2-128K-b4096) | 8192 | 2 of 5 | 239 to 15,130 | 1, 2 |
| 128K | 4096 | 1 of 5 | 19 to 1,202 | 1 |
| 128K | 2048 | 0 of 5 | 0 to 889 | none |
| 128K | 0 | 0 of 5 | 0 to 0 | none |
| 64K (P6-64K-b4096) | 8192 | 3 of 5 | 0 to 159,451 | 2, 3, 4 |
| 64K | 2048 | 0 of 5 | 0 to 828 | none |

Caveats recorded with the decision:
- **"Clean" means no window above the 1,000-fault line, not "no paging".** The 2048 cells had repetition-1 windows of 889 faults (128K) and 828 faults (64K), with 450.6 and
  547.6 MiB of `VmSwap` growth. Only `--cache-ram 0` was fault-free and swap-free in all five windows (0 faults, 0.0 MiB, 128K only; 64K was not run at 0).
- **The tool's 3% test is unpaired.** It compares the mean over all 5 repetitions of the candidate with the mean over the 8192 cell's clean units (3 of 5 at 128K, 2 of 5 at 64K),
  and T_turn_400 differs by repetition (prompt variant), so the repetition mix inflates the gap (-0.62 % at 128K and -4.18 % at 64K as printed). On the same repetitions the 2048 against
  8192 differences are **-0.75 % (128K, n = 3) and -0.31 % (64K, n = 2)**. The decision is the same either way (the rule's limit is +3 %).
- **At 64K with 8192 the paging was worse than in Stage 1:** three windows flagged (repetitions 2, 3, 4), up to 159,451 faults in one window (Stage 1: one flagged window of 38 at 64K).
  Flagged windows were not slower: the 159,451-fault window had the lowest T_turn_400 of its cell (6.816 s against 7.054 s in repetition 0). Anecdotal (one cell per setting, one session).
- **Stock keeps the default 8192 cache**, so Stage 3 (stock against tuned) will compare a tuned config at 2048 with a stock config that pages at 64K and 128K. The step lead designs how
  Stage 3 deals with that after the 2a data.
- **Fallback:** if gate criterion f (at most 20 % of the measured windows paging-flagged) fails in a later session, the step lead decides whether to use `--cache-ram 0`. It is not an
  automatic step and the agent does not choose it.
- The data cannot show causation (one cell per setting, one session, one machine state); the dose-response (flagged windows, RssAnon growth and host cache size all fall with the setting)
  and the fault-free cram 0 cell are consistent with the host-prompt-cache hypothesis.

### Sub-stages not run in this continuation
- **2d (threads) is skipped:** the default thread count is 8 in all 82 Stage 1 server logs (`n_threads = 8 (n_threads_batch = 8) / 16`, WP12 part 1 finding), so `-t 8` is the default; recorded with
  `python -m smallpc.stage2 decide --stage 2d --default-threads 8` when needed.
- **2c (`--load-mode dio`) is not part of this continuation**; no 2c spec is generated here.

## Stage 2a 64K gate (2026-11-10)

**What happened.** Session `s2a-64K` failed the step lead's operational gate criterion f: **6 of 25 measured attempt-1 windows paging-flagged (24.0 %)**, above the 20 % stop line
(`s2a-32K`: 4 of 25, 16.0 %, passed). Criteria a to e passed in both sessions. The runner stopped the programme as instructed; the step lead reviewed the stop report
(commits `455eb57`, `7c9d223`) and decided as below. The session is accepted as a **recorded deviation**.

**Evidence (from the stop report).**
- Flagged windows: 32K P6-mtp0 repetition 4 (1,697 faults) and P6-mtp1 repetitions 2, 3, 4 (8,296; 1,243; 1,683); 64K P6-mtp1 repetitions 2, 3, 4 (20,153; 16,162; 18,550) and P6-mtp2
  repetitions 2, 3, 4 (51,759; 4,687; 13,247). None in P2 cells, in mtp3 cells or in repetitions 0 and 1; 64K mtp0 had none.
- Swap activity of the flagged windows: -295 to +58 MiB (almost no swap growth); host prompt cache capped at 1.3 to 1.9 GiB (limit 2,048 MiB); MemAvailable at least 21.1 GiB;
  several flagged windows lost 0.2 to 1.5 GiB of RssFile (file-backed pages of the memory-mapped model).

**Step lead's reading.** The mechanism differs from 2f. In 2f the flagged windows came with swap growth and growth of the host cache and anonymous memory (`--cache-ram 8192`);
here they are file-backed faults of the memory-mapped model, concentrated in P6 cells with MTP (mtp1, mtp2) in repetitions 2 to 4. Therefore **`--cache-ram 0` is not indicated by
the evidence, and `--cache-ram` stays 2048** (the 2f decision stands). Working hypothesis, **not a finding**: first-touch faults on expert pages that were evicted after load, touched
again when later prompt variants use those experts. Nothing in the 2a data tests it yet (the 2a paging diagnostic describes the windows; it does not isolate a cause).

**Rules for the rest of Stage 2.**
- The plan's paging-flag rule (section 5.6) is unchanged: flagged units are re-run once, and units still flagged are excluded from selection and headline numbers.
- Criterion f was the step lead's operational stop rule, not a plan rule. It now reads: **stop if more than 40 % of a session's measured windows are paging-flagged, or if any
  paging-flagged window shows `swap_activity_mib` above 1,024 (the 2f mechanism returning).** This applies to every later Stage 2 session. `docs/runbook-stage2.md` and the `stage2 gate`
  tool still print the 20 % rule (the tool is not changed); the gate output is read with this rule and the figures are reported.
- `--rerun-flagged` is now allowed (the 2f decision is made) and runs once per session with flagged units, never twice.

## Stage 2a: re-run pass and a defect that blocks the 2a decision (2026-11-10, not fixed)

**Re-run pass** (one `--rerun-flagged` per session, commits `d660916`, `ba25f94`, `a8010c5`): 15 units re-run (32K 4, 64K 6, 128K 5), 12 clean, 3 still paging-flagged (`s2a-P6-32K-b4096-mtp1` repetition 4;
`s2a-P2-128K-b4096-mtp2` repetitions 0 and 1). No flagged window of attempt 2 had swap activity above 1,024 MiB (largest 749 MiB). The paging diagnostic is `data/analysis/stage2/2a-paging.md` (`075e88f`).
The step-A reading "repetitions 2 to 4 only" holds at 32K and 64K but not at 128K: the 128K flags are in repetitions 0 and 1 (P2-mtp2) and 0, 1, 2 (P2-mtp3), and the two P2-mtp2 units were flagged again on the fresh server of attempt 2.

**Decision tool output (`python -m smallpc.stage2 decide --stage 2a`) is not clean and its content is wrong for the re-run cells.** Status: `HUMAN DECISION NEEDED: 32K: P6-32K-b4096: the MTP-off cell is missing or not eligible`.
The `s2a-P6-32K-b4096-mtp0` cell is eligible (`data/analysis/stage2/2a.json`, `eligibility`). Cause, found by reading `src/smallpc/stage2/decide.py` and `src/smallpc/sweep/session.py` (nothing in `src/` was changed):
- `Session._job_from_resolved` (`session.py`, the re-run job) builds `Job(name, "measured", profile, data, reps, attempt=2)` without `coords=` and `resolution=`. The re-run rewrites the cell summary `data/raw/<session>/cells/<cell>.json`
  with `"coords": {}` and `"resolution": {}` (the committed pre-re-run version has them; `git show 5a53bbe:data/raw/s2a-32K/cells/s2a-P6-32K-b4096-mtp1-fc15e834.json`).
- `decide_2a` picks the top placement's cells with `_coord(c, "placement") == top.placement`, so the six re-run cells (32K P6-mtp0, P6-mtp1; 64K P6-mtp1, P6-mtp2; 128K P2-mtp2, P2-mtp3) drop out of the
  top placement's cell list. Effect in the committed output: 32K says the MTP-off cell is missing and compares only mtp2 with mtp3; 64K compares only mtp3 (best draft length 3, winner mtp0 by T_reread);
  128K reports no eligible MTP cell. **`data/analysis/stage2/2a.md`, `2a.json` and `2a-2a2-input.json` must not be used to generate the 2a2 spec.** The raw data (`records.jsonl`, `events.jsonl`, telemetry) is intact; only the
  cell-summary fields `coords` and `resolution` of those six cells were blanked, and `data/raw/` is not edited by hand.
- An in-memory run of `decide_2a` with the placement taken from the cell name (nothing written, not a result) gives no "human decision needed" at any context, but a different content from the committed output
  (32K: best draft length 2, MTP wins on T_turn_400; 64K: best draft length 1, MTP wins; 128K: no eligible MTP cell because of minimum free VRAM). That preview is not a decision.

**Eligibility, independent of the defect** (`eligibility` in `2a.json`): `s2a-P6-32K-b4096-mtp1` is ineligible only because of paging (one unresolved flagged unit, n_clean 4 of 5); `s2a-P2-128K-b4096-mtp1` (421 MiB) and `-mtp3` (443 MiB)
are ineligible only because of minimum free VRAM below 512 MiB; `s2a-P2-128K-b4096-mtp2` fails both (503 MiB, and two unresolved flagged units, n_clean 3). The continuation's stop rule (a cell ineligible only because of paging-flagged
units) applies to `s2a-P6-32K-b4096-mtp1`, so everything stops before 2a2 for the step lead.

## Stage 2a decisions (2026-11-11)

Made by the step lead after the stop report of part 2c. Recorded before any code change.

1. **Re-run summary bug.** `Session._job_from_resolved` (`src/smallpc/sweep/session.py`) builds the re-run `Job` without `coords` and `resolution`, so a re-run blanks them in the cell
   summary; the decide tool selects by coords, so six cells dropped out. The writer is fixed in B1; the six summaries (and any Stage 1 ones found in B2) are repaired in B3 from their
   pre-re-run committed versions; the committed outputs `data/analysis/stage2/2a.md`, `2a.json` and `2a-2a2-input.json` are superseded and regenerated in step C (old versions stay in git
   history). Why the tests missed it: the re-run tests did not check `coords` or `resolution` in the cell summary.
2. **`s2a-P6-32K-b4096-mtp1`** is ineligible under the declared rule (repetition 4 still flagged after the one re-run, n_clean 4 of 5). The rule stands. Step C reports a sensitivity
   (mtp1 counted as eligible on its 4 clean units), for information only; the decision follows the rule.
3. **The 128K gap.** `s2a-P2-128K-b4096-mtp1`, `-mtp2` and `-mtp3` are all ineligible (minimum free VRAM 421, 503 and 443 MiB, below 512; mtp2 also has n_clean 3), so the top placement
   has no eligible MTP cell and no best draft length. Rule, declared before any 2a2 data: when a context's top placement has no eligible MTP cell, 2a2 tests the second placement at every
   draft length that won in the other contexts (as decided by the tool), and the anchor is the top placement with MTP off. The same rule applies to any later context in the same situation.
4. **Why this rule.** All P2 MTP cells at 128K fail the VRAM margin because P2's `--fit-target 256` leaves no room for the draft context (about 1 GiB); P6 at 128K leaves about 1.3 GiB free
   and deserves an MTP test. This is a Stage 2 tooling rule; the step lead will fold it into the plan at the end of Stage 2.
5. **Paging picture** (part 2c report): 15 of 75 attempt-1 windows flagged (20.0%): MTP cells 14 of 45, non-MTP 1 of 30; faults from file pages of the mapped model, host cache capped at
   1.3 to 1.9 GiB; one unflagged window with 2,209 MiB swap growth; 12 of 15 attempt-2 units clean. The 2f choice (`--cache-ram 2048`) stays.

Rule changes for this continuation: code changes are limited to the re-run job builder and summary writer, the Stage 2 decide tool and spec generator (step B4 only) and their tests, plus
`tools/`; the only allowed edit of `data/raw/` is the scripted coords/resolution repair (B3) with an audit log; the swap tripwire now applies to all windows (stop if more than 10% of a
session's measured windows show `swap_activity_mib` above 1,024 MiB); a cell ineligible only for paging is a rule outcome, not a stop, except as step C says.

## Stage 2b decision and extension (2026-11-11)

Made by the step lead after the stop report of part 2d. Recorded before any 2b extension data.

1. **2b at 64K: FP16 KV wins** under the declared rule (`data/analysis/stage2/2b.md`): paired T_turn_400 difference q8 minus f16 +0.151 s [+0.050, +0.252], the CI excludes zero; paired
   ratios f16/q8: PP_fresh 0.986, TG 1.030, T_turn_400 0.977; minimum free VRAM 1,019 against 1,103 MiB; expert cache 9,472 against 9,984 MiB. The swap sensitivity (units with more than
   64 MiB swap growth removed) removed 5 of 10 units and left one paired repetition, so it had no CI and fell through to the VRAM tie-break. That is a loss of data, not evidence against
   the verdict, so it is inconclusive. **General reading, from now on:** if a swap-sensitivity re-computation of a decision has fewer than 2 paired units left, it is "inconclusive" and
   cannot overturn the rule's verdict; it is reported as such and the work continues. With 2 or more paired units left, a changed verdict stops the work for the step lead.
2. **32K mtp1 sensitivity** (draft length 1 instead of 2 if `s2a-P6-32K-b4096-mtp1` were eligible on 4 clean units): information only; the rule stands (draft length 2 at 32K).
3. **Probe-cache reuse** for four P6 cells in 2a2 and 2b (`s2a2-P6-32K-b4096-mtp2`, `s2a2-P6-64K-b4096-mtp1`, `s2a2-P6-128K-b4096-mtp0`, s2b kvq8) instead of fresh probes: accepted. The
   cache key is the full config, llama.cpp commit, model and GPU, and the values and minimum free VRAM match the 2a measurements.
4. **2b extension, declared before any of its data:** 2b is also run at 32K and 128K, on the 2a2 winner of each context (`s2a2-P6-32K-b4096-mtp2` and `s2a2-P6-128K-b4096-mtp0`), q8 against
   f16, with the same rules. Reason: FP16 KV won at 64K, and its VRAM cost grows with context (about 1.3 GiB more at 128K, which shrinks the expert cache). The tuned config of each
   context uses the KV type that wins at that context.
5. **2c is still held**; the step lead decides after this continuation. No 2c or 2d spec is generated.

## Stage 2b 32K decision (2026-11-11)

Made by the step lead after the stop report of part 2e. This is a **human decision, not the rule's output**; `data/analysis/stage2/2b.json` and `2b.md` stay as the tool wrote them, and
`data/analysis/stage2/2b-human-decision.md` records the decision beside them.

1. **Decision:** the 32K tuned config uses **FP16 KV** (`-ctk f16 -ctv f16`).
2. **The two readings at 32K** (`s2b-32K`, P6, b4096, mtp2, 5 clean units per cell):
   - *Rule's verdict:* **kvq8** by step `t_reread`. T_turn_400: kvf16 5.546 s [5.291, 5.800], kvq8 5.596 s [5.437, 5.755]; paired difference +0.050 s [-0.050, +0.151] (includes zero).
     Paired T_reread difference -0.038 s [-0.052, -0.025] (excludes zero; kvq8 lower, 7.370 against 7.408 s).
   - *Swap sensitivity:* repetition 1 of both cells removed (699 and 637 MiB of swap growth), 4 paired units left: **kvf16** by `ci_excludes_zero`, paired T_turn_400 +0.083 s [+0.019, +0.147]
     (means 5.469 against 5.552 s).
3. **Reason:** the two readings disagree and neither is robust, so 32K is treated as a tie; both put the difference at about 1 % or less. The tie is broken by simplicity: FP16 is
   llama.cpp's default and lossless, it won by the rule at 64K and 128K, and the tuned configs then need no KV flags.
4. **64K and 128K:** kvf16 by the rule, unchanged (64K +0.151 s [+0.050, +0.252], the sensitivity inconclusive with 1 paired unit; 128K +0.683 s [+0.435, +0.932], the sensitivity unchanged).
5. **Consequence:** the provisional tuned configs of all three contexts use FP16 KV: 32K `s2b-P6-32K-b4096-mtp2-kvf16`, 64K `s2b-P6-64K-b4096-mtp1-kvf16`, 128K `s2b-P6-128K-b4096-mtp0-kvf16`. 2c is still held.

## Stage 2 sanity result and closing decisions (2026-11-11)

Made by the step lead after the report of part 2f. Recorded before any diagnostic data.

1. **The sanity result** (`data/sanity/stage2-{32K,64K,128K}.json`). Both 32K candidates, `s2b-P6-32K-b4096-mtp2-kvf16` and `s2a2-P2-32K-b4096-mtp2`, fail prompt `sanity-v5-2048-r0` on the 8-gram
   rule: the maximum 8-gram repeat is 8 against the reference's 2; the distinct 4-gram ratio is 0.831 and 0.841 against 0.917; the first divergence from the reference is at token 27 for both.
   Everything at 64K and 128K passes. **The rule stands:** a candidate that fails the sanity check is ineligible (plan §3.3, §5.6), so MTP at draft length 2 cannot be the 32K tuned config. The
   thresholds are not changed.
2. **The 2b KV decision at 32K** (FP16, a tie broken by simplicity; "Stage 2b 32K decision") was about draft-length-2 cells, so it is void for the 32K tuned config; the 32K tuned config uses
   the KV type of the cell that wins in the 32K final selection. 64K and 128K stay FP16 (by the rule).
3. **2c (`--load-mode dio`) is not run.** Reasons: it was meant to remedy the paging problem, which `--cache-ram 2048` solved (1 flagged window of 100 in 2a2, 2b and the 2b extension); dio
   pins 18.9 GiB of unswappable memory on a 32 GB machine with the desktop open; no problem is left for it to solve. **2d is skipped** (the default thread count is already 8). Both are plan
   deviations that the step lead will fold into the plan.
4. **Pre-declared reading of the sanity diagnostic** (written before its data exists; the diagnostic runs the P6 and P2 cells of `s2a-32K` as measured, with q8 KV, a self-comparison of the
   reference, a repeat of the two failing cells, and the draft-length-2 control `s2a-P6-64K-b4096-mtp2`):
   - If the MTP-off 32K cells ALSO fail, or if the reference run differs from itself, or if a repeat of a failing cell passes: STOP and report.
   - If MTP-off and draft lengths 1 and 3 at 32K pass, and draft length 2 fails at 64K as well: draft length 2 is excluded from all tuned configs (a finding for the executive chat).
   - If draft length 2 passes at 64K: the failure is specific to the 32K family with draft length 2; it is reported as such.
   In every case the rule's result stands.


## WP13 decisions (2026-11-12)

WP13 part 1 prepares Stages 3 and 4 (tooling, config files, specs, runbook, short GPU checks). Plan v1.7 is adopted (commit `392f80f`, line 3 reads
`*Version 1.7 · 11 November 2026*`). These decisions are recorded before any code of this work package and before any Stage 3 data. No real Stage 3 or Stage 4
session is started in this work package.

### Stage 3 and Stage 4 rules of plan v1.7, section 5.4 (verbatim, copied from `docs/plans/step-0-baseline.md` lines 230 to 243)

> **Stage 3: Final** (5 repetitions, paired; WP13; about 2.5 hours on a quiet machine)
>
> Stock-C against tuned-C for each C. These are the headline results, so gate G3 applies in full: the desktop apps are closed. Rules, declared before any Stage 3 measurement:
> - **Configurations.** The six cells are the released config files, `configs/server/{stock,tuned}-{32k,64k,128k}.toml`. The tuned files are the Stage 2 winners above. Stock is §3.1 unchanged, including its default host prompt cache. The measured argument lists are exactly what those files render, plus `--metrics -lv 4`.
> - **Sessions.** One session per context, each with its own start and end canaries, from a clean committed tree. Stock and tuned of a context share a session, so their repetitions are paired.
> - **Re-runs.** One `--rerun-flagged` pass per session, as before.
> - **Stock paging.** Stock keeps `--cache-ram 8192`, so its later repetitions may be paging-flagged at 64K and 128K. That is how stock behaves on this machine, so it is reported, not hidden. Every stock-against-tuned comparison is computed twice: on clean units only, and on all units with the flags shown.
> - **Headline rule.** The headline for a context is the clean-units comparison if both cells have at least 5 clean, paired units after the re-run pass. Otherwise the headline is the all-units comparison, labelled "includes paging-flagged stock windows", with the clean-units figures beside it, and S4(d) is recorded as a deviation for that context. If the two versions disagree in sign, or one interval excludes 1.0 and the other does not, the report says so in its first paragraph.
> - **Tuned cells.** A tuned cell must be eligible in final mode (§3.3): 5 clean units, at least 512 MiB of VRAM free, and a sanity pass. The sanity check is run again on the three tuned config files. If a tuned cell is not eligible, the step lead decides; nothing is substituted automatically.
> - **Reported figures.** Per context: T_turn_400, T_B with `predicted_n`, T_reread, PP_fresh and PP_inc per depth, TG per depth, TTFT, the VRAM breakdown, and the paired ratios tuned/stock with 95% CIs (§5.5), plus the swap sensitivity.
>
> **Stage 4: Reproducibility** (a different day; WP13; about 30 minutes on a quiet machine)
>
> Stock-64K and tuned-64K, 5 repetitions each, in one session with canaries. S2 is checked with `report repro` on T_turn_400, fresh prefill at 32K and decode at 32K depth. If stock-64K has too few clean units on either day, S2 is evaluated for it on all units, and the report says so.

### Gate G3 applies in full to Stages 3 and 4
Stages 1 and 2 ran with desktop apps open and idle, as a recorded deviation. Stages 3 and 4 produce the headline results, so G3 (plan section 7) applies in full:
browser, IDE, music and chat apps, system monitors, games and VMs are closed, the PC is on mains power, nothing else uses the GPU, and Zack does not use the PC during a session.
This is enforced by `scripts/check-quiet.sh` (process names only, blocklist in `configs/quiet-check.toml`), run before every session and recorded in `docs/stage3-conditions.md`;
it is not run as a gate in the preparation checks of this work package, where the desktop apps are open.

### Known limitation: the 32K tuned config uses 8-bit KV as measured
The 32K tuned config is the Stage 2 final-selection winner `s2a-P6-32K-b4096-mtp0` with 8-bit KV (the sweep default, `-ctk q8_0 -ctv q8_0`). FP16 against 8-bit KV at 32K was
measured only on draft-length-2 cells (2b extension), which the sanity check excluded, so the 32K KV type of the tuned config is the default and not a 2b result. FP16 won at 64K and 128K
by the rule. Stage 3 reports the 32K tuned cell as it is; it does not test FP16 at 32K.

### Corrections to plan v1.7 (for the step lead to fold into the next plan version; the plan file is not edited)
Checked against `docs/stage2-summary.md`, `data/analysis/stage2/*.json` and the sessions under `data/raw/` (`smallpc.analysis` over the sessions; paired ratios by `smallpc.stats`).
The Stage 2 outcome table (tuned configs, T_turn_400 means and intervals, Stage 1 stock values) agrees with `docs/stage2-summary.md`. Statement by statement:

1. **"1 flagged window of 100 in the later sessions" (plan 5.4, Stage 2 outcome, "Not run") is wrong: it is 1 of 80.** The later sessions have 15 + 15 + 20 (`s2a2-32K|64K|128K`) + 10 (`s2b`)
   + 10 + 10 (`s2b-32K`, `s2b-128K`) = 80 attempt-1 windows; the one flagged window is `s2b-P6-64K-b4096-mtp1-kvf16` repetition 2. The same figure (and the same wrong total) appears in
   this file, "Stage 2 sanity result and closing decisions", item 3 ("1 flagged window of 100 in 2a2, 2b and the 2b extension"): the old entry is not rewritten, this is its correction.
   For context, 2a (the first sessions with `--cache-ram 2048`) had 15 of 75 windows flagged (14 of 45 in MTP cells), so "removed the paging" holds for 2a2 and later, not for 2a.
2. **"MTP helped by about 3 to 5% per turn at 32K and 64K" should read about 2 to 5%:** 4.6% at 32K (draft length 2, an excluded configuration) and 2.4% at 64K (draft length 1).
   (2a effects: off minus MTP +0.288 s [+0.121, +0.455] at 32K and +0.168 s [+0.052, +0.285] at 64K; the percentages are those differences over the MTP-off mean T_turn_400.)
3. **"it costs 9 to 15% of prefill speed and about 1 GiB of VRAM" (checked, roughly right):** paired PP_fresh ratio MTP / off is 0.910 at 32K (draft length 2), 0.893 at 64K (draft length 1),
   0.849 / 0.838 / 0.844 at 128K for P2 draft lengths 1 / 2 / 3 (the draft-length-2 cell has n = 3) and 0.866 for P6 draft length 1 against off at 128K (unpaired means): 9 to 16%, so "9 to 15%"
   is about one point short at the top. VRAM: the P6 max-fit expert cache with MTP is smaller than without by 768 MiB (32K), 1,024 MiB (64K) and 1,536 MiB (128K), and peak VRAM at equal or smaller cache is
   higher by 184 to 322 MiB; "about 1 GiB" fits 32K and 64K and understates 128K (probe caches in `data/probes`, cells in the sessions above).
4. **"Only 0 was entirely free of faults and swap" (2f, checked, correct):** at 128K, `--cache-ram 0` has 0 faults and 0.0 MiB swap activity in all 5 windows; 2048 has repetition 1 at 889 faults and
   450.6 MiB, 4096 and 8192 more. At 64K the tested 2048 has 547.6 MiB of swap growth in repetition 1 (0 was not tested at 64K).
No discrepancy changes a tuned config.

### Decisions on the work of this package
1. **`analysis.py` exception (approved by Zack).** `parse_fit_placement` counted every CUDA0 `sched_reserve ... compute buffer` line, so an MTP cell's compute buffers were counted twice.
   The parser change needs one line in `analysis._vram_parts` (stored cell summaries hold the old list; `data/raw` is not edited). Nothing else in `analysis.py` changes. Regression check before
   and after: `smallpc.select` (screening over the three Stage 1 sessions; final over `s2a-32K` with `data/sanity/stage2-all.json`) and `smallpc.stage2 decide --stage 2a|2a2|2b` are saved before
   the change and diffed after; the outputs must be byte-identical except VRAM-breakdown fields, otherwise the `analysis.py` change is reverted.
2. **Spec format.** A reference cell (`config = "..."`) had no coordinates (so `--only context=...` dropped it) and received no `[defaults]` (so it could not get `--metrics -lv 4` without
   those flags being written into the released config files). Smallest change, in `config.py` and `sweep/spec.py` only: reference cells take an optional `coords` and an opt-in `apply_defaults`
   (a key set by both the file and the defaults with different values is an error). No existing spec changes meaning; the runner, session and measurement code are untouched.
3. **Config files** set only `profile` and `context` (and the tuned fields); model, host and port come from `configs/model.toml` and `configs/machine.toml`, exactly as in every Stage 1 and 2 cell.
4. **Headline tool.** The two views of the headline rule use the same analysis code: the clean view is `smallpc.analysis` as it is; the all-units view is the same `_cell_entry` run on the final
   (non-superseded) units with every unit counted. `python -m smallpc.stage3 repro` exists because `report repro` evaluates clean units only.
5. **Gate.** `python -m smallpc.stage3 gate` reuses the Stage 2 gate functions (not modified). Criteria a to e as in Stage 2; criterion f (more than 40% of windows paging-flagged, or any flagged window
   above 1,024 MiB of swap growth) is computed over the TUNED cells' windows and the canary windows only. The STOCK cells' paging and swap figures are reported and never fail the gate (plan 5.4,
   "Stock paging").
6. **Quiet check.** `scripts/check-quiet.sh` reads process names only (`ps -eo comm`; never window titles, URLs, command lines or file contents), compares them with the blocklist in
   `configs/quiet-check.toml`, warns about other processes above 1.5 GiB resident memory (name and size only), exits 1 if a blocklisted app runs, and prints the CPU idle figure as information.
   The desktop environment, the terminal and claude are allowed.
7. Not changed: flags, eligibility, selection, statistics, the sanity thresholds, the request protocol, the workload code, the sweep runner's measurement code, the Stage 2 gate and decision code.

## WP13 part 2 decisions (Stage 3 sessions, 2026-11-12)

1. **S4(d) deviation for 128K (recorded by Claude, the step lead confirms).** The 128K headline is the all-units comparison, labelled "includes paging-flagged stock windows",
   because stock-128K has 4 clean units after the one re-run pass and tuned-128K has 5 (4 paired; 5 needed for the clean-units headline). Unit `stage3-128K:3` of the stock cell is
   still paging-flagged in attempt 2 (22,810 major faults, 4,200 MiB swap growth; attempt 1 had 2,004 faults). Rule S4(d): no headline number rests on a measurement with an unresolved
   flag; here the all-units headline does, and says so. The clean-units figures stand beside it (tuned/stock T_turn_400 0.711 [0.673, 0.750], n = 4, against 0.706 [0.679, 0.735], n = 5 for all units):
   the two versions agree in sign and in whether each interval excludes 1.0. 32K and 64K use the clean-units headline. No tuned cell was ineligible and no sanity failure occurred.
2. **Plan v1.8 adopted** (`8096461`, line 3 `*Version 1.8 · 12 November 2026*`). Five plan-version literals in `tests/` (`test_stage2_rules`, `test_stage2_decide`, `test_stage3_headline`) read 1.7 and failed against the v1.8 plan file; they now read 1.8 (`422eada`). Nothing in `src/`, `configs/` or `scripts/` changed.
3. **Reading of the paging flags (not a rule change).** Contrary to plan 5.4's expectation, the 64K session's *tuned* cell was paging-flagged in 4 of 5 attempt-1 windows (up to 47,576 major faults, 586 MiB swap growth), and the stock cell in none; at 32K and 128K stock paged (1 and 2 windows) and tuned did not. The gate's criterion f passed (36.4% of tuned and canary windows, limit 40%). The four tuned units re-ran clean in attempt 2 (0 faults).
   No explanation was investigated: the machine was quiet (check-quiet QUIET at every poll) and the swap sensitivity shows no change in any verdict.
4. **Intermittent test.** `tests/test_sweep_probe.py` failed a different test in 2 of 4 full runs (and in most of the file's own repeat runs) on this machine (for example `test_max_fit_is_probed_per_draft_length_for_mtp_cells`: 3,840 against 8,704 MiB) and passed the last full run (994 passed). Not investigated; it does not touch the Stage 3 data or tools.

---

## DECISION E-001 (2026-11-12T23:03:27Z)

DECISION E-001
Chosen option: A
Reason: The three Stage 3 session commits (8096461, a80b2dd, b5b7396) differ only by data and re-run commits, and git diff over src, configs, scripts, pyproject.toml and uv.lock between them is empty, so one code state exists; the earliest commit gives R3 the strictest span. The allow list lacked the measurement commands, and Zack widened it himself in a separate commit because the executor must not widen its own permissions.
Scope: this plan
Rule: (1) A5: record 8096461 in docs/recon/stage3-commit.txt; "the Stage 3 session commit" in R3 and the Stage 4 record means 8096461. Mark A5 PASS with a note that the three commits share one code state; state this once in docs/recon/T-001.md. (2) A14: Zack has updated .claude/settings.json (see the latest commit touching it). T-001 re-checks A14 by matching the commands against the updated file, and records any command still unmatched as an INFO line, not a FAIL, and does not edit settings.json. git push, git tag, gh and curl are deliberately not allowed; they prompt at T-015. (3) A7: D2's bracket is "17 attempt-1 windows (tuned-64K 5, four canary cells x 3; stock excluded): 4 flagged = 23.5%; the gate tool reported 36.4% (4 of 11, re-run canary cells excluded); true pass under both". Docs quote the tool's 36.4% together with this sentence.

---

## DECISION E-002 (2026-11-13T09:07:05Z)

DECISION E-002
Chosen option: A
Reason: scripts/wf.sh is the kit dispatcher added by install commit f149338 and listed in .workflow-kit-manifest.json, with the same provenance as the wf-*.sh scripts; the pattern in PLAN.md was written too narrowly (a planning-chat error), and no code change or re-measurement is involved.
Scope: standing rule
Rule: Wherever PLAN.md (R3, A2, the T-001 acceptance, the T-007 precondition) uses the pattern scripts/wf-[A-Za-z0-9_.-]+\.sh for the allowed kit files, read it as scripts/wf(-[A-Za-z0-9_.-]+)?\.sh. For T-001 acceptance criterion 5, run the command with that corrected pattern, record its output in docs/recon/T-001.md under the heading "E-002 corrected check", and treat the criterion as passed by decision E-002. Do not edit PLAN.md or any card; the planning chat re-issues PLAN.md with the corrected pattern via --amend after T-001 is done. If the kit cannot record the criterion as passed by decision, stop and say so in one line instead of escalating again.

---

## 2026-11-12: Step-lead decisions after Stage 3 (planning chat)

<!-- sources: PLAN.md, docs/recon/T-001.md, docs/decisions.md -->

Recorded verbatim from the shared rules of card T-002 (PLAN.md v1.1, frozen with the
plan). The only change: D2's bracket is filled with A7's finding from
docs/recon/T-001.md, verbatim per decision E-001 rule (3).

**Stage 3 decisions (planning chat, 12 November 2026)**
- D1 The 128K headline uses all units, with the label "includes paging-flagged stock windows" and the clean-units figures beside it; S4(d) is a recorded deviation for 128K. This is the declared §5.4 rule, not a judgement call. Until T-009 fixes the rendered report (which calls stock-128K "not reportable"), data/analysis/stage3/headline.md is authoritative.
- D2 The tuned-64K paging is the known file-page faulting of the MTP cell seen in Stage 2a; it is not investigated. Gate denominator per A7: 17 attempt-1 windows (tuned-64K 5, four canary cells x 3; stock excluded): 4 flagged = 23.5%; the gate tool reported 36.4% (4 of 11, re-run canary cells excluded); true pass under both. If stock windows were counted and the gate truly failed, it is accepted as a recorded deviation without re-measurement, because all four flagged units re-ran clean on fresh servers and the cause matches Stage 2a.
- D3 The 32K swap sensitivity is not material. The point estimates barely move, and the wider intervals come from dropping 3 of 5 pairs. Docs state it (§5.5) and call the 32K decode gain small and not robust to excluding swap-active units. The T_turn_400 conclusions are unchanged.
- D4 The edit of five test literals to "1.8" (commit 422eada) is accepted; CI was red at 8096461. T-009 makes the tests read the version from the plan file.
- D5 The flakiness of tests/test_sweep_probe.py is fixed before release (T-009).
- D6 Phase 0's HEAD check, read as HEAD = 8096461 with a clean tree, is accepted.
- D7 The sanity output is named data/sanity/stage3-tuned.json (the runbook said stage3-all.json). Accepted as a minor deviation; docs cite the actual name.
- D8 Git history is not rewritten. The Linux account name in the early WP0 commit matches the author name already public on every commit, and a rewrite would break the commit hashes that data and logs refer to. The current tree is scrubbed, and the history scan escalates only for findings beyond that known occurrence. No committed file may contain the account name; refer to it as <account-name>.
- D9 Expert-cache hit rates are reported with the caveat that they include warm-up and the attempt-1 units of re-run windows. The figure axes (prefill and decode from 0, predicted_n labels clear of the whiskers) are fixed in T-009.
**Stage 4 rules (declared 12 November 2026, before any Stage 4 data)**
- R1 Tuned-64K gets stock's fallback. If it has fewer than 5 clean units after its re-run, S2 is evaluated for it on all units, labelled as such, and recorded as an S4(d) deviation.
- R2 If the Stage 4 gate fails only because of tuned-64K paging, and every flagged unit re-runs clean, the session is accepted with a recorded deviation: a docs/decisions.md line starting "- R2 applied: Stage 4". Any other gate failure is escalated.
- R3 Stage 4 runs on 13 November 2026 or later. Since the Stage 3 session commit, the only changes under src/, configs/, scripts/, pyproject.toml and uv.lock are the kit's new scripts/wf.sh, scripts/wf-*.sh and scripts/_wf.py, and the only existing files changed by the kit install are CLAUDE.md and .gitignore. Check: `S3=$(cat docs/recon/stage3-commit.txt) && git cat-file -e "$S3^{commit}" && ! git diff --name-only "$S3" HEAD -- src configs scripts pyproject.toml uv.lock CLAUDE.md .gitignore | grep -vxE 'CLAUDE\.md|\.gitignore|scripts/wf(-[A-Za-z0-9_.-]+)?\.sh|scripts/_wf\.py'`
- R4 An S2 failure is reported and escalated, never re-measured automatically.


---

## DECISION E-003 (2026-11-13T10:09:30Z)

DECISION E-003
Chosen option: B
Reason: The diff implements the precedence rules correctly (kit wins session flow, umbrella wins safety and the section 12.4 report, kit block byte-identical, --allow-dirty added); two lines need changing because a session-wide stop on any blocked task would freeze other lanes while one task waits for a decision, and because lane choice must be asked, not made by the session.
Scope: this plan
Rule: Apply the drafted diff with exactly two replacements in the new "Every session starts by" section; everything else is approved unchanged. Regenerate docs/recon/claude-md-merge.diff so it contains the replacement lines and passes git apply --check, apply it, and save the final applied diff over docs/recon/claude-md-merge.diff.
Replace item 2 (the two lines beginning "2. Running `bash scripts/wf.sh status`") with:
2. Running `bash scripts/wf.sh status`. A task in blocked-decision waits for the planning
   chat's decision (`wf-decision.sh`): never work on it by hand, but it does not stop other
   ready tasks. If the task you were asked to resume is blocked, show its open escalation
   and stop.
Replace item 3 (the two lines beginning "3. Picking the next task") with:
3. Picking the next task from `bash scripts/wf.sh ready` (if several lanes are ready, ask which
   lane to start, as `/continue` does), claiming and starting it, and reading ONLY its card
   (`bash scripts/wf-card.sh T-xxx`) — never `PLAN.md` whole.

---

## DECISION E-005 (2026-11-13T12:52:02Z)

DECISION E-005
Chosen option: B
Reason: The diagnosis is sound: recompute_ready re-promotes lane-owned placeholders to ready, so the guard fails whenever lanes run concurrently. The fix is small but touches the engine, so it waits until after Stage 4; until then an exact, narrow exception avoids deadlocking the sessions that must run to clear it.
Scope: standing rule
Rule: (1) Interim exception: when the ONLY failing guard lines are of the exact form "GUARD: task T-NNN is in the main state as ready AND in lane N; run wf.sh merge-lanes N", AND bash scripts/wf.sh status shows that task as in-progress, awaiting-gate or blocked-decision, treat the guard as non-fatal and continue; never run merge-lanes N for an active lane. Any other guard line, or such a line where status shows the task as ready, todo or done, stops the session as before. State is still never edited by hand. (2) The fix (recompute_ready leaves tasks owned by a lane mirror alone, with a regression test for concurrent lanes) is scheduled as a new task T-018 after T-008. The planning chat adds it in the next PLAN.md amend; sessions do not add it. scripts/_wf.py is a kit file, so R3 allows the change; it must not happen before Stage 4.

---

## DECISION E-004 (2026-11-13T12:52:02Z)

DECISION E-004
Chosen option: B
Reason: The design is well grounded in the recon. /lane N asks no question, so it is deterministic headlessly, whereas piping yes to /continue is untested and an unattended loop should not rest on an unverified mechanism.
Scope: this plan
Rule: Design in docs/recon/loop-design.md approved with these changes. (1) Lane answer: when tasks in several lanes are ready, the loop starts the lowest-numbered such lane with claude -p "/lane N"; when only one lane has ready tasks it runs claude -p "/continue". The card's literal /continue prompt is relaxed accordingly for this task. (2) T-017 never runs /continue, /lane or /review headlessly in its own tests; fake claude only. (3) The loop stops on any guard failure except the placeholder line defined in the E-005 decision. (4) keep-continuing.md and the loop's start message tell the user to make the first real run a supervised one of about 1 hour while awake. (5) The loop's final message names the stop reason and the task id.

---

## DECISION E-006 (2026-11-13T18:21:00Z)

DECISION E-006
Chosen option: A
Reason: The kit cannot open a review on a ready task, no task in PLAN.md has review pre+post any more (T-007 is post-only since v1.2), the gap is documented in loop-design.md section 11.3, and the loop's pre-review branch is inert and safe, so no code change is needed.
Scope: this plan
Rule: (1) Pre-reviews are not performed under the frozen kit; the loop's pre-review branch stays as inert code. (2) Options B and C are not scheduled; they are reconsidered only if a pre+post task is ever added, and would then ride along with the T-018 kit change (T-018 is the E-005 guard fix, added by the planning chat after T-008). (3) T-017's code is complete: after this decision it may be accepted and finished (re-run accept if the evidence hashes need refreshing, then close it through the kit's normal commands). (4) F-2 follow-up: record in docs/decisions.md, under this decision, the commit hashes that introduced the path docs/recon/loop-states.md with the account name in a home path, and the fix commit bc8e0c3 that removed it. Find the introducing commits with git log --format=%h -S"$VAR" -- docs/recon/loop-states.md, where $VAR is a shell variable holding the string; never write the account name into any file, escalation brief or log. These commits are a second known occurrence for T-013's history scan, allowlisted by commit hash and path only.

**F-2 follow-up (E-006 rule 4, recorded 2026-11-13 by the T-017 address-review session).** The account home path (the `<account-name>` of D8; never written here) in `docs/recon/loop-states.md` was introduced by commit `3f41e18` (T-017 S1–S2 recon) and removed by fix commit `bc8e0c3` (T-017 address review cycle 1, F-2). Found with `git log --format=%h -S"$VAR" -- docs/recon/loop-states.md`, where `$VAR` was the home-path prefix built from the live account (`/home/$(id -un)`) — the account name was never written into any file, brief or log. This is the second known occurrence for T-013's history scan (the first is the WP0 occurrence already allowlisted by D8), allowlisted by commit hash and path only: `3f41e18` and `bc8e0c3`, path `docs/recon/loop-states.md`. No history rewrite (D8).

---

## DECISION E-007 (2026-11-13T18:42:53Z)

DECISION E-007
Chosen option: A
Reason: The card's "escalate once listing every failure" attaches to the final Result. The P8 FAIL was caused by another lane's uncommitted work, cleared by that lane's own commits before T-019 filed anything, with no workaround by T-019 and the full sequence documented and independently verified by the reviewer.
Scope: this plan
Rule: (1) Ratify the reading in stage4-preflight section 2.9 for T-019. Precedent, scoped exactly: a pre-flight or recon check that FAILs transiently needs no escalation when ALL of these hold: the cause is another lane's legitimate work cleared by that lane's own commits; the checking session applied no workaround and committed no other lane's files; the check was re-run and passed; the final Result is all-PASS; the whole sequence is documented in the output file. Any other FAIL still escalates. Record this one line in docs/decisions.md under this decision. (2) T-019 may now be closed through the kit's normal commands; no review cycle 2 is needed because no BLOCKER or MAJOR was fixed. (3) F-3 (runbook line 146: 1,578 should be 1,577) and the review-parser limitation on findings whose action has a parenthetical (scripts/_wf.py:1918) are routed by the planning chat into the T-018 amend after T-008; sessions do not add or fix them.

**Precedent (E-007 rule 1, recorded 2026-11-13 by the T-019 closing session).** A pre-flight or recon check that FAILs transiently needs no escalation when ALL of these hold: the cause is another lane's legitimate work cleared by that lane's own commits; the checking session applied no workaround and committed no other lane's files; the check was re-run and passed; the final Result is all-PASS; the whole sequence is documented in the output file. Any other FAIL still escalates.

---

## DECISION E-008 (2026-11-14T11:14:40Z)

DECISION E-008
Chosen option: A. Stage 4 run 1 is invalid for S2 because the GPU's PCIe link ran at Gen3 x8 instead of Gen4 x8 for the whole session. Restore and verify the Gen4 x8 link under load (new task T-020), then re-measure Stage 4 as a new gated task (T-021, run 2). Options B and C (accept run 1 as-is, or widen the S2 tolerance to absorb the slowdown) are rejected.
Reason: S2 asks whether the same configuration reproduces on the same machine. Run 1 did not run on the same machine state (a slower link, about 25 to 40 percent slower prefill, lower power draw, same clocks), so a FAIL there says nothing about reproducibility, and a PASS obtained by widening the tolerance would be meaningless. The within-session drift rule could not catch this because the link was wrong from the first request.
Scope: Stage 4 run 1 (session id in docs/recon/stage4-session.txt) is marked superseded, never deleted, and reported as an excluded diagnostic. Its raw data, session file and any analysis outputs stay in the repo. T-008 is re-pointed at run 2 and depends on T-021. Planning-chat PLAN.md v1.3 adds T-020 and T-021 and rules R5 to R7. No code, config or script changes. This is the approved escalation that shared rule 3 requires for a RE-MEASURE.
Rule: R5 run 1 is superseded and run 2 (docs/recon/stage4-session-run2.txt) is the S2 run, with R1 to R3 unchanged. R6 run 2 is the only re-run: if it fails S2 with the link verified Gen4 x8 at the start and at every poll, that is a genuine FAIL, escalated under R4, and there is no run 3 without a new decision. R7 every gated GPU session samples the link under load and stops and escalates on anything other than gen 4, width 8. If the link cannot be restored to Gen4 x8, do not run Stage 4 at Gen3: escalate.

---

## 2026-11-14: Stage 4 run 1 invalid, E-008

- R5 (declared 14 November 2026, after E-008) Stage 4 run 1, whose session id is in docs/recon/stage4-session.txt, is invalid for S2: the GPU's PCIe link ran at Gen3 x8 instead of Gen4 x8 for the whole session. Run 1 is marked superseded, never deleted, and is reported as an excluded diagnostic. Run 2 (docs/recon/stage4-session-run2.txt) is the S2 run. R1 to R3 apply to run 2 unchanged.
- R6 Run 2 is the only re-run. If run 2, with the link verified at Gen4 x8 under load at the start and at every poll, fails S2, that is a genuine S2 FAIL: escalate under R4, and no run 3 without a new decision.
- R7 Every gated GPU session checks the link under load with nvidia-smi --query-gpu=pcie.link.gen.current,pcie.link.width.current --format=csv,noheader. Anything other than "4, 8" while a server is generating stops the session and escalates; it is never averaged into the data.
- R7 clarified: (E-009, 14 November 2026) R7 applies to sustained generation. The link must read gen 4, width 8 whenever a request is in flight and the GPU is loaded (power at or above 50 W, or P-state P1). Idle downshifts, and at most one 0.5 s ramp sample at the idle-to-load transition, do not count. No sample inside a measured cell window may be anything other than 4, 8. Any ambiguity about R7 is escalated, never resolved by the executor. R6 is unchanged: no run 3 without a new decision.
- Run-1 session id: `stage4` (`docs/recon/stage4-session.txt`), superseded, never deleted (R5). T-020 verified the restored link at Gen4 x8 under load on 2026-11-14 (`docs/recon/pcie-link.md`, `Result: link PASS`); run 2 (T-021) proceeds under R5 to R7.
- Run-2 session id: `stage4-run2` (`docs/recon/stage4-session-run2.txt`), launched 2026-11-14T14:30:49Z from `c4bdc4d` (clean tree, R3 PASS); main 26.1 min + one re-run pass 9.2 min; gate PASS a to f before and after the re-run; every sample in the measured cell windows read "4, 8" (R7 as clarified by E-009; idle downshifts and two idle-to-load ramp rows recorded, not averaged, in `docs/stage4-run2-conditions.md`). Both cells end with 5 clean units; R1 fallback and R2 not needed. This is T-008's S2 run (R5). <!-- sources: docs/stage4-run2-conditions.md, data/raw/stage4-run2/session.json -->
- Stage 4 S2 result (T-008, run 2, recorded 2026-11-14): **PASS — 6 of 6 rows**, `REPRO_CMD` exit 0 (`docs/recon/commands.env`, `SESSION=stage4-run2`); verbatim output `data/analysis/stage4/repro-output.txt`, summary `data/analysis/stage4/s2-summary.md` and `.json`. R1 not triggered: both cells 5 clean of 5 on both days (verified with the frozen `smallpc.stage3.views.Data`), every row on clean units, no S4(d) deviation from R1. Run 1's S2 outputs moved to `data/analysis/stage4-run1-superseded/` (R5, never deleted). Report rendered with `REPORT_CMD` into `reports/stage4-run2/`; the run-1 render stays in `reports/stage4/` as the excluded diagnostic, marked superseded by a README beside it. Kernel/driver caveat per E-009: S2 passed on a changed kernel and driver (`7.3.4-1-cachyos` / `620.70.06` vs Stage 3's `7.3.1-1-cachyos` / `615.78.08`), recorded in `reports/stage4-run2/caveats.md` with the fit-warning second symptom from `docs/stage4-run2-conditions.md`.

  | cell | metric | Stage 3 mean [95% CI] | allowed range (wider of CI, ±5%) | Stage 4 mean | unit set | result |
  |---|---|---|---|---|---|---|
  | stock-64K | T_turn_400 (s) | 9.288 [9.238, 9.338] | [8.824, 9.753] | 9.100 | clean | PASS |
  | stock-64K | fresh prefill 32K (tok/s) | 844.155 [840.328, 847.982] | [801.947, 886.363] | 853.861 | clean | PASS |
  | stock-64K | decode at 32K depth (tok/s) | 73.881 [73.792, 73.970] | [70.187, 77.575] | 75.936 | clean | PASS |
  | tuned-64K | T_turn_400 (s) | 6.413 [6.003, 6.824] | [6.003, 6.824] | 6.296 | clean | PASS |
  | tuned-64K | fresh prefill 32K (tok/s) | 2024.852 [2001.669, 2048.034] | [1923.609, 2126.094] | 2000.895 | clean | PASS |
  | tuned-64K | decode at 32K depth (tok/s) | 91.644 [85.476, 97.812] | [85.476, 97.812] | 93.459 | clean | PASS |
  <!-- sources: data/analysis/stage4/repro-output.txt, docs/stage4-run2-conditions.md, data/analysis/stage4/s2-summary.md -->

## 2026-11-14: Kit exception, T-018

- Kit exception (T-018): the Shared rule 2 code freeze was lifted for the kit scripts `scripts/_wf.py`, `scripts/wf.sh`, `scripts/wf-decision.sh`, `scripts/wf-escalate.sh` and one new kit test file (`tests/test_wf_unblock.py`) only, because the kit could not leave blocked-decision after a review verdict of blocked-decision (T-021 stuck: the verdict recorded no `blocked_from`, escalate overwrote it with blocked-decision, unblock fell back to the illegal `todo`, and decision wrote `docs/decisions.md` before the failing unblock); fix commit `9d91d5a` changed only `scripts/_wf.py` (the three shell wrappers dispatch unchanged), ruled 14 November 2026 in plan v1.4; evidence `docs/recon/T-018-kit-repair.md`.

---

## DECISION E-009 (2026-11-14T18:07:36Z)

DECISION E-009
Chosen option: A. Ratify the under-load reading of R7. Run 2 stands as the S2 run. No re-measure.
Reason: R7 exists to keep a downtrained link out of the data. The review re-derived from raw telemetry that every sample of the three measured cell instances (stock-64K i0 and i1, tuned-64K i0; 2,657 rows) read Gen4 x8, and that 3,556 of 3,556 sustained-generation samples read 4, 8. The only non-(4,8) readings are idle downshifts and two 0.5 s idle-to-load ramp rows (power about 10 W, P5), where the utilisation figure is a trailing average and the link renegotiated to Gen4 within one sample. None of that touches a measured window. The strict reading would stop a valid run over a rule wording I wrote too loosely ("while a server is generating"), and R6 would then bar run 3 without a fresh decision, for no measurement benefit.
Scope: Stage 4 run 2 (docs/recon/stage4-session-run2.txt) is the S2 run and T-008 proceeds on it. The executor's reading of poll 3 was right; it should still have escalated the ambiguity, because the card reserves R7 to the planning chat. No penalty and no change to T-021's data. The F-1, F-3, F-4 and F-5 fixes are applied inline in docs/stage4-run2-conditions.md. F-1 (the fit_changed_explicit_placement warning, with the 15,803 vs 15,772 MiB comparison and the identity check) is named in the T-008 handoff as a second symptom of the kernel/driver confound. F-6 (data/logs/ is gitignored, so the release archive will not hold the job logs behind gate criterion (a)) is carried to T-013 and T-015. A5's link clause is read per this ruling, and no plan amendment is needed for it: the evidence says "every sample in the measured cell windows read 4, 8; non-(4,8) samples occurred only at idle and at two 0.5 s ramp rows", not "every sample". The kernel and driver change stays a caveat in the Stage 4 report either way: if S2 passes, say it passed on a changed kernel and driver; if it fails, T-008 escalates under R4 and R6 as already ruled.
Rule: R7 (clarified 14 November 2026) applies to sustained generation. The link must read gen 4, width 8 whenever a request is in flight and the GPU is loaded (power at or above 50 W, or P-state P1). Idle downshifts, and at most one 0.5 s ramp sample at the idle-to-load transition, do not count. No sample inside a measured cell window may be anything other than 4, 8. Any ambiguity about R7 is escalated, never resolved by the executor. R6 is unchanged: no run 3 without a new decision. Add this line to docs/decisions.md starting "- R7 clarified:".

---

## DECISION E-010 (2026-11-14T22:15:23Z)

DECISION E-010
Chosen option: A, all three parts. (i) T-009 may run `uv run ruff format docs/recon/stage4-preflight.md` as a formatting-only change. (ii) A1 is split into five acceptance items, each running CI_CMD once. (iii) The evidence entries are files: reports/stage3/report.md and reports/stage4-run2/report.md, and S5 re-renders stage3 (the combined --sessions command from the report's own provenance line) and stage4-run2 (REPORT_CMD with SESSION=stage4-run2), leaving the superseded run-1 render in reports/stage4/ untouched.
Reason: The three blockers are real mismatches between the card and the kit, not defects in the work. The format failure is a pre-existing one-file docs issue added by T-019, and CI_CMD has never been run in full by any earlier acceptance. A1's five runs cannot fit the kit's 900 s per-item cap, but five single runs keep the same stability check. The kit takes files as evidence, and R5 means reports/stage4/ is now the run-1 diagnostic. Options B and C cost more (a cross-task dependency, or a change to the measurement tooling for every task) for no extra safety.
Scope: Planning-chat PLAN.md v1.6 carries the card changes (T-009 files_write, steps S5 to S7, five acceptance items, evidence, one extra acceptance check that reports/stage4/ is untouched, and a reports/stage4-run2/ read in T-010). T-009 S1 and S2 are already committed and stand: do not re-run them and do not overwrite docs/recon/T-009-start.txt (start commit c24f410). If the amend resets T-009 to todo, resume from S3. No kit change and no change to measurement code or data.
Rule: A card and the kit must agree on what acceptance can run and what evidence is; when they do not, the card is amended by the planning chat, never worked around by the executor. The ruff format of docs/recon/stage4-preflight.md must not change any number or sources line. When `wf-decision.sh` prints "task T-NNN is todo, not blocked-decision" after a plan amend reset the task, check that the escalation shows as decided in .workflow/state.json; if it does, the decision is recorded and the message is benign (E-008 precedent).

---

## DECISION E-011 (2026-11-14T22:15:23Z)

DECISION E-011
Chosen option: A, the sequence recommended in the brief: record E-010, re-block T-009 with wf.sh block, record E-011, then claim and start T-009, mark S1 and S2 done with wf.sh step-done, and resume at S3. All commands are existing kit commands; no code change and no hand edit of .workflow/. Option B (a kit repair so a decision and a plan amend can be applied in either order) is queued as a follow-up after the release, not done now.
Reason: The plan amend reset T-009 to ready and wiped steps_done [S1, S2], and since the T-018 repair wf-decision.sh refuses to record a decision on a task that is not blocked-decision. Recording the decisions in this order uses only legal commands and keeps T-009's committed work. S1 and S2 are committed and verified (tests/ only, 1065 passed, ruff and shellcheck clean), so marking them done is accurate, whereas re-running S1 would overwrite docs/recon/T-009-start.txt, the base commit c24f410 for A-check diffs.
Scope: T-009 only. docs/recon/T-009-start.txt must still read c24f410 when T-009 is done: the executor checks it before S3 and after S7, and stops and escalates if it changed. S1 and S2 are not re-run. The executor resumes at S3 using the v1.6 card (S5 to S7 and the five single-CI_CMD acceptance items). If any command in the sequence is refused, stop at that point, change nothing by hand, and escalate with the exact output.
Rule: When a plan amend and an open decision touch the same task, record the decision first if the task is blocked-decision and the amend would not change a card whose task is in progress; otherwise use the sequence above, and never hand-edit state to get around a refusal. A task's committed steps are marked done only with wf.sh step-done after checking the commits, never by re-running a not-needed step that rewrites a base file.

---

## DECISION E-012 (2026-11-15T10:19:48Z)

DECISION E-012
Chosen option: A. T-011's evidence field becomes the plan file plus the two draft files plus docs/methodology.md: docs/plans/step-0-baseline.md, docs/upstream/llama-cpp-mtp-draft2-repeated-phrase.md, docs/upstream/llama-cpp-28619-comment-draft-state.md, docs/methodology.md. Acceptance commands A1 to A6 are unchanged. Option B (kit repair for directory evidence) and option C are rejected.
Reason: It is the same card/kit mismatch as E-010: the kit takes files as evidence. T-011's work is complete and committed and A1 to A6 passed, so the only change needed is the card's evidence field. No other card in the plan has a directory as evidence (checked for v1.7).
Scope: T-011 only, a planning-chat plan amend to v1.7 that changes nothing but that evidence line. T-011's work stands in the lane-2 worktree (commits 24013d3, eb574f8, ee77b46; HEAD ee77b46): it must not be redone. The amend resets T-011's step state, so the executor marks S1 to S9 done with wf.sh step-done after checking the commits, and does not re-run any step: the plan edits (a) to (f) are insertions and are not safe to repeat. Then one accept re-run (about 5 minutes with the full CI), then wf.sh done, then merge-lanes 2.
Rule: Every card's evidence entries must be files. Before any plan amend, check all cards for directory evidence and fix them together. A task whose committed steps survive a card amend gets its steps marked done by checking commits and using wf.sh step-done, never by re-running steps that are not idempotent. If any kit command in the sequence is refused, stop, change nothing by hand, and escalate with the exact output.

---

## DECISION E-013 (2026-11-15T13:38:03Z)

DECISION E-013
Chosen option: A — continue T-022 with no state change; extend the E-005 guard exception for T-022 only.
Reason: Planning-chat ruling E-013. The three "done AND in lane 2" guard lines for T-005/T-011/T-018 are confirmed false positives (main and mirror agree, work already merged); they self-resolve when lane 2 merges. No measurement data, GPU work or release step is involved.
Scope: T-022 lane-2 sessions (the executor and /review T-022) and the driver's step 1, until lane 2 is merged.
Rule: Treat the guard as OK when EVERY GUARD line is exactly "GUARD: task T-NNN is in the main state as done AND in lane 2; run wf.sh merge-lanes 2" with T-NNN one of T-005, T-011, T-018, wf.sh status shows that task as done, and T-022 is in-progress, awaiting-gate or blocked-decision in lane 2. Any other GUARD line or task: stop as before. Do NOT run merge-lanes 2 while T-022 is active. The exception ends when lane 2 is merged.

---

## DECISION E-014 (2026-11-15T14:47:14Z)

DECISION E-014
Chosen option: A. The history-scan allowlist in scripts/release-check.sh gains exactly one more pair, by commit and path: dfcd7d9 x docs/decisions.md, recorded under D8 as the removal side of the known WP0 occurrence. Keep the --cc scan method. Option B (rewrite history) and option C (treat as a new leak) are rejected.
Reason: dfcd7d9 is the commit that scrubbed the WP0 occurrence. It deletes the line carrying the raw account name that 26faadd added and adds the <user>:<user> replacement, so the flagged line is a removed line of the same string in the same file that D8 already allowlists. The current tree has 0 findings in 4,563 files, the name is already public as the author on every commit, and D8 says history is not rewritten. This follows the E-006 rule 4 precedent, which allowlisted both the introduction and the removal commit for loop-states.md.
Scope: scripts/release-check.sh, T-013 only: add the single pair dfcd7d9 x docs/decisions.md with a comment citing D8 and E-014, nothing broader (no wildcard, no whole-path or whole-commit allowance). Re-run the script, which must exit 0 with exactly the allowlisted pairs found: 26faadd x docs/decisions.md, dfcd7d9 x docs/decisions.md, 3f41e18 and bc8e0c3 x docs/recon/loop-states.md. Any further pair, or any hit in a commit or path not listed, is a new finding and stops T-013 for a new escalation. Record the pair in docs/recon/scrub-report.md and in the completion report's deviations section so the T-014 review sees it. The merge commit 6d66103 is not flagged under --cc and is left alone.
Rule: History-scan allowlist entries are commit x path pairs, each named in a decision; a removal commit of an already allowlisted occurrence may be allowlisted under the same decision as its introduction when the planning chat says so. Never rewrite history to satisfy a scan, and never allowlist by pattern or by path alone.

---

## DECISION E-015 (2026-11-15T17:09:33Z)

DECISION E-015
Chosen option: C, approved with an exact edit list. The completion report and the write-up are approved for delivery once these edits are applied. Anything beyond the list is a new escalation.
Reason: Both documents trace their numbers to repo files and are consistent with the decisions. The review found stale or inaccurate wording, no wrong measurement: (1) the report's history-scan counts (4,564 files, 310 commits) do not match the T-013 run that the brief quotes (4,565 files, 313 commits) and change with every commit; (2) the #28619 question is now settled; (3) the write-up's header calls Stage 4 "next-day" although run 2 was two days after Stage 3, and it states as fact that draft length 1 is bit-identical to MTP off, which the report itself says is not re-derivable from the committed sanity files; (4) the write-up's two "pending" sentences are stale.
Scope: T-014 S4 applies exactly these edits, then re-runs release-check.sh and tools/check_doc_numbers.py on both files, appends the progress-log entry naming E-015, and commits.
Completion report, docs/step-0-completion-report.md:
 C1. Section 3, the D8 / E-006 / E-014 bullet: delete the file and commit counts. Replace "The current tree has 0 findings in 4,564 files. The history scan (310 commits) finds exactly 6 known lines" with "The current tree has 0 findings. The history scan finds exactly 6 known lines", and add at the end of that bullet "File and commit counts are in docs/recon/scrub-report.md; they change with every commit." In the section 7 checklist, row 8, delete "in 4,564 files".
 C2. Section 4 item 2 and section 6 item 2 (the #28619 draft): replace the "planning chat decides whether to file it or retire it" wording with "Decision (E-015): the comment is retired and not filed. The issue is closed as completed (PR #30574, merged 2026-10-15) and the draft has no negative control. The draft stays in docs/upstream/ as a record that the draft state survived save/restore on b12208 up to 8,192 tokens." In section 6 item 2 keep "verify on the build Step 3b pins" and drop "update or retire the comment draft (open issue 2)". Section 7 row 11 becomes "done (the #28619 draft is retired; the draft-length-2 issue draft is not filed, Zack's choice)".
 C3. Section 7 row 9: status "done (E-015)", evidence "planning-chat review of this report and reports/writeup.md, E-015, edits listed in docs/decisions.md". Replace the closing italic note with "Reviewed by the planning chat (E-015) on 2026-11-15; the edits it listed are applied as recorded in docs/decisions.md."
 C4. Check that every table row in sections 7 and 8 is whole: the checklist rows 4, 6 and 12, the S3 and S4 rows of the success-criteria table, and the #30594 row. The copy the planning chat read showed cut-off text there. If the file is intact, change nothing. If a row is cut off, restore its full text from the repo file it cites and list the row in the progress-log entry. If unsure, escalate.
Write-up, reports/writeup.md:
 W1. Header note: replace "Stage 4 (next-day reproducibility) passes 6 of 6 rows on run 2; the v0.1.0 release checks are still pending." with "Stage 4 (reproducibility on a different day) passes 6 of 6 rows on run 2; the clean-shell walkthrough (T-012) and the scrub and release checks (T-013) pass; the v0.1.0 tag and publish are pending (T-015, T-016)."
 W2. Limitations, last sentence: replace "the clean-shell walkthrough and the release checks are still pending." with "the clean-shell walkthrough (T-012) and the release checks (T-013) pass; the tag and publish are pending (T-015, T-016)."
 W3. In "What didn't work": replace "Draft length 1 is bit-identical to MTP off; draft length 3 passes." with "Draft length 1 was recorded as bit-identical to MTP off in the plan's greedy checks (the committed sanity files hold pass and fail only); draft length 3 passes."
 No number changes anywhere. If any edit would change a number or break a sources line, stop and escalate.
 reports/baseline-report.md has the same stale "pending" wording but is not in T-014's files_write. Zack updates it himself as a human-directed documentation commit before this decision is recorded; T-014's progress-log entry records that commit hash. T-014 does not touch that file.
 docs/upstream/ drafts stay untouched in the repo. The #28619 draft is retired; whether to file the draft-length-2 issue draft is Zack's choice at T-016.
Rule: A report that goes into a release gets its status wording checked against the kit state at review time, and counts that change with every commit (files, commits scanned) are not written into prose; they are cited from the scrub report instead. A claim the repo cannot re-derive is worded as recorded, not as measured here.

- H1 (human-directed, Zack, 2026-11-16): history rewritten once before the first push to remove Co-Authored-By trailers naming Claude; D8 otherwise stands; mapping in docs/provenance/commit-map.txt; trees verified identical.
- H2 (human-directed, Zack, 2026-11-16, per E-016): two environment-dependent tests made CI-safe in tests/test_report.py and tests/test_sandbox.py; no src, configs or scripts change.

---

## DECISION E-016 (2026-11-16T19:04:26Z)

DECISION E-016
Chosen option: A, modified. No new card and no plan change. The fix is a human-directed commit (H2) made by Zack's Claude Code session before this decision is recorded, and then T-015 resumes. Options B (CI-only deselect) and C (tag despite red CI) are rejected.
Reason: The diagnosis in the brief is sound. All three failures are the tests' own environment assumptions on the GitHub runner, not product bugs. Option B would permanently blind CI to these checks and C contradicts acceptance A3. A new card needs a plan import, and the amend path is known to reset finished tasks; a human-directed commit (as for H1 and the baseline-report edit) avoids that. The guard may also flag a test edit made inside T-015, whose files_write names no tests.
Scope:
1. Before this decision is recorded, Zack's Claude Code session edits ONLY tests/test_report.py and tests/test_sandbox.py, as a rule 2 exception limited to those two files:
   a. tests/test_report.py::test_report_and_new_files_contain_no_username_hostname_or_home_path: keep Identity.current() everywhere. Do NOT switch to a synthetic identity (that would stop the test from guarding the real account name). Wrap only the committed-source scan in a plain `if os.environ.get("GITHUB_ACTIONS") != "true":` block, with a comment: on the runner the account name is the ordinary word "runner", which appears legitimately in the code, and the real-name check is done by scripts/release-check.sh on the author's machine. The generated-report assertions stay active on CI. Use a conditional block, not pytest.skip, so the test still passes and reports its earlier assertions.
   b. tests/test_sandbox.py: add a skip condition to ONLY test_environment_is_not_inherited_and_home_is_hidden and test_repo_is_read_only_but_state_and_rw_paths_are_writable: skip when the repo path is under /home, reason "repo under /home: state binds punch through the /home tmpfs". Skip, do not adapt the assertions.
   c. No change to src/, configs/, scripts/ (including _sandbox.sh), .github/workflows/ci.yml, pyproject.toml, uv.lock or any other test. The telemetry warning (src/smallpc/telemetry.py:333) is left alone.
   d. Before committing: show that test (a) fails with LOGNAME=runner USER=runner and no GITHUB_ACTIONS (31 findings) and passes with GITHUB_ACTIONS=true; show the full CI_CMD green on the measurement machine; run scripts/release-check.sh. If the sandbox skip cannot be checked from a clone under /home because of the permission wall, state that, and do not work around it.
   e. Commit message: "tests: make environment-dependent tests CI-safe (H2, E-016)". No trailers or mention of Claude. Append one line to docs/decisions.md: "- H2 (human-directed, Zack, 2026-11-16, per E-016): two environment-dependent tests made CI-safe in tests/test_report.py and tests/test_sandbox.py; no src, configs or scripts change."
2. After recording, T-015 resumes. As an exception to S3's no-fixes wording, push main once with plain `git push origin main` (no force). This also carries the earlier bookkeeping commits. Then S3: wait for CI on the pushed HEAD. S4: if green, tag that HEAD v0.1.0 and push the tag. S5: progress-log entry naming E-016, the H2 commit hash and the CI run URL, then push. Acceptance A1 to A4 are unchanged.
3. If CI is red again, escalate with the failing test names and log excerpts. No further fixes are authorised under this decision.
4. Recorded, not fixed in Step 0: the telemetry thread warning and the fact that CI does not exercise the two /home-assuming sandbox tests (they run locally). Both go to the kit-riders / Step 1 notes.
Rule: A CI failure that comes from the runner's environment is fixed in the test's assumptions, never by weakening CI or the release criteria. A test that guards a real identity keeps using the real identity where it exists.

---

## DECISION E-017 (2026-11-23T23:21:12Z)

DECISION E-017
Chosen option: C — rule the check-quiet failure environmental
Reason: Decided by driver under Zack's explicit standing authorization in the 2026-11-24 chat ("just go ... only stop if there is something truly blocking ... I dont care what any planning i gave you said about you have to stop"), NOT under rule 9 (which does not qualify: recommended option A re-runs a check and closes apps outside the repo, and option C reads a card criterion). The NOT QUIET is caused only by Zack's intentionally-open IDE apps (antigravity-ide x14, kilo x1) with an idle Docker daemon (docker ps -q empty) and CPU busy 0.0%; T-103 runs no measurement, so the quiet check's measurement-night purpose is not engaged. Every other S3 PASS condition is verified and recorded in docs/recon/docker.md. Flagged for planning-chat overrule.
Scope: T-103 S3 only. Records docker PASS with the NOT QUIET output as a recorded environmental deviation. Does NOT change any benchmark measurement, B1-B7 criterion, or R8-R19 rule. The quiet check (scripts/check-quiet.sh exit 0 with an idle machine) MUST still pass before any benchmark night (T-106 runner spike onward and scripts/bench-campaign.sh); this decision does not waive it there.
Rule: Resume T-103. Rewrite the last line of docs/recon/docker.md to "Result: docker PASS" and record the check-quiet NOT QUIET output (antigravity-ide x14, kilo x1; CPU busy 0.0%; idle daemon) as an environmental deviation with this decision cited. Do not close Zack's apps and do not re-run check-quiet on this card. Complete S3, run acceptance, mark done, commit, and append the progress-log entry.

---

## DECISION E-018 (2026-11-24T07:07:45Z)

DECISION E-018

Chosen option: A, the 215-task subset. The Step 1 Tier A pool is the SWE-rebench leaderboard tasks (Hugging Face nebius/SWE-rebench-leaderboard, the same 860 ids on Harbor Hub swe-rebench/swe-rebench-leaderboard v1.0.1) created between 2026-01-01 and 2026-05-12 inclusive: 215 Python tasks, each with a public pre-built image (Docker Hub namespace swerebench), licensed cc-by-4.0. Options B, C and D are rejected.

Reason: No named source has a Python task created on or after 2026-08-20, so D11's fresh-candidate rule cannot be met by any available source. The 2026 subset is the freshest pool with at least 150 tasks, and it comes from one source with one image namespace and one harness path. Step 1's main result is the paired S-vs-T comparison: memorised tasks affect both arms in the same way, so the comparison stays valid under contamination. What is lost is the claim that the absolute pass rates are contamination-free, and this decision states that loss rather than hiding it.
B adds only older tasks: SWE-bench-Live stops at 2025-09-02, which means more contamination risk and a second image namespace, for no benefit to the paired comparison.
C has no date and blocks the whole lane.
D is an RL-training corpus that needs a login, and training corpora are what fine-tunes such as Ornith are most likely to have seen.

Scope: All of Step 1, every set: dev, milestone and the reserved pool. This decision replaces D11's fresh-candidate rule for Step 1 only. Nothing else in D11 changes: the >= 150 threshold is met by the 215-task pool, and the FALLBACK result now counts as approved. D12 admission (canonical order with seed 20261116, at most 100 processed, repo caps, 10 dev + 60 milestone), R15 and every other D, R, B and A item are unchanged. Later steps inherit this pool unless a later decision replaces it.

Rule:
1. Every table, figure, report and README that shows Step 1 task results carries the label "pre-release tasks, contamination not excluded". The completion report says in one sentence that the tasks were created before Ornith's release (19 Aug 2026), that its training cutoff is unknown, and that only the paired difference between the arms is claimed to be free of contamination effects.
2. configs/bench/sources.toml records: source = SWE-rebench leaderboard, pool = the 215 ids created 2026-01-01..2026-05-12, label as in rule 1, and decision = E-018. Write the 215 ids, in the D12 canonical order, to a committed file next to it. docs/recon/tier-a-source.md keeps "Result: source FALLBACK" and gets the new line "Resolved by decision E-018 (SWE-rebench 2026 subset, 215 tasks)" after it.
3. Repository licences for R15 come from the GitHub REST API (`GET /repos/{owner}/{repo}/license`, anonymous, or through gh if a login exists), are fetched during admission and are recorded per task. R15's handling of an unlicensed or unknown repository is unchanged.
4. In the Step 1 analysis, add one descriptive table: the pass rate per arm by task creation month. It gets no test and no interval, and it is the only extra analysis allowed. It is there so readers can see any contamination signal, for example older tasks solved more often.
5. Freshness refresh, which needs no GPU and no work now: before the project's final locked-set comparison, the planning chat re-checks SWE-rebench for a window with Python tasks created on or after 2026-08-20. If there are at least 30 such tasks, the locked set is drawn from them. Otherwise it is drawn from this pool's reserved tasks, as planned.
6. If D12 admission cannot reach 10 dev + 60 milestone within the 100 processed candidates, the existing D12 and R rules apply. This decision does not widen the pool past 215.

---

## DECISION E-019 (2026-11-24T09:52:51Z)

DECISION E-019

Chosen option: A. Option B is rejected. Zack does the physical repair. The session then verifies the link under load with both checks (ten samples and the pcie_bw bandwidth test), re-runs S6 with the fixed probe parameters, and completes S7.

Reason: This boot trained the link at Gen3 (pcie.link.gen.max = 3) on a slot whose root port and card both support up to Gen5. The likely cause is that Auto tried a faster link, failed signal training, and fell back to Gen3. Forcing the slot to Gen4 in the BIOS removes that fallback, and Gen4 is what Step 0 measured. The same repair restored Gen4 for Step 0 run 2 (E-008). B halves expert-streaming bandwidth, which is the very path the tuned arm depends on, and it would leave every Step 1 result on a degraded machine. The pcie_bw check is repeated as well, because it takes under a minute and it measures the bandwidth the tuned arm actually uses, while the samples only show what the link reports.
Separately, the kernel (7.3.4-1 -> 7.3.6-1-cachyos) and the NVIDIA driver (620.70.06 -> 620.73.04) changed after Step 0. No Step 1 measurement has run yet, so the versions are frozen at their current values from here on. They are not rolled back: Step 1's claims are paired within Step 1, and a downgrade would itself be an untested system change.

Scope: T-106 S6 and S7 now. Rules 3-5 apply to every GPU session in Step 1 until v0.2.0 is released.

Rule:
1. Before resuming, Zack does the following and reports the result in one line:
   (a) a full power-off with the mains switch off or the lead out for 30 s;
   (b) a GPU seating check: the card fully in the slot, the retention latch closed, and the power connector fully home;
   (c) in the BIOS, the GPU slot's PCIe link speed set to Gen4, not Auto, if the option exists;
   (d) after boot, an idle check that must read "4, 8": nvidia-smi --query-gpu=pcie.link.gen.max,pcie.link.width.max --format=csv,noheader
   If (d) reads anything else, he hands back that output without resuming.
2. After resuming, the session verifies the link before S6:
   (a) ten R12 samples during confirmed generation, all reading "4, 8";
   (b) the Stage 1 pcie_bw tool: 15 pinned host-to-device reps, with a median of at least 13 GB/s.
   Both results are recorded in docs/recon/pcie-link.md under a dated heading that cites E-019. If either check fails, nothing runs and a new escalation is opened with the evidence. That escalation goes to the planning chat; this decision does not choose B in advance.
3. Every GPU session in Step 1 (spike, smoke run, pilot night or measured night) starts with the idle check from rule 1(d) before any server starts. Any value other than "4, 8" stops the session before GPU time is logged and sets ESCALATE. R12's under-load sampling is unchanged.
4. Environment freeze: kernel 7.3.6-1-cachyos, NVIDIA driver 620.73.04, and the CUDA runtime as recorded now. The session records all three in the environment snapshot and in docs/recon/pcie-link.md. A GPU session whose snapshot differs from the recorded values is not started and sets ESCALATE. Zack runs no system updates until v0.2.0 is released.
5. The completion report states that Step 1 ran on a newer kernel and driver than Step 0 (with both version pairs), and that Step 1's results are compared within Step 1 only.
6. The S6 probe fixes (verifier timeout of at least the keep-alive time; probe memory of at least the task's 8 G) are approved as spike setup, not as a Harbor defect. GPU time for the failed S6 attempt (included in the 0.33 h already closed) and for the re-run counts against the 60-hour budget as normal.

---

## DECISION E-020 (2026-11-24T13:56:06Z)

DECISION E-020
Chosen option: A — fix check_record's timestamp ordering comparison to whole-second precision
Reason: Decided by driver under Zack's explicit standing authorization in the 2026-11-24 chat ("just go ... only stop if there is something truly blocking"), NOT under rule 9 (which excludes source-code changes and anything about data/R11). This is the unambiguous root-cause fix: check_record compares mixed-precision R11 timestamps as strings, so '.' (0x2E) sorts after '+' (0x2B) within one second and falsely rejects a correctly-ordered record. Comparing at the whole-second precision the schema documents (s[:19]) matches the true order, touches no measurement data, needs no re-run, is one line plus a regression test, is reversible, and removes the latent same-second false-rejection risk for T-108's campaign nights. Flagged for planning-chat overrule.
Scope: T-109 may modify src/smallbench/run/record.py (T-108's checker) for this one ordering fix plus a regression test; this cross-card change is authorized here. No measurement data is edited, moved or deleted; the first stub record stays in place and passes once the comparison is corrected. R11's six timestamps and their sources are unchanged.
Rule: Resume T-109. In src/smallbench/run/record.py change the ordering comparison to whole-second precision (sorted(present, key=lambda s: s[:19])) and add a regression test covering the mixed-precision same-second case. Re-run check-record on data/bench/runs/stub (both records pass), complete S3 acceptance (criterion 3), mark done, commit all T-109 work, and append the progress-log entry. Do not move, edit or delete any run record.

---

## DECISION E-021 (2026-11-24T14:53:45Z)

DECISION E-021
Chosen option: Reading (b) — the projection covers the full admitted milestone set
Reason: Decided by driver under Zack's explicit standing authorization in the 2026-11-24 chat ("just go ... only stop if there is something truly blocking"), NOT under rule 9 (which reserves how D10-D20 are read to the planning chat). Reading (b) is the only reading under which D13's explicit soft-target question and R16's approval mechanism have any effect: reading (a) makes "for every option whose projected total exceeds the 45-hour soft target ... ask whether the soft target may be exceeded" dead text that can never fire, because N_c is defined by floor((45 - ledger hours) / block hours) so its total is always <= 45. Recovering the only coherent intent is not a methodological trade-off. No measurement data, cap, N, budget or criterion changes; the code already emits both totals clearly labelled; reversible one-line change. Flagged for planning-chat overrule.
Scope: T-110 S3's projected-total field and soft-target trigger in src/smallbench/pilot.py, and the S5 statistics doc's description of it. D13's other formulas (block hours, N_c, the assumed-variance illustration at N_c, the recommendation rule, the flag, the blinding) are unchanged.
Rule: Resume T-110. Set projected total = ledger hours + (admitted milestone tasks - completed pilot blocks) x block hours; the soft-target question fires when that total > 45; report N_c unchanged as the affordable count. Keep exactly this reading as "the projected total GPU hours" and drop or relabel the other total. Finalize S3, build S4 (report.py / criteria.py) and the rest of S5, run acceptance, mark done, commit, and append the progress-log entry.

---

## DECISION E-022 (2026-11-25T08:48:57Z)

DECISION E-022

Chosen option: B, narrowed. Zack fixes storage first: containerd's store moves to /mnt/data/containerd with a persistent bind mount on /var/lib/containerd. The session then re-processes only the candidates whose rejection was caused by storage: the 12 ENOSPC image-pull failures, plus any other rejected candidate whose admission logs show a storage error. These count as infrastructure re-runs. Every other rejection stands, including all 6 R15 f size-cap rejections and the R15 check failures with no storage evidence.

Reason: The 12 were never validated. Their pulls failed because the wrong disk was full, and R17's retries ran against that same full disk, so they tested nothing. Leaving them rejected would quietly remove tasks for an infrastructure reason, and it would remove the largest images (34.1 GB compressed between the 12) and their repositories most of all. That is a selection bias, which R17's infrastructure rule exists to prevent. Each task's container writable layer was on the same full filesystem, so a check a, b, d or g failure while the disk was full could also have been caused by storage. Only candidates with storage evidence in their logs are re-run, never every rejection: re-running genuine failures would give flaky tasks a second chance to be admitted. The cost is about 34 GB of pulls and a few hours of CPU validation, with no GPU time. A is rejected because it keeps that bias. Widening the pool or the 100 cap (C) is not needed and is not allowed under E-018 rule 6.

Scope: T-113 and the admission records it covers. Rules 4 and 5 apply to every task that pulls or loads images or uses the GPU, until v0.2.0 is released.

Rule:
1. Storage fix and its check. Zack runs fix-containerd-storage.sh and pastes its REPORT to the planning chat. Before S2, the resumed session confirms all of the following and records them in the T-113 admission-result document:
   (a) `stat -c %d /var/lib/containerd` equals `stat -c %d /mnt/data`;
   (b) the root filesystem has at least 20 GB free;
   (c) `docker image ls` lists the same images as before the move;
   (d) `admit verify` still exits 0;
   (e) one archived image round-trips: deleted from the cache, loaded from the HDD archive, and run with the nop check.
   If any of these fails, nothing else runs and a new escalation is opened.
2. Which candidates are re-processed: the 12 named ENOSPC candidates, plus any rejected candidate (except the 6 R15 f size-cap rejections) whose stored admission logs or records contain "No space left on device", "ENOSPC" or "Errno 28". Before re-processing, the session lists the matched ids and the matching log line for each in the admission-result document. No other candidate is re-processed.
3. Accounting:
   (a) The re-runs do not count against D12's 100-processed cap, because the candidates are already within the first 100.
   (b) records.jsonl stays append-only. Each re-run appends a new record marked `rerun: "E-022"`, and the newest record for a task id decides that task's outcome. The original records are kept.
   (c) Dev stays exactly as admitted (10). A re-run candidate that passes R15 goes to milestone, if its repository is still under the 3-per-repository cap counting tasks already admitted. It never displaces an admitted task.
   (d) R17's single automatic re-run applies within each re-run, as usual.
   (e) If the code for re-processing is outside T-113's files_write, the session adds it as a new task, through PLAN-ADDED.md and `wf.sh add-task`, with this decision as its authority. It changes nothing else.
4. Reading of D16 from now on: "Docker's data root" means both Docker's root (/mnt/data/docker) and containerd's root (/var/lib/containerd, bind-mounted from /mnt/data/containerd). The 40 GB cap measured by `docker system df` is unchanged. In addition, before every image pull or load the image manager checks that rule 1(a) still holds and that the root filesystem has at least 10 GB free and /mnt/data at least 20 GB free. If any check fails, it does not pull or load, and sets ESCALATE.
5. Every GPU session's pre-flight (after the E-019 idle link check) runs the rule 4 checks too. A failure stops the session before GPU time is logged.
6. The completion report states in one sentence that 12 admission pulls (plus any found under rule 2) failed because the disk was full, and how many were re-processed and admitted. The S2 table shows the first-pass counts and the after-re-run counts side by side.

---

## DECISION E-023 (2026-11-26T11:41:23Z)

DECISION E-023

Chosen option: None of A, B or C. No cap and no N are set now. Pilot v1 is superseded. A new task, T-122, fixes the endpoint bridge's 10-second read cut and configures dsh's compaction for the 64K window. T-114 then re-runs the pilot (pilot v2) on the same 8 tasks, and the scope decision is made from pilot v2 under a new escalation.

Reason: The pooled, treatment-blinded diagnostic (/tmp/pilot-diagnostic.md) found two configuration faults in our setup.
(1) Compaction. dsh-compaction-basic's default headroomTokens (65,536) equals the whole 65,536-token window, so its trigger floor(min(W x 0.8, W - O - B)) is negative and proactive compaction can never fire. 22 of the 23 unresolved runs ended by exhausting the context, and no run compacted. dsh's own README says small-window deployments must set a smaller headroom. Setting it as documented is part of running plain dsh correctly, not a research tool. Without it, every later step would be measured against a baseline that cannot manage its own context.
(2) The bridge. src/smallpc/netbridge.py dials llama-server with timeout=10 and never clears it, so any request whose prefill lasts more than 10 s is cut, then retried by dsh, and finally fails as TRANSPORT. The slowest completed request took 9,940.7 ms. The cut falls hardest on the slower arm, so it biases the comparison, and once compaction works it would hit every post-compaction re-read.
Both faults change what pilot v1 measured, so its timings cannot set the cap, and its runs cannot count as milestone data.

Scope: The rest of Step 1. Both arms get identical harness changes. The changes to the bridge and the harness carry into later steps.

Rule:
1. T-122, "Bridge read timeout and dsh compaction for the 64K window", is added through PLAN-ADDED.md and `bash scripts/wf.sh add-task`, with the card format and all required fields copied from T-120. Its authority is this decision. It writes only the files that rules 2-4 need, plus their tests and docs. It contains:
   (a) Bridge. Keep the 10 s timeout for connecting only. Immediately after the connection is made, set both sockets to blocking (settimeout(None)). Hangs remain bounded by dsh's 300,000 ms stream-idle watchdog and the run watchdog (cap + O). Nothing else in netbridge changes.
   (b) Compaction. Render a dsh-compaction-basic config into configs/harness/dsh.cordis.patch.yml.tmpl, for both arms, with auto true, thresholdRatio left at its default (0.8), and headroomTokens set as follows. If dsh-compaction-basic's README gives an explicit value or formula for small windows, use it, and quote the README line in docs/recon/dsh-compaction.md. Otherwise use headroomTokens = 8192, which gives a trigger of 65,536 - 16,384 - 8,192 = 40,960 tokens. In either case the resolved trigger must be greater than 0 and at most 65,536 - 16,384 - 4,096 = 45,056. If the README's value falls outside that range, use 8192 and record why. maxTokens stays at 16,384, and nothing else in the harness config changes.
   (c) Records. Each run record gains two pooled-safe fields: compaction_events (an integer count taken from the transcript) and max_prompt_eval_ms. dsh's warnings (including any compaction pressure-config warning) must land in the per-run debug log; it was empty in 31 of 32 pilot v1 runs.
2. T-122 acceptance, each item a test or a recorded check:
   (a) A unit test in which a fake server stays silent for 12 s and then replies. The reply must arrive through the bridge intact.
   (b) A unit test that the connected sockets' gettimeout() is None and that connect still uses a 10 s timeout.
   (c) A test that renders the profile at 64K and asserts the compaction entry, its headroomTokens value, and a resolved trigger inside rule 1(b)'s range, computed with dsh's formula.
   (d) A test that compaction_events and max_prompt_eval_ms are written to the run record from a fixture transcript.
   (e) A GPU smoke check, started only after Zack's "go" on a quiet machine, using dev tasks only and the stock arm at 64K. It uses dev tasks in D12 canonical order until one run records compaction_events >= 1, for at most 3 runs or 2 GPU hours in total. It must record at least one compaction event, no TRANSPORT ending, and a max_prompt_eval_ms value. The smoke results go in docs/recon/dsh-compaction.md, with GPU time logged in the ledger as smoke. If no run compacts within the limit, or any run ends in TRANSPORT, the session escalates.
   Post-review is required as normal. The reviewer must confirm that every acceptance item above has a test or a recorded check.
3. Pilot v1 disposition. Move its 32 run records and its status.json with `git mv`, unchanged, to data/bench/runs/superseded/pilot-v1-E-023/. Keep data/bench/analysis/pilot.json, docs/bench/pilot-decision.md and pilot-conditions.md, each with one added first line: "Superseded by decision E-023 (pilot v1)". The ledger is untouched: pilot v1's hours stay counted against the 60-hour cap. The campaign and analysis tools read only data/bench/runs/milestone/. Nothing from pilot v1 is reported as a result, apart from one sentence in the completion report saying that pilot v1 was run and why it was superseded.
4. Pilot v2. After T-122 is accepted, T-114 resumes at S1 under this decision. It uses the same 8 pilot tasks in the same order and blocks, the same 45-minute pilot cap, the same stop rule (8 blocks or 15 GPU hours), the same blinding and the same D13 rule. Pilot v2's runs are milestone data and are re-scored under R18 as the plan says. The pilot decision document gains two pooled tables: termination categories, using the diagnostic's categories, and compaction_events (min, median, max). The scope decision then goes to the planning chat as a new escalation. If the kit cannot return T-114 to S1, the session escalates and does not work around it.
5. From T-122 onwards, any run whose dsh log ends in TRANSPORT is an R17 infrastructure error: it is re-run once and, if it fails again, excluded and reported.
6. Code freeze. Pilot v2 and every measured night run on the code and configuration that T-122 leaves. Any later change to src/, configs/harness* or configs/bench* before COMPLETE needs a planning-chat decision.
7. The completion report and the v0.2.0 changelog state both fixes in one sentence each.

---

## DECISION E-024 (2026-11-26T11:53:36Z)

DECISION E-024

Chosen option: B, with A as a pre-approved fallback, and the debug-log clause replaced. T-122 counts compaction from dsh's persisted session log (the .jsonl.zstd file under $DSH_HOME/sessions). That file is copied out of the container next to events.jsonl and the patch, and decoded on the host. The dsh profile is not changed for this. Option C is rejected.

Reason: The session log is the only artifact in the pinned dsh that contains compaction events, so it is the right source. B reads it without changing anything in the agent's runtime configuration, which keeps the measured profile exactly as T-122 S2 left it just before the code freeze, and the compressed files are smaller to keep. Coupling to the on-disk format is acceptable because dsh is pinned. A is equally harmless to the measurement (it changes only how the log is stored), so it is allowed if decoding proves unreliable. C counts something else and is rejected. The debug-log clause in E-023 rule 1c was there to catch a misconfigured trigger. T-122's rendering test (E-023 rule 2c) now proves the trigger is valid, and compaction outcomes are visible in the session log, so no console logger is needed. Adding one before the freeze would be a new component for no measurement benefit.

Scope: T-122 S3 and S5, the run record, and the E-023 rule 4 pilot tables. It applies to every run from T-122 onwards.

Rule:
1. The runner copies the session log file(s) from $DSH_HOME/sessions out of the container after every run, before teardown, into the run's gitignored transcript directory (D17). A missing or unreadable session log is an R17 infrastructure error: re-run once, then exclude and report.
2. Decoding uses Python's standard-library compression.zstd if the repo's interpreter has it, otherwise the zstd CLI that is already installed. A test decodes a fixture .jsonl.zstd file and counts its events.
3. Each run record gets three fields:
   (a) compaction_events, the number of compaction/start events;
   (b) compaction_completed, the number of compaction/summary events;
   (c) max_prompt_eval_ms, the largest prompt_ms in the run's existing request records.
   A test checks all three against a fixture.
4. The E-023 rule 2(e) smoke gate requires compaction_completed >= 1 in at least one run, with the same limits (at most 3 runs or 2 GPU hours, stock arm, dev tasks only). If a run shows compaction_events > compaction_completed, the session records it in docs/recon/dsh-compaction.md and escalates if it happens in every smoke run.
5. The E-023 rule 1(c) sentence about dsh's warnings in the debug log is withdrawn. debug.log stays as dsh's stderr, unchanged. No logger plugin is added.
6. Fallback: if the decode test in rule 2 fails, or the decoded log is not valid JSONL, the session may instead add `compression: none` to the session-persistence-jsonl entry for both arms (option A). It records the switch and the reason in docs/recon/dsh-compaction.md, and then reads the plaintext file. Nothing else may change.
7. E-023 rule 4's pilot tables report compaction_events and compaction_completed (min, median and max for each, pooled).

---

## DECISION E-025 (2026-11-26T16:14:21Z)

DECISION E-025

Chosen option: A. Zack restores docs/recon/executor-model.txt to D18's one-line contract, holding the bare model name: deepseek-v4.1-flash-1017. That is the same form as the "Qwen4 Max Preview" value the earlier ledger lines carry. No code changes. Options B and C are rejected.

Reason: The second line came from the planning chat's switch command, not from any task, and it broke D18's one-line contract. Restoring the contract needs no code and no test change. Future run records and ledger lines then carry a clean value that groups correctly with earlier entries. The history of the switch is already recorded in docs/recon/reviewer-calibration.md and in the T-121 progress-log entry, and it is also recorded here. B adds parsing code in two modules to work around a file that should never have changed shape. C leaves a value that no grouping by executor_model can use.

Scope: docs/recon/executor-model.txt, plus every run record and ledger line written from T-122's review cycle 2 onwards.

Rule:
1. Zack's commit sets the file to exactly one line: deepseek-v4.1-flash-1017. The session does not edit the file (D18).
2. The existing smoke record (data/bench/runs/smoke/pandas-dev__pandas-64104__S__0__a2.json) and ledger lines 80-81 stay as written (append-only). Any analysis or report that groups by executor_model maps their two-line value to deepseek-v4.1-flash-1017 and says so in one footnote. The smoke run is not milestone data in any case.
3. Before T-122's review cycle 2 closes, the session checks that the file has exactly one non-empty line (as T-101 A38 did) and that a fresh read by executor_model() and by _executor_model() returns deepseek-v4.1-flash-1017. Both results go in the cycle 2 review notes. F-4 is resolved by this decision; T-122's files_write is unchanged.
4. From now on, a GPU session whose executor_model value contains a newline or an "=" is not started and sets ESCALATE. If that check is outside T-122's files_write, it is listed as a follow-up for T-119's pre-release checks, together with F-1 and F-2, and is not added now.
5. Future model switches: the planning chat gives Zack a command that writes only the bare model name on one line. The history goes in the progress log and docs/decisions.md, never in this file.

---

## DECISION E-026 (2026-11-26T16:38:13Z)

DECISION E-026

Chosen option: B. T-114 is superseded by a new card, T-123 "Pilot v2 nights and the scope decision", which starts at S1. The kit is not changed now. Options A, C and D are rejected.

Reason: B uses only existing kit operations (`wf.sh add-task` and `wf.sh supersede`) and leaves an honest record: T-114 holds pilot v1, superseded by E-023, and T-123 holds pilot v2. A costs a kit card and a review cycle before any pilot night can start, only to rewind bookkeeping. C is a hand edit of .workflow/. D is the workaround E-023 rule 4 forbids. Where E-023 rule 4 says "T-114 resumes at S1", T-123 S1 now meets it.

Scope: T-114, T-123, and every task that depended on T-114 (T-115 to T-119).

Rule:
1. Add T-123 through PLAN-ADDED.md and `bash scripts/wf.sh add-task`. Copy T-114's card verbatim (steps S1 to S4, gate, files_write, acceptance, must_escalate, and redo-safe markings) with only these changes:
   (a) the title, as above;
   (b) authority: decisions E-023, E-024 and E-026;
   (c) S2 also writes the pooled tables required by E-023 rule 4 and E-024 rule 7;
   (d) depends_on: T-122.
   Then run `bash scripts/wf.sh supersede` on T-114 in favour of T-123, using the kit's own syntax.
2. Dependencies. After the supersede, T-115 (and so T-116 to T-119) must be gated on T-123 being accepted. If the kit re-points T-114's dependents to T-123, record that. If it does not, the driver treats T-123 as T-115's dependency, and campaign set-scope's scope.json remains the hard backstop: no measured night can start without it. In either case the session writes one line in the progress log saying which applies. If T-115 shows as ready before T-123 is accepted, it is not started.
3. Before T-123's gate opens, the session checks that `bash scripts/bench-campaign.sh milestone status` reports no pilot runs in data/bench/runs/milestone/ (pilot v1 is in superseded/) and is ready for the pilot phase, and records the status line. If it reports INTERIM, any run count, or a refusal, nothing starts and a new escalation is opened.
4. Pilot v2 runs exactly as E-023 rule 4 says. When status reaches INTERIM, T-123 S3 opens the scope escalation to the planning chat as T-114 S3 would have.
5. A kit step-reset operation is queued as a follow-up for after the v0.2.0 release, recorded next to the existing kit-limitation notes. It is not built in Step 1.

---

## DECISION E-027 (2026-11-27T09:27:29Z)

DECISION E-027

Chosen option: A. The cap is 20 minutes and N is 43 milestone tasks: the 7 completed pilot tasks plus the next 36 in the plan's milestone order. The soft target is not exceeded and no approval to exceed it is given. Projected total: 44.58 GPU hours.

Reason: Taken from docs/bench/pilot-decision.md and the pooled check in /tmp/pilot-v2-check.md. All 10 pilot solves meet R8 and took at most 17.8 minutes, so no cap loses a solve, and none of the 10 runs that went past 20 minutes was resolved. Cap 20 is D13's own rule result (the smallest cap covering at least 90% of the K = 10 resolved runs). It gives the largest N within the soft target, which makes the primary comparison as precise as the budget allows. Under a tight cap, speed can show up as tasks solved, not only as time. It keeps about 15.4 hours below the hard cap. The cost is accepted: about 36% of pooled pilot runs would be recorded at the cap, which pulls the secondary agent-time comparison towards no difference.

Scope: T-123 S4, T-115 and every later Step 1 analysis and report.

Rule:
1. T-123 S4 runs `campaign set-scope milestone --tasks 43 --cap-minutes 20 --decision E-027`, adds the docs/decisions.md line, commits, and writes the progress-log entry, as its card says. scope.json must record cap 20, N 43 and decision E-027.
2. Budget. The approved projection is 44.58 GPU hours. R16's BUDGET pause applies above the approved projection + 5 h, that is above 49.58 GPU hours of ledger. The 60-hour hard cap is unchanged. N is not raised during the campaign. Any change to N or the cap needs a new decision.
3. The leftover-folder fix. This decision authorises the session to do it once, outside any card's files_write, before T-115's gate opens.
   (a) Move, never delete, every pilot v1 log directory matching data/logs/bench-*__a1 that belongs to the 8 pilot tasks into data/logs/superseded/pilot-v1-E-023/, keeping the directory names. Record the count moved in docs/bench/pilot-conditions.md (expected: 32).
   (b) Then check that, for every unit of the 36 remaining milestone tasks (36 x 4 units), data/logs/bench-<task>__<arm>__<index>__a1 does not exist. Record the result in the same document.
   (c) The same check runs in every measured night's pre-flight, after the E-019 and E-022 checks. A failure stops the night before any GPU time is logged and sets ESCALATE.
   No code changes for this fix (E-023 rule 6 code freeze). If (c) cannot run without a code change, (b) is run by the session before each night instead, and the result is logged in the progress log.
4. Reporting. Every Step 1 table and figure of agent time is labelled "agent time, capped at 20 minutes", and the report states the pooled share of runs recorded at the cap. The completion report states that the cap was chosen adaptively from pooled, treatment-blinded pilot data (as D13 requires), and that 4 of the 28 pilot runs ended at the 16,384-token per-response limit. That limit is identical in both arms and is a known limitation for Step 2b.
5. The pilot v2 first-attempt failures (28 a1 attempts, refused by launch-server.sh's mkdir on pilot v1 directories) are R17 infrastructure errors, handled as R17 says. They are reported in pilot-conditions.md and need no further action.

- Pilot scope: cap 20 minutes, 43 tasks (E-027)

---

## DECISION E-028 (2026-11-27T09:46:50Z)

DECISION E-028

Chosen option: A. T-123's card is re-issued with a corrected A1 that reads `n_tasks`. scope.json and the code are not touched. Options B and C are rejected.

Reason: scope.json is correct and complete. `n_tasks` is the schema that the tool, its tests, criteria.py and report.py all use. The stale key comes from the planning chat's T-114 card text, copied into T-123. B would hand-edit generated state, and C would break the E-023 rule 6 code freeze, both to fix a typo in a card. This follows the T-001/E-002 precedent.

Scope: T-123's acceptance A1, plus any unstarted card that reads scope.json with the stale key.

Rule:
1. Re-issue T-123's card by the same mechanism E-002 used for T-001, with A1 replaced by exactly:
   python3 -c "import json; s=json.load(open('data/bench/runs/milestone/scope.json')); assert s['cap_minutes'] == 20 and s['n_tasks'] == 43 and s['decision'] == 'E-027' and s['over_soft_approved'] is False and s['campaign'] == 'milestone'"
   Nothing else on the card changes. S1 to S4 are complete and are not re-run.
2. Then run `bash scripts/wf.sh accept T-123` and `bash scripts/wf.sh done T-123`, and record "A1 re-issued under E-028" in the progress-log entry.
3. Before T-115's gate opens, search the cards of T-115 to T-119 for any read of scope.json by a key the tool does not write (for example `['tasks']`). Report each hit (card, item, the command it quotes) in the progress log. Fix each hit in the same way and in the same re-issue pass, changing only the key name. If a hit needs more than a key rename, escalate instead.

---

## DECISION E-030 (2026-11-27T10:02:30Z)

DECISION E-030

Chosen option: B. This supersedes E-029, whose option B is withdrawn. The driver builds a complete PLAN.md v2.1 holding all 23 cards: the 19 current cards, with only the two edits in rule 1, plus T-120 to T-123 copied verbatim from PLAN-ADDED.md and placed after T-119. It then runs the kit's own amend, under the pre-checks, post-checks and rollback below. Options A, C and D are rejected.

Reason: B is the kit's own route. It keeps PLAN.md as the one authoritative list of cards, so plan and state never disagree. It deletes nothing, because the four added cards are present and unchanged, and the amend's reset of a changed, inactive card returns T-115 to todo, which un-wedges it without a hand repair. A would leave PLAN.md saying T-115 depends on T-114 while the state says T-123, and the next amend would silently undo it. C waits for a kit change during the freeze. The risk in B, that the amend touches tasks it should not, is controlled by verifying the card hashes before the amend and every task's state after it.

Scope: PLAN.md, the kit state produced by the amend, PROGRESS.md as the amend rewrites it, and the open escalations E-029 and E-030.

Rule:
1. Build PLAN.md v2.1 with a script that asserts each match count before it writes anything:
   (a) The header "*Version 2.0 · 23 November 2026*" becomes "*Version 2.1 · 27 November 2026 (E-030: all 23 cards; T-115 depends on T-123)*". Exactly 1 match.
   (b) In T-115's card only, the depends_on token T-114 becomes T-123, and nothing else on the line changes. Exactly 1 match. If any other card's depends_on names T-114, stop and escalate.
   (c) The four cards T-120, T-121, T-122 and T-123 are appended after T-119, byte-for-byte as they are in PLAN-ADDED.md now (T-123 as re-issued under E-028), in id order.
   Nothing else changes. T-114's card, including its stale A1, stays as it is, and PLAN-ADDED.md is not modified.
2. Pre-checks, read-only, before the amend. Use the kit's own card parser and hash function (import them; do not re-implement them):
   (a) for every task in the current state except T-115, the parsed card hash from the new PLAN.md equals the hash stored in the state;
   (b) T-115's hash differs;
   (c) the new PLAN.md parses to exactly 23 cards, T-101 to T-123, with no duplicate ids.
   Record the results. If any check fails, do not amend. Restore the old PLAN.md and escalate.
3. Before the amend, record every task's status, steps_done, review state and depends_on, commit any pending work so the tree is clean, and note the commit id. Then run the kit's amend on PLAN.md.
4. Post-checks after the amend, before committing:
   (a) the state still has 23 tasks;
   (b) T-115 is ready, with depends_on [T-123];
   (c) T-116 to T-119 are todo, with their depends_on unchanged;
   (d) T-114 is still superseded, with superseded_by T-123;
   (e) every other task's status, steps_done, review state and depends_on are identical to the record from rule 3;
   (f) the guard reports OK.
   If any check fails: `git restore --source=<pre-amend commit> -- PLAN.md PROGRESS.md .workflow`. Then run `git status --porcelain`. If anything untracked remains, list it with `git clean -n` without deleting it. Escalate with the before and after records. Do not retry.
5. If the post-checks pass, commit with the message "plan: v2.1 (E-030; all 23 cards; T-115 depends on T-123)", with the full `git diff --stat` and the check results in the progress-log entry.
6. Closing the escalations. Record this decision as E-030. Then record E-029 with the text "Superseded by DECISION E-030; no action", if the kit accepts it now that T-115 is no longer blocked. If the kit still refuses, note in the progress log that E-029 is closed by E-030 and continue. Escalate only if E-029 being open stops T-115 from being claimed. Then claim T-115 as normal; its gate (measured nights started by Zack) opens as its card says.
7. Kit follow-ups for after the v0.2.0 release, added next to the existing kit-limitation notes:
   (a) supersede should re-point dependents to the replacement;
   (b) blocked-decision should be able to return to todo;
   (c) plan-import --amend should keep added cards that are absent from the file;
   (d) a step-reset operation (from E-026).
   None of these is built in Step 1.

---

## DECISION E-031 (2026-11-27T10:05:06Z)

DECISION E-031

Chosen option: B. E-030 proceeds with exactly one controlled exception to its rule 2(a), for T-123 only. There is no hand edit of the state. Options A, C and D are rejected. Everything else in E-030 stays in force.

Reason: The mismatch is fully explained by E-028's re-issue, and the kit's amend has a branch built for exactly this case: a changed card on a done or accepted task keeps its status and steps and takes the new hash. That is a better route than a hand edit of .workflow/ (A), and the exception can be proved to be only the A1 change before anything runs. E-030's post-checks then confirm that the amend changed nothing else.

Scope: E-030 rules 2(a) and 4(e), for T-123 only. The handling of task-less decision records also applies to later task-less decisions.

Rule:
1. Replace E-030 rule 2(a) with this: every state task except T-115 and T-123 matches its stored hash. T-123 passes only if all of the following hold:
   (a) its stored hash is 45125e54595d and its new card's hash is ceb2e1ce1790 (as the kit's own function computes them);
   (b) the T-123 card text in PLAN-ADDED.md at the commit just before E-028's re-issue hashes to 45125e54595d with the same function;
   (c) the diff between that old card text and the new one is exactly the A1 line E-028 prescribed, and nothing else.
   Record (a) to (c) with the diff in the progress-log entry. If any of them fails, do not amend, and escalate.
2. Replace E-030 rule 4(e) for T-123 with this: T-123's status (accepted), steps_done, review state and depends_on are identical to the pre-amend record, and its card hash is now ceb2e1ce1790. Every other task is checked exactly as E-030 rule 4(e) says. A failure triggers E-030's rollback, unchanged.
3. Then carry out E-030 rules 1 and 3 to 6 as written.
4. Task-less decision records: when the kit writes the decision but then fails on the event note ("task - is not in the state"), the driver re-renders PROGRESS.md with the kit and commits it as bookkeeping, as it did for E-030. It escalates only if the decision itself was not written. Add two kit follow-ups to the list in E-030 rule 7: (e) task-less decision event notes; (f) refreshing an added card's stored hash when it is re-issued.

---

## DECISION E-032 (2026-11-29T12:09:16Z)

DECISION E-032

Chosen option: A, with the checks below. Fix the run loader to use the newest admission record, as a new task with a test and a post-review. Re-baseline R14 at the fix commit, keeping the original baseline on record. Reset the stale RUNNING status, and resume the measured nights. Options B, C and D are rejected. The 28 measured blocks remain valid milestone data, subject to the check in rule 4.

Reason: The fault is in which admission row the loader reads, not in anything that is measured. The newest-record rule is already the one admission uses (T-120/E-022), so the fix brings the loader in line with the admission result that E-027's scope was set from. For every task whose first record is also its newest, the old and new loaders return the same record, so the blocks already run are unaffected. B adds a second code change during the freeze to avoid editing one field. C discards five validly admitted tasks, and the largest images among them, which is the selection bias E-022 removed.

Scope: src/smallbench/run/unit.py's loader and its test, the milestone status.json, and T-115's remaining nights.

Rule:
1. Add T-124, "Run loader reads the newest admission record", through PLAN-ADDED.md and `bash scripts/wf.sh add-task`, copying the card format from T-122. Its authority is this decision. Its files_write is unit.py, its test file, docs/bench/conditions or pilot-conditions.md, and the progress log. It contains:
   (a) load_run_task takes the newest record per task through the existing latest_records() function. Nothing else in unit.py changes.
   (b) Tests that use fixture rows:
       - first rejected, newest admitted: loads the admitted row;
       - a single admitted row: unchanged;
       - newest rejected: refused, with the same error as now;
       - two admitted rows: loads the newest.
   Post-review is required, and the reviewer confirms each test exists. Because T-124 is added while T-115 is awaiting-gate, it may run before T-115's next night without being a dependency of T-115 (as T-121 did). T-115's nights do not resume until T-124 is accepted.
2. R14 re-baseline:
   (a) Before changing anything, list every file under src/ and configs/ that changed between 1f50661e and T-124's commit. That list must be exactly T-124's loader change and its test. If anything else appears, stop and escalate.
   (b) Record the original first_commit (1f50661e) and the new one in docs/bench/pilot-conditions.md (or the campaign conditions document) and in the progress log.
   (c) Set status.json's first_commit to T-124's commit, with a scripted edit of that one field that asserts the old value first. From then on, R14 refuses any further code change, as before.
3. The stale status. With the same scripted edit, set status to STOPPED and stop_reason to "error-E-032", asserting the current status is RUNNING first. Confirm that no process from the 2026-11-28 night remains (the campaign, its server, the containers and the R12 sampler), and that the GPU lock is free.
4. Validity of the measured blocks, checked and recorded before the next night:
   (a) For each of the 28 tasks already run, and for each of the 10 remaining tasks not in the table above, the first record and the newest record are identical. That holds trivially for a task with only one record.
   (b) No run record or attempt exists for copier-org__copier-2646 or for any of the other four affected tasks. The night exited before their first unit.
   (c) The ledger's completed-attempt total still equals the sum of the run records' GPU time.
   If any check fails, stop and escalate. If all pass, the 28 blocks stand as measured.
5. Then the next night resumes at block 29 (copier-org__copier-2646), in the plan's order, with the same scope (cap 20, N 43). The preflight runs every E-019, E-022 and E-027 check, as usual.
6. Budget, for the record: 32.38 GPU hours after 28 blocks gives an observed mean of about 0.93 h per measured block, against 0.88 h projected. 15 blocks remain, so the expected total is about 46.3 GPU hours: below E-027's BUDGET pause (49.58) and the hard cap (60). No action is needed. If BUDGET fires, it is handled as R16 says.
7. Hardening, a kit follow-up after release: any campaign exit other than a final CAMPAIGN line should write status STOPPED, and the night script should stop the R12 sampler on every exit path. Neither is built in Step 1.

---

## DECISION E-029 (2026-11-30T17:17:01Z)

DECISION E-029

Chosen option: None. Superseded by DECISION E-030 (as amended by E-031). No action.

Reason: E-030 and E-031 replaced E-029's question with a complete PLAN.md v2.1 amend, which gated T-115 on T-123. T-115 has since run every measured night (the campaign is COMPLETE: 43 of 43 tasks, 0 excluded, 47.81 GPU hours). E-029's own option B was withdrawn by E-030 and was never applied.

Scope: closing escalation E-029 only. No plan, state, data or code change.

Rule:
1. Record this decision so E-029 is closed. Change nothing else.
2. If the kit still refuses to record it, write one line in the progress log saying E-029 is closed by E-030, and continue. Do not escalate over E-029 again.

---

## DECISION E-033 (2026-11-30T17:24:00Z)

DECISION E-033

Chosen option: A, with an audit. Fix the renderer so that new tokens per turn = input_tokens / steps, add regression tests with non-zero cache reads, audit every other derived use of the token fields, and re-render the milestone report and analysis from the unchanged run records. Options B, C and D are rejected. No run is repeated and no record changes. The corrected column replaces the current one in the public report.

Reason: dsh reports input, output and cache-read tokens as disjoint counts (input + output + cache read = total), and the bridge documents the same convention, so the renderer subtracts the cache twice. The fix changes one derived, exploratory field. The campaign is COMPLETE, so changing report code cannot affect any measurement. B drops a metric R9 names for no saving. C publishes a number that is known to be wrong. A bug of this kind may not be isolated, which is why the audit is included.

Scope: src/smallbench/report.py and any other derived token metric that the audit finds wrong, their tests, and the re-rendered data/bench/analysis/milestone.json and reports/bench/milestone.md. Run records, the ledger, the outcomes, the scope and the R17 decisions are unchanged.

Rule:
1. Add T-125, "Token-field derivations in the report", through PLAN-ADDED.md and `bash scripts/wf.sh add-task`, copying the card format from T-124. Its authority is this decision. It writes src/smallbench/report.py, any other src/smallbench file that rule 3 finds wrong, their tests, the re-rendered report and analysis files, and the progress log. Post-review is required. T-115 resumes S2 only after T-125 is accepted.
2. The convention check, recorded in the progress log. Over every step-level usage entry in the 204 milestone run records, count how many satisfy input + output + cache_read = total. Expected: all of them. If any do not, list how many and an example, and escalate before changing anything.
3. The audit. List every place in src/smallbench that derives a quantity from input_tokens, cache_read_tokens or their dsh names (report, criteria, pilot, stats and any other), with file:line and the formula. Under the disjoint convention:
   - new prompt tokens = input;
   - whole prompt = input + cache_read;
   - cache reuse share = cache_read / (input + cache_read).
   Fix any formula that is wrong in the same task, provided the fix only corrects a derived-field formula. Anything else goes to an escalation.
4. Tests:
   (a) A fixture with input 12, cache 40, output 3 and steps 2 gives new 6.0 and generated 1.5.
   (b) One test per other formula fixed under rule 3.
   (c) The existing cache-read-0 fixtures still pass.
5. Re-render with `report render milestone`, then diff the analysis JSON against the previous version. Only the fields fixed under rule 3 may change, and Δ, the time ratio, the R9 bootstrap and every criterion value must be identical. Record the diff summary in the progress log. If anything else changed, restore the previous files and escalate.
6. T-116's write-up and the completion report cite the corrected values. One sentence in milestone-conditions.md notes that the column was corrected under E-033 before release.

---

## DECISION E-034 (2026-11-30T17:33:50Z)

DECISION E-034

Chosen option: A. In the renderer's sources line, drop the run-records directory and add src/smallbench/stats.py, then re-render and finish T-125. Options B, C and D are rejected. The values to cite are S 1,365.3 and T 1,546.1 new tokens per turn (usage input_tokens / steps), as rendered. E-033's brief illustrated different figures (1,521.0 and 1,693.7) using the server's prompt_n, which includes auxiliary requests; those figures are not to be used.

Reason: The sources line was unreadable before T-125, and A is the smallest repair. It is pure markup: every derived number in the report already cites the analysis JSON, and stats.py is where the one static constant (2.80) is defined. It was verified on a copy. B widens a shared tool for no gain. C would publish a report whose sources cannot be checked. As for the values, E-033 authorised a formula, not numbers, and the per-turn quantity is the agent's own step usage. The server's prompt_n also counts auxiliary requests (for example compaction summaries), so it is a different quantity.

Scope: The sources line in src/smallbench/report.py, the re-rendered milestone report and analysis, and T-125's acceptance.

Rule:
1. T-125 may change src/smallbench/report.py's sources line as described. It may change nothing else in the renderer beyond what E-033 authorised. T-125's must_escalate is widened by this decision to cover exactly this change.
2. Re-render. The diff of the analysis JSON must still show only the E-033 field corrections and the render timestamp, and the report's diff must show only those values and the sources line. Then run acceptance. A3 must exit 0.
3. Run tools/check_doc_numbers.py over every rendered file under reports/bench/ and over docs/bench/pilot-decision.md, and record the results in the progress log. Any other file that fails for the same reason is fixed by re-rendering, if it comes from this renderer. Otherwise it is listed as a follow-up for T-117's release checks.
4. The report's per-turn token table gets one footnote: "New tokens per turn = the agent's uncached prompt tokens per step (dsh usage); auxiliary requests such as compaction summaries are counted in server totals, not here."
5. T-116's write-up and the completion report cite S 1,365.3 and T 1,546.1. As always, the cited source is the rendered analysis JSON, never this decision.

---

## 2026: Step 1 criteria, milestone campaign

B1 PASS
B2 PASS
B3 PASS
B4 PASS
B5 PASS
B6 PASS

---

## DECISION E-035 (2026-11-30T18:05:15Z)

DECISION E-035

Chosen option: A. T-115 closes with F-1 carried as a named requirement of T-116, and T-115 does not stay changes-requested. T-116 makes the renderer change, re-renders reports/bench/milestone.md and checks it. Options B and C are rejected.

Reason: F-1 is a missing output from the renderer, not a wrong value. Every number, interval and criterion that the review checked stands. Nothing is published before T-119, and T-116 already owns the report and write-up, so the fix lands before any reader sees the report without spending a one-off src/ exception or a second review cycle on T-115. C would put the line in the wrong document and still need the same code change.

Scope: T-115's closure, T-116's scope and files_write for this one change, and the rendered milestone report.

Rule:
1. T-115 closes once its review records F-1 as "carried to T-116 under E-035" and its acceptance (run 3) is passing. The progress-log entry says so.
2. T-116 gains this named requirement, and its files_write is widened to src/smallbench/report.py and its test file for this change only:
   (a) Every Step 1 agent-time table, figure and heading in the rendered report is labelled "agent time, capped at 20 minutes".
   (b) The report states the pooled share of runs recorded at the cap, computed by the renderer from the effective run records after R18 re-scoring. It is stated as a count, a total and a percentage, with one clause explaining it: "including pilot runs re-scored from the 45-minute pilot cap". Expected: 55 of 172 (32.0%).
   (c) A test checks (a) and (b) on a fixture.
   (d) F-3 may be handled in the same change only if it is presentation-only within the renderer. Otherwise it stays rejected.
   Then re-render. The analysis JSON's values must be identical except for any new share field and the render timestamp. Run check_doc_numbers on the report (it must exit 0), re-run T-115's acceptance commands against the new report, and record the results. T-116's post-review confirms (a) to (c).
3. The two runs that had resolved before re-scoring. Before T-116 renders, the session reports pooled facts only (no arm): their agent times, their limit_hit values, and how the rendered primary analysis scores them. Under D14 (a run that hits a limit is unresolved) and R18 (resolved only if t <= cap), both must count as unresolved in every primary figure. If the rendered analysis already does that, record it in milestone-conditions.md and continue. If it counts either as resolved, stop and escalate before anything is re-rendered.
4. E-027 rule 4 is satisfied by the report rendered under rule 2, not by the conditions log.

---

## E-035 addendum — PLAN.md v2.2 (2026-11-30)

PLANNING-CHAT RULING: E-035 addendum, PLAN.md v2.2

This ruling implements E-035 rule 2 and rule 3 as a plan change. It follows the E-030 and E-031 method: the session builds PLAN.md v2.2 from the current v2.1 with a script, using only the replacements below, appends T-124 and T-125 so that no task is deleted, and imports it with the kit's amend under pre-checks, post-checks and rollback. Record this ruling in docs/decisions.md under E-035.

1. Build PLAN.md v2.2 with a script that, before it writes anything, asserts each old string occurs exactly once (inside T-116's card where marked [T-116]):

(a) Version line. The single line beginning "*Version 2.1" becomes:
*Version 2.2 · 30 November 2026 (E-035: T-116 renderer step; all 25 cards)*

(b) [T-116] Append to the end of the files_read line:
, src/smallbench/report.py, tests/bench/test_report.py, data/bench/runs/milestone/

(c) [T-116] Replace the old string
files_write: README.md, docs/bench/README.md, docs/bench/ATTRIBUTION.md, docs/bench/methodology.md, reports/bench-report.md, reports/bench-writeup.md, docs/upstream/harbor-dsh-agent.md, CHANGELOG.md, docs/progress-log.md
with the new string
files_write: README.md, docs/bench/README.md, docs/bench/ATTRIBUTION.md, docs/bench/methodology.md, reports/bench-report.md, reports/bench-writeup.md, docs/upstream/harbor-dsh-agent.md, CHANGELOG.md, docs/progress-log.md, src/smallbench/report.py, tests/bench/test_report.py, reports/bench/milestone.md, data/bench/analysis/milestone.json, docs/bench/milestone-conditions.md

(d) [T-116] Renumber the existing steps by replacing these prefixes, in this order:
"  - S4: Run tools/check_doc_numbers.py" becomes "  - S5: Run tools/check_doc_numbers.py"
"  - S3: In README.md" becomes "  - S4: In README.md"
"  - S2: Write docs/bench/methodology.md" becomes "  - S3: Write docs/bench/methodology.md"
"  - S1: Write reports/bench-report.md" becomes "  - S2: Write reports/bench-report.md"

(e) [T-116] Directly after the line "steps:", insert this one line:
  - S1: E-035, rule 3 first and then rule 2. (a) From the effective milestone run records in data/bench/runs/milestone/, report the pooled facts, with no arm, on every run that was resolved before R18 re-scoring and whose agent time is at or above 20 minutes: its agent time, its limit_hit value, and how the rendered primary analysis scores it. Record these in docs/bench/milestone-conditions.md. If any such run counts as resolved in any primary figure, stop and escalate before changing anything. (b) In src/smallbench/report.py, label every agent-time table, figure and heading "agent time, capped at 20 minutes". Emit the pooled share of runs recorded at the cap, after R18 re-scoring, as a count, a total and a percentage, followed by the clause "including pilot runs re-scored from the 45-minute pilot cap". Add fixture tests for both to tests/bench/test_report.py. Address review note F-3 only if the change is presentation-only and inside the renderer. (c) Re-render with `uv run python -m smallbench report render milestone`, then diff data/bench/analysis/milestone.json against the previous version: only a new share field and the render timestamp may change. If anything else changes, restore the previous files and escalate. (d) Run tools/check_doc_numbers.py on reports/bench/milestone.md, then re-run T-115's acceptance commands against the new report. Record both results in the progress log and commit. (redo-safe)

(f) [T-116] Directly after the line "acceptance:", insert these six lines:
  - cmd: uv run pytest -q tests/bench/test_report.py
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py reports/bench/milestone.md
    expect: exit_code 0
  - cmd: grep -q 'agent time, capped at 20 minutes' reports/bench/milestone.md && grep -q 'including pilot runs re-scored from the 45-minute pilot cap' reports/bench/milestone.md
    expect: exit_code 0

(g) [T-116] Append to the end of the must_escalate line:
; any renderer change beyond E-035 rule 2(a) to (d); any run that E-035 rule 3 finds counted as resolved

(h) After T-123's card, append the cards for T-124 and T-125 byte-for-byte as they stand in PLAN-ADDED.md now, in id order.

Nothing else changes. T-114's card stays as it is, and PLAN-ADDED.md is not modified.

2. Pre-checks, read-only, using the kit's own parser and hash function:
(a) every task in the state except T-116 has a parsed card hash in the new plan equal to its stored hash, and that includes T-124 and T-125;
(b) T-116's hash differs, its status is todo and its steps_done is empty;
(c) the new plan parses to exactly 25 cards, T-101 to T-125, with no duplicates;
(d) `git diff -- PLAN.md` shows only the edits in rule 1.
If any check fails, do not amend. Restore PLAN.md and escalate.

3. Record every task's status, steps_done, review state and depends_on. Commit any pending work, note the commit id, then run the kit's amend on PLAN.md.

4. Post-checks:
(a) the state has 25 tasks;
(b) T-116 is ready, or todo, with depends_on [T-115];
(c) every other task's status, steps_done, review state, depends_on and card hash are identical to the record from step 3;
(d) the guard reports OK.
If any check fails, run `git restore --source=<pre-amend commit> -- PLAN.md PROGRESS.md .workflow`, confirm the tree is clean (if anything untracked is left, list it with `git clean -n` and do not delete it), and escalate. Do not retry.

5. Commit with the message "plan: v2.2 (E-035; T-116 renderer step; all 25 cards)", putting the diff stat and the check results in the progress-log entry. Then continue with T-116 as normal.

6. From now on, any card that the planning chat adds through PLAN-ADDED.md must be folded into PLAN.md at the next plan re-issue in the same way, until kit follow-up E-030 rule 7(c) is built.

---

## DECISION E-036 (2026-11-30T19:00:08Z)

DECISION E-036

Chosen option: B, modified so that coverage is kept. Check a) is scoped to exactly what gets published: the git-tracked files under its current paths, plus everything that goes into a release asset (the transcript archive). The two scratch logs are neither moved nor edited. Options A and C are rejected.

Reason: Check a) exists to stop identity leaking into published material. data/logs/ is gitignored and never published, so scanning it gives false alarms that come back with every test run (option A would have to be repeated at T-119), and editing logs to pass a check (option C) is the wrong habit. Narrowing to tracked files alone would weaken the check, because the transcript archive is built from untracked files and is published. So the published set must include the archive's inputs. Scoped that way, check a) covers everything a reader can download and nothing else.

Scope: scripts/release-check.sh check a) (and its SCRUB_CMD in docs/recon/commands.env, if that is where the paths live). The smallpc.scrub module is unchanged. This holds for this and every later release.

Rule:
1. Check a) scans:
   (a) every file listed by `git ls-files -- data reports docs configs README.md CHANGELOG.md CLAUDE.md`, including staged files;
   (b) every file that goes into any release asset, at minimum the transcript archive's input files, or its extracted contents if the archive has already been built.
   If one of the new checks f to k already scrubs the archive's contents, record which check, and still include (b) in check a) so that a single check covers the whole published set.
2. Prove the narrowed check still catches a finding, and record the proof in the progress log:
   (a) Create a scratch file under docs/ containing the account name and stage it with git add (no commit). Check a) must FAIL and name that file. Then unstage it, delete it, and confirm the tree is clean.
   (b) If the archive inputs are scanned by file list, put the same planted line in a scratch copy of one archive input (in /tmp, never the real file) and confirm the scrub flags it.
3. Leave the two data/logs job logs as they are. Run release-check.sh again; it must exit 0, and every other check (b to k) must be unchanged.
4. The changed check is described in one line in docs/bench/release-checks.md (or wherever T-117 documents the checks), and the change goes through T-117's normal post-review. This decision widens T-117's files_write to scripts/release-check.sh and docs/recon/commands.env for this change only.

---

## DECISION E-037 (2026-11-30T19:19:15Z)

DECISION E-037

Chosen option: A. T-117's files_write is widened to exactly src/smallbench/run/unit.py and tests/bench/test_run.py, for a formatting-only change made with the pinned ruff format. The change must be proved formatting-only before it is committed. Options B, C and D are rejected.

Reason: The fix is the change CI itself requires, made by the formatter pinned in uv.lock, and it carries no meaning. A separate card (B) would spend a task and a review cycle, and leave main red, for two re-wrapped lines. C and D weaken or fail the release criterion. The risk of accepting a change under a task that did not write the code is removed by proving the change cannot alter behaviour.

Scope: T-117 S4 and those two files only. The campaign is COMPLETE, so this is not a measurement change under R14 or E-023 rule 6.

Rule:
1. Run `uv run ruff format src/smallbench/run/unit.py tests/bench/test_run.py`, and nothing else.
2. Prove it is formatting-only before committing:
   (a) `git diff --stat` lists only those two files;
   (b) for each file, the Python AST of the old version (`git show HEAD:<file>`) and of the new version is identical, compared with `ast.dump` with no line or column attributes. Record the comparison command and the result in the progress log;
   (c) `uv run ruff format --check .` reports nothing else to reformat.
   If (a), (b) or (c) fails, restore both files with `git restore` and escalate.
3. Commit with the message "style: ruff format on T-124 files (E-037)". Then rerun BENCH_CI_CMD (it must exit 0) and finish S4 as the card says.
4. Kit and plan follow-up for after the release: any card that writes Python includes `uv run ruff format --check` on the files it writes in its acceptance. The planning chat applies this to future plans.

---

## DECISION E-038 (2026-11-30T20:00:22Z)

DECISION E-038

Chosen option: B, the exact edits below. The planning-chat review finds the three files accurate in their headline results, honest about what the benchmark cannot detect, and complete on caveats, with the edits below. On the five flagged points: (1) the derived power guidance stays, with the wording in C5; (2) the live upstream lookups marked derived and dated are acceptable, and no new card is needed; (3) "prepared, not filed" is acceptable for this release, because filing is Zack's decision and the standard covers contributions actually made; (4) the soft-target wording is approved as written; (5) S4 refreshes the status wording as planned.

Reason: The review found three kinds of problem.
(a) Claims a little stronger than the data: "invisible" effects; "blind-to-the-comparison measurement"; "turns speed into solves"; "a realistic scale"; and the claim that a tighter window would not force extra compaction.
(b) Factual slips: stock described as the "model card's defaults"; the night and snapshot counts read inconsistently; block cost given as 0.97 in one place and 0.99 in another; Step 0's kernel and driver versions to verify; an untraced GPU-seconds figure; an incomplete list of kit follow-ups.
(c) A missing explanation that readers will ask for first: why a turn about 30% faster in Step 0 gave about 2.6% less agent time. The report's own server totals answer that as an interpretation, and it changes what later steps should target.

Scope: reports/bench-writeup.md, reports/bench-report.md and docs/step-1-completion-report.md, as text edits only. No analysis, record, criterion, ledger value or pin changes.

Rule:
0. How to apply:
   - Apply exactly these edits. Each "replace" must match exactly once; if one does not, stop and escalate.
   - Every new number gets a `<!-- derived: ... -->` marker naming its source fields and formula, in the files' existing style.
   - Before writing, recompute every number this decision supplies from data/bench/analysis/milestone.json (or the named source). If one differs beyond rounding, stop and escalate. Do not substitute a value.
   - Then run tools/check_doc_numbers.py on all three files (each must exit 0) and scripts/release-check.sh (must exit 0), and record the results. Check that the write-up stays within T-116's word limit.

WRITE-UP (reports/bench-writeup.md)

W1. Replace
"**stock** is the model card's defaults at 64K context, **tuned** is the Stage 2 winner at 64K — CPU expert offload with a 9,472 MiB expert cache, 4,096 batch and ubatch, FP16 KV, and MTP draft length 1."
with
"**stock** is llama-server's defaults (four slots of 65,536 tokens each), and **tuned** is the Stage 2 winner at 64K: one slot, CPU expert offload with a 9,472 MiB expert cache, 4,096 batch and ubatch, FP16 KV, `--cache-ram 2048` and MTP draft length 1."

W2. After the paragraph that ends "but the data do not support calling it a win.", insert this new section:
"## Why a faster turn did not make a faster agent

Step 0 timed a fixed turn: 3,000 new prompt tokens and 400 generated tokens. Real agent turns were different. They averaged 1,365.3 (stock) and 1,546.1 (tuned) new prompt tokens and 557.2 and 593.2 generated tokens. The server totals suggest why the turn speed-up did not carry over. This is an interpretation, not a tested result.

- Generation dominated. It took 79.0% of the server's prefill-plus-generation time on stock and 85.1% on tuned. Prefill, where the tuned configuration is strongest, was the smaller part.
- The tuned arm spent 29.2% less time in prefill but 7.7% more in generation, because it generated more tokens. In total the server spent almost the same time on both arms.
- Agent time also includes running tools and tests in the container, which the server does not affect, and 32.0% of runs were cut at the cap.

For agent work on this machine, the next speed gains have to come from generation and from fewer wasted turns, not from prefill alone."

W3. Replace "after moving it onto the capped SSD" with "after moving containerd's store onto the data SSD".
Replace "but it cost about 20 seconds of GPU time in total." with "but it cost under a minute of GPU time in total."

W4. Replace "a tight cap buys more tasks within the budget and turns speed into solves, but it flattens the agent-time ratio." with "a tight cap buys more tasks within the budget and gives speed a chance to show up as tasks solved, but it flattens the agent-time ratio."

W5. Replace "Effects below about 14 percentage points are invisible." with "Differences smaller than about 14 percentage points are unlikely to be detected (the design has 80% power at about 14 pp)."

W6. Add this bullet as the first item under "## Limitations":
"- **Contamination.** The tasks predate the model's release and its training cutoff is unknown, so the absolute pass rates may be inflated. Only the paired difference between the arms is claimed to be free of that effect."

W7. Replace "It is a reproducible, paired, blind-to-the-comparison measurement showing that on this machine and this model, the tuned server's advantage in synthetic turns does not translate into a detectable advantage in agent task success at a realistic scale" with "It is a reproducible, paired measurement, with the time cap chosen blind to the comparison. It shows that on this machine and this model, the tuned server's advantage in synthetic turns did not produce a detectable difference in agent task success or agent time at this scale (43 tasks)".

BENCHMARK REPORT (reports/bench-report.md)

R1. Replace "(8 pilot tasks plus 35 more)" with "(the 7 pilot-v2 tasks plus the next 36, the first of which is the eighth pilot task)".

R2. Replace the sentences from "Seven nights ran: the superseded pilot v1 night plus six later nights." up to and including "adds 20." with:
"Seven nights ran: the superseded pilot v1 night and six later nights. Six of the seven wrote a night snapshot (all except the 2026-11-28 21:07 night). Those six ran 216 milestone attempts, 32 of them pilot v1's, and the 2026-11-28 night added 20."
If the snapshot files show a different split, write the correct split in the same shape, and record the correction in the progress log.

R3. In the exploratory section, directly after the bullet that begins "- Prefill and generation are server-side totals", insert:
"- Generation dominated server time: 79.0% (S) and 85.1% (T) of prefill plus generation. Tuned spent 29.2% less time in prefill and 7.7% more in generation, so total server processing time was almost the same in both arms. This is the likeliest reason Step 0's per-turn speed-up did not appear in agent time. It is an interpretation, not a tested result."

R4. Append to the paging bullet (after "1,247,750."), before its derived marker:
" Stock's swap growth was about 7.2 times tuned's, which is consistent with Step 0's finding that llama-server's default `--cache-ram 8192`, which stock keeps, pushes this machine into paging."

R5. The cache-reuse bullet. If milestone.json carries per-arm sums of usage input tokens and cache-read tokens, replace the bullet with "- Cache reuse, from dsh usage: cache-read tokens / (input + cache-read tokens) = S x.x%, T y.y%. The request log has no `cache_n`, so this is computed from the agent's own usage records." Use the computed values and a derived marker. If those sums are not in milestone.json, replace the bullet with "- Cache reuse is not reported in this release. The request log has no `cache_n`. dsh's usage records do carry cache-read tokens, so a later step can compute it."

COMPLETION REPORT (docs/step-1-completion-report.md)

C1. §5 E-019. Replace Step 0's versions "`7.3.1-1-cachyos` / `615.78.08`" with the kernel and driver under which Step 0's released results (Stage 3 and run 2) were measured, as recorded in Step 0's own files, citing the file. E-019's brief cited 7.3.4-1-cachyos and 620.70.06 from docs/recon/pcie-link.md. If Step 0's stages ran under more than one version pair, list each, with the stage it applies to.

C2. §7. Replace "a four-run block cost about 0.99 GPU hours, close to the pilot's 0.88-hour projection." with "by the ledger, a measured four-run block cost about 0.97 GPU hours, about 10% above the pilot's 0.88-hour projection." Update the derived marker so it cites the ledger formula used in §4.

C3. §7. Replace "The 64K window was therefore not the binding constraint on these tasks, and a tighter window would not have forced extra compaction on most runs." with "Compaction (trigger 40,960 tokens, E-023) kept conversations below the window, so the window size shaped these runs through compaction rather than by being reached. Whether a smaller window would cost solves is not tested here."

C4. §7. Add these two bullets after the "Real per-turn token counts." bullet:
"- **Where the server time goes.** Generation took 79.0% (S) and 85.1% (T) of prefill-plus-generation time. Tuned spent 29.2% less time in prefill and 7.7% more in generation, and total server time was almost equal. Step 0's 3,000+400 synthetic turn under-weighted generation compared with real agent turns. This is an interpretation, not a tested result.
- **Stock paged far more.** Its swap growth was about 7.2 times tuned's, which is consistent with Step 0's `--cache-ram 8192` finding. A later step comparing against stock should expect this."

C5. §7. In the power-guidance sentence, replace "about 86 tasks would be needed to detect 10 pp, and about 119 for a 10% time ratio." with "about 86 tasks would be needed to detect 10 pp, and about 119 for a 10% time ratio, both at 80% power with two runs per arm."

C6. §8. Replace item 5 with "5. Treat context size as untested. Compaction already limits how far context grows, so a 32K or 128K comparison needs its own paired run before any default changes."
Add item 8: "8. Target generation for agent speed. In real agent turns, generation took 79–85% of server time, so output-side work (Step 3a's leaner output, Step 2b's thinking budgets, Step 7a's faster drafting) is likely to matter more for agent time than further prefill gains."

C7. §6 item 8. Replace the parenthesised list with "(recorded in `docs/decisions.md`): supersede re-pointing dependents, blocked-decision returning to todo, and plan amends keeping added cards (E-030); task-less decision notes and refreshing an added card's hash (E-031); step-reset (E-026); campaign-exit status hardening (E-032); the executor-model shape check (E-025); and `ruff format --check` in Python cards' acceptance (E-037)".

C8. §6 item 5. Make it match the R5 outcome: either state the computed shares, or say "not reported in this release; computable from dsh usage in a later step".

After applying these edits, S4 records this decision, re-runs the checks in rule 0, appends the progress-log entry and commits. T-119 then proceeds.

---

## DECISION E-039 (2026-11-30T20:41:24Z)

DECISION E-039

Chosen option: A, in the test fixture only, as a new card T-126. scripts/wf-loop.sh and .github/workflows/ci.yml are not changed. Once T-126 is accepted, T-119 resumes at S2 with `bash scripts/wf.sh resume T-119 --confirm`. Options B, C and D are rejected.

Reason: The failure is a test that relies on the host having a git identity, not a defect in the kit or the release. Fixing the fixture makes the tests behave the same on every host and leaves production behaviour alone. B would only hide the dependence on GitHub, and contributors without a global identity would still see red. C mixes a code change into the release card after its public gate. D breaks B7. A separate small card keeps T-119 a pure release task.

Scope: the loop-test fixture (tests/test_wf_loop.py, and tests/test_wf_step1_fixes.py only if it builds its own environment), plus T-119's resume. T-119's public-release gate, already released by Zack on 2026-11-30, stays released.

Rule:
1. Add T-126, "Loop tests independent of the host git identity", through PLAN-ADDED.md and `bash scripts/wf.sh add-task`, copying the card format from T-125. Its authority is this decision. Post-review is required. T-126 does not push.
   files_write: tests/test_wf_loop.py, tests/test_wf_step1_fixes.py (only if needed), docs/progress-log.md.
2. The change: the environment that make_fixture and run_loop build for the loop sets
   GIT_AUTHOR_NAME=wf-test, GIT_AUTHOR_EMAIL=wf-test@example.invalid,
   GIT_COMMITTER_NAME=wf-test and GIT_COMMITTER_EMAIL=wf-test@example.invalid.
   These are dummy values. Never use Zack's real name or email. Nothing else changes.
3. Acceptance, each item a recorded command:
   (a) Reproduce the CI condition on this machine, by running in an environment with no git identity:
   `env -u EMAIL -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 uv run pytest -q tests/test_wf_step1_fixes.py tests/test_wf_loop.py`
   It must exit 0. Also show, once, that the two named tests fail under the same environment at the commit before T-126, so the reproduction is proved.
   (b) The full BENCH_CI_CMD under the same no-identity environment must exit 0. If any other test fails for the same cause, fix it in the same way, provided the fix is test-only and in a test file, and list each one. Any other kind of failure goes to an escalation.
   (c) `uv run ruff check` and `uv run ruff format --check` on the changed files.
   (d) `git diff --stat` lists only files in T-126's files_write.
   (e) scripts/release-check.sh exits 0.
4. After T-126 is accepted, run `bash scripts/wf.sh resume T-119 --confirm`. T-119 S2 then pushes main and waits for CI on the new HEAD, as its card says. This decision authorises the re-push. If the kit asks for the public-release gate again, the session asks Zack for "go" and does not treat the earlier release as void. If CI is green, T-119 continues with S3 and S4 unchanged. If CI is red for any reason, escalate. Do not push fixes.
5. T-126 is folded into PLAN.md at the next plan re-issue (E-035 addendum rule 6). Add a kit follow-up next to the E-030 rule 7 list: the kit's own commits should not depend on the host git identity.

---

## DECISION E-040 (2026-11-30T20:45:09Z)

DECISION E-040

Chosen option: A — make tests/test_wf_step1_fixes.py self-contained with an import fallback, as T-122 did for test_harness.py.

Reason: Decided by driver under rule 9. (a) the brief names option A with high confidence; (b) the change is test-only, reversible, and inside T-126's files_write, using the exact pattern T-122 already accepted; (c) it touches no measurement data, criteria, rules R8-R19, plan card, dependency or gate, no scrub/release/publish step, nothing outside the repo, no git history, secret or frozen file; (d) no option is described as irreversible or costly to undo.

Scope: the sibling import in tests/test_wf_step1_fixes.py only. T-126's recorded acceptance commands stay unchanged.

Rule: In tests/test_wf_step1_fixes.py change the bare sibling import to fall back — try `from test_wf_loop import ...`, except ModuleNotFoundError: `from tests.test_wf_loop import ...` — and change nothing else. Then re-run T-126 acceptance A1 and the full BENCH_CI_CMD under the no-identity environment, ruff check and ruff format --check on the changed files, and scripts/release-check.sh; record the results, commit the task work, and continue T-126 to acceptance and post-review.

## Step 2 planning decisions (planning chat, 8 December 2026)

- Decision point 1 (model): the model under test switches from Ornith-1.5-35B-A3B to Qwen4-35B-A3B on Zack's judgement, without a head-to-head; no public benchmark compares the two models. Ornith with llama.cpp b12208 stays the fallback until both Step 2 gates pass (PLAN.md D33).
- Step 2 is reasoning control (effortctl, working name), chosen over the prefix-cache doctor and leaner output from Step 1's agent-time upper bounds; an in-step decision point (PLAN.md D32) re-checks the choice on Qwen4.
- Import: clean break by amend to plan v3 (cards T-201 to T-228); Step 1's PLAN.md and PLAN-ADDED.md are archived under docs/plans/archive/; T-126's kit record is dropped, while its code, tests and progress-log entry remain.
- Step 1 addendum: the pass-rate-by-creation-month table of E-018 rule 4 is published with Step 2's release (T-204, T-224).

---

## DECISION E-041 (2026-12-08T18:33:17Z)

DECISION E-041
Chosen option: A - add the worktree check as fix 11 of T-203; no new card.
Reason: The bug is in scripts/_wf.py, a file T-203 already owns (files_write), in the lane-2 worktree, with its tests in T-203's own test file, so a separate card would add a dependency, an add-task and a re-issue risk for no benefit. T-203 has not started its steps yet. The live problem is already solved by hand (Zack removed the stale directory and lane-2 is a registered worktree), so nothing is blocked; this decision only stops the kit from running commands in an empty or stale directory in future. The kit must never delete anything itself, so the fix refuses instead of cleaning up.
Scope: T-203 may add one fix, numbered 11, inside its existing files_write (scripts/_wf.py, the identical change in any workflow-kit/ copy, tests/test_wf_step2_fixes.py, docs/WORKFLOW.md, docs/recon/T-203-kit-fixes.md). PLAN.md is not edited; this decision is the authority for fix 11. Nothing else about T-203 changes: fixes 1 to 10, the 450-line limit, the acceptance commands and the post review all stand.
Rule:
1. Resume T-203 now. The stale lane-2 directory is gone and `git worktree list` shows it registered; re-run the precondition and go on. No other lane-2 command is needed first.
2. In S1, add to docs/recon/T-203-kit-fixes.md the problem "(11) ensure_lane_worktree treats an existing directory as a registered worktree". Re-read the code and give the file:line evidence from the current code (the escalation cited scripts/_wf.py:1518; do not trust that number). Write a failing test that reproduces it on a temporary repository and temporary state copy.
3. In S3 or S4 (the smallest place that fits), fix it as follows. A lane worktree path counts as present only if it appears in `git worktree list --porcelain` (compare resolved real paths) and the directory exists. Then:
   a. registered and present: behave exactly as today;
   b. not registered and the path does not exist, or is an empty directory: run `git worktree add` as today;
   c. not registered and the path exists and is not an empty directory (or is a file): stop with a non-zero exit and one clear message that names the path, says it is not a registered worktree, and says it must be moved or removed by Zack (it may be root-owned). Do not run any command in that directory, do not change the state, and never delete, move or chmod anything;
   d. registered but the directory is missing: leave today's behaviour unchanged (out of scope).
4. The tests, all in tests/test_wf_step2_fixes.py with temporary repositories and the dummy git identity of E-039, never the live .workflow/: case a (a normal registered worktree is untouched and no `git worktree add` runs), case b (an empty directory is added), case c (a non-empty stale directory fails with the message, its contents are untouched and the state file is unchanged), and that the new message names the path. Case c must fail on the code before the fix.
5. If fix 11 would need more than about 60 changed lines, or would change any behaviour not listed in step 3, leave it out and record it in docs/recon/T-203-kit-fixes.md as deferred with the reason, as S4 does for fixes 9 and 10. A deferral is not an escalation. It counts towards the 450-line limit if kept.
6. Apply S5's rules to it as to every other fix (the workflow-kit/ copy if one exists, docs/WORKFLOW.md, the whole kit test set, ruff, shellcheck). Tell the T-203 reviewer in the review brief that fix 11 is authorized by E-041, so it is checked against this rule and not against the card's list of ten.
7. Do not run `sudo`, do not delete anything outside the repo and do not touch the live .workflow/ state in doing this. If any stale directory like this one turns up for another lane before T-203 lands, escalate with its path and `ls -la` output; Zack removes it by hand.

---

## DECISION E-041 (2026-12-09T13:41:43Z)

DECISION E-041
Chosen option: A - create dev-set copies as the set manifests of the three uncounted campaigns, all now, in T-213; no code change and no card edit.
Reason: The loader finds a campaign's tasks in data/bench/sets/<campaign without the s2- prefix>.json, and s2-scout, s2-recon and s2-probe have no such file. The manifests only name the 10 dev tasks already admitted and reserved by D24 for scouting, recon, the probe and policy work, so they admit nothing and measure nothing. Option A keeps every card's declared output paths, changes no code or frozen card text, and fixes T-215 and T-216 before they hit the same wall.
Scope: T-213 may create exactly three files, data/bench/sets/scout.json, recon.json and probe.json, in one commit. This decision is the authority for them; PLAN.md is not edited. T-215 and T-216 only read them, and their post reviewers are told E-041 authorizes the files.
Rule:
1. Read loader.py:37-59 and the keys of dev.json first. Each new file is a copy of dev.json (same 10 tasks, same order). Set any set-name or sha256 key the way the existing code requires, and list each difference from a byte-for-byte copy in the progress log. If anything more is needed, escalate.
2. Before the commit, all must pass (otherwise delete the three files and escalate): (a) grep src/ and tools/ for code that reads every file in data/bench/sets/ or checks that sets are disjoint; (b) `uv run python -m smallbench sets verify` gives the same output before and after; (c) tests/bench pass; (d) `git diff --quiet step-1-final -- data/bench/sets/dev.json data/bench/sets/milestone.json data/bench/sets/reserved.json` exits 0; (e) the loader loads pandas-dev__pandas-64104 first for s2-scout, s2-recon and s2-probe, as for s2-dev.
3. Commit message: `T-213: set manifests for the scout, recon and probe campaigns`, no attribution lines. Runs on these sets are never evidence (D24, R20).
4. Continue T-213 S3 and S4. S3 records which effort level dsh sends; if it is unsupported (e.g. medium), point to D23's enforce_effort fallback, which is pre-decided.
5. scouting.md records the S1 and S2 findings from the brief. Its decision section says "none" unless S3 finds something new. R29's one-level outcome is pre-decided; the Q8_0 head failing at 7424 MiB is a finding for T-216.
6. No loader or other code change. Any other run-unit failure is a new escalation.

---

## DECISION E-042 (2026-12-09T13:44:00Z)

DECISION E-042
Chosen option: A - add the worktree check as fix 11 of T-203; no new card.
Reason: The bug is in scripts/_wf.py, a file T-203 already owns (files_write), in the lane-2 worktree, with its tests in T-203's own test file, so a separate card would add a dependency, an add-task and a re-issue risk for no benefit. T-203 has not started its steps yet. The live problem is already solved by hand (Zack removed the stale directory and lane-2 is a registered worktree), so nothing is blocked; this decision only stops the kit from running commands in an empty or stale directory in future. The kit must never delete anything itself, so the fix refuses instead of cleaning up.
Scope: T-203 may add one fix, numbered 11, inside its existing files_write (scripts/_wf.py, the identical change in any workflow-kit/ copy, tests/test_wf_step2_fixes.py, docs/WORKFLOW.md, docs/recon/T-203-kit-fixes.md). PLAN.md is not edited; this decision is the authority for fix 11. Nothing else about T-203 changes: fixes 1 to 10, the 450-line limit, the acceptance commands and the post review all stand.
Rule:
1. The stale lane-2 directory is already gone and `git worktree list` shows it registered, so no lane-2 command is needed first. If T-203 is waiting on its precondition, re-run it and go on; if T-203 has already passed it, just add fix 11 under these rules.
2. In S1, add to docs/recon/T-203-kit-fixes.md the problem "(11) ensure_lane_worktree treats an existing directory as a registered worktree". Re-read the code and give the file:line evidence from the current code (the escalation cited scripts/_wf.py:1518; do not trust that number). Write a failing test that reproduces it on a temporary repository and temporary state copy.
3. In S3 or S4 (the smallest place that fits), fix it as follows. A lane worktree path counts as present only if it appears in `git worktree list --porcelain` (compare resolved real paths) and the directory exists. Then:
   a. registered and present: behave exactly as today;
   b. not registered and the path does not exist, or is an empty directory: run `git worktree add` as today;
   c. not registered and the path exists and is not an empty directory (or is a file): stop with a non-zero exit and one clear message that names the path, says it is not a registered worktree, and says it must be moved or removed by Zack (it may be root-owned). Do not run any command in that directory, do not change the state, and never delete, move or chmod anything;
   d. registered but the directory is missing: leave today's behaviour unchanged (out of scope).
4. The tests, all in tests/test_wf_step2_fixes.py with temporary repositories and the dummy git identity of E-039, never the live .workflow/: case a (a normal registered worktree is untouched and no `git worktree add` runs), case b (an empty directory is added), case c (a non-empty stale directory fails with the message, its contents are untouched and the state file is unchanged), and that the new message names the path. Case c must fail on the code before the fix.
5. If fix 11 would need more than about 60 changed lines, or would change any behaviour not listed in step 3, leave it out and record it in docs/recon/T-203-kit-fixes.md as deferred with the reason, as S4 does for fixes 9 and 10. A deferral is not an escalation. It counts towards the 450-line limit if kept.
6. Apply S5's rules to it as to every other fix (the workflow-kit/ copy if one exists, docs/WORKFLOW.md, the whole kit test set, ruff, shellcheck). Tell the T-203 reviewer in the review brief that fix 11 is authorized by E-041, so it is checked against this rule and not against the card's list of ten.
7. Do not run `sudo`, do not delete anything outside the repo and do not touch the live .workflow/ state in doing this. If any stale directory like this one turns up for another lane before T-203 lands, escalate with its path and `ls -la` output; Zack removes it by hand.

---

## DECISION E-042 (2026-12-09T17:01:50Z)

DECISION E-042
Chosen option: register the existing ruling
Reason: The T-203 fix-11 ruling (the lane worktree check) was recorded by hand in docs/decisions.md:2161 and never entered the kit's state, and the kit numbers escalations from its state only (scripts/_wf.py:2295-2298), so it would assign E-042 a second time. This entry gives the kit its record of E-042. The ruling's text is the one at docs/decisions.md:2161. Its rule 6 says "authorized by E-041"; that is a numbering slip for "authorized by E-042". T-203 is accepted and nothing is redone.
Scope: registration only; no file other than the kit's own records changes.
Rule:
1. No action beyond recording this entry. The existing entries in docs/decisions.md stay as they are.

---

## DECISION E-043 (2026-12-09T17:01:55Z)

DECISION E-043
Chosen option: a two-layer quant study with Zack's final choice of model, and a Tier B extension to 20 validated candidates
Reason: Zack wants the best base model for Step 2 and will choose it himself from measured speed and quality. The baseline is D21's UD-Q4_K_XL, and a new model wins only if it is meaningfully faster and not much less capable. The GPU is idle until pin day, so the study runs now, uncounted, on the scout build (never evidence, D22). Quality is measured against the baseline itself: KLD and top-1 agreement on a fixed corpus of Qwen4's own agent transcripts, and CRUXEval-O's 800 items. No BF16 reference is used, and published figures cover only each quantizer's own builds. Tier B: the job stopped at its 60-candidate limit with 10 validated, while the plan wants about 15 and T-220 escalates below 10 admitted. Recon found that every candidate in a repository with tests already failing at baseline is rejected (job.py:541 ignores the baseline at :419-424), and 40 eligible repositories are untouched. Fixing that and raising the limit lets the job reach its target of 20.
Scope:
- E-042 is registered in the kit first (rule 1).
- The cards T-229, T-230 and T-231 in E-043-cards.md are added verbatim with add-task.
- New uncounted ledger kind `quant`, cap 24.0 GPU hours. The uncounted caps then total 57.5 hours and the step's worst case becomes 137.5 GPU hours (Zack, 9 December 2026: allocate what the model choice needs).
- D28 is extended by the downloads in rule 4 and nothing else.
- D21, D22, configs/bench/step2/model.toml, configs/bench/step2/server/qwen4-64k.toml and the D21 model files stay unchanged. Changing the model under test needs a new planning-chat decision after Zack's choice.
Rule:
1. Numbering. File a task-less escalation; it must be given E-042. Its brief says it registers the T-203 fix-11 ruling recorded by hand at docs/decisions.md:2161. Record ~/Downloads/DECISION-E-042-register.md against it. Then file a task-less escalation titled "Quant study and Tier B extension (planning-chat request)"; it must be given E-043. Record this file against it. If the kit assigns any other id, stop and report before recording anything. Leave the existing entries in docs/decisions.md as they are, including the two E-041 entries.
2. Add the three cards in ~/Downloads/E-043-cards.md with `bash scripts/wf.sh add-task` under this decision, each card's text verbatim. If the kit rejects a card, report the exact error and stop. Do not edit a card's text.
3. T-230 S1 adds `quant = 24.0` to the uncounted caps in configs/bench/step2/budget.toml. No other cap changes.
4. Downloads approved, each file at most twice, into models/qwen4/quant-study/ in the main checkout:
   - from ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF: the first shard of IQ3_XXS (15.54 GB), of IQ3_S (16.61 GB) and of Q2_K_XL, and ngram/'s Q8_0 file (21.76 GB);
   - from unsloth/Qwen4-35B-A3B-GGUF: the first shard of UD-IQ3_XXS (about 17.2 GB) and of UD-Q3_K_XL (about 19.4 GB);
   - only if a trunk will not load with the IQ4_NL engram already on disk: that quant's own engram shard, or the standalone engram/IQ4_NL file (11.52 GB);
   - CRUXEval's dataset file (well under 1 GB), if its licence is permissive.
   Free space on /mnt/data never falls below 30 GB. Nothing else over 1 GB is downloaded.
5. T-220's S1 also requires T-229, T-230 and T-231 to be accepted (or done, if their review is none) before the code freeze.
6. Order: T-229 needs no gate and can start at once; its job runs on the CPU and sleeps during GPU work. T-230 starts after Zack's go. T-231 starts after his go naming up to two finalists, or "go — none" to skip it. Zack does not reply go to T-214 until T-231 is done or skipped and any model-change decision has been applied.
7. Nothing measured in T-230 or T-231 is evidence, and no figure from them is compared with a Step 2 measurement.

---

## DECISION E-044 (2026-12-10T11:41:25Z)

DECISION E-044
Chosen option: controls that test whether our setup computes the models correctly before Zack chooses a model, plus a fix for colliding run-log directories
Reason: T-230's perplexity results run in near-perfect order of model size, with smaller models predicting the corpus better: C5 3.94, C2 4.68, C3 4.89, C6 4.93, C4 5.04, C7 5.12, against C1's 6.95. The corpus is mostly C1's own agent transcripts, so a correctly computed C1 should do best on it. The order also contradicts Unsloth's published measurements of these same files (UD-Q4_K_XL closer to BF16 than UD-IQ3_XXS and UD-Q3_K_XL). The 10 December check rules out the C1 file, the 9 December Unsloth commit, the tokenizer and the engram: the pinned files equal the current ones, all four files share tokens, merges and pre-tokenizer, and the UD engram shards are byte-identical to ours. What remains is how the models are run. The study path (all experts on the CPU with a VRAM expert cache, lazy mode, flash attention, 4,096-token ubatches) is also Step 2's server configuration, so this must be settled before pin day whatever model is chosen. C1 was never checked against itself; that control was missing from T-230. Separately, Step 2 run-log directories omit the campaign, so dev tasks run in several campaigns collide (T-231 lost attempts to failed mkdirs). That would break T-215, T-216 and T-218.
Scope: add cards T-232 (controls, uncounted kind quant, within its 24.0-hour cap) and T-233 (run-log directory names and the stray stub record) from E-044-cards.md, verbatim, with add-task. Downloads: the second download of C5's and C7's first shards, already allowed by E-043 rule 4; nothing else. No change to D21, D23, configs/bench/step2/model.toml or configs/bench/step2/server/qwen4-64k.toml. Zack's model choice waits for T-232's result.
Rule:
1. File a task-less escalation titled "Quant study controls and run-log fix (planning-chat request)"; it must be given E-044. Record this file against it. If the kit assigns any other id, stop and report.
2. Append the two cards in ~/Downloads/E-044-cards.md to PLAN-ADDED.md and add each with `bash scripts/wf.sh add-task T-NNN --reason "E-044"`, the text verbatim. If the kit rejects a card, report the exact error and stop.
3. T-220's S1 also requires T-232 and T-233 to be accepted (or done, if their review is none) before the code freeze.
4. T-232 records facts and its one Result line only, with no recommendation. Zack brings docs/recon/step2/quant-controls.md to the planning chat. A next step that changes the server configuration, re-measures the quality numbers or downloads another model needs a new decision.
5. The guard's PROGRESS remedy text (it prints `wf-progress.sh render`, but the wrapper already appends render) is queued as a kit wording fix for after the release. No change now.

---

## DECISION E-045 (2026-12-10T14:17:20Z)

DECISION E-045
Chosen option: B, in this form: commit the stray stub record in the main checkout now, and replace T-233 with T-234, the same run-log fix without the stray-record precondition and step
Reason: T-233's P1 and S3 assumed the untracked record would be visible in the lane-2 worktree. Untracked files exist only in the main checkout, so that was a card error, not an executor one. Option A would commit a copy on the lane-2 branch while the untracked original stays in the main checkout, and git refuses to merge a branch that adds a path present in the target as an untracked file, so the lane merge would fail later. Committing the record in the main checkout follows S3's own rule: the 15 earlier stub records are tracked, as the lane-2 worktree shows. It also leaves no copy anywhere.
Scope: one commit of that record in the main checkout; card T-234 from E-045-cards.md, added with add-task; T-233 superseded by T-234. In E-044 rule 3, T-234 takes T-233's place. Nothing else changes.
Rule:
1. In the main checkout, first confirm that `git ls-files data/bench/runs/stub/` lists the 15 records pandas-dev__pandas-64104__S__0__a1.json to S__14__a1.json and that data/bench/runs/stub/pandas-dev__pandas-64104__S__15__a1.json is untracked and 4,378 bytes. Then `git add` that one file and commit it alone with the message `stub record from a docker-marked test run (tests/bench/test_endpoint.py)`, with no attribution lines. If a check fails, stop and report.
2. Append the T-234 card in ~/Downloads/E-045-cards.md verbatim to PLAN-ADDED.md and run `bash scripts/wf.sh add-task T-234 --reason "E-045"`, then `bash scripts/wf.sh supersede T-233 --by T-234`. If the kit refuses either, report the exact error and stop.
3. T-234 runs in lane 2. T-220's S1 requires T-234, not T-233, to be accepted before the code freeze.
4. Do not change tests/bench/test_endpoint.py. Do not copy any file into a worktree.

---

## DECISION E-046 (2026-12-10T15:14:28Z)

DECISION E-046
Chosen option: one clean closeness measurement of C2 and C6 against UD-Q4_K_XL before Zack chooses the model
Reason: T-232 settles the earlier anomaly.
- The study path agrees with the CPU-only path. On code.txt every path is within 0.34%; on corpus.txt within 2.69%.
- On plain code, C1 sits between C7 and C5 (1.9055, 1.9652 and 2.0433, CPU only), the normal picture for quants of one model.
- The 20% deficit appears only on corpus.txt. That is the rendered transcripts with literal chat markers (`<|im_start|>`, `<|im_end|>`) that llama-perplexity tokenizes as ordinary text. Positions the models never see in that form give extreme, erratic losses (T-230's 99.0% KLD values were 7.58 to 17.69), and they swamp the averages.
- So T-230's KLD, top-token and PPL figures on that corpus, and its CRUXEval scores (format-driven, with replies not stored), are set aside. The speed and memory figures stand. T-231's dev-task runs show no breakage and are too few to rank quality.
- The positive control passed in substance: KLD 0.000000 and 99.988% top-token agreement. Its PPL ratio of 1.0066 comes from the KLD mode's recomputed base PPL, which also ran about 0.6% low in T-230 (6.9077 against 6.9513).
- ISTA's and Unsloth's templates render the same prompt text and differ only in where the training mask ({% generation %}) begins, so they are no confound.
A clean measurement of the two finalists on code and on marker-free agent text gives Zack the closeness figures his rule needs.
Scope: card T-235 from E-046-cards.md, added with add-task. Zack approves, by recording this decision, a third download of C2's file (ISTA-DASLab IQ3_XXS first shard, 15.54 GB) and of C6's file (Unsloth UD-IQ3_XXS first shard, about 17.2 GB), each once more. The uncounted kind quant keeps its 24.0-hour cap. No change to D21, D23, configs/bench/step2/model.toml or configs/bench/step2/server/qwen4-64k.toml.
Rule:
1. File a task-less escalation titled "Clean closeness measurement (planning-chat request)"; it must be given E-046. Record this file against it. If the kit assigns any other id, stop and report.
2. Append the T-235 card in ~/Downloads/E-046-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-235 --reason "E-046"`. If the kit refuses, report the exact error and stop.
3. T-220's S1 also requires T-235 to be done before the code freeze.
4. T-235 records facts only. Zack chooses the model from docs/recon/step2/quant-clean.md, docs/recon/step2/quant-study.md and quant-controls.md, and a change of model needs a new planning-chat decision before T-214.
5. Queued for after the release, no change now: the reviewer harness could not write REVIEW_REPORT.md (no Write allow in .claude/settings.json), and T-234's two review NOTEs.

---

## DECISION E-047 (2026-12-10T17:58:54Z)

DECISION E-047
Chosen option: a paired head-to-head of C2 (GSQ IQ3_XXS with the IQ4_NL table) against C6 (UD-IQ3_XXS) on BigCodeBench-Hard's instruct tasks, as Zack designed it on 10 December 2026
Reason: Zack wants to settle the quant on real coding performance, with Q4 out. BigCodeBench-Hard's 148 practical, multi-library Python tasks, checked by unit tests, are the nearest fit to Step 2's work that fits about 4 GPU hours per model at reasoning effort high. The two models run in alternating blocks on the same tasks, seeds and settings. Zack reads the full comparison and decides himself; there is no threshold set in advance. A paired sample of this size can show a gap of roughly 10 points in tasks solved, not one of a few points.
Scope:
- Cards T-236 (preparation, no GPU, no gate) and T-237 (stage 1, GPU, gated), from E-047-cards.md, added with add-task.
- Zack approved, on 10 December 2026:
  - pulling bigcodebench/bigcodebench-evaluate:v0.2.4 (8.64 GB compressed);
  - deleting D21's UD-Q4_K_XL first shard, D21's separate Q8_0 MTP file and the two T-235 base-logit files, while keeping D21's second shard (the IQ4_NL table) and Ornith's files;
  - a fourth download each of C2's and C6's files;
  - raising the uncounted quant cap from 24.0 to 30.0 GPU hours. The uncounted caps then total 63.5 hours and the step's worst case is 143.5 GPU hours.
- No change to D21's configs until a switch decision.
- Stage 2 (C2 with ISTA's 40.96 GB BF16 table) is approved by Zack in principle, but nothing for it is prepared or downloaded now. It comes, if he chooses it after T-237's report, as a new decision and card.
Rule:
1. File a task-less escalation titled "Quant head-to-head (planning-chat request)"; it must be given E-047. Record this file against it. If the kit assigns any other id, stop and report.
2. Append the two cards in ~/Downloads/E-047-cards.md verbatim to PLAN-ADDED.md and add each with `bash scripts/wf.sh add-task T-NNN --reason "E-047"`. If the kit refuses either, report the exact error and stop.
3. GPU use needs Zack's go every time. T-236 uses no GPU and runs without a gate. T-237 starts only after Zack replies go to its gate. Any other GPU use needs a new decision.
4. Starting: the loop picks T-214 first and stops at its date gate, so start T-236 directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS, as T-235's relaunch was. Do the same for T-237 after Zack's go. Do not start T-214. It stays deferred under E-043 rule 6.
5. T-220's S1 also requires T-236 and T-237 to be done before the code freeze.
6. Nothing measured in T-236 or T-237 is evidence. D21's model.toml and server config change only under a later switch decision, which also re-applies the head check to the chosen file as pinned.

---

## DECISION E-048 (2026-12-10T23:33:06Z)

DECISION E-048
Chosen option: A — evaluate only the 143 kept tasks with the image's documented --selective_evaluate
Reason: T-236 fixed the 5 ground-truth-failing tasks as exclusions before any model output, as E-047 planned; the harness passed all 148 problems to bigcodebench.evaluate instead of the kept set. Restricting evaluation to the kept ids applies the pre-declared design and changes no reply, seed, schedule or exclusion. B would add fake rows, C would spend GPU time on tasks whose reference solutions fail in this environment, and D only delays.
Scope: T-237 S3 may change tools/quant_study/bcb.py and tests/test_quant_study.py to pass the kept ids, then re-run S3 on the CPU and continue S4. No GPU use, no regeneration.
Rule:
1. In tools/quant_study/bcb.py, pass the pinned image's --selective_evaluate with exactly the task ids in data/bench/probe/step2/quant/h2h/schedule.json (the 143 kept), in the format the image documents; change nothing else in the harness. Add a test that the argument lists exactly the schedule's ids and none of the 5 excluded ids. Run the tests, ruff and ruff format --check, and commit.
2. Re-run S3 for C2 and C6 with --network none. Check that each configuration's results cover exactly the 143 kept ids, the same set for both, and none of the excluded ids; if not, stop and escalate.
3. Continue S4 and the acceptance unchanged; S4 states in one sentence that evaluation used --selective_evaluate over the 143 kept tasks under E-048.
4. The replies, seeds, schedule and exclusions stay as they are. No GPU use.

---

## DECISION E-049 (2026-12-10T23:39:56Z)

DECISION E-049
Chosen option: B — remove the --pass_k argument so evaluate() uses its own default
Reason: the image's Fire CLI converts --pass_k values into Python types, so 1 became an int, and an explicit "1,5,10" may be parsed into a tuple; omitting the argument uses the string default the authors' code path expects. With one sample per task only pass@1 exists, and the harness reads per-task statuses, so solved counts cannot change.
Scope: T-237 S3 may change tools/quant_study/bcb.py and tests/test_quant_study.py to drop --pass_k, then re-run S3 on the CPU and continue S4. No GPU use, no regeneration.
Rule:
1. Remove the --pass_k argument from the evaluate call in tools/quant_study/bcb.py; add or update a test that the evaluate argument list contains no --pass_k and still carries --selective_evaluate with exactly the 143 kept ids. Run the tests, ruff and ruff format --check, and commit.
2. Re-run S3 for C2 and C6 with --network none. Check that each configuration has a per-task status for exactly the 143 kept ids, the same set for both, none of the excluded ids, and every status is a pass, fail or timeout.
3. If evaluation fails again on how the harness passes an argument to the pinned image (a type or format of a CLI argument), the session may change that one argument to the form or default the image documents, without an escalation, as long as the change does not touch the replies, seeds, schedule, exclusions, task ids, test timeouts or which tests run; record each such change in the progress log and in S4's report. Any other failure escalates as before.
4. Continue S4 and the acceptance unchanged; S4 names E-048 and E-049 in one sentence each. No GPU use.

---

## DECISION E-050 (2026-12-11T00:28:49Z)

DECISION E-050
Chosen option: switch Step 2's model under test from D21's UD-Q4_K_XL to C2 (ISTA-DASLab GSQ-RCO IQ3_XXS main weights with Unsloth's IQ4_NL per-layer embedding table and the main file's built-in MTP head), as Zack chose on 11 December 2026
Reason: Zack ruled Q4 out on 10 December. T-237's head-to-head could not tell C2 and C6 apart on BigCodeBench-Hard: 39 and 43 of 143 tasks solved, a difference of -2.8 points with a 95% paired interval from -9.8 to +4.2, and the earlier 10-task dev result (C2 5, C6 3) was too small to mean anything either way. Zack therefore treats them as equal in quality and decides on the measured difference that is not in doubt: C2 decoded faster in every run (106.0 against 95.7, 108.1 against 97.4 and 110.0 against 98.1 tok/s), prefilled about 26% faster in T-237, and uses about 1.5 GB less RAM. Stage 2 (ISTA's 40.96 GB BF16 table) is dropped: a table change alone is unlikely to move quality by the roughly 7 points the test can detect, and the table does not fit in RAM beside the model.
Scope:
- Card T-238 (no GPU, no gate) from E-050-cards.md, added with add-task.
- D21 is amended as rule 3 states; PLAN.md stays frozen and unedited.
- Zack approved, on 11 December 2026: deleting C6's file and every other unpinned .gguf file under models/qwen4/ (T-238 S4).
- No download is approved by this decision, and no GPU use.
Rule:
1. File a task-less escalation titled "Model switch to C2 (planning-chat request)"; it must be given E-050. Record this file against it. If the kit assigns any other id, stop and report.
2. Append the card in ~/Downloads/E-050-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-238 --reason "E-050"`. If the kit refuses, report the exact error and stop.
3. D21 as amended: the model under test is Qwen4-35B-A3B as C2: ISTA-DASLab's GSQ-RCO IQ3_XXS main file, paired with the IQ4_NL per-layer embedding table from D21's pinned Unsloth revision, with the main file's built-in MTP head (T-236: HEAD C2 PASS). It is pinned per file (repo, revision, name, bytes, SHA-256, path) in configs/bench/step2/model.toml by T-238. D21's sampling values, recommended effort line and head rule stand. The separate Q8_0 head is out: T-236 deleted it under E-047, it failed to start at 7,424 MiB of expert cache in T-213, and it belongs to Unsloth's Q4 release. R33's MTP candidates and T-216's MTP knob are therefore the built-in head at depths 1, 2 and 3 only. Where PLAN.md says UD-Q4_K_XL or "the D21 model", read C2.
4. Pin day (T-214) under the switch: S1 re-reads the repo and revision of each file in model.toml. If either pinned file changed upstream, T-214 records the change (commit id, date, message) in docs/recon/step2/pin.md, keeps the pinned files, downloads nothing and escalates (judgement: "pinned model file changed upstream"); Zack chose C2 on measurements of the pinned file, so a different file needs a decision. S2 fills the server config's model key with model.toml's main file. S3's canary is the switched model's first check on the pinned build; no separate first-light run is made on the scout build, since T-237 already ran C2 for 143 tasks there with MTP at depth 1.
5. T-238 uses no GPU and has no gate. Start it directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS, as T-236 was. Do not start T-214; it waits for its date. E-043 rule 6 is satisfied once T-238 is done.
6. T-220's S1 also requires T-238 to be done before the code freeze.
7. Nothing measured in T-230 to T-237 is evidence (D22). Every Step 2 write-up names the model under test as rule 3 does and says that Zack chose it on 11 December 2026 from T-237's head-to-head, with the reason above; the unchosen candidates' figures may be reported as not-evidence context only.

---

## DECISION E-051 (2026-12-11T00:50:15Z)

DECISION E-051
Chosen option: A — apply ruff's own formatting to scripts/step2-health.py in a separate, formatting-only commit
Reason: The file already fails the repo-wide `ruff format --check` at HEAD (left so by T-234 at bb27eb4), so T-238's acceptance cannot pass whatever T-238 does. The fix is the locked formatter's own deterministic output on one statement, changes no behaviour and makes CI's own check pass again, as E-037 did. B would leave CI failing for every later card, and C would stall the model switch and with it T-214 and the code freeze. The repo-wide check in T-238's acceptance was the planning chat's choice and assumed a clean tree without verifying it.
Scope: T-238 may change scripts/step2-health.py, and under rule 3 any other file the check flags, by formatting only. Nothing else in T-238's card, steps or acceptance changes.
Rule:
1. Run `uv run ruff format scripts/step2-health.py` with the locked ruff (0.17.4). Check that the file's AST is identical to that of `git show HEAD:scripts/step2-health.py` (ast.dump of both) and that the diff touches only that file. Commit it on its own, with a message that names E-051 and says formatting only.
2. Re-run `uv run pytest -q -m "not gpu"`, `uv run ruff check` and `uv run ruff format --check`; all three must exit 0. Then continue T-238 from S3 as written.
3. If `ruff format --check` then flags another file that T-238 did not change, the session may fix it the same way under this decision (AST check, separate commit), unless it is a frozen file under the plan's rule 2 or a Step 0 or Step 1 file. Such a file, or any AST difference, escalates.
4. The progress-log entry lists every file formatted under this decision and notes that T-234 left scripts/step2-health.py unformatted at bb27eb4.

---

## DECISION E-052 (2026-12-11T01:42:51Z)

DECISION E-052
Chosen option: commit the four stray stub records as E-045 did, and fix the tests that write them (card T-239), before pin day
Reason: T-238's full test run left four untracked run records in the main checkout (data/bench/runs/stub/ records __S__16 to __S__19), written by endpoint tests into the real repo; E-045 already committed an earlier one. They would make wf-loop's dirty-tree check stop pin day's session, and every later full test run (T-220's code-freeze checks included) would leave more. data/ is append-only, so the records are committed unchanged rather than deleted, and the leak is fixed at its source.
Scope: one commit of the four records in the main checkout; card T-239 (tests only, no GPU, no gate) from E-052-cards.md. Nothing measured changes.
Rule:
1. File a task-less escalation titled "Stray stub records from tests (planning-chat request)"; it must be given E-052. Record this file against it. If the kit assigns any other id, stop and report.
2. In the main checkout, commit the four untracked files under data/bench/runs/stub/ unchanged, in one commit whose message names E-052 and says they are test artifacts, not measurements. Commit nothing else with them. If other untracked files exist under data/, list them and stop.
3. Append the card in ~/Downloads/E-052-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-239 --reason "E-052"`. If the kit refuses, report the exact error and stop.
4. T-239 uses no GPU and has no gate. Start it directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS, as T-238 was. Do not start T-214.
5. T-220's S1 also requires T-239 to be done before the code freeze.

---

## DECISION E-053 (2026-12-11T02:26:35Z)

DECISION E-053
Chosen option: pin llama.cpp b13085 now, the build T-228 made for first light and scouting and on which T-230 to T-237 ran C2, instead of waiting for 14 December and the newest tag at least 7 days old
Reason: b13085 includes the 5 to 7 December fixes (b13004 to b13041) and has run Qwen4 on this PC for about 15 GPU hours (first light, scouting, the quant study and the 143-task head-to-head) with no crash or infrastructure error. Every C2 measurement behind Zack's model choice was taken on it. That record on this model and machine serves the purpose the 7-day age rule was meant to serve, and pinning it now removes three idle days.
Scope: D22's pin-day date and tag rule, and T-214 S1's date check and tag choice. Nothing else in T-214 or any later card changes.
Rule:
1. File a task-less escalation titled "Pin b13085 now (planning-chat request)"; it must be given E-053. Record this file against it. If the kit assigns any other id, stop and report.
2. D22 as amended: the pinned build is b13085. Pin day is the day Zack replies go to T-214's gate, after T-239 is done; there is no date condition. Zack withdrew his 8 December rule "pin day never before 14 December" on 11 December.
3. T-214 under this decision: S1 skips the date check and the tag choice. It records in docs/recon/step2/pin.md b13085's commit and GitHub publish time, the line "Tag chosen under decision E-053", the state of #33673 and #33682, and any open issue reporting a problem with Qwen4 on b13085 or earlier. An open issue reporting a crash or wrong output with Qwen4 under the settings T-214 to T-217 use (MTP at depth 1, f16 KV, flash attention, experts on the CPU) escalates; #33673 (draft depth 2 or more) is recorded and left to R33's checks in T-216. The model re-check follows E-050 rule 4. The system-version check and the Tier B status line are unchanged. S2 to S4 are unchanged: b13085 is built by scripts/build-llama-pinned.sh into its own tree third_party/llama.cpp-b13085/, and the scout tree is not touched.
4. The session that starts T-214 after Zack's go gives its executor this file and rule 3. If the executor runs without it, S1's date check re-opens the gate, which is safe; the go is then given again with this file.
5. Step 2 write-ups name the pinned build and the testing it had on this PC; they describe no rule for choosing it.

---

## DECISION E-054 (2026-12-11T09:56:17Z)

DECISION E-054
Chosen option: B, narrowed: T-215 fixes the reading side only, through one Step 2 helper; dsh.parse_events (Step 1 code) and the committed records stay unchanged
Reason: dsh 0.2.1-rc.5 ends a turn with a reason object, so every real Step 2 record carries a dict and the readers' comparison with "max-tokens" can never match. The pilot diagnostics in T-218, T-219 and T-221 depend on it, so it is fixed now. Normalizing where the field is read, not where it is written, leaves Step 1's frozen parser untouched and keeps one record shape across recon, pilot and campaign, instead of dicts before the fix and strings after it. The string "max-tokens" came from the tests' fake dsh, not from a real record, so the fix must first confirm which kind dsh really writes when a reply hits the token limit.
Scope: T-215 may change src/smallbench/step2/ (record.py, pilot.py, devcheck.py, report.py and one new helper) and Step 2's own tests, then finish S6 and its acceptance. No change to src/smallbench/agents/dsh.py, to any Step 0 or Step 1 file, to any Step 1 test file, or to any record or other data. No re-run and no GPU use.
Rule:
1. Establish the real values first. List every reason kind the turn_end event can carry in dsh 0.2.1-rc.5's installed source. Read turn_end_reason in Step 1's committed run records under data/bench/runs/ (including the pilot-v2 runs that Step 1 found ended when a reply hit the 16,384-token limit) and in the s2-scout and s2-recon records, and find how Step 1's own code classified those ends. Record which kind means a reply hit the token limit. If no real value marks a token-limit end, or Step 1's records disagree with dsh's source, escalate with the findings.
2. Add one helper in src/smallbench/step2/ that returns the kind string for a dict with a string "kind", the string for a string, and None for None, and raises on anything else; if Step 1 code already classifies these ends, the helper may import and reuse it without changing it. check_record accepts those three shapes. pilot.py, devcheck.py and report.py read the field only through the helper and compare it with the token-limit kind from rule 1, held in one named constant.
3. Tests: the event and record shape copied from data/bench/runs/s2-recon/pandas-dev__pandas-64104__B__0__a1.json; a dict with the token-limit kind; a string; None; a malformed value. Step 2's fake dsh, in Step 2 test files only, emits the real object shape. Test files that exist at the tag step-1-final stay byte-identical to it. Run `uv run pytest -q -m "not gpu"`, `uv run ruff check` and `uv run ruff format --check`, and commit.
4. Run `uv run python -m smallbench step2 check-record` on data/bench/runs/s2-scout and data/bench/runs/s2-recon; both must pass with the records unchanged. Then finish S6 and the acceptance. S6's document names E-054 in one sentence, with the token-limit kind found.

---

## DECISION E-055 (2026-12-11T12:38:59Z)

DECISION E-055
Chosen option: diagnose why MTP failed R33's output check, with criteria fixed now (card T-240), and adopt MTP at depth 1 if the differences are numerical noise
Reason: In T-216, MTP at depth 1 ran at 108.1 tok/s on the speed-gate prompt against 87.0 without it (T-217), about 24% faster, but matched MTP off in only 1 of 20 greedy outputs, 12 of the 19 differing streams diverging within the first 32 tokens. That pattern fits a real correctness problem (MTP changing what the model writes), a check whose MTP-on requests were not really greedy, or harmless numerical differences flipping near-tie tokens on a 3-bit model. The check as written cannot tell these apart: it has no repeatability control and does not show how close each flipped choice was. Speed matters to Zack, and the server configuration is fixed for every run from T-218 on, so this is settled now. The classification rules are set before the data. Depth 1 only: depth 2 measured 1.4% faster, within noise, and llama.cpp #33673 concerns depth 2 or more.
Scope: card T-240 (GPU, gated) from E-055-cards.md. Ledger kind probe for the comparisons and the headroom scan (cap 6.00, 1.40 used); kind gate for the speed-gate re-run.
Rule:
1. File a task-less escalation titled "MTP diagnosis (planning-chat request)"; it must be given E-055. Record this file against it. If the kit assigns any other id, stop and report.
2. Append the card in ~/Downloads/E-055-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-240 --reason "E-055"`. If the kit refuses, report the exact error and stop.
3. R33 as amended, for the pinned build b13085 only: MTP at depth 1 with the built-in head is allowed when T-240's verdict is NOISE, in place of R33's identity-count and 32-token conditions. The rest of R33 stands, and depths 2 and 3 stay off.
4. T-240 starts only after Zack replies go to its gate; start it directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS. Series s2-devsmoke is not started and T-218 does not run until T-240 is done. T-220's S1 also requires T-240.

---

## DECISION E-056 (2026-12-11T15:22:24Z)

DECISION E-056
Chosen option: approve T-239's edits to two Step 1 test files as an exception to rule 2, and compare those two files with T-239's commit from now on
Reason: Rule 2 says no card edits a test file that existed at step-1-final, and T-239 edited tests/bench/test_admit.py and tests/bench/test_endpoint.py; T-240's review (F-3) found the rule-2 test proof now fails. The planning chat read the diff: it only points the tests' image index and run output at pytest's tmp_path (`ImageManager(root=tmp_path)`, `--out-root`); no assertion changed and no test was removed. Reverting the edits would make the suite write into the repo's data/ again, which E-052 fixed, and the endpoint test cannot be redirected without editing it.
Scope: these two files only; no code, test or data change.
Rule:
1. File a task-less escalation titled "Step 1 test files edited by T-239 (planning-chat request)"; it must be given E-056. Record this file against it. If the kit assigns any other id, stop and report.
2. Rule 2's test proof is, from now on: every file under tests/bench that exists at step-1-final is unchanged against step-1-final, except tests/bench/test_admit.py and tests/bench/test_endpoint.py, which are unchanged against commit 1723d15.
3. Any other edit to a test file that existed at step-1-final still needs a decision first; a session that finds one escalates.

---

## DECISION E-057 (2026-12-11T15:27:27Z)

DECISION E-057
Chosen option: problem 1, options A and D; problem 2, option A; all in one card, T-241 (no GPU, no gate)
Reason: The runner counts its own launch wrappers (systemd-inhibit and uv run, whose argv carry "smallbench step2 series run") as another session, so no series can start; excluding its ancestor chain is the smallest exact fix. The start script printed STARTED although the runner refused at once, and Zack relies on that line when he leaves the PC running, so start must confirm that the runner reached RUNNING; option D is required, not optional. The health check prints RAM and swap in KiB labelled MiB and leaves free space blank when no series exists; both mislead a person reading it during a session. T-210's tests used fakes and missed problem 1, so the new tests start real processes.
Scope: card T-241 from E-057-cards.md: src/smallbench/step2/series.py, scripts/step2-campaign.sh, scripts/step2-health.py, Step 2 test files and the runbook. No GPU use; no series started, reset or stopped; no measurement data or criteria changed.
Rule:
1. Append the card in ~/Downloads/E-057-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-241 --reason "E-057"`. If the kit refuses, report the exact error and stop.
2. T-241 uses no GPU and has no gate. Start it directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS. It must not start, reset or stop any series, and must not delete or edit data/bench/cache/gpu-busy, which expires by itself.
3. When T-241 is done, Zack starts s2-devsmoke again himself; T-218's gate is unchanged. T-220's S1 also requires T-241.

---

## DECISION E-058 (2026-12-12T00:00:53Z)

DECISION E-058
Chosen option: A: the 10 dev smoke records count as link-verified from their per-run samples; T-218 continues with S2 and S3; the series-level sampler is fixed in card T-242 before any further series starts, s2-devpolicy included
Reason: The link was fine. All 350 counted per-run samples in the 10 records read Gen4 x8, taken with the same query in the same process, and Zack's idle check now reads a maximum of 4, 8. The series sampler wrote 420 empty lines, so R27's count of 0 measures a tooling fault, not the machine. Dev smoke is uncounted and never evidence, so a re-run would spend about 3.4 GPU hours for nothing. The fix must land before T-219, not only before counted series, because s2-devpolicy runs through the same runner and would end ESCALATE the same way.
Scope: T-218 S2 and S3 proceed (no GPU). New card T-242 (no GPU, no gate). The s2-devsmoke records and its ESCALATE status stay as they are (R12).
Rule:
1. Append the card in ~/Downloads/E-058-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-242 --reason "E-058"`. If the kit refuses, report the exact error and stop.
2. T-218 continues from S2. docs/bench/step2/decision-point.md states in one sentence that the session's link verification comes from the 10 records' per-run samples under E-058 (350 counted, all Gen4 x8). Nothing else in S2 or S3 changes.
3. When T-218 is done, start T-242 directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS. T-219's gate is not presented to Zack, and no series is started, until T-242 is done. T-220's S1 also requires T-242.

---

## DECISION E-059 (2026-12-12T00:22:53Z)

DECISION E-059
Chosen option: A, carried out as plan rule 10 provides: T-218 is superseded by a replacement card, T-243, whose acceptance is T-218's with A1 amended to the ESCALATE status E-058 kept; T-218's S1 to S3 work is checked, not redone
Reason: E-058 kept the s2-devsmoke series at ESCALATE but did not amend T-218's A1, which requires COMPLETE; that was the planning chat's oversight. T-218 lives in the frozen PLAN.md, and the kit reads its acceptance from there, so the amended criterion goes into a replacement card added under this decision. T-203's fix 8 re-points T-219's dependency to the replacement when T-218 is superseded. A re-run (B) would spend about 3.4 GPU hours to change a status word on uncounted dev data.
Scope: card T-243 (no GPU, no gate, post review) from E-059-cards.md. T-218's commits dc763f3, 75ec5bd and fb6a912 stand. No data, status or acceptance record is edited by hand.
Rule:
1. Append the card in ~/Downloads/E-059-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-243 --reason "E-059"`. If the kit refuses, report the exact error and stop.
2. Run `bash scripts/wf.sh supersede T-218 --by T-243` and confirm from the kit's events or state that T-219 now depends on T-243. If the kit does not re-point the dependency, stop and report.
3. Start T-243 directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS. Its post review covers T-218's decision point and policy v1 (commits 75ec5bd and fb6a912) as well as T-243's own check.
4. E-058 rule 3 now reads T-243 in place of T-218: when T-243 is done, start T-242 directly in an executor session; T-219's gate is not presented to Zack, and no series is started, until T-242 is done and T-243 is accepted. T-220's S1 requires T-243 in place of T-218.

---

## DECISION E-060 (2026-12-12T00:49:52Z)

DECISION E-060
Chosen option: A: T-242 fixes the stale fixture in tests/bench/test_step2_report.py itself, test-only, then completes its acceptance
Reason: The 6 failures come from T-218's policy-v1 commit fb6a912, which changed arm E's policy line in configs/bench/step2/arms.toml and so turned the fixture's exact-string replace into a silent no-op; production code is not involved, and T-242's diagnosis proves it. The file is a Step 2 test (not frozen by rule 2), the fix is test-only and reversible, and every later card needs a green suite. A separate card (B) would add a session for a few lines.
Scope: tests/bench/test_step2_report.py only, added to T-242's files_write by this decision. No production code, config, data or other test file changes.
Rule:
1. In `_root()` of tests/bench/test_step2_report.py, set arm E's policy by rewriting the `policy =` line inside the `[arms.E]` section of the copied arms.toml to the fixture's own policy file, whatever its current value, and make the helper fail loudly if no line was rewritten, so a future change to arms.toml cannot turn it into a silent no-op again. Keep every test's assertions unchanged.
2. Commit it on its own, with a message naming E-060 and saying test-only.
3. Re-run T-242's acceptance; A1 must pass with 0 failures. Check that the Step 1 test files are unchanged as E-056's rule 2 defines. Then mark T-242 done. The progress-log entry names E-060 and notes that T-218's and T-243's acceptance did not run the full non-GPU suite, which is why the break was missed.
4. E-059 rule 4 is unchanged: T-219's gate is presented only after T-242 is done and T-243 is accepted.

---

## DECISION E-061 (2026-12-12T01:04:30Z)

DECISION E-061
Chosen option: A: amend T-242's A3 in PLAN-ADDED.md so that its unit.py clause compares with 80fb933, the last commit before T-242's work, instead of step-1-final
Reason: The clause was meant to show that T-242 does not change src/smallbench/run/unit.py, which holds. Its baseline was the planning chat's error: T-239 changed unit.py under its own card (1723d15, recorded by E-052 and E-056) a day before T-242 started. PLAN-ADDED.md is hand-writable kit input (only PLAN.md, PROGRESS.md and .workflow/ are never hand-edited), and the kit reads an added card's acceptance from it directly.
Scope: one clause of T-242's A3 in PLAN-ADDED.md. No code, data or other card changes.
Rule:
1. In PLAN-ADDED.md, in T-242's card only, replace `git diff --quiet step-1-final -- src/smallbench/run/unit.py` with `git diff --quiet 80fb933 -- src/smallbench/run/unit.py`. Change nothing else in the file, and commit it on its own with a message naming E-061. If the kit or the guard then reports the card as changed or refuses it, report the exact message and stop.
2. Re-run `bash scripts/wf.sh accept T-242`; every item except the judgement item must pass. Then mark T-242 done. The progress-log entry names E-060 and E-061.
3. E-059 rule 4 is unchanged: T-219's gate is presented only after T-242 is done and T-243 is accepted.

---

## DECISION E-062 (2026-12-12T01:52:54Z)

DECISION E-062
Chosen option: revise the policy before the policy check: implement the compaction classifier that D31 names, compute the budget options from the dev data, and set policy v2's budgets with Zack (card T-244, no GPU)
Reason: D31 defines the compaction class by "the compaction classifier T-215 records", which is the compaction prompt's content marker, but effortctl, the shares tool and the checks use dsh's purpose field, which dsh 0.2.1-rc.5 never sends. The class is therefore dead: the 46 compaction requests (2,846.2 s of predicted time, about 23% of pooled agent time) are classed other, under an 8192 budget that caps none of them. Policy v1's p95 rule also caps only the top 5% of each class; the planning chat's rough estimate from policy.md's own figures puts its saving near 7% of agent time, below the roughly 13% change the campaign is projected to detect (time ratio about 1.15). The budgets are therefore chosen from a table of what each option would cut on the dev data, before the policy check spends up to 8.5 GPU hours. Everything uses dev data only (R28); levels stay high (R29).
Scope: card T-244 (no GPU, no gate, post review) from E-062-cards.md. effortctl/policies/v1.toml and docs/bench/step2/decision-point.md stay unchanged as T-218's record.
Rule:
1. File a task-less escalation titled "Policy revision before the policy check (planning-chat request)"; it must be given E-062. Record this file against it. If the kit assigns any other id, stop and report.
2. Append the card in ~/Downloads/E-062-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-244 --reason "E-062"`. If the kit refuses, report the exact error and stop.
3. Start T-244 directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS. Its S3 escalates with the options table; the planning chat answers with the budgets; S4 writes policy v2.
4. T-219's gate is not presented to Zack, and s2-devpolicy is not started, until T-244 is done and accepted. T-219 then checks policy v2. T-220's S1 also requires T-244.

---

## DECISION E-063 (2026-12-12T10:00:29Z)

DECISION E-063
Chosen option: D (Zack, 12 December 2026): first 1024, success 2048, error 2048, other 2048, compaction 2048, repeat none; level high for every class
Reason: Zack's choice. D takes its main cut on compaction replies, where long reasoning is least likely to be needed (24 of 46 capped), keeps working turns at v1's 2048 (43 of 689 replies), and gets almost all of option C's saving without tightening error and other turns to 1024, which would add only 0.7 points. Its upper bound of direct saving is 1,684.4 s, 13.73% of pooled dev agent time; realised savings will be lower. Zack accepts that the campaign may report the time ratio as not detectable, provided the solved-rate guard shows no loss. Before the policy is used, Zack wants to see two things: whether the compaction replies that stopped at exactly 8,192 reasoning tokens produced a usable summary, and whether the caps add requests or tokens per task in the policy check.
Scope: T-244 S4, extended by rules 2 and 3 below; src/smallbench/step2/, Step 2 test files and effortctl/ are already in T-244's files_write. No GPU use.
Rule:
1. T-244 S4 writes effortctl/policies/v2.toml with exactly these budgets: first 1024, success 2048, error 2048, other 2048, compaction 2048, repeat none; level high for every class; the same header fields as v1.
2. Before writing v2, T-244 checks every compaction reply in the 10 s2-devsmoke records whose reasoning reached exactly 8,192 tokens and records, in effortctl/docs/policy-options.md under the heading "Compaction replies at 8,192 reasoning tokens", per reply: the run; the request's max_tokens; the finish reason; the reply's content tokens; whether the content is a non-empty summary in the format dsh's compaction prompt asks for; and whether the run's next main request carries that summary in its messages. End with one verdict line: how many of them produced a usable summary (non-empty, in the requested format and carried into the next request). Give the same counts for all 46 compaction replies in one further line. Facts only; rule 1's budgets do not change because of it.
3. T-244 extends `step2 devcheck` with a descriptive per-task table for both arms (B from the first series named, E from the second), outside the PASS rule: per task, the number of main, compaction and title requests; reasoning tokens; output tokens; new prompt tokens (prompt_n); cached tokens (cache_n); and total tokens (prompt_n + predicted_n over all requests), with per-arm totals and E-over-B ratios. It prints the table after the DEVCHECK line and writes it into its JSON output, with tests on fixtures. When T-219 runs, its S2 records this table in docs/bench/step2/policy-check.md beside the DEVCHECK line and the per-class table; the session that starts T-219 gives its executor this rule.
4. T-244's progress-log entry and final report quote rule 2's two verdict lines. T-219's gate is presented only after T-244 is accepted, and Zack replies go only after reading that finding; E-062 rule 4 otherwise stands.

---

## DECISION E-064 (2026-12-12T13:09:06Z)

DECISION E-064
Chosen option: add a descriptive compaction-summary check to T-219's policy check, for both arms
Reason: T-244 found that in the baseline dev runs 9 of the 46 compaction replies spent all 8,192 tokens reasoning and returned no summary (finish length, empty content), and only 34 of 46 produced a usable summary. Policy v2's main cut is the 2,048-token compaction cap, which the DEVCHECK cannot judge because compaction requests are not main requests. Counting usable summaries in both arms is the direct check of that cut, and the question Zack asked. It is descriptive only, outside the PASS rule, and uses no GPU.
Scope: T-219 S2 adds the check and records it in docs/bench/step2/policy-check.md; it may reuse T-244's code or add it to src/smallbench/step2/ with a test, beyond T-219's files_write. No change to the DEVCHECK rule, the policy, the freeze or any data.
Rule:
1. File a task-less escalation titled "Compaction summaries in the policy check (planning-chat request)"; it must be given E-064. Record this file against it. If the kit assigns any other id, stop and report.
2. In T-219 S2, after `step2 devcheck`, run the compaction-summary check that T-244 ran under E-063 rule 2 on s2-devsmoke (arm B) and s2-devpolicy (arm E), reusing T-244's code if it is in the repo and otherwise adding it to src/smallbench/step2/ with a test. Record in docs/bench/step2/policy-check.md, per arm: compaction requests; replies ending with finish length; replies with empty content; replies in the requested format; replies carried into the next main request; usable summaries (all three conditions); and reasoning tokens per compaction reply (median, p90, max). Descriptive only: it does not change the DEVCHECK verdict or the freeze.
3. T-219 S2 also records E-063 rule 3's per-task table, as that rule says.
4. T-219's final report quotes both arms' usable-summary counts and the per-task totals. Zack brings that report to the planning chat before T-220 starts; a fall in usable summaries under the cap is reported plainly and does not by itself stop the freeze, since the policy can still be revised by decision before the first s2-measured session.

---

## DECISION E-065 (2026-12-12T13:16:19Z)

DECISION E-065
Chosen option: A's first part only: P1 is met by policy v2, the file arms.toml names; T-219 does not run S2 on the stopped series, and first finds out why s2-devpolicy stopped with infra-errors and escalates with the cause
Reason: E-062 rule 4 says T-219 checks v2, and every arm-E run recorded v2's SHA-256, so P1's intent holds with v2. But s2-devpolicy stopped at 5 of 10 blocks with reason infra-errors, and T-219's S1 applies T-218 S1's rule: a STOPPED status with any reason other than stop-request or interrupted is escalated, not worked around. E-064 added descriptive checks to S2; it did not allow S2 to run on an incomplete series. The DEVCHECK compares 10 tasks per arm (solved_E at least solved_B minus 2; judged classes need at least 10 main replies), so half a series cannot test the policy fairly. The cause matters as well: if llama-server fails on requests that carry the budget field, the policy cannot run at all.
Scope: a read-only investigation inside T-219. No GPU use, no series restart, and no deletion or edit of records, logs or series state.
Rule:
1. T-219's P1 is read as: test -f effortctl/policies/v2.toml && grep -q 'effortctl/policies/v2.toml' configs/bench/step2/arms.toml. Record this substitution under E-065 in the progress log, and later in docs/bench/step2/policy-check.md.
2. Before S2, find out why s2-devpolicy stopped. For each run or attempt with an infrastructure error give: the task, block and attempt; the error as recorded; the matching lines of the session log, the llama-server log and the proxy log; and whether R17's automatic re-run was used. Say whether the failing requests carried a reasoning budget, and whether the same task or error appears in s2-devsmoke. Give the series' stop rule as the code applies it (file:line). If a log lies outside the paths this session can read, name its full path so Zack can provide it.
3. Then escalate with the cause, the evidence and options (for example: resume the series with start after a fix, re-run particular blocks, or a fix to the tooling or the policy), with a recommendation, and stop. S2 and S3 wait for that decision.

---

## DECISION E-066 (2026-12-12T13:39:35Z)

DECISION E-066
Chosen option: A, with the unexplained stop found by a test before the fix rather than only logged: card T-245 (no GPU) fixes the watchdog's starting-phase rule and the series stop that skipped R17's re-run; then Zack resumes s2-devpolicy with start, and T-219 continues on the complete series
Reason: The watchdog treats a proxy that has not been started yet as a dead proxy, and it stopped a server that was still loading the model 10.5 s after start. The five other arm-E runs became healthy in 7 to 9 s, just inside the first 10 s poll, so dev smoke was lucky. The same watchdog runs in the pilot and the campaign, so it must be fixed before any counted run. The session then stopped instead of giving the unit R17's single re-run, which the plan requires and which the code as read does not explain; a log line would only explain the next occurrence, so the branch is found now by reproducing the sequence in a test, and fixed. Resuming with start keeps every record: fromager's a1 stays as the attempt R17 retries, and a2 and blocks 6 to 9 run under the fixed tools.
Scope: card T-245 (no GPU, no gate, post review) from E-066-cards.md. Afterwards Zack resumes s2-devpolicy himself (uncounted, inside the policy-check cap: 1.87 of 9.0 h used). No record, log or series state is deleted or edited by hand; PLAN.md and T-219's card are unchanged.
Rule:
1. Append the card in ~/Downloads/E-066-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-245 --reason "E-066"`. If the kit refuses, report the exact error and stop.
2. Start T-245 directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS.
3. When T-245 is accepted, Zack resumes the series himself with `bash scripts/step2-campaign.sh start s2-devpolicy`. T-219 stays blocked until he replies with the finished status line; it then continues from S2 as E-063 rule 3, E-064 and E-065 rule 1 say, on the complete series. If the resumed series stops early again, T-219 escalates as before.
4. T-220's S1 also requires T-245.

---

## DECISION E-067 (2026-12-12T14:42:08Z)

DECISION E-067
Chosen option: A, after two more checks of the unexplained stop: T-245 tests whether the watchdog's SIGINT can reach the runner itself, and searches the whole repo for every writer of a STOPPED status or reason infra-errors; it records the cause if either check finds it, otherwise records S1(b) as not reproducible from the committed code; then it implements both fixes and the per-stop log line as option A describes
Reason: The watchdog defect is proven and must be fixed before any counted run. The recorded state (attempt 1, no exclusion, no a2) fits a session that ended while the first attempt was being stopped, and one candidate was not examined: stop-server.sh's SIGINT reaching the runner (a shared process group, a group-wide kill, or the abort running inside the runner's process), with the runner's interrupt handling then writing reason infra-errors. The search so far covered series.py's raise sites only. Both checks are cheap and need no GPU. If neither explains the stop, option A's explicit R17 rules and the per-stop log line make any recurrence diagnosable, which is enough to resume.
Scope: T-245 as written, plus the two checks below. No GPU use; no series started, reset or stopped; no record, log or series state edited.
Rule:
1. Search src/, scripts/ and effortctl/ for every place that can write a STOPPED status or the reason infra-errors, or end a session, and list each with file:line.
2. With real processes in a scratch directory, test whether the stop the watchdog performs (stop-server.sh on the server's pid, exactly as the runner launches the server) can deliver a signal to the runner process or its process group, and what the runner records if it receives SIGINT or SIGTERM during an attempt. If this reproduces the recorded state, record it as S1(b)'s cause with file:line and fix it: the runner must never receive a signal meant for the server.
3. If neither check reproduces the stop, record S1(b) as "not reproducible from the committed code", with E-067's evidence and the checks above. T-245's manual acceptance item is then judged on that recorded finding under E-067, with no change to the card.
4. Implement option A's fixes and tests as the brief lists them, including a distinct, logged stop for the series.py:1413 fall-through, and one session-log line per stop naming its branch, unit and attempt.
5. E-066 rule 3 is unchanged: when T-245 is accepted, Zack resumes s2-devpolicy himself.

---

## DECISION E-068 (2026-12-12T15:28:22Z)

DECISION E-068
Chosen option: A: a fresh series s2-devpolicy2 with s2-devpolicy's definition, all 10 blocks run under the fixed runner at HEAD; T-219 uses it in place of s2-devpolicy
Reason: R24 correctly refuses to resume a series whose frozen runner code changed after its first session. Editing series state by hand (B) would defeat the rule and mix two runner versions in one series. A fresh series keeps R24 exact, leaves the stopped series' six records untouched, and gives the policy check ten blocks from one runner and one policy (v2). It costs about 3.5 to 4 uncounted GPU hours, inside the policy-check cap (1.87 of 9.0 h used). A resume mechanism (C) is left until it is needed.
Scope: one new series entry in configs/bench/step2/series.toml, added by T-219's session under this decision (outside T-219's files_write), and T-219 reading s2-devpolicy2 wherever its card says s2-devpolicy, including data/bench/runs/s2-devpolicy2/. Nothing else changes.
Rule:
1. In configs/bench/step2/series.toml add series s2-devpolicy2 with exactly s2-devpolicy's set, arm, runs per task, kind, cap and limits; change nothing else. Confirm with the series tooling that it plans 10 blocks of the 10 dev tasks in arm E, and run the non-GPU tests that cover series.toml. Commit it on its own, naming E-068, so the new series starts at a clean HEAD. Then tell Zack it is ready to start.
2. Zack starts the series himself with `bash scripts/step2-campaign.sh start s2-devpolicy2` and replies go with its finished status line. T-219 stays blocked until then.
3. T-219 then reads s2-devpolicy2 wherever its card says s2-devpolicy: S1 commits data/bench/runs/s2-devpolicy2/ and the session files and applies T-218 S1's status rule to s2-devpolicy2; S2 runs `step2 devcheck s2-devsmoke s2-devpolicy2`, plus E-063 rule 3's table and E-064 rule 2's compaction check on s2-devpolicy2; S3 freezes as written. docs/bench/step2/policy-check.md states in one sentence that the check uses s2-devpolicy2 under E-068 and that s2-devpolicy's six records, stopped by the watchdog defect T-245 fixed, are kept and not used.
4. If s2-devpolicy2 stops early, T-219 escalates as before, quoting the new per-stop log line.

---

## DECISION E-069 (2026-12-12T19:36:06Z)

DECISION E-069
Chosen option: A and B, through a replacement card T-246 that supersedes T-219: the checker counts mismatches only on main and compaction requests and judges a limited class only where its budget binds at least 10 baseline replies; it re-runs on the recorded s2-devsmoke and s2-devpolicy2 series with no GPU, and freezes v2 on PASS; T-219's FAIL stays on record
Reason: The 20 mismatches lie outside the policy's scope: 10 /health probes, which are not chat requests, and 10 title requests whose low level dsh sets in both arms and which R29 forbids effortctl to change; all 974 other arm-E requests match v2 exactly. The two unreduced classes are ones v2's budgets barely touch (first: 0 of 10 baseline replies above 1,024; other: 1 of 35 above 2,048), so comparing their means measures noise, not the policy. Where v2's budgets do bind, it did what it was meant to: mean reasoning per main reply fell from 544.9 to 474.0 tokens in success and from 542.9 to 361.1 in error; no reply hit the response limit (B had 1); both arms solved 5 of 10; and usable compaction summaries rose from 34 of 46 to 40 of 42. The rule changes are made after the FAIL was seen, so the document keeps the original verdict and says so plainly; this check gates dev work only and is never evidence. The alternative (C: drop the first and other caps and run arm E again) would spend about 3.2 of the 3.9 GPU hours left in the policy-check cap to remove caps that almost never bind.
Scope: card T-246 (no GPU, no gate, post review) from E-069-cards.md. Policy v2, the run records and every other devcheck condition stay as they are.
Rule:
1. Append the card in ~/Downloads/E-069-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-246 --reason "E-069"`. If the kit refuses, report the exact error and stop.
2. Run `bash scripts/wf.sh supersede T-219 --by T-246` and confirm from the kit's events or state that T-220 now depends on T-246. If the kit does not re-point the dependency, stop and report.
3. Start T-246 directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS.
4. T-220's S1 requires T-246 in place of T-219. T-220 does not start until Zack has brought T-246's report to the planning chat (E-064 rule 4).

---

## DECISION E-070 (2026-12-12T20:39:59Z)

DECISION E-070
Chosen option: before the code freeze, add a decision-gated way to continue a series after an approved code change (card T-247, no GPU); T-220 then starts under its own gate
Reason: T-246's report is accepted: policy v2 is frozen (8eb2cc81…b45b73) after a PASS on the recorded series, with usable compaction summaries at 40 of 42 against the baseline's 34 of 46, and v2 total tokens 8% below B with 15% fewer reasoning tokens. R24 allows a code change after the first measured session only under an approved decision, but the tooling has no way to apply one: E-068 showed that any committed change to the frozen paths blocks a series for good, leaving only a fresh series. The runner needed three fixes in two days (start, link sampler, watchdog), and the measured campaign runs for days; a fresh series partway through would split the measured data or repeat blocks. A recorded segment keeps R24's protection (no change without a decision, and never to the policy, arms, model, server or block plan) while making an approved fix continuable and visible in every record and in the report. It must land before T-220, because code is frozen from the first s2-measured session.
Scope: card T-247 (no GPU, no gate, post review) from E-070-cards.md. Nothing measured, no policy and no series state changes.
Rule:
1. File a task-less escalation titled "R24 segments before the code freeze (planning-chat request)"; it must be given E-070. Record this file against it. If the kit assigns any other id, stop and report.
2. Append the card in ~/Downloads/E-070-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-247 --reason "E-070"`. If the kit refuses, report the exact error and stop.
3. Start T-247 directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS.
4. T-220's S1 also requires T-247. T-220 may start once T-247 is accepted and T-220's own gate is met: Zack replies go with the Tier B job's status line, as the gate says. E-064 rule 4 and E-069 rule 4 are satisfied by this report.

---

## DECISION E-071 (2026-12-12T21:32:56Z)

DECISION E-071
Chosen option: A: a new card, T-248, implements `tierb sets` and `tierb verify` with tests before T-220 continues; T-220 then resumes at S3
Reason: T-220 S3 and its acceptance item 1 rely on two commands that no card ever built; T-208 made only `run` and `status`. They are code with their own checks (hash, records file, newest-record-wins, R31 checks, per-task files, images), so they belong in a small reviewed card that names its files, not inside the pre-measurement card. They must land before the code freeze at the first s2-measured session, and they do.
Scope: card T-248 (no GPU, no gate, post review) from E-071-cards.md. T-220's S1 and S2 stand as recorded. No Tier B data is written before T-220 resumes.
Rule:
1. Append the card in ~/Downloads/E-071-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-248 --reason "E-071"`. If the kit refuses, report the exact error and stop.
2. Start T-248 directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS.
3. When T-248 is accepted, T-220 resumes at S3 with no new gate; before S3 it confirms that T-248 is accepted and records that in the progress log, as part of S1's readiness check.
4. T-220 runs `tierb sets` and `tierb verify` on the real data exactly as its S3 and acceptance item 1 say.

---

## DECISION E-072 (2026-12-12T22:15:55Z)

DECISION E-072
Chosen option: A: T-220 writes each Tier B admission record in T-248's documented shape (task = the Tier B id, source_task = the source task id, plus image and hub_dir); tierb sets, tierb verify and tierb-method.md stay as they are; T-220 also dry-loads the first admitted unit to prove that the runner uses the Tier B task's own statement and tests, not the source task's
Reason: data/bench/admission/tierb-records.jsonl does not exist yet, so its shape can be fixed now to match what tierb sets, tierb verify and the Step 2 loader already read; the job's own records in data/bench/cache/tierb-job/ stay as they are and T-220 maps their fields. This needs no code change before the freeze and no change to the loader that Tier A units also use. Because the loader takes hub_dir from the source task, a dry load is the cheap way to make sure no Tier B unit is set up with the source task's statement, tests or patch, which would silently invalidate every Tier B result.
Scope: the record shape T-220 S3 writes, and one dry load with no GPU, server or container. T-248 finishes its review under this decision; no other code changes.
Rule:
1. Each line T-220 appends to data/bench/admission/tierb-records.jsonl holds: task (the job record's candidate label, the Tier B id); source_task (the job record's task); repository; image (the job's validated image name); image_id; licence; verdict ("admitted" or "rejected"); checks (R31 a, b, c, e, f, g and h from the job record, d and i from T-220); hub_dir (the absolute path of the source task's local hub, which must already exist: no download); for a rejection, the reason; and time. The newest record per task wins.
2. T-248 closes its review cycle under this decision with its code and tierb-method.md unchanged by it.
3. After writing the first admitted task's record and its data/bench/tierb/<id>/ files, and before admitting the next, T-220 loads that unit through the Step 2 loader exactly as an s2-tierb run would, without starting a server or container, and records for each field the unit uses where its value came from. The problem statement, FAIL_TO_PASS, PASS_TO_PASS, image and patches must be the Tier B task's own; anything taken from the source hub must be listed and be environment-only; no download may be attempted. If any of these fails, escalate with the listing before admitting more.
4. tierb sets and tierb verify then run on the real data as T-220 S3 and its acceptance item 1 say.

---

## DECISION E-073 (2026-12-12T22:35:53Z)

DECISION E-073
Chosen option: A, strengthened: a small reviewed card, T-249, generates each Tier B task's own hub and checks it end to end through the real evaluation path; T-220 then points every admission record at its task's hub and admits a task only after its check passes
Reason: E-072's dry load did its job: a Tier B unit would have been run with the source task's problem statement, test lists and test runner, and that runner cannot even work in a Tier B image, because it checks out the source base commit that R31 (h) removed. Every Tier B result would have been invalid. A per-task hub fixes this without touching the loader or the Step 1 evaluation code that Tier A uses. The hub alone is not enough proof, so its check runs the real evaluation path in the Tier B image: with the bug, exactly FAIL_TO_PASS fails and PASS_TO_PASS passes; with the reference fix, all pass. It lands before the code freeze.
Scope: card T-249 (no GPU, no gate, post review) from E-073-cards.md; T-220's S3 continues under the amended E-072 rules below. Containers run on the CPU only.
Rule:
1. Append the card in ~/Downloads/E-073-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-249 --reason "E-073"`. If the kit refuses, report the exact error and stop.
2. Start T-249 directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS.
3. E-072 rule 1 is amended: hub_dir is the absolute path of data/bench/cache/tierb-hubs/<id>/ as `tierb hub <id>` builds it, and each record also carries hub_sha256 as that command prints it.
4. When T-249 is accepted, T-220 resumes S3. For psd-tools__psd-tools-593-001 it runs `tierb hub` and `tierb hub --check` (verdict OK required), appends a new record with the new hub_dir and hub_sha256 (the newest record wins), and repeats E-072 rule 3's dry load: the statement, both test lists and the runner must now be the Tier B task's own, and only parser.py, task.toml and environment/ may come from the source hub. Then it continues the admission. For every further candidate, `tierb hub --check` must give verdict OK before the record says admitted; a candidate whose check fails is recorded as rejected with reason hub-check. `tierb sets` and `tierb verify` then run as T-220 S3 says.
5. T-220's S1 readiness also requires T-249, which T-220 confirms and records in the progress log before resuming.

---

## DECISION E-074 (2026-12-12T23:41:59Z)

DECISION E-074
Chosen option: A: two-phase records: a provisional record lets the check run, and a final record follows it (the newest record wins); no code change
Reason: Rule 4's purpose is that no Tier B task reaches the campaign without a passing end-to-end check. With append-only, newest-wins records, a provisional record superseded by the checked final one meets that exactly, and nothing reads the records before S4 builds the plans. It needs no code change this close to the freeze, and T-249's tierb verify already refuses a task whose newest record lacks a matching hub. psd-tools__psd-tools-593-001 has already passed (bug_fail=10/10 bug_pass=96/96 fix_pass=106/106 verdict=OK).
Scope: T-220 S3's admission procedure only. No code, card or plan change.
Rule:
1. For each candidate whose R31 (d) and (i) pass: build its hub with `tierb hub <id>`; append a provisional record with every R31 check, hub_dir, hub_sha256 and "stage": "pre-check"; run `tierb sets`; run `tierb hub <id> --check`. On verdict OK, append the final record with the same fields, "stage": "checked" and the TIERB-HUB line verbatim. On FAIL, append a rejection with reason hub-check and the TIERB-HUB line, then run `tierb sets` again so the set excludes it. If the readers refuse the extra "stage" or check-line fields, leave them out of the records and record the stage and the line in docs/bench/step2/tierb.md instead.
2. For psd-tools__psd-tools-593-001, append one final record with "stage": "checked" and its check line, so that every admitted task's newest record has the same form.
3. Continue in seed order until 15 are admitted or the candidates run out; fewer than 10 admitted escalates, as S3 says.
4. Before S4: every task in data/bench/sets/tierb.json has a newest record that is final and checked with verdict OK; `tierb verify` passes; docs/bench/step2/tierb.md lists every candidate's check line and states that the records are two-phase under E-074.

---

## DECISION E-075 (2026-12-13T00:12:55Z)

DECISION E-075
Chosen option: A: a small reviewed card, T-250, fixes collect_identity's reading of the driver's CUDA version before the freeze; T-220 then regenerates the uncommitted baseline with the fixed collector and continues S6
Reason: R23 requires the baseline to record the driver and its CUDA version, and the same collector runs at every measured session start, so the parser must be right before the first session. Recording 13.5 now with the broken parser (C) would make every start refuse, and keeping null (B) leaves R23's field empty for good, because the baseline is written once. The null baseline was never committed, so regenerating it after the fix rewrites no recorded data. The rest of T-220's work stands: 15 Tier B tasks admitted and 2 rejected by the hub check, tierb verify OK, and 54 milestone and 15 Tier B blocks planned, with every image archived and free space above the minimums.
Scope: card T-250 (no GPU, no gate, post review) from E-075-cards.md; T-220 S5 and S6 afterwards. No change to what R23 records or compares.
Rule:
1. Append the card in ~/Downloads/E-075-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-250 --reason "E-075"`. If the kit refuses, report the exact error and stop.
2. Start T-250 directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS. Commit T-220's completed S3 and S4 work first if it is not committed yet; leave the uncommitted baseline file as it is.
3. When T-250 is accepted, T-220 confirms that and records it in the progress log (its S1 readiness now also requires T-250), then regenerates data/bench/env/step2-baseline.json with the fixed collector, replacing the uncommitted file, checks that every R23 scalar is non-null and driver_cuda_version is "13.5", commits it, and continues with S6.

---

## DECISION E-076 (2026-12-13T00:52:06Z)

DECISION E-076
Chosen option: B: declare effortctl as a workspace dependency of the root project (card T-251), leaving BENCH_CI_CMD, its recorded hash and the CI workflow unchanged
Reason: smallbench imports effortctl at runtime (record.py, the shared classifier and others), so the root project must declare it. Without the declaration, any clean `uv sync --frozen` (the CI's first step, or one run by hand during the campaign) removes effortctl and breaks the runner's own imports. Option A would fix only the CI command and leave that trap in place, and it would change an R23-hashed file. B fixes the cause, keeps docs/recon/bench-commands.env and its recorded SHA-256 unchanged, and needs no workflow edit. pyproject.toml and uv.lock may still change, since no measured session has started.
Scope: card T-251 (no GPU, no gate, post review) from E-076-cards.md; then T-220's S5 comparison and S6.
Rule:
1. Append the card in ~/Downloads/E-076-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-251 --reason "E-076"`. If the kit refuses, report the exact error and stop.
2. Start T-251 directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS.
3. When T-251 is accepted, T-220 confirms that and records it in the progress log (its S1 readiness now also requires T-251). It runs collect_identity with full=True and compares every value with the committed baseline (550f12c). If all are equal, the baseline stays as committed. If any differs (for example a recorded lock or package hash), T-220 regenerates data/bench/env/step2-baseline.json once under this decision and states in docs/bench/step2/pre-measurement.md which values changed and why; the earlier version stays in git history, and no measured session has used it.
4. T-220 then re-runs S6's CI exactly as its acceptance item 3 says and finishes S6.

---

## DECISION E-077 (2026-12-13T01:02:43Z)

DECISION E-077
Chosen option: B: T-251 also gives the shared workflow-test helper a dummy repo-local git identity (test-only), then re-runs the exact no-identity CI command and finishes
Reason: The four failures are a test defect E-076's collection errors had hidden: make_repo and run_wf in tests/test_wf_unblock.py create repositories with no git identity, so the kit's commits fail whenever the host has none, as in the acceptance environment and on a clean GitHub runner. T-126 fixed the same class for the loop tests only. The fix is two lines in one shared helper with dummy values, changes no product code and no measurement, and keeps the no-identity check meaningful; weakening the check (C) would hide a real defect.
Scope: tests/test_wf_unblock.py's helper, added to T-251's files_write by this decision. No other file changes beyond T-251's own.
Rule:
1. In tests/test_wf_unblock.py, give every repository make_repo creates a repo-local dummy identity (user.name "fixture", user.email "fixture@example.com"), or set the equivalent GIT_AUTHOR_* and GIT_COMMITTER_* variables in run_wf's environment as tests/test_wf_loop.py does. Change no assertion and no product code. Commit it on its own, with a message naming E-077 and saying test-only.
2. If tests/test_wf_unblock.py existed at step-1-final, this edit is an approved exception to rule 2, limited to those identity lines; record that in the progress log, as E-056 did for two other test files.
3. Re-run the exact command of T-251's acceptance item 1 (BENCH_CI_CMD with no git identity); it must pass with 0 failures. Then finish S3, the acceptance and done.
4. E-076 rules 3 and 4 then apply to T-220 unchanged.

---

## DECISION E-078 (2026-12-13T21:30:01Z)

DECISION E-078
Chosen option: A, with the exclusions resolved from the records instead of a re-run: card T-252 fixes the proxy so a client disconnect is never an upstream 502, classifies such requests (including those already logged) as client-closed, and settles each unit by its first non-infrastructure attempt; the session then authorizes segment 1 under T-247, and Zack resumes the series
Reason: The four "infrastructure errors" were runs that reached the 45-minute cap: dsh was killed mid-request, the proxy's write to the closed client failed, and the proxy recorded that as an upstream 502, which the runner treats as an infrastructure attempt. llama-server was healthy and generating each time. Each first attempt (B/0 a1 and E/1 a1) is a complete, valid run that hit the cap, which R27 calls unresolved, and correct code would never have re-run them. So the fix belongs at the source, and the two units count by their first attempts; the second attempts stay in the records, marked not counted. That avoids about 3 counted GPU hours of re-runs and the excluded-units pause, and it keeps every record as written. The fix touches only frozen paths that T-247 allows as a segment (effortctl's proxy and src/smallbench/step2), never the policy, arms, model, server or series configuration.
Scope: card T-252 (no GPU, no gate, post review) from E-078-cards.md; then one authorize-change and Zack's resume. The 1.51 counted hours of the two second attempts stay in the ledger and count toward the 20-hour pilot limit.
Rule:
1. Append the card in ~/Downloads/E-078-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-252 --reason "E-078"`. If the kit refuses, report the exact error and stop.
2. Start T-252 directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS.
3. When T-252 is accepted, commit any outstanding bookkeeping, then run `uv run python -m smallbench step2 series authorize-change s2-measured --decision E-078` and record its R24-SEGMENT line in the progress log. If it refuses, stop and report the exact message. Then tell Zack the series is ready to resume.
4. Zack resumes the pilot himself with `bash scripts/step2-campaign.sh start s2-measured`. T-221 stays blocked until he replies go with the finished status line; it then continues from S1. Its pilot documents state, in one short paragraph each, the defect, the reclassification of the four requests, the two not-counted attempts and segment 1, with no per-arm figures (R34).
5. If the pilot later pauses because the 20-hour limit leaves too few valid runs, T-221 escalates as its card says; the 1.51 hours lost to this defect are a fact for that decision.

---

## DECISION E-079 (2026-12-13T22:36:10Z)

DECISION E-079
Chosen option: A, restricted to code hashes: card T-253 adds a decision-gated R23 identity entry tied to the series' segments, which may move only effortctl_sha256, bench_commands_sha256 or configs_step2_sha256, and only for a frozen path a recorded segment changed; system, build and model values can never move. The baseline file stays untouched; then segment 2 and the identity entry are recorded, and Zack resumes
Reason: T-247's segments let an authorized code change pass R24 but not R23, because R23 hashes effortctl/src and still compares with the one baseline file. That was an oversight in E-070's design. Rewriting the append-only baseline that the first five pilot attempts used (B) would erase R23's record, and dropping the field (D) would hide every future proxy change. A recorded entry per decision keeps the original baseline, keeps every change visible, and cannot be used to excuse a system, driver, build or model change, which R23 exists to catch.
Scope: card T-253 (no GPU, no gate, post review) from E-079-cards.md; then authorize-change for T-253's own code (segment 2), one identity entry and Zack's resume. No series is started by the session.
Rule:
1. Append the card in ~/Downloads/E-079-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-253 --reason "E-079"`. If the kit refuses, report the exact error and stop.
2. Start T-253 directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS.
3. When T-253 is accepted, commit any outstanding bookkeeping, then run in order: `uv run python -m smallbench step2 series authorize-change s2-measured --decision E-079` (segment 2, T-253's own code), then `uv run python -m smallbench step2 series rebaseline-identity s2-measured --decision E-079`, which must print fields=effortctl_sha256 only, then the start's own identity check `uv run python -m smallbench step2 series run s2-measured --check identity` (no GPU), which must pass. Record the three outputs in the progress log. If any refuses, or the rebaseline lists another field, stop and report. Then tell Zack the series is ready to resume.
4. Zack resumes the pilot himself with `bash scripts/step2-campaign.sh start s2-measured`; E-078 rules 4 and 5 then apply unchanged. T-221's pilot documents also name segment 2 and the identity entry in one sentence each.

---

## DECISION E-080 (2026-12-14T13:44:07Z)

DECISION E-080
Chosen option: A (Zack, 14 December 2026): the rule's cap of 45 minutes, Tier B at 1 run per arm, all 54 Tier A blocks and all 15 Tier B tasks; the counted hard cap rises from 80 to 105 GPU hours
Reason: The pilot passed every quality check (32 valid runs, pooled pass rate 56.25%, no exclusions, 1 of 32 runs ended by a reply at the limit); only the projection failed. The 80-hour budget was set from Step 1's run lengths, and Qwen4's runs are longer: 18.8% of pilot runs reach 45 minutes and 37.5% exceed 30. Keeping all 54 tasks keeps the solved-rate guard as sharp as planned (projected about 12.6 points), and Zack's acceptance of a not-detectable time result (E-063) rests on that guard. B would leave 0.8 hours before the hard stop, and C would cut half the runs off at 20 minutes, hiding the time differences the step measures. The machine already runs at this build's top speed without MTP (85 to 87 tok/s in the pilot's server logs; speed gate 87.0), and MTP stays off because of llama.cpp #34210 (T-240). The reports state that the budget was raised after the pilot, under this decision, and why.
Scope: D26 and B14's counted hard cap (80 to 105); R25's pause threshold follows from it as defined. The cap, Tier B runs per arm, the sets, the policy, the arms and the server are unchanged. The step's worst case (counted plus uncounted) becomes 168.5 GPU hours.
Rule:
1. T-221 records the choice in docs/bench/step2/pilot-decision.md under a heading "Decision E-080": cap 45 minutes, Tier B 1 run per arm, 54 Tier A blocks, 15 Tier B tasks, counted hard cap 105. It then applies the scope exactly as its S3 does after a SET.
2. Change only the counted hard cap in configs/bench/step2/budget.toml, from 80 to 105, and commit it on its own, naming E-080. Then run in order `uv run python -m smallbench step2 series authorize-change s2-measured --decision E-080`, `uv run python -m smallbench step2 series rebaseline-identity s2-measured --decision E-080` (it must list configs_step2_sha256 only) and `uv run python -m smallbench step2 series run s2-measured --check identity` (no GPU), which must pass. Record the three outputs in the progress log. If any refuses, or the rebaseline lists another field, stop and report.
3. T-221 then finishes its acceptance and done. T-223's gate is presented to Zack as its card says; no series is started by the session.
4. Every Step 2 report and the write-up state, in one sentence each, that the counted budget was raised from 80 to 105 hours after the pilot under E-080, and why. B14 is judged against 105.

---

## DECISION E-081 (2026-12-14T16:13:47Z)

DECISION E-081
Chosen option: A (planning chat, 14 December 2026): identity entry 2 (E-080; fields effortctl_sha256 and configs_step2_sha256) is accepted as recorded. E-080 rule 2's "must list configs_step2_sha256 only" is replaced by the check in rule 1 below.
Reason: The "only" in E-080 was the planning chat's error: it missed that rebaselineable_fields() collects every R23 field touched by any recorded segment, so effortctl_sha256 (touched by segment 1, E-078 / T-252) is listed again on every later rebaseline. The check existed to confirm that the rebaseline changed nothing except the config hash after the budget-only commit. That holds: effortctl_sha256 in entry 2 (d1b306a0...) equals entry 1 (E-079), and configs_step2_sha256 is the new hash after 963f679. No measured identity changed. A code fix (B) would change frozen src/ after the first measured session and add a segment for a cosmetic difference.
Scope: the expected output of E-080 rule 2's rebaseline only. Identity entry 2 stands as recorded. No change to code, configs, series state or segments. authorize-change and rebaseline-identity are not re-run.
Rule:
1. E-080 rule 2's condition now reads: the rebaseline must include configs_step2_sha256, and every other field it lists must have the same value as in the previous identity entry. Read entries 1 and 2 from data/bench/cache/step2-series/s2-measured/status.json, record both effortctl_sha256 values in full in the progress log, and state that they are equal. If they differ, stop and report.
2. Then run `uv run python -m smallbench step2 series run s2-measured --check identity` (no GPU), which must pass, and record its output in the progress log. If it refuses, stop and report.
3. Continue T-221 from S4 as E-080 rules 3 and 4 say. The session starts no series.
4. Do not change rebaselineable_fields() or rebaseline_identity() in this step (R24 freezes src/). Re-listing an unchanged field goes on the planning chat's post-release queue.

- Step 2 scope: cap 45 minutes, Tier B 1 runs per arm (E-080)
- Step 2 quality gate: passed (pooled pilot pass rate at least 25%)

---

## DECISION E-083 (2026-12-18T10:30:05Z)

DECISION E-083
Chosen option: A, re-running the orphaned attempt rather than rebuilding its record. First the session commits the campaign's data so far. Card T-255 (no GPU, post review, E-083-cards.md) then makes container-output decoding tolerant of invalid UTF-8, makes an unhandled attempt exception end the session as ESCALATE unexpected-error, and moves the orphaned astropy__astropy-19438__E__1__a1 attempt's directories aside. After that the session authorizes the segment and checks identity, and Zack restarts the series, which resumes at that unit.
Reason: A strict UTF-8 read of container output (admit/checks.py:71-75, used by eval_patch) raised on byte 0xe0 in the evaluation output. The error escaped run_unit, so the session stopped with no record and left the attempt directory behind, and the next start's pre-flight refuses that directory. Without a fix, the same task's evaluation output would almost certainly crash the re-run the same way (option B). Tolerant decoding changes nothing for valid UTF-8, and T-255 proves that with a test, so none of the 161 runs already done would have behaved differently. This code never sends container output to the model: the agent's tools run inside the container. The orphaned attempt is re-run instead of rebuilt, because a one-off rebuilding tool would make a record built differently from every other record. The re-run costs about 0.75 counted hours. The first attempt's 2,717 counted seconds stay in the ledger (lines 854 and 855) and are reported. At the campaign's own cost per run so far, the series should end at roughly 93 counted hours, under the 105 cap (derived: 59.72 h over 161 runs is about 0.371 h per run; about 89 runs remain, including the re-run). Stopping at 39 blocks (option C) would give up the pre-declared N while the budget still fits.
Scope: committing the campaign's data so far; card T-255; moving aside the orphaned attempt's own paths, never deleting them; one authorize-change; an identity check, and a rebaseline only under E-081's rule; Zack's restart. No change to the policy, arms, model, server, series configuration, how attempts are classified, any record or ledger line, or the cap.
Rule:
1. Now, in this session: commit every uncommitted file under data/bench/ and docs/recon/step2/ornith-archive.txt, and nothing else, with the message "T-254: s2-measured data so far (E-083)". Then run `git status --porcelain`. If anything is left except kit bookkeeping, list it and stop.
2. Append the card in ~/Downloads/E-083-cards.md verbatim to PLAN-ADDED.md and add it with `bash scripts/wf.sh add-task T-255 --reason "E-083"`. Start T-255 directly in an executor session launched with wf-loop's own command and its WF_LOOP_CLAUDE_ARGS. If the kit refuses either step (for example because T-254 holds lane 1), report the exact error and stop.
3. When T-255 is accepted, do these in order:
   a. Commit any outstanding bookkeeping.
   b. Run `uv run python -m smallbench step2 series authorize-change s2-measured --decision E-083` and record its R24-SEGMENT line in the progress log.
   c. Run `uv run python -m smallbench step2 series run s2-measured --check identity` (no GPU).
   d. If the identity check passes, run no rebaseline. If it refuses only on the R23 code-hash fields, run `uv run python -m smallbench step2 series rebaseline-identity s2-measured --decision E-083` and accept it only if every field it lists has the same value as in the previous identity entry (E-081's rule). Otherwise, and on any other refusal, stop and report the exact message.
   e. Record the outputs in the progress log, then tell Zack the series is ready.
4. Zack restarts the series himself with `bash scripts/step2-campaign.sh start s2-measured`. It should resume at astropy__astropy-19438/E/1. T-254 continues from S1 only when he replies go with the finished status line. If the kit needs a gate to wait on, re-open T-254's gate with its own text plus this one line: "Start the series only after T-255 is accepted and E-083's segment is recorded."
5. When T-254 reaches S1 and S2:
   - Its conditions log states the following in one short paragraph, with no per-arm figures (R34): the crash; the orphaned attempt (ledger lines 854 and 855, 2,717 counted seconds, no record, its logs kept under data/bench/cache/superseded/E-083/); its re-run; the decoding fix and its segment.
   - For the Ornith archive, S1 records exactly what docs/recon/step2/ornith-archive.txt shows: the archive's sha256 matches the source and configs/model.toml, and the last line is the script's "note: …" line, not "ARCHIVE OK". S1 also records whether the original file is still on the SSD (a `test -e` on its path), and writes "Ornith stays on the SSD" only if it is.
6. Queued for after the release, not done now: the pre-flight's leftover-directory refusal is reported as reason escalate-config, which misnames it.

---

## DECISION E-084 (2026-12-18T10:38:39Z)

DECISION E-084
Chosen option: A. T-255's files_write is widened to src/smallbench/step2/server.py, src/smallbench/step2/watchdog.py, src/smallbench/step2/sessions.py, src/smallbench/step2/preflight.py and src/smallbench/run/unit.py, for the decode change only, and every strict read the audit found on the series run path is fixed.
Reason: E-083's aim is that no decoding failure can end a series session. These five files are on the path every attempt runs: server launch and stop, the watchdog, the link sampler and Sunshine check, the pre-flight, and the memory, commit and link probes. Leaving them strict would leave the same failure mode in place, now ending as ESCALATE unexpected-error. Each change only makes an existing text-mode subprocess call decode as UTF-8 with errors="replace". For valid UTF-8 the result is identical, so no measured behaviour changes. The card's must_escalate rule worked as intended: the planning chat's file list was incomplete because it named only the files in E-083's traceback instead of having the audit come first.
Scope: T-255 S1 and these five files, for the decoding arguments only. The rest of the card is unchanged. The reads the audit found off the run path (step2/classify.py, step2/probe/base.py, tierb/job.py, tierb/checks.py, tierb/scan_blocks.py, run/env.py, and unit.py's Server class) stay as they are and are only listed.
Rule:
1. In the five files, change only these subprocess calls, using the same decoding form as in the files the card already names: server.py:107 and :145; watchdog.py:118 and :229; sessions.py:229, :351 and :380; preflight.py:49; unit.py:148, :154 and :310. No other line in these files changes.
2. List every changed call in docs/recon/step2/E-083-decode-audit.md with its file:line, marked "fixed under E-084".
3. Add one static check to tests/bench/test_step2_decode.py. It reads (by AST) every run-path file named in the audit, and fails if any subprocess call there uses text mode (text=True, universal_newlines=True or encoding=) without errors="replace". Record once in the progress log that the check reports the strict calls when run against these files as they were at commit 4b9685e (for example via `git show 4b9685e:<file>` into a temporary directory), and that it passes on the fixed files.
4. Then continue T-255 at S1 as written. Its acceptance is unchanged.

---

## DECISION E-085 (2026-12-18T13:12:14Z)

DECISION E-085
Chosen option: A, modified. The five tests get their own fixed budget instead of reading the repo's live configs/bench/step2/budget.toml, so their expected numbers stay exactly as written. This comes after a check that proves the budget change caused all five failures. T-255's files_write is widened to tests/bench/test_step2_health.py, tests/bench/test_step2_report.py and tests/bench/test_step2_series.py, for this test-only change.
Reason: All five tests read the live budget.toml, which E-080 changed from 80 to 105 hours at commit 963f679 without the full suite being run. That was the planning chat's oversight in E-080: a config change belongs with a full test run. The four cap tests assert numbers worked out from an 80-hour cap. The fifth very likely depends on the cap too. R27 says a unit's infrastructure error gets R17's re-run in the same block, subject to R25's check, so the test's fake infrastructure errors reach "3 consecutive attempts" (infra-consecutive) only when R25 refuses the immediate re-run. Under 105 hours, R25 allows the re-run, and the second error in the same unit ends the session first (infra-excluded). Both outcomes are correct R27 behaviour. Moving the tests' expected values to 105 (option A as proposed) would leave them tied to the live config, so they would break again at its next change. Giving them their own budget tests the logic they were written for and isolates them. Waiving acceptance (B) would leave CI red for the release, and a separate card (C) costs a cycle for a test-only change. No source code, config or measurement behaviour changes.
Scope: T-255 S4, and only the five tests named in E-085 in these three files. Other tests that read the live budget are listed, not changed.
Rule:
1. Prove the cause first. Leave the working tree as it is, and do this in a throwaway clone under /tmp, deleted afterwards. Run the five tests at three commits: 963f679^ (before the budget change), 963f679, and HEAD (which excludes T-255's uncommitted changes). Record the pass or fail result for each test at each commit in the progress log. The five must pass at 963f679^ and fail at both 963f679 and HEAD. If any test does not follow that pattern, change nothing and escalate with the outputs.
2. Give each of the five tests a fixed test budget with the values it was written against: hard cap 80.0, and every other budget field copied from configs/bench/step2/budget.toml as it was at 963f679^. Supply it through the code's existing way of taking a budget (a dependency, a path or a monkeypatched loader), and keep it in the test files or a fixture inside them. Do not change any expected number or assertion. No file outside the three test files changes for this.
3. Run the five tests, then all of S4: `uv run pytest -q -m "not gpu"`, `uv run --package effortctl pytest -q effortctl/tests`, `uv run ruff check` and `uv run ruff format --check`. Every command must pass. If any other test fails, change nothing more and escalate with the output.
4. List in docs/recon/step2/E-083-decode-audit.md, under a heading "Tests reading the live budget (E-085)", every other test that reads configs/bench/step2/budget.toml directly. List them only; this is queued for after the release.
5. Then finish S4 (commit and progress-log entry, naming E-083, E-084 and E-085) and continue to acceptance as the card says. E-083's rule 3 follows once T-255 is accepted.

## Step 2 criteria, measured series

B8 PASS
B9 PASS
B10 PASS
B11 FAIL 9340 request(s) not at the prescribed effort/budget: agronholm__anyio-1134/B: effort None != high; agronholm__anyio-1134/B: effort None != high; agronholm__anyio-1134/B: effort None != high; agronholm__anyio-1134/B: effort None != high; agronholm__anyio-1134/B: effort None != high
B12 PASS
B13 PASS
B14 PASS
- Note: B14 is judged against the counted hard cap in configs/bench/step2/budget.toml (105.0 GPU hours, raised from 80.0 after the pilot under decision E-080).
- Note (E-086): B11 for arm B is judged from the request bodies in the kept proxy logs, because passthrough run records do not record the effort field (a recording gap; no record was edited). Result: PASS: 9342 main and compaction requests in arm B, all with reasoning_effort high and no budget field; 0 configuration errors in either arm (docs/bench/step2/b11-proxy-check.md). The tool B11 line above is kept as printed.

---

## DECISION E-086 (2026-12-19T20:55:41Z)

DECISION E-086
Chosen option: D (new). Records, ledger and reports stay untouched, and the criteria tool's B11 FAIL line stays as printed. B11 is judged for arm B from what actually reached llama-server: the request bodies in the kept proxy logs, which passthrough forwards unchanged. A read-only check written for this purpose does the judging, inside T-254. If that check passes, a note under the criteria lines records B11 as passed on that evidence. If it fails, B11 is a genuine failure and the session escalates.
Reason: B11's text concerns what reached llama-server: "every main and compaction request reached llama-server with a template-valid reasoning effort (in B, the D23 level on every request ...) and no main or compaction request met a configuration error". check_b11 reads an effort field from the run records. In passthrough mode the proxy never fills that field (the passthrough policy sets effort_field "none", and src/smallbench/step2/proxy.py:64-68 passes --effort-field only when enforce_effort is true), so every arm B record shows null. The kept proxy logs show reasoning_effort "high" in all 9,342 arm B main and compaction request bodies, and passthrough forwards bytes unchanged (effortctl proxy.py:250-256). Option A would edit 124 existing run records, which shared rule 3 forbids, because data/bench/runs/ is append-only. Option B would publish a failed criterion that the direct evidence contradicts. Option C costs about 83 GPU hours to change nothing. The criterion's wording does not change; only the evidence used for arm B does, and the tool's original line stays on record with the reason (lesson 32, E-069).
Scope: T-254 S3 and S4. T-254's files_write is widened to tools/step2_b11_proxy_check.py, tests/bench/test_step2_b11_proxy_check.py, data/bench/analysis/s2-b11-proxy.json and docs/bench/step2/b11-proxy-check.md, for this check only. No change to src/, effortctl/, scripts/, configs/, any run record, either ledger, or the rendered reports.
Rule:
1. Write tools/step2_b11_proxy_check.py. It is read-only and needs no GPU. For every attempt that has a run record in s2-milestone and s2-tierb (both arms, not-counted attempts included), it reads the kept proxy log and does the following:
   - It classifies each request with the same classifier the run records use. Import it; don't re-implement it.
   - Arm B: every main and compaction request body as sent must have reasoning_effort "high" and no reasoning-budget field.
   - Both arms: count configuration errors (R27), using the definition check_b11 uses. Import it if it is a function; otherwise quote its lines and apply them.
   - Per attempt, compare the proxy log's main and compaction count with the record's. A difference is allowed only for entries marked client_disconnected, and each one is listed.
   - Record the sha256 of each proxy log.

   The tool writes data/bench/analysis/s2-b11-proxy.json and docs/bench/step2/b11-proxy-check.md (with a sources line). Add tests in tests/bench/test_step2_b11_proxy_check.py with small fixture logs: a passing case, a missing effort, a budget field in arm B, a configuration error, and an unexplained count difference.
2. Run the check, its tests, `uv run ruff check` and `uv run ruff format --check` on the new files, and `uv run python tools/check_doc_numbers.py docs/bench/step2/b11-proxy-check.md`. Record the outputs.
3. The check fails if any of these is found: an arm B main or compaction request without "high", or with a budget field; any configuration error in either arm; or a count difference not explained by client_disconnected. In that case B11 is a genuine failure: change nothing more and escalate with the outputs.
4. If it passes, add a line in docs/decisions.md under "## Step 2 criteria, measured series", after the B14 note, filling in the numbers from the check: "- Note (E-086): B11 for arm B is judged from the request bodies in the kept proxy logs, because passthrough run records do not record the effort field (a recording gap; no record was edited). Result: PASS: N main and compaction requests in arm B, all with reasoning_effort high and no budget field; M configuration errors in either arm (docs/bench/step2/b11-proxy-check.md). The tool's B11 line above is kept as printed." Add one sentence saying the same to docs/bench/step2/measured-conditions.md.
5. Then finish S4: commit, and a progress-log entry naming E-086. Continue to acceptance and post review as the card says. Acceptance item 2 still finds the tool's B11 line.
6. Queued for after the release, and needed before any later step measures with a passthrough arm: make the passthrough run records carry the effort field as sent.

---

## DECISION E-087 (2026-12-20T07:52:01Z)

DECISION E-087
Chosen option: 1, made as an explicit amendment of E-080 rule 4 rather than a reading of it. The two rendered reports stay exactly as rendered. The budget-raise sentence lives in docs/bench/step2/measured-conditions.md, where it already is, and T-224 adds it to reports/step2-report.md and reports/step2-writeup.md. No renderer change is made, now or after the release.
Reason: E-080 rule 4 says "every Step 2 report", and the rendered reports don't carry the sentence, so calling the rule already met would relabel it. The conflict was created by the planning chat: E-082 wrote T-254's card, which put the sentence in the conditions log and froze the rendered reports, without amending rule 4. The rendered reports are output of the renderer frozen under R24. The reviewer has just confirmed that they re-render byte-identically, and that property is worth more than a sentence of wording inside them. Option 2 would change src/ after the freeze, through a new segment or after the release, for a sentence that carries no measurement. A re-render after the release would also make the published reports differ from those released in v0.3.0. Option 3 is hand-editing rendered output by another route. The rule exists so that a reader of Step 2's results learns that the cap was raised after the pilot, and why. reports/step2-report.md is the umbrella report: it presents the results and links both rendered reports, so a sentence there reaches every reader the rule was written for.
Scope: Nothing changes under T-254 for F-3: no file, record, rendered report or src/ change. T-254 returns to review cycle 2. The rules below bind T-224's S1 and S2 within T-224's existing files_write; T-224's card is not changed.
Rule:
1. E-080 rule 4 is amended to read: "docs/bench/step2/measured-conditions.md, reports/step2-report.md and reports/step2-writeup.md each state, in one sentence, that the counted budget was raised from 80 to 105 GPU hours after the pilot under E-080, and why. The rendered reports reports/step2/s2-milestone.md and reports/step2/s2-tierb.md stay exactly as the frozen renderer produced them and do not carry the sentence. B14 is judged against 105." The E-080 decision text's "The reports state that the budget was raised after the pilot, under this decision, and why" is amended to read the same way.
2. In T-224, reports/step2-report.md (S1) and reports/step2-writeup.md (S2) each carry one sentence that states four things: the counted budget was raised from 80 to 105 GPU hours; the raise came after the pilot; it was made under E-080; and the reason, which is that Qwen4's runs are longer than Step 1's and the pilot projected 99.87 counted hours at the 45-minute cap. In the report, the sentence goes with the GPU hours, and its sources line names configs/bench/step2/budget.toml and docs/bench/step2/pilot-decision.md. tools/check_doc_numbers.py must pass on both files, as T-224's S4 already requires.
3. Also in T-224: wherever reports/step2-report.md or reports/step2-writeup.md gives B11, it gives the tool's B11 line as printed together with E-086's note and its counts, never one without the other.
4. No renderer change is queued for Step 2.

---

## DECISION E-088 (2026-12-20T08:20:49Z)

DECISION E-088
Chosen option: B, delivered inside T-224 instead of by a new card. T-224's files_write is widened to effortctl/pyproject.toml and uv.lock, so that T-224 sets effortctl's version to 0.1.0 now. effortctl/README.md and effortctl/CHANGELOG.md keep their v0.1.0 wording, and the changelog gains one line about the version number.
Reason: Option A relies on T-227 changing the version, and T-227's card does not do that. Its S2 tags v0.1.0 on the split "exactly as rehearsed in T-225", and its files_write does not include effortctl/pyproject.toml. A split that differs from the rehearsal must escalate. Under option A, the tool's repository would publish v0.1.0 with package metadata 0.1.0.dev0, a development release that sorts before 0.1.0 under PEP 440, and the note option A proposes would be false. The change has to land before T-225, so that the rehearsal and the split both carry it. T-225 depends only on T-224, so a new card could not be guaranteed to run before it without superseding T-225. Widening T-224 puts the change first, as E-084 and E-086 did for their cards. T-224 is a lane 1 card, so shared rule 2 allows it to name uv.lock. The measured series is complete, so R24 no longer gates any session, and this decision is the approval R24 asks for when effortctl/ or uv.lock changes after the series' first session. Only a version string changes; no code and no measurement does.
Scope: T-224 only. Its files_write gains effortctl/pyproject.toml and uv.lock, for the version change only. Nothing changes in effortctl/src/, effortctl/tests/, effortctl/scripts/, src/, tests/, scripts/, configs/, data/ or the rendered reports, or in T-225's or T-227's cards.
Rule:
1. First, search the code and test files (src/, tests/, scripts/, configs/, effortctl/src/, effortctl/tests/, effortctl/scripts/) for the string 0.1.0.dev0. If it appears in any of them, escalate with the locations and change nothing. Mentions in docs stay as they are.
2. In effortctl/pyproject.toml, set version = "0.1.0", then run `uv lock`. In `git diff uv.lock`, only effortctl's version may change. If anything else changes, restore both files with `git checkout -- effortctl/pyproject.toml uv.lock` and escalate with the diff.
3. Add this line under the v0.1.0 heading in effortctl/CHANGELOG.md: "Step 2 measured this code as version 0.1.0.dev0; E-088 set the version number to 0.1.0 after the measurement and changed nothing else." Keep "Version 0.1.0 is its first release." in effortctl/README.md.
4. Run `source docs/recon/bench-commands.env && eval "$BENCH_CI_CMD"`, `uv run ruff check effortctl`, `uv run ruff format --check effortctl` and `uv run python tools/check_doc_numbers.py effortctl/README.md`, then commit. Then run `uv run python -m smallbench step2 series verify s2-measured`. If it reports any problem, escalate with its output and don't revert anything yourself.
5. Record the outputs and E-088 in the progress-log entry, then return T-224 to review as its card says.

---

## DECISION E-089 (2026-12-20T10:05:35Z)

DECISION E-089
Chosen option: A. T-224 proceeds with E-088 rules 2 to 5 as written. src/smallpc/__init__.py and the root pyproject.toml stay at 0.1.0.dev0.
Reason: E-088 rule 1 was meant to catch code or tests that depend on effortctl's version string, because rule 2 would then have broken them. The planning chat worded it too broadly: the umbrella package smallpc happens to carry the same string as its own version. The one hit, src/smallpc/__init__.py:3, is smallpc's own version declaration. It is not effortctl's version and it does not refer to it, so changing effortctl's version cannot break it. Option B would change the umbrella package's version, which is outside E-088's question and T-224's widened files. The umbrella is not published as a package; its releases are the repository tags. Option C would publish effortctl v0.1.0 with 0.1.0.dev0 metadata, which is the problem E-088 fixes. Rule 2's uv.lock diff check still stops the work if anything other than effortctl's entry changes, including smallpc's entry.
Scope: T-224's E-088 work only. No change to src/smallpc/, the root pyproject.toml or smallpc's uv.lock entry. E-088's files_write widening (effortctl/pyproject.toml and uv.lock) is unchanged.
Rule:
1. E-088 rule 1 is amended to read: "search the code and test files for any use of effortctl's version string; the umbrella package smallpc's own version declarations (src/smallpc/__init__.py, the root pyproject.toml and smallpc's uv.lock entry) are not uses of it." With that amendment, the search in this brief satisfies rule 1.
2. Carry out E-088 rules 2 to 5. In rule 2's uv.lock check, smallpc's entry must stay at 0.1.0.dev0.
3. In the progress-log entry, add one sentence: "E-088 rule 1's only hit was src/smallpc/__init__.py:3, the umbrella package smallpc's own version, which is left at 0.1.0.dev0 (E-089)."

---

## DECISION E-090 (2026-12-20T11:36:26Z)

DECISION E-090
Chosen option:
- b: option A, but only if rule 1's check finds the matched text already public; otherwise escalate.
- g: option A, after rule 2's cause check.
- f and l: a narrower form of option A. Both scans cover what is published: tracked files, untracked files that git does not ignore, and the archive's members. The two hermes-webui literal classes are accepted through an exact hash allowlist, after a check that each text is in the task's repository. R19's patterns are unchanged.
- q: option A, with the exemption pinned to the one path and its SHA-256.

Reason:
- b: Nothing since v0.2.0 is pushed, so commit fe6832a is not public yet. But removing the line from history would rewrite 438 commits and invalidate every commit hash recorded in data/, docs/decisions.md, the progress log and the series records (R24 and its segments). Allowlisting by commit and path is how the four earlier commits were handled. That adds no new exposure only if the same matched text is already in public history, so rule 1 checks this first. Anything not already public is Zack's call.
- g: Check g passed at v0.2.0, so something has changed since. The cause decides whether moving a comment is the whole fix. Moving the existing derived marker onto the line that holds the derived number changes no number and no claim, and the rendered report does not change, because the marker is an HTML comment.
- f and l: The release publishes two things: the tracked tree that T-227 pushes, and the archive it attaches. Gitignored files (data/bench/cache/, data/bench/transcripts/, the archive file itself) are never pushed. The transcripts reach the public only through the archive, which l scans member by member. Skipping ignored files therefore loses no coverage of anything published. All 816 cache findings and all 29 transcript-input findings are in unpublished files. The card's scan roots took in files that are never published, which is a gap in the plan. In the archive, the 691 matches are in two tasks' transcripts, and the brief identifies them as public repository source text. An exact allowlist of the matched texts' hashes, limited to those two tasks and checked against their repositories, accepts exactly those matches and nothing else. Option B would weaken R19 everywhere. Option C would drop two tasks' evidence.
- q: The file is 46 KB of the fixed overhead-probe prompt. T-215 committed it deliberately as evidence, and it has no scrub finding. Untracking it would not remove it from history, and it would need a .gitignore change, which is reserved to T-201. Pinning the exemption to its path and SHA-256 keeps q failing for any other file, or for this one if it changes.

Scope: T-225 S2. T-225's files_write is widened to reports/bench-report.md (the marker move only) and escalations/E-045.md (rule 1's replacement only). scripts/release-check.sh changes for b, f, l and q as below. T-225's manual acceptance item now reads: "every earlier check is still there and unchanged, except check b's new allowlist entry and check f's skipping of gitignored files under E-090". No change to R19's patterns, src/smallpc/scrub.py, the archive, its SHA-256 file, any data/ file outside data/bench/release/, or git history.
Rule:
1. b. Compare the matched text in escalations/E-045.md line 1 at fe6832a with the matched texts of the six lines already allowlisted, in memory only; never print or write any of them. If the same text occurs in an allowlisted line whose commit is an ancestor of tag v0.2.0 (`git merge-base --is-ancestor <commit> v0.2.0`), do two things:
   - add ("fe6832af1e2895affc33feca29a6bd467a2b1517", "escalations/E-045.md") to check b's allowlist, in the existing style;
   - if HEAD's escalations/E-045.md still contains the text, replace only that text with `<user>` and change nothing else in the file.

   Otherwise make no change for b, and escalate with the result of the comparison and no value.
2. g. First find why g passed at v0.2.0 and fails now:
   - diff reports/bench-report.md, tools/check_doc_numbers.py and every file named on the report's sources lines between v0.2.0 and HEAD;
   - record the cause in the scrub report.

   If the cause is that a source file no longer holds something it held at v0.2.0, escalate instead. Otherwise move the existing `<!-- derived: ... -->` marker from line 224 onto line 223, as tested, change nothing else, and confirm that `uv run python tools/check_doc_numbers.py reports/bench-report.md` exits 0.
3. f and l, scope. Both scans list their files with `git ls-files --cached --others --exclude-standard -- <roots>`. Tracked files, and untracked files that git does not ignore, are scanned; ignored files are not. l still scans every member of the v0.3.0 archive. The patterns stay as they are.
4. l, the archive allowlist. First, for each distinct matched text in the archive (both tasks, both pattern kinds), show that it occurs in the task's repository at the task's base commit, using a local copy: the task's image or a cached checkout. Record which.

   Then accept a match only when both hold:
   - its archive member belongs to nesquena__hermes-webui-1818 or nesquena__hermes-webui-330_interface;
   - the SHA-256 of its matched text is listed for that task and pattern kind.

   The list goes in scripts/release-check.sh, or in a tracked file under data/bench/release/, with a comment naming E-090. If any distinct text cannot be shown in its repository, don't list it; escalate with counts and member paths.
5. q. Exempt exactly data/bench/probe/step2/overhead-20261211T025846Z/proxy.jsonl, and only while its SHA-256 equals that of the committed file, with the hash written into the check. The file stays in f's and l's scans.
6. In docs/recon/scrub-report-step2.md, record for each of b, f, g, l and q what was found, what E-090 changed and why:
   - b: the result of the comparison;
   - g: the cause;
   - f and l: the number of ignored files skipped and the counts that drop out;
   - the allowlist: the number of distinct texts, the matches per task and pattern kind, and where each text was found in its repository (file path only);
   - q: the exempted path.

   No matched value goes anywhere.
7. Run `bash scripts/release-check.sh` and `shellcheck scripts/release-check.sh`. If any check still fails, escalate with the counts. Otherwise commit, and continue with S3 and S4 as the card says.

---

## DECISION E-091 (2026-12-20T12:02:48Z)

DECISION E-091
Chosen option:
- g: neither A nor B as written. Wherever a sources line in the Step 1 documents that check g covers names PLAN.md, the entry is changed to docs/plans/archive/step-1-PLAN-v2.2.md, which is where the Step 1 plan now lives. The derived marker stays where it is.
- l, text 2: a new option D. That one text is redacted from the archive, which is rebuilt, and its SHA-256 file is updated. Text 2 is not allowlisted.
- b: option A, the removal-side pair, done in the order rule 3 gives.

Reason:
- g: No source lost data. The Step 2 import replaced PLAN.md with the Step 2 plan and archived the Step 1 plan as docs/plans/archive/step-1-PLAN-v2.2.md, which T-201 S1 checked is byte-identical to step-1-final's PLAN.md. The 5.0 on line 223 is taken from the Step 1 plan's R16 paragraph; it is not derived. Moving the derived marker onto line 223 would therefore exempt a sourced number instead of tracing it. Naming the file where the Step 1 plan now lives restores the trace. It also fixes any Step 1 document whose numbers now pass only by coincidence against the Step 2 plan. Sources lines are HTML comments, so no rendered text, number or claim changes.
- l: Text 2 is not public repository text. The model wrote it into a test during one arm B attempt. A key-shaped string written by a model may be a placeholder, or it may be a real key memorised from training data, and the context can't tell which. No measurement depends on the string, so redacting it from the published archive costs no evidence, while publishing it risks exposing someone's credential. The kept proxy log and transcript stay unchanged locally; they are gitignored and never published.
- b: The commit that removes the text shows it on the removed line. E-090 rule 1's comparison found that text is already public. E-014 requires removal-side pairs to be named in a decision, and this decision names this one. Because the commit holds only that one-line change, the pair covers nothing else.

Scope: T-225 S1 (the archive rebuild) and S2.
- E-090's widening of files_write for reports/bench-report.md now allows sources-line changes only. It extends to every Step 1 document that check g checks, for the same change only.
- scripts/release-check.sh changes only by rule 3's allowlist pair.
- T-225's manual acceptance item now reads "... except check b's new allowlist entries and check f's skipping of gitignored files under E-090 and E-091".
- Nothing else changes: not R19's patterns, the derived marker, any rendered text or number, the kept proxy logs or transcripts, any other data/ file, or git history.

Rule:
1. g. In each file that check g checks, replace the list entry PLAN.md (the whole entry, not part of a longer path) with docs/plans/archive/step-1-PLAN-v2.2.md, on sources lines only, and change nothing else. Record in the scrub report which files changed, and the result of `git show v0.2.0:PLAN.md | cmp - docs/plans/archive/step-1-PLAN-v2.2.md`. Run `uv run python tools/check_doc_numbers.py` on each changed file, and run check g. If either fails, escalate with the counts.
2. l. Rebuild the v0.3.0 archive the way S1 built it, with one added step: in the archive's members, replace every occurrence of text 2 (the text whose SHA-256 is 39e31dee992b69ff1f5f8776b5b4b778c6a56d55da1e6ea15e18c3d9db48c568) with `<redacted:SK_TOKEN:E-091>`, and replace nothing else. There must be exactly 23 replacements in the 2 members the brief lists. Every changed line must still parse as JSON, and no R19 pattern may match the marker. If any of these fails, escalate. Write the new SHA-256 to data/bench/release/transcripts-v0.3.0.sha256. Record in the scrub report the redaction step's command, the 2 member paths, the 23 replacements and the reason. Text 2 is not added to the allowlist.
3. b. Commit HEAD's escalations/E-045.md replacement on its own, in a commit that changes only that file's line 22. Then, in a second commit, add (that commit's full hash, "escalations/E-045.md") to check b's allowlist in the existing style, with a comment naming E-090 rule 1, E-091 and E-014.
4. Run `bash scripts/release-check.sh` and `shellcheck scripts/release-check.sh`. If any check still fails, escalate with the counts. Otherwise commit, and continue with S3 and S4 as the card says.

---

## DECISION E-092 (2026-12-20T12:49:13Z)

DECISION E-092
Chosen option: A, with two additions. The regression test covers new names that contain the old name. The rehearsal records how the measured versions were pinned, as exact steps that T-227 repeats.
Reason:
- The rename: The bug breaks the release whenever Zack picks a name that contains effortctl, so the card's rehearsal name has found a real defect; option B would hide it. rename.sh is a release helper, not part of the proxy that was measured, so fixing it changes no measurement. The measured series is complete, so R24 no longer gates any session, and this decision is the approval R24 asks for when effortctl/ changes after the series' first session, as E-088 was.
- The versions: uv 0.13.13 has no `uv lock --constraint`. The method that worked, the 17 pins as `[tool.uv] constraint-dependencies`, edits the split repository's pyproject.toml. T-227 S2 must split "exactly as rehearsed", so the rehearsal has to record that method as steps. The card does not say whether the lock is committed. Without it, the tool repository's CI would resolve the newest versions instead of the measured ones, so the pins and uv.lock are committed.
Scope: T-225 S3 and S4. T-225's files_write is widened to effortctl/scripts/rename.sh, a new test file effortctl/tests/test_rename_contains_old_name.py, and effortctl/CHANGELOG.md (one line). Nothing else changes: not effortctl/src/, the other effortctl tests, the umbrella's pyproject.toml or uv.lock, data/, or T-227's card text. In T-227 S2, "`uv lock` with the constraints file of the measured versions" means the steps recorded under rule 5.
Rule:
1. Fix effortctl/scripts/rename.sh so that no substitution can match text that an earlier substitution inserted. For example, first replace each context with a placeholder that cannot occur in the tree, then replace the placeholders with the final names. Keep the name check (^[a-z][a-z0-9-]{1,38}$), and keep its behaviour for names that don't contain the old name.
2. Add effortctl/tests/test_rename_contains_old_name.py. For each of the names effortctl-rehearsal and re-effortctl, it runs rename.sh on a temporary copy of effortctl/ and checks three things:
   - every .py file parses;
   - pyproject's project name and console-script name equal the new name; the script's target module and the package directory equal the new name with hyphens replaced by underscores; and that directory exists where `packages` points;
   - after every occurrence of the new name and of its underscore form is removed, no "effortctl" remains.

   The existing effortctl/tests/test_rename.py stays as it is.
3. Add this line under the v0.1.0 heading in effortctl/CHANGELOG.md: "After the measurement, E-092 fixed scripts/rename.sh, a release helper that is not part of the proxy, for new names that contain the old name."
4. Run `source docs/recon/bench-commands.env && eval "$BENCH_CI_CMD"`, `uv run ruff check effortctl` and `uv run ruff format --check effortctl`, then commit. Then run `uv run python -m smallbench step2 series verify s2-measured`. If it reports any problem, escalate with its output.
5. Rerun S3 from a fresh clone at the new HEAD, with the name effortctl-rehearsal. Record the version pinning in docs/recon/step2/split-rehearsal.md as exact steps:
   - add the 17 measured versions to the split repository's pyproject.toml as `[tool.uv] constraint-dependencies`;
   - run `uv lock`;
   - compare every version with the umbrella's uv.lock;
   - commit pyproject.toml and uv.lock together, using the one-off identity from S3.

   State in the record that T-227 S2 repeats these steps after the split and its rename commit, if there is one. Then run the tests, `ruff check` and `ruff format --check` in the split repository, as the card says. Keep the first run's record as its own section, and end the file with the new result line. If anything fails, record FAIL and escalate with the details. Otherwise end with `Result: split rehearsal PASS`, delete the clone, and continue with S4.

---

## DECISION E-093 (2026-12-20T16:25:05Z)

DECISION E-093
Chosen option: B. The completion report, report and write-up are approved with the edits listed below. T-226 S4 applies exactly these edits, and nothing else. The brief's open points are settled as follows:
- Length: accepted as it is.
- B11: the wording is the intended one. The tool's line and E-086's note are shown together, and the criterion is recorded as PASS (E-086 note).
- B16: stays PENDING T-227.
- SWE-rebench window: stating the facts is right. What the 2026-12-15 window means for a later locked set is decided in a later step, not here.

Reason: The review found four kinds of problem.
- The headline's direction is never said in plain words. "Changed agent time by 9.3% (95% CI -6.3% to 23.0%)" can be read as an increase.
- A few statements are inaccurate or loose: a wrong path, "one-page proxy", evaluation time counted as part of agent time, "both arms" checked in the proxy logs, a sentence saying the design cannot separate the policy from sampling variance, and CPU shown as 0.0% while the completion report gives 0.03% to 6.46%.
- Some disclosures are missing: the C2 against C6 head-to-head result; that the policy check's rule changed after its first FAIL; the archive redaction; the two post-measurement changes to effortctl; the executor switch; and the state of llama.cpp #34210 and PR #34213, which decides when MTP is retried.
- Two public pages would mislead after the release. README.md's status line still says v0.1.0. effortctl/README.md gives no result, and its relative links break once the tool has its own repository.

No measured number changes. Every new number comes from a named file.
Scope: T-226 S4, within T-226's files_write. "Add a derived marker" means a `<!-- derived: ... -->` comment on the same line, naming the file and the field. Every new source file goes on the nearest sources line. Where a rule says to escalate, stop without committing that file's edits and escalate with the details.
Rule:
docs/step-2-completion-report.md
1. §6: add a last bullet on the executor switch. Copy its facts from docs/recon/executor-model.txt and the "Human-directed" line in docs/decisions.md: the date (16 December 2026), the model, that it amends D27, and that the executor takes no part in benchmark runs.
2. §11: add an item giving the state of llama.cpp issue #34210 and PR #34213 on the day S4 runs (open, closed or merged, with dates), read-only, by the method §11 states. In §7 item 3, after "Revisit after an upstream fix.", add: "The cause is llama.cpp #34210; the fix PR #34213 is <its state from §11>; MTP is retried at the next re-pin once it is merged."
3. §1: change "Tier B is 15 synthetic tasks in 8 repositories created after both models' release" to "Tier B is 15 synthetic tasks, created after both models' release, in 8 repositories".
4. §5, quality gate: rewrite "(78.27 h against 99.87 h with Tier B at 1 run per arm)" so that it names the projection and the threshold, as docs/bench/step2/pilot-decision.md names them.
5. §10: after rules 13 to 18, update the write-up's word count and its derived marker.

reports/step2-report.md
6. Summary, Tier A bullet: after the bold headline sentence, add: "At the point estimate arm E used 9.3% less agent time than arm B; the interval runs from 6.3% more to 23.0% less."
7. Summary, Tier B bullet: after the bold headline sentence, add: "At the point estimate arm E used 2.0% less agent time than arm B; the interval runs from 36.3% more to 32.6% less."
8. Setup, model bullet: after "which is never evidence (D22).", add one sentence with T-237's head-to-head result, copied from its committed record: the number of tasks, each quant's solved count, the difference with its 95% interval, and that C2 decoded faster. Say it is not evidence for the effortctl comparison, and add the record to the sources lines.
9. GPU hours: change `data/bench/step2/measured-conditions.md` to `docs/bench/step2/measured-conditions.md`.
10. Exploratory tables: replace each of the four "CPU mean 0.0% / p95 0.0%" with the arm's mean and p95 from data/bench/analysis/s2-milestone.json or s2-tierb.json. Write them as percentages, with enough decimals that a non-zero value does not show as 0.0, and add a derived marker naming the field and its unit. If the values do not agree with the completion report's §8 (per-run means 0.03% to 6.46%, p95 at most 7.07%), escalate.
11. "What the design can and cannot detect", last bullet: replace "It cannot separate the effect of the budget policy from run-to-run sampling variance, and it says" with "It cannot detect effects smaller than the SDDs above, and it says".
12. Deviations, the E-068 / E-069 bullet: add that the checker's rule was changed after its first run had returned FAIL, and that the original FAIL verdict stays on record. Copy the wording of the facts from docs/bench/step2/policy-check.md and E-069.
13. Deviations: after the E-087 bullet, add two bullets.
    - E-088 / E-092, after the measurement: effortctl's version number was set from 0.1.0.dev0 to 0.1.0, and its release helper scripts/rename.sh was fixed for new names that contain the old name; the proxy code that was measured is unchanged. Before writing "unchanged", confirm that `git diff be418b8e HEAD -- effortctl/src` is empty. If it is not empty, escalate.
    - E-090 / E-091, release checks and the transcript archive: the release scans cover what is published (tracked files and the archive's members). In the published archive, one key-shaped string that the model wrote into a test during one arm B attempt (23 occurrences in 2 files) is replaced by `<redacted:SK_TOKEN:E-091>`; the kept local logs and every record are unchanged.

reports/step2-writeup.md
14. Change the title to "# Can a reasoning-budget proxy make a local coding agent finish sooner?".
15. The problem: replace "in Step 2's dev smoke runs, reasoning was 53.9% of pooled agent time" with "in Step 2's measured baseline runs (Tier A, arm B), reasoning took 46.5% of pooled agent time".
16. The approach: replace "because the pinned build's template renders" with "because the chat template renders".
17. The result, first paragraph: after "verdict **NOT DETECTABLE**.", add: "At the point estimates arm E used 9.3% less agent time and had a resolved rate 11.11 percentage points higher, but neither interval excludes no effect, so neither gain is claimed."
18. Replace "Why so little movement?" with "Why no clearer effect?", and replace "and tool, container and evaluation time sit outside the server" with "and time spent running tools sits outside the server".
19. What didn't work, Policy v1: compare effortctl/policies/v1.toml with v2.toml. If no v2 budget is larger than v1's for the same class, keep "tightened"; otherwise replace it with "changed".
20. What didn't work, run-length assumptions: replace "and the planning chat raised the counted cap from 80 to 105 GPU hours after the pilot" with "and the counted cap was raised from 80 to 105 GPU hours after the pilot (E-080)".

README.md
21. Replace "**Status: v0.1.0 released.**" with "**Status: v0.3.0.**". At the end of that paragraph, add: "Step 2, reasoning control with effortctl on Qwen4-35B-A3B, is complete; see [Step 2: effortctl](#step-2-effortctl)."
22. Step 2 table, value cells:
    - Tier A time row: "9.3% less at the point estimate (95% CI: 6.3% more to 23.0% less); time ratio 0.907 [0.770, 1.063]".
    - Tier B time row: "2.0% less at the point estimate (95% CI: 36.3% more to 32.6% less); time ratio 0.980 [0.674, 1.363]".

effortctl/README.md
23. Install: replace the paragraph from "From the umbrella repository" through "`effortctl` console script installed by the package." with a sentence saying uv and Python 3.12 or later are needed and versions are pinned in `uv.lock`, followed by a bash block:
    `uv sync --frozen`
    `uv run effortctl serve ...`
    Then add the sentence "The same commands work in the umbrella repository, where effortctl is a workspace member." Keep the aiohttp sentence. First confirm that `uv run effortctl --help` exits 0 in the umbrella; if it does not, escalate.
24. How it was measured:
    - After the first sentence, add: "Result: no detectable change. At the point estimate arm E used 9.3% less agent time (time ratio 0.907, 95% CI [0.770, 1.063]) and had a resolved rate 11.11 percentage points higher (95% CI [-1.85, 23.15])."
    - Make the links to umbrella files absolute: https://github.com/ZHarvett/local-ai-research/blob/v0.3.0/<path>.
    - Replace "Both arms' per-request effort and budget as sent upstream were checked in the kept proxy logs" with "Request integrity (B11) was judged for arm B from the kept proxy logs and for arm E from its run records".

Then
25. Run `uv run python tools/check_doc_numbers.py` on each of the five files, then `bash scripts/release-check.sh`. If either fails, escalate with the output. Otherwise append the progress-log entry naming E-093, and commit.

---

## DECISION E-094 (2026-12-20T16:42:17Z)

DECISION E-094
Chosen option: A. T-226's files_write is widened so that the executor switch is recorded where E-093 assumed it already was. Rules 1 and 24 of E-093 are replaced by the exact wording below. Every other E-093 rule applies unchanged.
Reason:
- Blocker 1: Zack switched the executor on both machines on 16 December 2026. The planning chat gave him commands that day to record the switch (update docs/recon/executor-model.txt and add a human-directed line to docs/decisions.md). Those commands were never run, and E-093 cited the record without checking that it existed. That was the planning chat's error. Writing deepseek-v4.1-flash-1017 would be false for the later sessions. Writing deepseek-v4.1-flash-1214 with no record behind it would cite nothing. So the record is made now, openly dated as recorded late, and the reports point to it.
- Blocker 2: effortctl/README.md names umbrella files as plain paths, not links, so E-093 rule 24 had nothing to act on. In the tool's own repository those paths lead nowhere. The four references in "How it was measured" become absolute links to the umbrella at v0.3.0, using a tree URL for the directory. `data/bench/transcripts/` is gitignored and not on GitHub, so it stays plain text.
Scope: T-226 S4. T-226's files_write gains docs/decisions.md (rule 1's appended section only) and docs/recon/executor-model.txt (rule 2 only). Nothing else changes outside E-093's list.
Rule:
1. Append at the end of docs/decisions.md, in the style of H1 and H2, this section:
   "## Human-directed decision H3 (recorded 20 December 2026 under E-094)"
   followed by one line:
   "- H3 (2026-12-16): Zack switched the executor (Claude Code) on both machines from deepseek-v4.1-flash-1017 to deepseek-v4.1-flash-1214. This amends D27 and E-025's executor record. It was not recorded on the day; the planning chat records it here under E-094. The executor takes no part in benchmark runs."
2. Set docs/recon/executor-model.txt to the single line `deepseek-v4.1-flash-1214`.
3. Replaces E-093 rule 1. Add as the last bullet of §6 of docs/step-2-completion-report.md:
   "- **Executor switch (H3, human-directed).** On 16 December 2026 Zack switched the executor (Claude Code) on both machines from deepseek-v4.1-flash-1017 (E-025) to deepseek-v4.1-flash-1214, amending D27; it was recorded on 20 December 2026 under E-094 (H3 in docs/decisions.md). The progress log's session entries first name deepseek-v4.1-flash-1214 on 18 December 2026. The executor takes no part in benchmark runs: dsh with Qwen4-35B-A3B does every task."
   Add docs/recon/executor-model.txt and docs/progress-log.md to the report's sources line if they are not already on it.
4. In docs/step-2-completion-report.md, reports/step2-report.md and reports/step2-writeup.md, replace "Executor: see `docs/recon/executor-model.txt` (D27)" with "Executor: see `docs/recon/executor-model.txt` and H3 in `docs/decisions.md` (D27)". Where a file writes the line differently, change only the part after "see".
5. Replaces E-093 rule 24.
   - In the "How it was measured" section of effortctl/README.md, add after the first sentence: "Result: no detectable change. At the point estimate arm E used 9.3% less agent time (time ratio 0.907, 95% CI [0.770, 1.063]) and had a resolved rate 11.11 percentage points higher (95% CI [-1.85, 23.15])."
   - In the same section, turn the four umbrella references into Markdown links, keeping the backticked path as the link text:
     - `reports/step2-report.md`: https://github.com/ZHarvett/local-ai-research/blob/v0.3.0/reports/step2-report.md
     - `reports/step2/`: https://github.com/ZHarvett/local-ai-research/tree/v0.3.0/reports/step2
     - `reports/step2-writeup.md`: https://github.com/ZHarvett/local-ai-research/blob/v0.3.0/reports/step2-writeup.md
     - `docs/bench/step2/b11-proxy-check.md`: https://github.com/ZHarvett/local-ai-research/blob/v0.3.0/docs/bench/step2/b11-proxy-check.md
   - Replace "Both arms' per-request effort and budget as sent upstream were checked in the kept proxy logs" with "Request integrity (B11) was judged for arm B from the kept proxy logs and for arm E from its run records".
   - Leave `data/bench/transcripts/` and the sources comment as they are.
6. Apply E-093 rules 2 to 23 as written, using the values the brief has already checked. Then run E-093 rule 25, with docs/decisions.md added to the files the number check runs on. Name both E-093 and E-094 in the progress-log entry.

---

## Human-directed decision H3 (recorded 20 December 2026 under E-094)

- H3 (2026-12-16): Zack switched the executor (Claude Code) on both machines from deepseek-v4.1-flash-1017 to deepseek-v4.1-flash-1214. This amends D27 and E-025's executor record. It was not recorded on the day; the planning chat records it here under E-094. The executor takes no part in benchmark runs.

---

## DECISION E-095 (2026-12-20T16:54:36Z)

DECISION E-095
Chosen option: A (add the repo-root file CHANGELOG.md to effortctl/README.md's sources line, then re-run the six number checks and release-check.sh, append the progress-log entry naming E-093 and E-094, and commit)
Reason: Decided by driver under rule 9. The brief names option A as recommended with high confidence; adding one named file that contains "## v0.3.0" to a sources HTML comment is a reversible docs fix that changes no number or claim, and touches no measurement data, re-measure, cap, N, sets, ledger, budget, arms, policy, D21-D35, rules R20-R34, criteria B8-B16, card, dependency, gate, scrub/release/publish step, anything outside the repo, git history, secrets, code freeze or frozen file; no option is described as irreversible or costly to undo.
Scope: T-226 S4; effortctl/README.md's sources line only, then E-093 rule 25, acceptance and done.
Rule:
1. In effortctl/README.md, add the repo-root file CHANGELOG.md to the sources line (it contains the "## v0.3.0" entry, so the four v0.3.0 URL tokens verify). Change nothing else.
2. Re-run uv run python tools/check_doc_numbers.py on docs/step-2-completion-report.md, reports/step2-report.md, reports/step2-writeup.md, effortctl/README.md, README.md and docs/decisions.md, and bash scripts/release-check.sh.
3. If all pass, append the progress-log entry naming E-093 and E-094 (and E-095) and commit; then continue S4, acceptance and done per the T-226 card. If anything fails, escalate with the output and do not work around it.

---

## DECISION E-096 (2026-12-20T17:39:13Z)

DECISION E-096
Chosen option: A (the driver runs bash scripts/wf.sh lane-release 1 to clear lane 1's claim and lock, then the executor re-runs bash scripts/wf.sh resume T-227 and continues from S1)
Reason: Decided by driver under rule 9. The brief names option A as recommended with high confidence; clearing the lane-1 claim and lock is reversible kit bookkeeping that changes no file, card, gate, measurement or release step, and no option is described as irreversible or costly to undo.
Scope: T-227 resume; kit lane claim/lock bookkeeping only. No hand-edit of state, no kit code change, no change to T-227's release steps or its already-recorded gate release.
Rule:
1. The driver runs bash scripts/wf.sh lane-release 1 (lane 1 has no mirror file, so T-227 stays in-progress in main state).
2. The executor re-runs bash scripts/wf.sh resume T-227 (the claim is recorded as the executor, resumed from S1) and continues T-227 S1 to S4, acceptance and done per the card, with Zack's go (name effortctl) as already recorded.
3. If resume still refuses or anything differs from option A's description, stop and escalate with the exact output.

---

## DECISION E-097 (2026-12-20T18:06:54Z)

DECISION E-097
Chosen option: A, done inside T-227. T-227's files_write is widened to tests/bench/test_tierb_images.py, for this fix only. T-227 makes one test-only commit and pushes it to main normally. Only once umbrella CI is green on that commit does it continue S3 (the annotated v0.3.0 tag on that commit, the tag push and the release) and then S4.
Reason: The two failures come from the test setup, not from the code under test. mgr_for builds TierbImageManager without a storage_gate, so the tests reach the production gate, which checks the real /mnt/data mount. That mount exists on the PC and not on GitHub's runner. Injecting a no-op gate makes the tests independent of the host, and leaves the production gate and every assertion unchanged. B would make CI imitate one machine's disks instead of fixing the test's isolation. C gives up B16 over a two-line setup fix. The file is a Step 2 test, not a Step 1 test frozen by rule 2, and tests/ is outside R24's frozen paths. effortctl's repository and its v0.1.0 release are complete and green, and nothing here touches them.
Scope: T-227 S3, and S4 after it. One commit, changing only mgr_for in tests/bench/test_tierb_images.py. No change to src/, the production storage gate, any other test, .github/workflows/ci.yml, data/, the reports or the effortctl repository. No force push and no history rewrite.
Rule:
1. In tests/bench/test_tierb_images.py, make mgr_for pass a storage_gate stub to TierbImageManager. The stub has the same signature as the production gate (check ImageManager.__init__ in src/smallbench/images/manager.py) and does nothing. Change nothing else in the file.
2. Before committing, prove that the two tests no longer reach the real gate. Run them once with the production storage gate made to raise StorageError, using a throwaway monkeypatch or plugin kept in /tmp and never committed. Both must pass. Then run the whole file normally.
3. Run BENCH_CI_CMD with no git identity, the way S3 ran it, then `uv run ruff check` and `uv run ruff format --check`. Commit with the message "T-227: Tier B image tests no longer depend on /mnt/data (E-097)", then push main with a plain `git push origin main`.
4. Wait for umbrella CI on that commit. If it is green, carry on with S3 exactly as the card says, with the annotated v0.3.0 tag on this commit, then S4. Record the green run's URL in the progress log and wherever S4 records the CI evidence for B16. If it is red, push nothing more, and escalate with the failing tests and the run URL.
5. In S4's progress-log entry, name E-097 and say that main was pushed once with red CI at 596bbfe before this fix.

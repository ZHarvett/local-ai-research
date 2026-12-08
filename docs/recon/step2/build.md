# Step 2 builds: the pinned llama.cpp script and the Step 2 launcher

<!-- sources: docs/recon/T-202.md, scripts/build-llama-pinned.sh, scripts/build-llama.sh, scripts/launch-server.sh, scripts/launch-server-step2.sh, src/smallpc/render.py, src/smallpc/config.py, data/env/build-info.json, docs/recon/bench-commands.env -->

T-205. No build was run and no server was started: every check here is a dry-run, a test or a
reading of the code.

## Build script

`scripts/build-llama-pinned.sh TAG [--scout] [--dry-run]` builds one pinned b-tag into its own
tree, beside b12208.

- `TAG` must match `^b[0-9]+$` and be at least `b12969`; a malformed tag, a lower tag and an
  existing target are refused before anything runs.
- The tree is `third_party/llama.cpp-TAG/` (or `third_party/llama.cpp-scout-TAG/`) and the build
  directory is `TARGET/build`. The clone uses `--reference third_party/llama.cpp --dissociate`
  and the origin URL read from that reference clone, so the upstream URL cannot drift from the
  one b12208 was built from.
- The CMake flags and the build targets are Step 0's, copied exactly (A49): `-G Ninja
  -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=120 -DGGML_NATIVE=ON -DCMAKE_BUILD_TYPE=Release
  -DCMAKE_CUDA_COMPILER=/opt/cuda/bin/nvcc -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++`, targets
  `llama-server llama-bench llama-cli`. `tests/test_build_llama_pinned.py` compares both lists
  against `scripts/build-llama.sh`.
- The build uses 6 parallel jobs; on an out-of-memory kill (the same log grep as Step 0) it
  retries once with 4.
- `data/env/step2/build-info-TAG.json` (or `build-info-scout-TAG.json`) records the tag, commit,
  scout flag, remote, target and binary paths, build start and end time, build seconds, CMake
  flags, targets, jobs, OOM retry, the nvcc, gcc and g++ versions, and the llama-server SHA-256
  from `sha256sum`.
- The script never writes `third_party/llama.cpp/` or `data/env/build-info.json`: the only
  write destinations are the new tree, its build directory and the new Step 2 build-info file.
- `--dry-run` prints every command it would run and writes nothing.

The acceptance dry-run:

```
$ bash scripts/build-llama-pinned.sh b12999 --dry-run
+ mkdir -p /mnt/data/local-ai-research/third_party
+ git clone --reference /mnt/data/local-ai-research/third_party/llama.cpp --dissociate https://github.com/ggml-org/llama.cpp /mnt/data/local-ai-research/third_party/llama.cpp-b12999
+ git -C /mnt/data/local-ai-research/third_party/llama.cpp-b12999 checkout --detach refs/tags/b12999
+ git -C /mnt/data/local-ai-research/third_party/llama.cpp-b12999 rev-parse HEAD
+ cmake -S /mnt/data/local-ai-research/third_party/llama.cpp-b12999 -B /mnt/data/local-ai-research/third_party/llama.cpp-b12999/build -G Ninja -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=120 -DGGML_NATIVE=ON -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_COMPILER=/opt/cuda/bin/nvcc -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++
+ cmake --build /mnt/data/local-ai-research/third_party/llama.cpp-b12999/build --target llama-server llama-bench llama-cli -j 6
+ sha256sum /mnt/data/local-ai-research/third_party/llama.cpp-b12999/build/bin/llama-server
+ write /mnt/data/local-ai-research/data/env/step2/build-info-b12999.json
```

## Binary selection (S2)

A50 is the deciding reading: a server TOML can name the model (`ServerConfig.model`, an absolute
path is accepted by `resolve_model_path`), but `ServerConfig` has no `binary` field and the
binary comes only from `configs/machine.toml`, which is frozen. Naming another binary therefore
needs `scripts/launch-server-step2.sh`; Step 0's `scripts/launch-server.sh` is unchanged.

The Step 2 launcher is Step 0's script plus this block: it reads `binary` and `model` from the
server TOML, requires both to be absolute, and renders a temporary copy of the TOML with the
`binary` line removed (Step 0's strict schema rejects unknown keys). It then replaces
`argv[0]` with the named binary. The model is the TOML's `model` path already, through Step 0's
renderer. Every Step 0 refusal is kept (missing binary, busy port, GPU lock, stale lock
variable, slot-save path outside `/dev/shm/local-ai-research-*`), and `--dry-run` shows the
Step 2 binary. The explicit port is the `port` key of the same server TOML: the rendered argv
must contain `--host` and `--port` (Step 0's check), and `$PORT` in `bench-commands.env` is that
value, used by `HARNESS_RENDER_CMD` and the health check.

`diff -u scripts/launch-server.sh scripts/launch-server-step2.sh`:

```diff
--- scripts/launch-server.sh	2026-11-07 10:30:48.167899424 +0200
+++ scripts/launch-server-step2.sh	2026-12-08 21:52:01.995311857 +0200
@@ -47,6 +47,18 @@
 [ -n "$server_toml" ] || { usage >&2; exit 2; }
 [ -f "$server_toml" ] || die "no such config: $server_toml"
 
+# Step 2: the server TOML names the llama-server binary (`binary`) and the model (`model`),
+# both absolute. Step 0's renderer rejects unknown keys, so it reads a copy without `binary`.
+step2_binary="$(sed -nE 's/^[[:space:]]*binary[[:space:]]*=[[:space:]]*"([^"]+)".*/\1/p' "$server_toml" | tail -n 1)"
+step2_model="$(sed -nE 's/^[[:space:]]*model[[:space:]]*=[[:space:]]*"([^"]+)".*/\1/p' "$server_toml" | tail -n 1)"
+[ -n "$step2_binary" ] || die "server config has no binary key: $server_toml"
+[ -n "$step2_model" ] || die "server config has no model key: $server_toml"
+case "$step2_binary" in /*) ;; *) die "binary must be an absolute path: $step2_binary" ;; esac
+case "$step2_model" in /*) ;; *) die "model must be an absolute path: $step2_model" ;; esac
+render_toml="$(mktemp)"
+trap 'rm -f "$render_toml"' EXIT
+sed -E '/^[[:space:]]*binary[[:space:]]*=/d' "$server_toml" >"$render_toml"
+
 render_args=()
 [ -z "$machine" ] || render_args+=(--machine "$machine")
 [ -z "$model_cfg" ] || render_args+=(--model-config "$model_cfg")
@@ -55,15 +67,17 @@
 render() { uv run --frozen --quiet python -m smallpc.render "${render_args[@]}" "$@"; }
 
 if [ "$dry_run" = 1 ]; then
-  render "$server_toml"
+  # Step 2: show the binary the TOML names, not the machine config's.
+  render "$render_toml" | sed "1s|^[^ ]*|$step2_binary|"
   exit 0
 fi
 
 # ---- render the argv (NUL-separated, via a temp file so a render failure is not lost) ----
 tmp="$(mktemp)"
-trap 'rm -f "$tmp"' EXIT
-render --nul "$server_toml" >"$tmp" || die "could not render $server_toml"
+trap 'rm -f "$tmp" "$render_toml"' EXIT
+render --nul "$render_toml" >"$tmp" || die "could not render $render_toml"
 mapfile -d '' -t argv <"$tmp"
+argv[0]="$step2_binary"
 gpu_index="$(render --gpu-index)"
 
 host="" port="" slot_dir=""
```

`tests/test_launch_server_step2.py` starts the fake server the TOML names, checks its `-m`
argument, re-checks the Step 0 refusals, and checks that the diff above is limited to the
binary and model lines (every removed line is a render call or its trap, every added line names
the Step 2 binary, model or render copy).

## Commands

`docs/recon/bench-commands.env` gains, each with its one-line source comment:

```
STEP2_LAUNCH_CMD='bash scripts/launch-server-step2.sh --run-id $RUN_ID --health-timeout $HEALTH_TIMEOUT $CONFIG'
STEP2_BUILD_CMD='bash scripts/build-llama-pinned.sh $TAG'
```

## Checks

- `shellcheck scripts/build-llama-pinned.sh scripts/launch-server-step2.sh`: clean.
- `tests/test_build_llama_pinned.py` (7 tests): flags and targets equal Step 0's; the dry-run
  names the clone, the checkout, every CMake flag, the three targets and both output paths;
  the scout tree and its build-info name; refusals for a malformed tag, a tag below b12969 and
  an existing target; the reference clone is untouched and no command writes
  `data/env/build-info.json`.
- `tests/test_launch_server_step2.py` (8 tests): the TOML binary and model reach the argv;
  dry-run shows the TOML binary; refusals for missing keys, relative paths, a missing binary, a
  busy port, a held GPU lock and a slot-save path outside `/dev/shm`; the diff check above.
- The manual acceptance item: the script can never write the b12208 tree or
  `data/env/build-info.json` (its only write destinations are the new tree, its build directory
  and `data/env/step2/build-info-*.json`); Step 0's CMake flags are reused exactly (tested);
  binary selection needs no Step 0 change (A50 plus the frozen-file check); every acceptance
  item has a test or this recorded check.
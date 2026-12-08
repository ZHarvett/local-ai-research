#!/usr/bin/env bash
# Build a pinned mainline llama.cpp b-tag into its own tree beside b12208, with Step 0's CMake
# flags, and write data/env/step2/build-info-<tag>.json. b12208 is never touched.
#
#   scripts/build-llama-pinned.sh TAG [--scout] [--dry-run]
#
# TAG is bNNNNN at or after b12969. The tree is third_party/llama.cpp-TAG/ (with --scout:
# third_party/llama.cpp-scout-TAG/), cloned from third_party/llama.cpp's origin with that clone
# as a reference and dissociated, then built with 6 jobs (4 after an out-of-memory kill).
# Runs for 15-40 minutes: start it through scripts/run-detached.sh. Not a GPU job.
# --dry-run prints the commands and writes nothing.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_common.sh
source "$here/_common.sh"

usage() { sed -n '2,/^set -euo/p' "${BASH_SOURCE[0]}" | sed '$d' | sed 's/^# \{0,1\}//'; }

MIN_BUILD=12969
MAX_JOBS=6
FALLBACK_JOBS=4
# Overridable for tests; the defaults are the real third_party tree in the main checkout.
TP="${SMALLPC_LLAMA_TP:-$SMALLPC_REPO/third_party}"
REF="${SMALLPC_LLAMA_REF:-$TP/llama.cpp}"
TARGETS=(llama-server llama-bench llama-cli)

tag=""
scout=0
dry_run=0
for arg in "$@"; do
  case "$arg" in
    --scout) scout=1 ;;
    --dry-run) dry_run=1 ;;
    -h | --help) usage; exit 0 ;;
    -*) die "unknown option: $arg" ;;
    *)
      [ -z "$tag" ] || die "more than one TAG given: $tag $arg"
      tag="$arg"
      ;;
  esac
done
[ -n "$tag" ] || { usage >&2; exit 2; }
[[ "$tag" =~ ^b[0-9]+$ ]] || die "TAG must match ^b[0-9]+$: $tag"
num=$((10#${tag#b}))
[ "$num" -ge "$MIN_BUILD" ] || die "TAG must be at least b$MIN_BUILD: $tag"

[ -d "$REF/.git" ] || die "reference clone not found: $REF"
REMOTE="$(git -C "$REF" remote get-url origin 2>/dev/null || true)"
[ -n "$REMOTE" ] || die "no origin remote in $REF"

if [ "$scout" = 1 ]; then
  TARGET="$TP/llama.cpp-scout-$tag"
  OUT="$SMALLPC_REPO/data/env/step2/build-info-scout-$tag.json"
else
  TARGET="$TP/llama.cpp-$tag"
  OUT="$SMALLPC_REPO/data/env/step2/build-info-$tag.json"
fi
[ ! -e "$TARGET" ] || die "target already exists: $TARGET"

# Step 0's CMake flags and targets, reused exactly (A49).
export PATH="/opt/cuda/bin:$PATH"
CMAKE_FLAGS=(
  -G Ninja
  -DGGML_CUDA=ON
  -DCMAKE_CUDA_ARCHITECTURES=120
  -DGGML_NATIVE=ON
  -DCMAKE_BUILD_TYPE=Release
  -DCMAKE_CUDA_COMPILER=/opt/cuda/bin/nvcc
  -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++
)
BUILD="$TARGET/build"

run() {
  if [ "$dry_run" = 1 ]; then
    printf '+'
    printf ' %q' "$@"
    printf '\n'
  else
    "$@"
  fi
}

run mkdir -p "$TP"
run git clone --reference "$REF" --dissociate "$REMOTE" "$TARGET"
run git -C "$TARGET" checkout --detach "refs/tags/$tag"

if [ "$dry_run" = 1 ]; then
  run git -C "$TARGET" rev-parse HEAD
  run cmake -S "$TARGET" -B "$BUILD" "${CMAKE_FLAGS[@]}"
  run cmake --build "$BUILD" --target "${TARGETS[@]}" -j "$MAX_JOBS"
  run sha256sum "$BUILD/bin/llama-server"
  printf '+ write %s\n' "$OUT"
  exit 0
fi

commit="$(git -C "$TARGET" rev-parse HEAD)"
[ "$(git -C "$TARGET" rev-parse "refs/tags/$tag^{commit}")" = "$commit" ] || die "checkout mismatch"
echo "checked out $tag = $commit"

echo "== configure: cmake -S $TARGET -B $BUILD ${CMAKE_FLAGS[*]}"
cmake -S "$TARGET" -B "$BUILD" "${CMAKE_FLAGS[@]}"

build_start="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
t0="$(date +%s)"
buildlog="$BUILD/build-output.log"
jobs="$MAX_JOBS"
oom_retry=false
build_once() {
  echo "== build: cmake --build $BUILD --target ${TARGETS[*]} -j $1"
  set +e
  cmake --build "$BUILD" --target "${TARGETS[@]}" -j "$1" 2>&1 | tee "$buildlog"
  local rc="${PIPESTATUS[0]}"
  set -e
  return "$rc"
}
if ! build_once "$jobs"; then
  if grep -q -i -E 'Killed|signal 9|out of memory|cannot allocate memory' "$buildlog"; then
    echo "== build looks OOM-killed; retrying once with $FALLBACK_JOBS jobs"
    oom_retry=true
    jobs="$FALLBACK_JOBS"
    build_once "$jobs" || die "build failed again with $jobs jobs"
  else
    die "build failed (not an OOM kill; see log above)"
  fi
fi
duration=$(($(date +%s) - t0))
build_end="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "== build finished in ${duration}s with $jobs jobs"

for t in "${TARGETS[@]}"; do [ -x "$BUILD/bin/$t" ] || die "missing binary $BUILD/bin/$t"; done
server_sha="$(sha256sum "$BUILD/bin/llama-server" | cut -d' ' -f1)"
nvcc_v="$(nvcc --version | tail -n 2 | tr '\n' ' ' | sed 's/ *$//')"
gcc_v="$(/usr/bin/gcc --version | head -n 1)"
gxx_v="$(/usr/bin/g++ --version | head -n 1)"
mkdir -p "$(dirname "$OUT")"
python3 - "$OUT" "$tag" "$commit" "$scout" "$REMOTE" "$TARGET" "$BUILD/bin" "$server_sha" \
  "$build_start" "$build_end" "$duration" "$jobs" "$oom_retry" "$nvcc_v" "$gcc_v" "$gxx_v" \
  "${CMAKE_FLAGS[@]}" <<'PY'
import json, sys

(out, tag, commit, scout, remote, target, bindir, sha, start, end, secs, jobs, oom, nvcc,
 gcc, gxx, *flags) = sys.argv[1:]
info = {
    "tag": tag,
    "commit": commit,
    "scout": scout == "1",
    "remote": remote,
    "target": target,
    "binary": f"{bindir}/llama-server",
    "build_start": start,
    "build_end": end,
    "build_duration_seconds": int(secs),
    "cmake_flags": flags,
    "targets": ["llama-server", "llama-bench", "llama-cli"],
    "parallel_jobs": int(jobs),
    "oom_retry": oom == "true",
    "tools": {"nvcc": nvcc, "gcc": gcc, "g++ (CUDA host compiler)": gxx},
    "llama_server_sha256": sha,
}
with open(out, "w") as f:
    json.dump(info, f, indent=2)
    f.write("\n")
PY
echo "== wrote $OUT"
cat "$OUT"
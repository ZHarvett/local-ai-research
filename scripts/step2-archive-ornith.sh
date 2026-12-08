#!/usr/bin/env bash
# Archive Ornith's GGUF on the HDD after both D33 gates passed. Zack runs this himself; a
# session never deletes outside the repo.
#
#   scripts/step2-archive-ornith.sh [--dry-run]
#
# Refuses unless the speed and quality gates passed, /mnt/hdd is mounted, no series session or
# llama-server runs, the source exists and the HDD has room. Copies the GGUF to the HDD archive,
# checks the copy with sha256sum, and removes the SSD copy only if that matches. Writes
# docs/recon/step2/ornith-archive.txt and ends with `ARCHIVE OK <sha256>` or
# `ARCHIVE FAILED <reason>`, in which case nothing is removed. --dry-run prints the result of
# every check and every command it would run, changes nothing and exits 0.
#
# The identity constants are Ornith's from configs/model.toml (frozen). The SMALLPC_ARCHIVE_*
# environment variables are set only by tests/test_step2_archive_ornith.py.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

SOURCE_PATH="${SMALLPC_ARCHIVE_SOURCE:-/mnt/data/local-ai-research/models/Ornith-1.5-35B-Q4_K_M.gguf}"
MODEL_SHA256="${SMALLPC_ARCHIVE_SHA256:-42739874cc2ccfdb8523b23fbe52e29b2a7555c8176737ca9ca0b5d59859d41f}"
REVISION="${SMALLPC_ARCHIVE_REVISION:-f60452672689e0040be350560267a614cc172a18}"
MODEL_REPO="ornith-ai/Ornith-1.5-35B-A3B-GGUF"
MODEL_FILE="Ornith-1.5-35B-Q4_K_M.gguf"
ARCHIVE_ROOT="${SMALLPC_ARCHIVE_ROOT:-/mnt/hdd/local-ai-model-archive/ornith}"
MOUNTPOINT_PATH="${SMALLPC_ARCHIVE_MOUNTPOINT:-/mnt/hdd}"
REPO="${SMALLPC_ARCHIVE_REPO:-$(cd "$here/.." && pwd)}"
SERIES_PATTERN="${SMALLPC_ARCHIVE_SERIES_PATTERN:-smallbench step2 series run}"
SERVER_COMM="${SMALLPC_ARCHIVE_SERVER_COMM:-llama-server}"
SPEED_GATE="$REPO/docs/recon/step2/speed-gate.md"
DECISIONS="$REPO/docs/decisions.md"
OUT_FILE="$REPO/docs/recon/step2/ornith-archive.txt"
ARCHIVE_DIR="$ARCHIVE_ROOT/$REVISION"
ARCHIVE_PATH="$ARCHIVE_DIR/$MODEL_FILE"

dry_run=0
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) dry_run=1 ;;
    -h | --help) sed -n '2,/^set -euo/p' "${BASH_SOURCE[0]}" | sed '$d' | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "usage: $(basename "$0") [--dry-run]" >&2; exit 2 ;;
  esac
  shift
done

# Home paths are written as ~ in the report.
display_path() {
  local home="${HOME:-/nonexistent}"
  case "$1" in
    "$home"/*) printf '%s/%s\n' "~" "${1#"$home"/}" ;;
    *) printf '%s\n' "$1" ;;
  esac
}

problems=0
first_fail=""
fail_check() {
  printf 'check %s: FAIL (%s)\n' "$1" "$2"
  problems=$((problems + 1))
  [ -n "$first_fail" ] || first_fail="$1 ($2)"
}
pass_check() {
  if [ -n "${2:-}" ]; then printf 'check %s: PASS (%s)\n' "$1" "$2"; else printf 'check %s: PASS\n' "$1"; fi
}

# D33 speed gate: `Result: speed CONTINUE` or a decision line.
if [ -f "$SPEED_GATE" ] && grep -qE '^(Result: speed CONTINUE|Resolved by decision E-[0-9]+)' "$SPEED_GATE"; then
  pass_check "speed gate" "$(display_path "$SPEED_GATE")"
else
  fail_check "speed gate" "no passing line in $(display_path "$SPEED_GATE")"
fi

# D33 quality gate: `- Step 2 quality gate: passed` or `waived by E-...`.
if [ -f "$DECISIONS" ] && grep -qE '^- Step 2 quality gate: (passed|waived by E-)' "$DECISIONS"; then
  pass_check "quality gate" "$(display_path "$DECISIONS")"
else
  fail_check "quality gate" "no passing line in $(display_path "$DECISIONS")"
fi

if mountpoint -q "$MOUNTPOINT_PATH" 2>/dev/null; then
  pass_check "mountpoint" "$MOUNTPOINT_PATH"
else
  fail_check "mountpoint" "$MOUNTPOINT_PATH is not a mountpoint"
fi

if pgrep -f -- "$SERIES_PATTERN" >/dev/null 2>&1; then
  fail_check "series session" "a process matches '$SERIES_PATTERN'"
else
  pass_check "series session" "none running"
fi

if pgrep -x -- "$SERVER_COMM" >/dev/null 2>&1; then
  fail_check "llama-server" "$SERVER_COMM is running"
else
  pass_check "llama-server" "none running"
fi

size_bytes=""
if [ -f "$SOURCE_PATH" ]; then
  pass_check "source" "$(display_path "$SOURCE_PATH")"
  size_bytes="$(stat -c %s -- "$SOURCE_PATH")"
else
  fail_check "source" "$(display_path "$SOURCE_PATH") is missing"
fi

free_before=""
if [ -n "$size_bytes" ]; then
  free_before="$(df -B1 --output=avail -- "$MOUNTPOINT_PATH" 2>/dev/null | tail -n 1 | tr -d '[:space:]')"
  if [ -n "$free_before" ] && [ "$free_before" -ge "$size_bytes" ]; then
    pass_check "free space" "$free_before bytes free, $size_bytes needed"
  else
    fail_check "free space" "${free_before:-unknown} bytes free, $size_bytes needed"
  fi
fi

if [ "$dry_run" = 1 ]; then
  echo "would run: mkdir -p $(display_path "$ARCHIVE_DIR")"
  echo "would run: sha256sum -- $(display_path "$SOURCE_PATH")"
  echo "would run: cp -- $(display_path "$SOURCE_PATH") $(display_path "$ARCHIVE_PATH")"
  echo "would run: sha256sum -- $(display_path "$ARCHIVE_PATH")"
  echo "would run: rm -- $(display_path "$SOURCE_PATH")"
  echo "would run: write $(display_path "$OUT_FILE")"
  echo "dry-run: nothing changed"
  exit 0
fi

if [ "$problems" -gt 0 ]; then
  echo "ARCHIVE FAILED $first_fail"
  exit 1
fi

source_sha="$(sha256sum -- "$SOURCE_PATH" | cut -d ' ' -f1)"
if [ "$source_sha" != "$MODEL_SHA256" ]; then
  echo "ARCHIVE FAILED source sha256 mismatch: $source_sha"
  exit 1
fi

mkdir -p -- "$ARCHIVE_DIR"
cp -- "$SOURCE_PATH" "$ARCHIVE_PATH"
archive_sha="$(sha256sum -- "$ARCHIVE_PATH" | cut -d ' ' -f1)"
if [ "$archive_sha" != "$MODEL_SHA256" ]; then
  echo "ARCHIVE FAILED archive sha256 mismatch: $archive_sha"
  exit 1
fi

rm -- "$SOURCE_PATH"
free_after="$(df -B1 --output=avail -- "$MOUNTPOINT_PATH" 2>/dev/null | tail -n 1 | tr -d '[:space:]')"
mkdir -p -- "$(dirname "$OUT_FILE")"
{
  echo "Ornith GGUF archive"
  echo "written_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "revision: $REVISION"
  echo "source: $(display_path "$SOURCE_PATH")"
  echo "archive: $(display_path "$ARCHIVE_PATH")"
  echo "size_bytes: $size_bytes"
  echo "source_sha256: $source_sha (matches configs/model.toml)"
  echo "archive_sha256: $archive_sha (matches configs/model.toml)"
  echo "free_before_bytes: $free_before"
  echo "free_after_bytes: ${free_after:-unknown}"
  echo "restore: copy $(display_path "$ARCHIVE_PATH") back to $(display_path "$SOURCE_PATH") and check sha256sum = $MODEL_SHA256; or re-download $MODEL_REPO file $MODEL_FILE at revision $REVISION and check the same SHA-256"
  echo "note: the archive copy is re-creatable (D16)"
} >"$OUT_FILE"

echo "ARCHIVE OK $MODEL_SHA256"
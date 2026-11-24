#!/usr/bin/env bash
# Run one benchmark night (T-111 S3): preflight, the R12 link sampler, then campaign run
# detached under systemd-inhibit. The night's own image loads, containers and evaluations
# are part of the night (shared rule 4); nothing else heavy may run while it does.
#
#   scripts/bench-campaign.sh NAME HOURS     HOURS a whole number from 1 to 14
#   scripts/bench-campaign.sh NAME status    print the campaign status line
#
# Refuses with a one-line reason, in this order: another night / admission job /
# llama-server running; /mnt/hdd not mounted; Docker daemon silent; R14 frozen code;
# R13 identity; check-quiet.sh; a status that does not allow running. Then it starts the
# R12 sampler, confirms it is running and has written its first sample, and starts
# campaign run detached with its log in /tmp. Never needs sudo; never uses --allow-dirty.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=_common.sh
source "$here/_common.sh"
cd "$SMALLPC_REPO"

if [ $# -ne 2 ]; then
  echo "usage: $(basename "$0") NAME HOURS|status (HOURS a whole number 1..14)" >&2
  exit 2
fi
name="$1"
arg="$2"

if [ "$arg" = status ]; then
  exec uv run --frozen --quiet python -m smallbench campaign status "$name"
fi

case "$arg" in
  ''|*[!0-9]*) die "HOURS must be a whole number 1..14: $arg" ;;
esac
hours="$arg"
if [ "$hours" -lt 1 ] || [ "$hours" -gt 14 ]; then
  die "HOURS must be 1..14: $hours"
fi

# The ordered refusal checks (R12/R13/R14 and the machine state); one-line reason on failure.
uv run --frozen --quiet python -m smallbench campaign preflight "$name" || exit 1

# ---- R12 sampler: nvidia-smi every 30 s for the whole night, iso-tab-csv lines ----
nightdir="$(mktemp -d /tmp/local-ai-research-night-XXXXXX)"
linkfile="$nightdir/link.csv"
stopfile="$nightdir/link.stop"
pidfile="$nightdir/sampler.pid"
# shellcheck disable=SC2016  # the single quotes are deliberate: expanded by the inner bash
setsid nohup bash -c '
  linkfile=$1; stopfile=$2; pidfile=$3
  echo $$ >"$pidfile"
  while [ ! -f "$stopfile" ]; do
    printf "%s\t%s\n" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
      "$(nvidia-smi --query-gpu=pcie.link.gen.current,pcie.link.width.current,power.draw,pstate --format=csv,noheader)" \
      >>"$linkfile"
    sleep 30
  done
' _ "$linkfile" "$stopfile" "$pidfile" >/dev/null 2>&1 </dev/null &
disown

# The sampler must be seen running and have written its first sample before the campaign.
for _ in $(seq 1 60); do
  if [ -s "$linkfile" ] && [ -s "$pidfile" ]; then break; fi
  sleep 0.5
done
[ -s "$linkfile" ] || die "the R12 sampler wrote no first sample"
sampler_pid="$(cat "$pidfile")"
if ! kill -0 "$sampler_pid" 2>/dev/null; then
  die "the R12 sampler is not running"
fi

stop_time="$(date -u -d "+$hours hours" +%Y-%m-%dT%H:%M:%SZ)"
logfile="$nightdir/campaign.log"
setsid nohup systemd-inhibit --what=sleep:idle --who=smallbench \
  --why="benchmark night $name" --mode=block \
  uv run --frozen --quiet python -m smallbench campaign run "$name" --hours "$hours" \
  --link-file "$linkfile" --sampler-pid-file "$pidfile" \
  >"$logfile" 2>&1 </dev/null &
disown

echo "log: $logfile"
echo "latest stop: $stop_time"

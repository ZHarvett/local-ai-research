#!/usr/bin/env bash
# Step 2 series sessions (T-210 S3): start, stop, stop-soon, status, health, reset-stale.
#
#   scripts/step2-campaign.sh start SERIES
#   scripts/step2-campaign.sh status SERIES
#   scripts/step2-campaign.sh health
#   scripts/step2-campaign.sh stop SERIES [--wait]
#   scripts/step2-campaign.sh stop-soon SERIES [--wait]
#   scripts/step2-campaign.sh reset-stale SERIES
#
# start refuses with one clear line, in this order: another session / admission job /
# llama-server / proxy; a Tier B job container still running after 10 minutes; /mnt/hdd not
# mounted; the Docker daemon silent; R24; R23; the Step 2 quiet check from
# configs/bench/step2/quiet-check.toml; an arm that is not fully configured; a status that
# does not allow running. It then starts `smallbench step2 series run` detached under
# systemd-inhibit with its log under /tmp, prints the log path, and waits up to 15 minutes
# for the series' status to say RUNNING: STARTED only then; START FAILED with the log's last
# line if the runner exits; START UNCONFIRMED with the log path on the time limit.
#
# status, stop, stop-soon, health and reset-stale need only bash, coreutils, procps and the
# system python3, so they work as one-line commands over a non-interactive SSH session with
# PATH=/usr/bin:/bin. Never needs sudo; never uses --allow-dirty.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/.." && pwd)"
state_root="$repo/data/bench/cache/step2-series"
sessions_root="$repo/data/bench/env/step2-sessions"
server_py="$repo/src"

die() {
  echo "step2-campaign: error: $*" >&2
  exit 1
}

usage() {
  sed -n '2,/^set -euo/p' "${BASH_SOURCE[0]}" | sed '$d' | sed 's/^# \{0,1\}//'
}

# The main checkout holds the D35 state and the model files (rule 4). When this script is
# copied into a lane worktree, git-common-dir finds the main checkout; git is optional.
main_repo() {
  local common
  if common="$(git -C "$repo" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)"; then
    printf '%s\n' "$(dirname "$common")"
  else
    printf '%s\n' "$repo"
  fi
}
main="$(main_repo)"
state_root="$main/data/bench/cache/step2-series"
sessions_root="$main/data/bench/env/step2-sessions"

py() {
  PYTHONPATH="$server_py" python3 -m smallbench.step2.series "$@"
}

uv_path() {
  local uv
  uv="$(command -v uv 2>/dev/null || true)"
  if [ -z "$uv" ]; then
    uv="${HOME:-/root}/.local/bin/uv"
  fi
  [ -x "$uv" ] || die "uv not found (command -v uv, then \$HOME/.local/bin/uv)"
  printf '%s\n' "$uv"
}

process_running() {
  local pattern="$1" exact="${2:-0}"
  if [ "$exact" = 1 ]; then
    pgrep -x "$pattern" >/dev/null 2>&1
  else
    pgrep -f "$pattern" >/dev/null 2>&1
  fi
}

tierb_container_running() {
  [ -n "$(docker ps -q --filter label=smallbench.tierb-job 2>/dev/null || true)" ]
}

write_gpu_busy() {
  mkdir -p "$main/data/bench/cache"
  date -u -d '+20 minutes' +%Y-%m-%dT%H:%M:%SZ >"$main/data/bench/cache/gpu-busy"
}

quiet_check() {
  # D34: the mean CPU busy fraction over the window from quiet-check.toml; Docker idle and
  # Sunshine are allowed (process names are never inspected here).
  python3 - "$repo/configs/bench/step2/quiet-check.toml" <<'PY'
import sys, time, tomllib
cfg = tomllib.load(open(sys.argv[1], "rb"))
window = float(cfg.get("window_seconds", 60))
sample = float(cfg.get("sample_seconds", 5))
limit = float(cfg["cpu_outside_max_fraction"])

def read():
    parts = open("/proc/stat").readline().split()[1:]
    values = [int(v) for v in parts]
    total = sum(values)
    idle = values[3] + (values[4] if len(values) > 4 else 0)
    return total, idle

t0, i0 = read()
start = time.monotonic()
fractions = []
while time.monotonic() - start < window:
    time.sleep(min(sample, max(0.0, window - (time.monotonic() - start))))
    t1, i1 = read()
    dt, di = t1 - t0, i1 - i0
    if dt > 0:
        fractions.append(max(0.0, (dt - di) / dt))
    t0, i0 = t1, i1
mean = sum(fractions) / len(fractions) if fractions else 0.0
if mean > limit:
    print(f"CPU use outside the run {mean:.4f} over {window:.0f}s > {limit:.2f}")
    raise SystemExit(1)
print(f"{mean:.4f}")
PY
}

newest_summary() {
  local series="$1" newest
  newest="$(find "$sessions_root" -maxdepth 1 -name "$series-*-summary.txt" -printf '%T@ %p\n' \
    2>/dev/null | sort -n | tail -n 1 | cut -d' ' -f2- || true)"
  [ -n "$newest" ] && cat "$newest"
}

series_status_word() {
  py status "$1" 2>/dev/null | awk -v series="$1" '
    $1 == "STEP2" && $2 == series { print $3; exit }'
}

# 0: status RUNNING; 1: the launch chain exited; 2: still unconfirmed after the limit.
confirm_start() {
  local series="$1" pid="$2"
  local limit="${STEP2_START_CONFIRM_SECONDS:-900}" waited=0 word
  while :; do
    word="$(series_status_word "$series")"
    [ "$word" = RUNNING ] && return 0
    kill -0 "$pid" 2>/dev/null || return 1
    [ "$waited" -ge "$limit" ] && return 2
    sleep 2
    waited=$((waited + 2))
  done
}

wait_for_runner() {
  local series="$1"
  local pidfile="$state_root/$series/runner.pid"
  local pid
  [ -s "$pidfile" ] || return 0
  pid="$(cat "$pidfile")"
  while kill -0 "$pid" 2>/dev/null; do
    sleep 10
  done
}

start_series() {
  local series="$1" uv logdir logfile quiet had_busy=0 rc=0 last launch_pid
  [ $# -eq 1 ] || die "usage: $(basename "$0") start SERIES"

  if process_running 'smallbench step2 series run' ||
    process_running 'smallbench admit run' ||
    process_running 'llama-server' 1 ||
    process_running 'effortctl serve'; then
    die "another session, admission job, llama-server or proxy is running"
  fi

  mkdir -p "$main/data/bench/cache"
  if [ -e "$main/data/bench/cache/gpu-busy" ]; then
    had_busy=1
  fi
  write_gpu_busy
  local waited=0
  while tierb_container_running; do
    [ "$waited" -ge 600 ] && die "a Tier B job container is still running after 600s"
    sleep 10
    waited=$((waited + 10))
  done

  mountpoint -q /mnt/hdd || die "/mnt/hdd is not mounted"
  docker info >/dev/null 2>&1 || die "the Docker daemon does not answer"

  uv="$(uv_path)"
  "$uv" run --frozen --quiet python -m smallbench step2 series run "$series" --check identity ||
    die "R24/R23 refused the start"

  if ! quiet="$(quiet_check)"; then
    die "quiet check: $quiet"
  fi

  "$uv" run --frozen --quiet python -m smallbench step2 series run "$series" --check ready ||
    die "the arms or the status refuse the start"

  mkdir -p "$repo/data/logs"
  logdir="$(mktemp -d /tmp/local-ai-research-step2-XXXXXX)"
  logfile="$logdir/session.log"
  # shellcheck disable=SC2094  # the runner records --log; the shell redirects its output to it
  (
    cd "$repo"
    exec setsid nohup systemd-inhibit --what=sleep:idle --who=smallbench \
      --why="step2 series $series" --mode=block \
      "$uv" run --frozen --quiet python -m smallbench step2 series run "$series" \
      --quiet-mean "$quiet" --uv "$uv" --log "$logfile" \
      >"$logfile" 2>&1 </dev/null
  ) &
  launch_pid=$!
  echo "log: $logfile"
  confirm_start "$series" "$launch_pid" || rc=$?
  case "$rc" in
    0) echo "STARTED $series" ;;
    1)
      last="$(tail -n 1 "$logfile" 2>/dev/null || true)"
      echo "START FAILED $series: $last"
      # Remove only the flag this start wrote; a pre-existing one expires by itself (E-057).
      if [ "$had_busy" = 0 ]; then
        rm -f "$main/data/bench/cache/gpu-busy"
      fi
      exit 1
      ;;
    *)
      echo "START UNCONFIRMED $series log=$logfile"
      exit 1
      ;;
  esac
}

case "${1:-}" in
  start)
    shift
    start_series "$@"
    ;;
  status)
    [ $# -eq 2 ] || die "usage: $(basename "$0") status SERIES"
    exec env PYTHONPATH="$server_py" python3 -m smallbench.step2.series status "$2"
    ;;
  stop | stop-soon)
    level="block"
    [ "$1" = stop-soon ] && level="run"
    [ $# -ge 2 ] || die "usage: $(basename "$0") $1 SERIES [--wait]"
    series="$2"
    wait=0
    [ "${3:-}" = "--wait" ] && wait=1
    mkdir -p "$state_root/$series"
    printf '%s\n' "$level" >"$state_root/$series/stop"
    echo "STOP REQUESTED level=$level series=$series"
    if [ "$wait" = 1 ]; then
      wait_for_runner "$series"
      newest_summary "$series"
    fi
    ;;
  health)
    exec python3 "$repo/scripts/step2-health.py" --root "$main"
    ;;
  reset-stale)
    [ $# -eq 2 ] || die "usage: $(basename "$0") reset-stale SERIES"
    exec env PYTHONPATH="$server_py" python3 -m smallbench.step2.series reset-stale "$2"
    ;;
  -h | --help | "")
    usage
    ;;
  *)
    die "unknown command: $1 (start, status, health, stop, stop-soon, reset-stale)"
    ;;
esac
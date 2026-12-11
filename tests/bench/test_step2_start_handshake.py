"""T-241 S2: scripts/step2-campaign.sh start confirms the runner (no GPU)."""

from __future__ import annotations

import contextlib
import os
import shutil
import signal
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts/step2-campaign.sh"
SERIES = "s2-devsmoke"

FAKE_PYTHON = r"""#!/bin/sh
case "$1" in
  -m)
    if [ "$3" = status ]; then
      word="$(sed -n 's/.*"status": "\([A-Z-]*\)".*/\1/p' \
        "$FAKE_ROOT/data/bench/cache/step2-series/$4/status.json" 2>/dev/null)"
      printf 'STEP2 %s %s blocks=0/1 runs=0 excluded=0 counted_hours=0.00 uncounted_hours=0.00 reason=none\n' \
        "$4" "${word:-NOT-STARTED}"
      exit 0
    fi
    ;;
  -)
    echo 0.0000
    exit 0
    ;;
esac
exit 1
"""

FAKE_UV = r"""#!/bin/sh
case " $* " in
  *" --check "*) exit 0 ;;
esac
echo "$$" >"$FAKE_PIDFILE"
case "$FAKE_MODE" in
  running)
    mkdir -p "$FAKE_ROOT/data/bench/cache/step2-series/$FAKE_SERIES"
    printf '{"series": "%s", "status": "RUNNING", "reason": "none"}\n' \
      "$FAKE_SERIES" >"$FAKE_ROOT/data/bench/cache/step2-series/$FAKE_SERIES/status.json"
    exec sleep 300
    ;;
  failed)
    echo "REFUSE another session is running"
    exit 1
    ;;
  *)
    exec sleep 300
    ;;
esac
"""

FAKE_SYSTEMD_INHIBIT = r"""#!/bin/sh
while [ $# -gt 0 ]; do
  case "$1" in
    --*) shift ;;
    *) break ;;
  esac
done
exec "$@"
"""

EXIT_ONE = "#!/bin/sh\nexit 1\n"
EXIT_ZERO = "#!/bin/sh\nexit 0\n"


def make_repo(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    shutil.copy(SCRIPT, root / "scripts/step2-campaign.sh")
    (root / "data/bench/cache").mkdir(parents=True)
    (root / "src").mkdir()
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    for name, body in {
        "uv": FAKE_UV,
        "systemd-inhibit": FAKE_SYSTEMD_INHIBIT,
        "python3": FAKE_PYTHON,
        "pgrep": EXIT_ONE,
        "docker": EXIT_ZERO,
        "mountpoint": EXIT_ZERO,
    }.items():
        path = fakebin / name
        path.write_text(body)
        path.chmod(0o755)
    return root, fakebin


def run_start(root: Path, fakebin: Path, mode: str, limit: str = "4"):
    env = {
        **os.environ,
        "PATH": f"{fakebin}:/usr/bin:/bin",
        "FAKE_ROOT": str(root),
        "FAKE_SERIES": SERIES,
        "FAKE_MODE": mode,
        "FAKE_PIDFILE": str(root / "fake-runner.pid"),
        "STEP2_START_CONFIRM_SECONDS": limit,
    }
    return subprocess.run(
        ["bash", str(root / "scripts/step2-campaign.sh"), "start", SERIES],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )


def stop_fake(root: Path) -> None:
    path = root / "fake-runner.pid"
    if not path.exists():
        return
    with contextlib.suppress(ProcessLookupError, ValueError):
        os.kill(int(path.read_text().strip()), signal.SIGTERM)


def test_started_only_after_running(tmp_path):
    root, fakebin = make_repo(tmp_path)
    try:
        done = run_start(root, fakebin, "running")
        assert done.returncode == 0, done.stdout + done.stderr
        assert f"STARTED {SERIES}" in done.stdout
        assert "START FAILED" not in done.stdout
    finally:
        stop_fake(root)


def test_failed_runner_prints_the_last_log_line_and_removes_its_flag(tmp_path):
    root, fakebin = make_repo(tmp_path)
    done = run_start(root, fakebin, "failed")
    assert done.returncode != 0
    assert f"START FAILED {SERIES}: REFUSE another session is running" in done.stdout
    assert f"STARTED {SERIES}" not in done.stdout
    assert not (root / "data/bench/cache/gpu-busy").exists()


def test_unconfirmed_leaves_the_runner_and_the_flag(tmp_path):
    root, fakebin = make_repo(tmp_path)
    try:
        done = run_start(root, fakebin, "unconfirmed", limit="2")
        assert done.returncode != 0
        assert f"START UNCONFIRMED {SERIES} log=" in done.stdout
        assert (root / "data/bench/cache/gpu-busy").exists()
        pid = int((root / "fake-runner.pid").read_text().strip())
        os.kill(pid, 0)  # start left the runner alone
    finally:
        stop_fake(root)

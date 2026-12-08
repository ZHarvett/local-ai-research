"""scripts/step2-archive-ornith.sh: gates, copy verification, refusals and --dry-run.

Every path runs under tmp_path and the mountpoint is / (always a mountpoint), so nothing here
touches the real Ornith GGUF or /mnt/hdd. The SMALLPC_ARCHIVE_* variables are the script's
test-only overrides.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess

import pytest

from conftest import REPO

SCRIPT = REPO / "scripts/step2-archive-ornith.sh"
MODEL = b"fake ornith gguf\n" * 64
SHA = hashlib.sha256(MODEL).hexdigest()
REVISION = "0123456789abcdef0123456789abcdef01234567"
NAME = "Ornith-1.5-35B-Q4_K_M.gguf"
SERVER_COMM = "ornith-srv"
SPEED_OK = "Result: speed CONTINUE\n"
QUALITY_OK = "- Step 2 quality gate: passed\n"


class Archive:
    def __init__(self, tmp_path):
        self.tmp = tmp_path
        self.repo = tmp_path / "repo"
        (self.repo / "docs/recon/step2").mkdir(parents=True)
        (self.repo / "docs/decisions.md").write_text(QUALITY_OK)
        (self.repo / "docs/recon/step2/speed-gate.md").write_text(SPEED_OK)
        self.source = tmp_path / "models" / NAME
        self.source.parent.mkdir()
        self.source.write_bytes(MODEL)
        self.root = tmp_path / "hdd/local-ai-model-archive/ornith"
        self.procs = []
        self.env = {
            **os.environ,
            "SMALLPC_ARCHIVE_REPO": str(self.repo),
            "SMALLPC_ARCHIVE_SOURCE": str(self.source),
            "SMALLPC_ARCHIVE_ROOT": str(self.root),
            "SMALLPC_ARCHIVE_MOUNTPOINT": "/",
            "SMALLPC_ARCHIVE_SHA256": SHA,
            "SMALLPC_ARCHIVE_REVISION": REVISION,
            "SMALLPC_ARCHIVE_SERIES_PATTERN": "ornith-test-no-series-zz",
            "SMALLPC_ARCHIVE_SERVER_COMM": SERVER_COMM,
        }

    @property
    def dest(self):
        return self.root / REVISION / NAME

    @property
    def report(self):
        return self.repo / "docs/recon/step2/ornith-archive.txt"

    def run(self, *args, env=None):
        return subprocess.run(
            [str(SCRIPT), *args],
            capture_output=True,
            text=True,
            timeout=120,
            env={**self.env, **(env or {})},
        )


@pytest.fixture
def archive(tmp_path):
    a = Archive(tmp_path)
    yield a
    for proc in a.procs:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def last_line(r):
    return r.stdout.strip().splitlines()[-1]


def test_matching_copy_removes_the_source(archive):
    r = archive.run()
    assert r.returncode == 0, r.stdout + r.stderr
    assert last_line(r) == f"ARCHIVE OK {SHA}"
    assert not archive.source.exists()
    assert archive.dest.read_bytes() == MODEL
    text = archive.report.read_text()
    assert str(archive.dest) in text
    assert str(archive.source) in text
    assert REVISION in text
    assert SHA in text
    assert "source_sha256:" in text and "archive_sha256:" in text
    assert "free_before_bytes:" in text and "free_after_bytes:" in text
    assert "restore:" in text and "re-download" in text
    assert "re-creatable (D16)" in text


def test_corrupted_copy_keeps_the_source(archive):
    bindir = archive.tmp / "bin"
    bindir.mkdir()
    fake_cp = bindir / "cp"
    fake_cp.write_text(
        f'#!/usr/bin/env bash\n{shutil.which("cp")} "$@"\ndest="${{@: -1}}"\nprintf x >> "$dest"\n'
    )
    fake_cp.chmod(0o755)
    r = archive.run(env={"PATH": f"{bindir}:{archive.env['PATH']}"})
    assert r.returncode != 0
    corrupt_sha = hashlib.sha256(MODEL + b"x").hexdigest()
    assert last_line(r) == f"ARCHIVE FAILED archive sha256 mismatch: {corrupt_sha}"
    assert archive.source.read_bytes() == MODEL
    assert not archive.report.exists()


def _missing_speed_gate(a):
    (a.repo / "docs/recon/step2/speed-gate.md").unlink()


def _speed_gate_stop(a):
    (a.repo / "docs/recon/step2/speed-gate.md").write_text("Result: speed STOP\n")


def _missing_quality_gate(a):
    (a.repo / "docs/decisions.md").write_text("# decisions\n")


def _not_a_mountpoint(a):
    a.env["SMALLPC_ARCHIVE_MOUNTPOINT"] = str(a.tmp)


def _series_running(a):
    a.env["SMALLPC_ARCHIVE_SERIES_PATTERN"] = "smallbench step2 series run"
    a.procs.append(
        subprocess.Popen(["bash", "-c", 'exec -a "smallbench step2 series run" sleep 30'])
    )


def _server_running(a):
    srv = a.tmp / SERVER_COMM
    shutil.copy(shutil.which("sleep"), srv)
    a.procs.append(subprocess.Popen([str(srv), "30"]))


def _source_missing(a):
    a.source.unlink()


def _source_sha_mismatch(a):
    a.source.write_bytes(b"different\n")


def _no_room(a):
    with open(a.source, "wb") as f:
        f.truncate(1_000_000_000_000)


@pytest.mark.parametrize(
    ("arrange", "reason", "keeps_source"),
    [
        (_missing_speed_gate, "speed gate", True),
        (_speed_gate_stop, "speed gate", True),
        (_missing_quality_gate, "quality gate", True),
        (_not_a_mountpoint, "mountpoint", True),
        (_series_running, "series session", True),
        (_server_running, "llama-server", True),
        (_source_missing, "source", False),
        (_source_sha_mismatch, "source sha256 mismatch", True),
        (_no_room, "free space", True),
    ],
)
def test_refusal_keeps_the_source(archive, arrange, reason, keeps_source):
    arrange(archive)
    r = archive.run()
    assert r.returncode != 0, r.stdout
    assert last_line(r).startswith("ARCHIVE FAILED "), r.stdout
    assert reason in last_line(r), r.stdout
    assert archive.source.exists() is keeps_source
    assert not archive.report.exists()
    assert not archive.dest.exists()


@pytest.mark.parametrize(
    "speed", [SPEED_OK, "Resolved by decision E-012\n"], ids=["result", "decision"]
)
@pytest.mark.parametrize(
    "quality", [QUALITY_OK, "- Step 2 quality gate: waived by E-012\n"], ids=["passed", "waived"]
)
def test_gate_lines_accepted(archive, speed, quality):
    (archive.repo / "docs/recon/step2/speed-gate.md").write_text(speed)
    (archive.repo / "docs/decisions.md").write_text(quality)
    r = archive.run("--dry-run")
    assert r.returncode == 0, r.stdout
    assert "check speed gate: PASS" in r.stdout
    assert "check quality gate: PASS" in r.stdout


def test_dry_run_changes_nothing(archive):
    r = archive.run("--dry-run")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "check speed gate: PASS" in r.stdout
    assert "check quality gate: PASS" in r.stdout
    assert "would run: cp" in r.stdout
    assert str(archive.root) in r.stdout
    assert last_line(r) == "dry-run: nothing changed"
    assert archive.source.read_bytes() == MODEL
    assert not archive.root.exists()
    assert not archive.report.exists()


def test_dry_run_without_gates_exits_zero(archive):
    (archive.repo / "docs/recon/step2/speed-gate.md").unlink()
    (archive.repo / "docs/decisions.md").write_text("# decisions\n")
    r = archive.run("--dry-run")
    assert r.returncode == 0
    assert "check speed gate: FAIL" in r.stdout
    assert "check quality gate: FAIL" in r.stdout
    assert "would run: cp" in r.stdout
    assert archive.source.exists()
    assert not archive.root.exists()

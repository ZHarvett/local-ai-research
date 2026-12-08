from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKIP = "EFFORTCTL_SKIP_RENAME"


def _copy(tmp_path: Path) -> Path:
    dest = tmp_path / "copy"
    shutil.copytree(
        ROOT,
        dest,
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".ruff_cache", ".venv"),
    )
    return dest


def test_rename_on_a_copy(tmp_path):
    if os.environ.get(SKIP):
        pytest.skip("nested rename run")
    dest = _copy(tmp_path)
    subprocess.run(["bash", str(dest / "scripts" / "rename.sh"), "proxytool"], cwd=dest, check=True)

    assert (dest / "src" / "proxytool").is_dir()
    assert not (dest / "src" / "effortctl").exists()
    pyproject = (dest / "pyproject.toml").read_text()
    assert 'name = "proxytool"' in pyproject
    assert 'proxytool = "proxytool.cli:main"' in pyproject
    assert "effortctl" not in (dest / "src" / "proxytool" / "cli.py").read_text()

    env = dict(os.environ)
    env[SKIP] = "1"
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests"],
        cwd=dest,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("bad", ["Bad", "1abc", "a", "a_b", "x" * 40])
def test_rename_refuses_bad_names(tmp_path, bad):
    dest = _copy(tmp_path)
    result = subprocess.run(
        ["bash", str(dest / "scripts" / "rename.sh"), bad],
        cwd=dest,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0

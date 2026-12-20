from __future__ import annotations

import ast
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache"}


def _copy(tmp_path: Path) -> Path:
    dest = tmp_path / "copy"
    shutil.copytree(
        ROOT,
        dest,
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".ruff_cache", ".venv"),
    )
    return dest


@pytest.mark.parametrize("new", ["effortctl-rehearsal", "re-effortctl"])
def test_rename_with_new_name_containing_old(tmp_path, new):
    dest = _copy(tmp_path)
    subprocess.run(["bash", str(dest / "scripts" / "rename.sh"), new], cwd=dest, check=True)
    new_import = new.replace("-", "_")

    for path in dest.rglob("*.py"):
        ast.parse(path.read_text(), filename=str(path))

    data = tomllib.loads((dest / "pyproject.toml").read_text())
    assert data["project"]["name"] == new
    scripts = data["project"]["scripts"]
    assert list(scripts) == [new]
    module, _, func = scripts[new].partition(":")
    assert module == f"{new_import}.cli"
    assert func == "main"
    assert module.split(".")[0] == new_import
    packages = data["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"]
    assert packages == [f"src/{new_import}"]
    assert (dest / packages[0]).is_dir()

    for path in dest.rglob("*"):
        if not path.is_file():
            continue
        parts = path.relative_to(dest).parts
        if EXCLUDED.intersection(parts):
            continue
        relative = path.relative_to(dest).as_posix()
        assert "effortctl" not in relative.replace(new, "").replace(new_import, "")
        data = path.read_bytes()
        if b"\0" in data:
            continue
        text = data.decode()
        assert "effortctl" not in text.replace(new, "").replace(new_import, ""), relative

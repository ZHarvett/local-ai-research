"""Load the Step 2 configs (D35) from configs/bench/step2/."""

from __future__ import annotations

import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG_DIR = REPO_ROOT / "configs" / "bench" / "step2"


def _load(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def load_arms(path: Path | None = None) -> dict:
    return _load(path or CONFIG_DIR / "arms.toml")


def load_limits(path: Path | None = None) -> dict:
    return _load(path or CONFIG_DIR / "limits.toml")


def load_server(path: Path) -> dict:
    return _load(path)

"""Step 2 GPU budget (D26): counted kinds, uncounted kinds and their caps."""

from __future__ import annotations

import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
BUDGET_PATH = REPO_ROOT / "configs" / "bench" / "step2" / "budget.toml"


def load_budget(path: Path = BUDGET_PATH) -> dict:
    if not path.exists():
        return {"counted": [], "uncounted": {}, "hard_cap_hours": None}
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return {
        "counted": list(data.get("counted", [])),
        "uncounted": dict(data.get("uncounted", {})),
        "hard_cap_hours": data.get("hard_cap_hours"),
        "soft_target_hours": data.get("soft_target_hours"),
        "pilot_max_hours": data.get("pilot_max_hours"),
    }


def cap_for(kind: str, budget: dict) -> float | None:
    return budget["uncounted"].get(kind)


def check_uncounted(kind: str, used_seconds: float, reserve_minutes: float, budget: dict):
    """R25: an uncounted use starts only if its kind's total plus its reservation fits."""
    cap = cap_for(kind, budget)
    if cap is None:
        return True, None
    total_hours = (used_seconds + reserve_minutes * 60.0) / 3600.0
    if total_hours > cap:
        return False, f"uncounted cap: {kind} would reach {total_hours:.2f} h > {cap:.2f} h"
    return True, None

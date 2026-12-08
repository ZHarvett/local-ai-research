"""Policy file loading and application (D31, D23).

A policy is a TOML file with a header (effort field, budget field, switching
outcome, compaction classifier, valid levels, error patterns) and one table per
D31 turn class. Loading refuses unknown classes, levels and budgets. Applying a
policy changes only the effort and budget fields.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .turns import TURN_CLASSES

BUDGETS = ("none", 1024, 2048, 4096, 8192, 12288)
SWITCHING = ("unknown", "cache-safe", "cache-unsafe")


class PolicyError(ValueError):
    """A policy file is malformed or outside D31's sets."""


@dataclass(frozen=True)
class Policy:
    effort_field: str | None
    budget_field: str | None
    switching: str
    compaction_purpose: str
    levels: tuple[str, ...]
    error_patterns: tuple[str, ...]
    error_res: tuple[re.Pattern[str], ...]
    classes: dict[str, tuple[str, str | int]]


def _text(value: Any, key: str) -> str | None:
    if value is None or value == "none":
        return None
    if not isinstance(value, str) or not value:
        raise PolicyError(f"{key} must be a non-empty string or 'none'")
    return value


def load_policy(path: str | Path) -> Policy:
    with Path(path).open("rb") as handle:
        data = tomllib.load(handle)

    for key in ("effort_field", "budget_field", "switching", "compaction_purpose"):
        if key not in data:
            raise PolicyError(f"missing header key {key!r}")
    levels = data.get("levels")
    if not isinstance(levels, list) or not levels or not all(isinstance(v, str) for v in levels):
        raise PolicyError("levels must be a non-empty list of strings")
    switching = data["switching"]
    if switching not in SWITCHING:
        raise PolicyError(f"switching {switching!r} not one of {SWITCHING}")
    compaction_purpose = data["compaction_purpose"]
    if not isinstance(compaction_purpose, str) or not compaction_purpose:
        raise PolicyError("compaction_purpose must be a non-empty string")

    patterns = data.get("error_patterns", [])
    if not isinstance(patterns, list) or not all(isinstance(p, str) for p in patterns):
        raise PolicyError("error_patterns must be a list of strings")
    try:
        error_res = tuple(re.compile(p) for p in patterns)
    except re.error as exc:
        raise PolicyError(f"bad error pattern: {exc}") from exc

    table = data.get("classes")
    if not isinstance(table, dict):
        raise PolicyError("classes must be a table")
    unknown = set(table) - set(TURN_CLASSES)
    if unknown:
        raise PolicyError(f"unknown turn classes: {sorted(unknown)}")
    missing = set(TURN_CLASSES) - set(table)
    if missing:
        raise PolicyError(f"missing turn classes: {sorted(missing)}")

    classes: dict[str, tuple[str, str | int]] = {}
    for name in TURN_CLASSES:
        entry = table[name]
        if not isinstance(entry, dict):
            raise PolicyError(f"classes.{name} must be a table")
        level = entry.get("level")
        if level not in levels:
            raise PolicyError(f"classes.{name}.level {level!r} not one of {list(levels)}")
        budget = entry.get("budget")
        if isinstance(budget, bool) or budget not in BUDGETS:
            raise PolicyError(f"classes.{name}.budget {budget!r} not one of {list(BUDGETS)}")
        classes[name] = (level, budget)

    return Policy(
        effort_field=_text(data["effort_field"], "effort_field"),
        budget_field=_text(data["budget_field"], "budget_field"),
        switching=switching,
        compaction_purpose=compaction_purpose,
        levels=tuple(levels),
        error_patterns=tuple(patterns),
        error_res=error_res,
        classes=classes,
    )


def apply_policy(body: dict[str, Any], turn: str, policy: Policy) -> bool:
    """Set the policy's effort and budget fields for this turn class.

    Returns whether the body changed. The level is applied only when T-215 found
    effort switching cache-safe (R29); the budget is applied whenever the budget
    field is a real field.
    """
    if turn not in policy.classes:
        return False
    level, budget = policy.classes[turn]
    changed = False
    if policy.switching == "cache-safe" and policy.effort_field is not None:
        body[policy.effort_field] = level
        changed = True
    if policy.budget_field is not None and budget != "none":
        body[policy.budget_field] = budget
        changed = True
    return changed

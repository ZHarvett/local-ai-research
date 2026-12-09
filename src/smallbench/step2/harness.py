"""Render the Step 2 dsh template (D23): Step 0's renderer against the Step 2 template."""

from __future__ import annotations

import json
from pathlib import Path

from smallpc import harness

REPO_ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = REPO_ROOT / "configs" / "bench" / "step2" / "harness" / "dsh.cordis.patch.yml.tmpl"


def render_dsh(props: harness.ServerProps, host: str, port: int, root: Path = REPO_ROOT) -> str:
    # the harness context policy is the project's, not the run root's (tests use a temp root)
    policy = harness.load_harness(REPO_ROOT / "configs/harness.toml").context_policy
    text = TEMPLATE.read_text(encoding="utf-8")
    for name, val in harness.template_values(props, host, port, policy).items():
        text = text.replace(
            f"@@{name}@@", json.dumps(val)[1:-1] if isinstance(val, str) else str(val)
        )
    return text

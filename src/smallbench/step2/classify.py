"""Re-classify logged requests from their request bodies (T-244, D31).

New run records carry the shared classifier's kind and turn class. Records written before
T-244 (the s2-devsmoke runs) carry the old purpose-field classes, so the dev analysis re-derives
them from the proxy logs' bodies. Only dev data uses this path (R28).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from effortctl.policy import PolicyError, load_policy
from effortctl.turns import request_class

from .record import classify_entry, request_body


def transcript_path(data_root: Path, rec: dict) -> Path | None:
    if not rec.get("campaign"):
        return None
    name = f"{rec['task']}__{rec['arm']}__{rec['index']}__a{rec['attempt']}"
    return Path(data_root) / "data/bench/transcripts" / rec["campaign"] / f"{name}.proxy.jsonl.zst"


def load_entries(path: Path) -> list[dict]:
    """A proxy log's entries, plain or zstd-compressed."""
    if path.suffix == ".zst":
        proc = subprocess.run(["zstd", "-dc", str(path)], capture_output=True)
        if proc.returncode != 0:
            raise RuntimeError(f"zstd: {proc.stderr.decode(errors='replace').strip()[-500:]}")
        text = proc.stdout.decode("utf-8")
    else:
        text = path.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def reclassify(records: list[dict], data_root: Path) -> int:
    """Set each request's kind and turn class from its logged body. Returns records re-read."""
    done = 0
    policies = {}
    for rec in records:
        path = transcript_path(data_root, rec)
        if path is None:
            continue
        if not path.exists():
            path = path.with_suffix("")  # an uncompressed proxy log (tests)
        if not path.exists():
            continue
        policy_rel = rec.get("policy")
        if policy_rel not in policies:
            policy_path = Path(data_root) / policy_rel if policy_rel else None
            policy = None
            if policy_path and policy_path.exists():
                try:
                    policy = load_policy(policy_path)
                except (OSError, PolicyError):
                    policy = None
            policies[policy_rel] = policy
        entries = {e.get("request_id"): e for e in load_entries(path)}
        policy = policies[policy_rel]
        purpose = policy.compaction_purpose if policy is not None else "compaction"
        for req in rec.get("requests") or []:
            entry = entries.get(req.get("request_id"))
            if entry is not None:
                req["kind"], req["turn_class"] = classify_entry(entry, policy)
                body = request_body(entry)
                # title is a request class, not a D31 turn class; the devcheck table needs it
                req["request_class"] = request_class(body, purpose) if body is not None else None
        done += 1
    return done

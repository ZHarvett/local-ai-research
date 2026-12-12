"""Request classification for the effortctl policy (D31)."""

from __future__ import annotations

import json
import re
from typing import Any

TURN_CLASSES = ("first", "compaction", "error", "repeat", "success", "other")

# T-215's content markers (docs/recon/step2/recon.md): dsh 0.2.1-rc.5 sends no purpose field.
COMPACTION_PROMPT = "You are now acting as a compaction engine for this AI coding assistant"
TITLE_PROMPT = "Create a concise title for an AI coding-assistant session"


def _message_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
            elif isinstance(part, str):
                parts.append(part)
        return "\n".join(parts)
    return ""


def _first_text(messages: list[Any], role: str) -> str:
    for message in messages:
        if isinstance(message, dict) and message.get("role") == role:
            return _message_text(message.get("content"))
    return ""


def request_class(body: dict[str, Any], compaction_purpose: str) -> str:
    """main, compaction, title or other from the request body alone (D31)."""
    purpose = body.get("purpose")
    messages = body.get("messages")
    if not isinstance(messages, list):
        messages = []
    last = messages[-1] if messages else {}
    if purpose == compaction_purpose or (
        isinstance(last, dict) and _message_text(last.get("content")).startswith(COMPACTION_PROMPT)
    ):
        return "compaction"
    if _first_text(messages, "developer").startswith(TITLE_PROMPT):
        return "title"
    if purpose is not None:
        return "other"
    return "main"


def request_kind(body: dict[str, Any], compaction_purpose: str) -> str:
    """Return main, compaction or other (R22); a title request is other."""
    kind = request_class(body, compaction_purpose)
    return "other" if kind == "title" else kind


def _tool_calls(messages: list[Any]) -> list[tuple[str, str]]:
    """Flatten every assistant tool call, in order, as (name, arguments)."""
    calls: list[tuple[str, str]] = []
    for message in messages:
        if not isinstance(message, dict) or message.get("role") != "assistant":
            continue
        for call in message.get("tool_calls") or []:
            if not isinstance(call, dict):
                continue
            function = call.get("function") or {}
            calls.append((str(function.get("name", "")), str(function.get("arguments", ""))))
    return calls


def turn_class(
    body: dict[str, Any],
    compaction_purpose: str,
    error_patterns: tuple[re.Pattern[str], ...],
) -> str:
    """Classify a chat-completion request in D31's order."""
    messages = body.get("messages")
    if not isinstance(messages, list):
        messages = []
    if request_class(body, compaction_purpose) == "compaction":
        return "compaction"
    if not any(isinstance(m, dict) and m.get("role") == "assistant" for m in messages):
        return "first"
    last = messages[-1] if messages else {}
    if isinstance(last, dict) and last.get("role") == "tool":
        text = _message_text(last.get("content"))
        if any(pattern.search(text) for pattern in error_patterns):
            return "error"
    calls = _tool_calls(messages)
    if len(calls) >= 2 and calls[-1] == calls[-2]:
        return "repeat"
    if isinstance(last, dict) and last.get("role") == "tool":
        return "success"
    return "other"


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

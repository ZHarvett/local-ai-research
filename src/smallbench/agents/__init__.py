"""The Step 1 benchmark agent: plain dsh, pinned, headless, inside the task container (D10)."""

from .dsh import (
    BRIDGE_SOCK_DIR,
    DSH_BIN,
    NODE_BIN,
    attach_usage,
    dsh_command,
    overlay_yaml,
    parse_events,
    probe_task_files,
)

__all__ = [
    "BRIDGE_SOCK_DIR",
    "DSH_BIN",
    "NODE_BIN",
    "attach_usage",
    "dsh_command",
    "overlay_yaml",
    "parse_events",
    "probe_task_files",
]

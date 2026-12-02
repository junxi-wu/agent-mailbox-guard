"""agent-mailbox-guard: local-first multi-agent mailbox and guard skeleton.

A dependency-free Python skeleton for coordinating several autonomous
agents over an asynchronous file-based mailbox, with a task ledger,
heartbeat health checks, atomic file locks, log rotation and a small
event stream.

All storage locations are injected by the caller; this package ships no
hard-coded paths or environment-specific data.
"""

__version__ = "0.1.0"

__all__ = [
    "filelock",
    "logrotate",
    "roster",
    "mailbox",
    "tasks",
    "health",
    "events",
    "scheduler",
]

"""Heartbeat age classification and layered health checks.

Health is read from three separate signals instead of a single heartbeat
age, so a busy long-running task is not mistaken for a crash:

* **process**  - the OS process still exists
* **channel**  - the reachable channel (port / probe) answers
* **progress**  - recent evidence of work (message, log write, artifact)

Alert levels: ``CRIT`` (severe), ``WARN`` (needs attention), ``INFO`` (notice).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Optional

CRIT = "CRIT"
WARN = "WARN"
INFO = "INFO"

_TZ = timezone(timedelta(hours=8))

# Age thresholds in minutes.
ONLINE_MAX = 30
STALE_MAX = 60
QUIET_MAX = 180


def _parse(value: str) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value[:19])
    except ValueError:
        return None


def age_minutes(last: str, now: Optional[datetime] = None) -> Optional[int]:
    dt = _parse(last)
    if dt is None:
        return None
    now = now or datetime.now(_TZ).replace(tzinfo=None)
    dt = dt.replace(tzinfo=None)
    return max(0, int((now - dt).total_seconds() // 60))


def classify(age_min: Optional[int]) -> str:
    """Map heartbeat age to online / stale / quiet / offline."""
    if age_min is None:
        return "unknown"
    if age_min < ONLINE_MAX:
        return "online"
    if age_min < STALE_MAX:
        return "stale"
    if age_min < QUIET_MAX:
        return "quiet"
    return "offline"


@dataclass
class HealthSignals:
    process_alive: bool
    channel_ok: bool
    progress_seen: bool

    def verdict(self) -> str:
        if not self.process_alive:
            return CRIT
        if not self.channel_ok:
            return WARN
        if not self.progress_seen:
            return WARN
        return INFO


@dataclass
class Alert:
    level: str
    title: str
    ev: str = ""
    key: str = ""

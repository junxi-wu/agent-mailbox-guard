"""Append-only JSONL event stream.

A minimal, dependency-free trace log. Each event is one JSON line so a
message, task and alert can share a ``trace_id`` and be replayed in order.

Schema fields (all optional except ``ts`` and ``action``):

* ``ts``        - ISO timestamp
* ``end``       - agent/endpoint name
* ``actor``     - what produced the event
* ``action``    - what happened
* ``result``    - ok / error / skipped ...
* ``latency_ms``- elapsed milliseconds
* ``mail_id``   - related message id
* ``task_id``   - related task id
* ``trace_id``  - joins the whole chain
"""
from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional

_TZ = timezone(timedelta(hours=8))


class EventLog:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(
        self,
        action: str,
        end: str = "",
        actor: str = "",
        result: str = "",
        latency_ms: Optional[int] = None,
        mail_id: str = "",
        task_id: str = "",
        trace_id: str = "",
        **extra,
    ) -> dict:
        event = {
            "ts": datetime.now(_TZ).isoformat(timespec="seconds"),
            "end": end,
            "actor": actor,
            "action": action,
            "result": result,
            "latency_ms": latency_ms,
            "mail_id": mail_id,
            "task_id": task_id,
            "trace_id": trace_id,
        }
        event.update(extra)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event

    def read(self) -> list[dict]:
        if not self.path.exists():
            return []
        events = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return events

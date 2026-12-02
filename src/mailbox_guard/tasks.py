"""Task ledger with evidence-based terminal states.

A task is registered only when it has a title, an owner and a done-by
criterion. The ``done`` terminal state requires evidence (a checkable
artifact or reading); a blocked task must record what it waits on.

States:

* ``todo``    - registered, not started
* ``doing``   - in progress
* ``blocked`` - waiting on an external condition (reason required)
* ``done``    - finished, evidence required
* ``cancelled`` - withdrawn by the requester
* ``failed``  - retry budget exhausted; keeps a snapshot for replay
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional

TODO = "todo"
DOING = "doing"
BLOCKED = "blocked"
DONE = "done"
CANCELLED = "cancelled"
FAILED = "failed"
TERMINAL = {DONE, CANCELLED, FAILED}
VALID_STATES = {TODO, DOING, BLOCKED, DONE, CANCELLED, FAILED}

_TZ = timezone(timedelta(hours=8))


def _now() -> str:
    return datetime.now(_TZ).isoformat(timespec="seconds")


@dataclass
class Task:
    title: str
    owner: str
    done_by: str
    state: str = TODO
    id: str = ""
    created: str = ""
    updated: str = ""
    evidence: str = ""
    blocker: str = ""
    note: str = ""
    attempts: int = 0
    history: list[str] = field(default_factory=list)

    def ensure_ids(self) -> None:
        if not self.id:
            self.id = f"T-{uuid.uuid4().hex[:8]}"
        if not self.created:
            self.created = _now()
        self.updated = _now()


class TaskLedger:
    """JSON-backed task ledger. Storage path is caller-provided."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._tasks: dict[str, Task] = {}
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            for raw in data.get("tasks", []):
                task = Task(**{k: v for k, v in raw.items() if k in Task.__dataclass_fields__})
                self._tasks[task.id] = task

    def save(self) -> None:
        payload = {"tasks": [asdict(t) for t in self._tasks.values()]}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    def register(self, task: Task) -> str:
        if not task.title.strip() or not task.owner.strip() or not task.done_by.strip():
            raise ValueError("task requires title, owner and done_by")
        task.ensure_ids()
        task.history.append(f"{_now()} registered")
        self._tasks[task.id] = task
        self.save()
        return task.id

    def transition(self, task_id: str, state: str, reason: str = "",
                   evidence: str = "") -> Task:
        if state not in VALID_STATES:
            raise ValueError(f"unknown state: {state}")
        task = self._tasks.get(task_id)
        if not task:
            raise KeyError(task_id)
        if state == DONE and not evidence.strip():
            raise ValueError("done state requires evidence")
        if state == BLOCKED and not reason.strip():
            raise ValueError("blocked state must record what it waits on")
        if state == FAILED and not reason.strip():
            raise ValueError("failed state must record the reason")

        previous = task.state
        task.state = state
        task.updated = _now()
        if evidence:
            task.evidence = evidence
        if reason:
            task.blocker = reason
        if state == FAILED:
            task.attempts += 1
        task.history.append(f"{_now()} {previous} -> {state}" + (f": {reason}" if reason else ""))
        self.save()
        return task

    def active(self) -> list[Task]:
        return [t for t in self._tasks.values() if t.state not in TERMINAL]

    def get(self, task_id: str) -> Optional[Task]:
        return self._tasks.get(task_id)

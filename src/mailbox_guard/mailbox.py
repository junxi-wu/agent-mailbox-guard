"""File-based asynchronous mailbox for agents.

Each message is one JSON file under a per-state directory
(``new`` / ``doing`` / ``done`` / ``deadletter``). State moves by moving the
file, so the mailbox needs no broker or background service.

The envelope carries the fields needed to thread messages together and
trace them back to a task or alert:

* ``thread``    - conversation chain id; replies reuse the parent's thread
* ``reply_to``  - parent message id
* ``attempts``  - delivery attempts
* ``trace_id``  - joins messages, tasks and alerts in one trace

Files without a valid ``id`` and ``to`` are treated as non-message banners
and skipped during collection, so helper checklists do not pollute the
pending count.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional

NEW = "new"
DOING = "doing"
DONE = "done"
DEAD = "deadletter"
VALID_STATES = {NEW, DOING, DONE, DEAD}

_PRIORITY_RANK = {"P0": 0, "P1": 1, "P2": 2}
_TZ = timezone(timedelta(hours=8))


def _now() -> str:
    return datetime.now(_TZ).isoformat(timespec="seconds")


@dataclass
class Message:
    frm: str
    to: str
    title: str
    body: str = ""
    priority: str = "P2"
    mtype: str = "message"
    need_ack: bool = False
    thread: str = ""
    reply_to: str = ""
    trace_id: str = ""
    attempts: int = 0
    id: str = ""
    created: str = ""
    updated: str = ""
    state: str = NEW

    def ensure_ids(self) -> None:
        if not self.id:
            self.id = f"{datetime.now(_TZ).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
        if not self.created:
            self.created = _now()
        if not self.updated:
            self.updated = self.created
        if not self.thread and self.reply_to:
            self.thread = self.reply_to


class Mailbox:
    """File mailbox rooted at ``root``; all paths are caller-provided."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        for state in VALID_STATES:
            (self.root / state).mkdir(parents=True, exist_ok=True)

    def _dir(self, state: str) -> Path:
        return self.root / state

    def post(self, msg: Message) -> str:
        msg.ensure_ids()
        if msg.state not in VALID_STATES:
            raise ValueError(f"unknown state: {msg.state}")
        self._write(msg)
        return msg.id

    def _write(self, msg: Message) -> None:
        msg.updated = _now()
        path = self._dir(msg.state) / f"{msg.id}.json"
        path.write_text(
            json.dumps(asdict(msg), ensure_ascii=False, indent=1),
            encoding="utf-8",
        )

    def _read(self, path: Path) -> Optional[Message]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
        if not data.get("id") or not data.get("to"):
            # Banner / helper checklist without a valid envelope header.
            return None
        return Message(**{k: v for k, v in data.items() if k in Message.__dataclass_fields__})

    def collect(self, states: Optional[set[str]] = None) -> list[Message]:
        """Return messages in the given states, ordered by priority then age."""
        states = states or {NEW, DOING}
        out: list[Message] = []
        for state in states:
            for path in sorted(self._dir(state).glob("*.json")):
                msg = self._read(path)
                if msg:
                    out.append(msg)
        out.sort(
            key=lambda m: (
                _PRIORITY_RANK.get(m.priority, 9),
                m.created,
            )
        )
        return out

    def _move(self, msg_id: str, target: str) -> Optional[Message]:
        for state in VALID_STATES:
            path = self._dir(state) / f"{msg_id}.json"
            if path.exists():
                msg = self._read(path)
                if not msg:
                    return None
                msg.state = target
                path.unlink()
                self._write(msg)
                return msg
        return None

    def claim(self, msg_id: str) -> Optional[Message]:
        """NEW -> DOING."""
        return self._move(msg_id, DOING)

    def done(self, msg_id: str) -> Optional[Message]:
        """DOING -> DONE."""
        return self._move(msg_id, DONE)

    def deadletter(self, msg_id: str, reason: str = "") -> Optional[Message]:
        """Move a message to the dead-letter archive for later replay."""
        msg = self._move(msg_id, DEAD)
        if msg and reason:
            msg.body = f"{msg.body}\n\n[deadletter] {reason}".strip()
            self._write(msg)
        return msg

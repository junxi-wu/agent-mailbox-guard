"""Minimal end-to-end demo for agent-mailbox-guard.

Runs against a temporary directory, so it touches no real data.

    python examples/demo.py
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from mailbox_guard.mailbox import Mailbox, Message
from mailbox_guard.tasks import TaskLedger, Task
from mailbox_guard.health import classify
from mailbox_guard.filelock import acquire, release
from mailbox_guard.logrotate import rotate_if_needed
from mailbox_guard.events import EventLog


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # Mailbox: post a message, claim it, finish it.
        box = Mailbox(root / "mailbox")
        msg_id = box.post(Message(
            frm="agent-a",
            to="supervisor",
            title="Report finished research note",
            body="See artifact pointer in the task ledger.",
            priority="P1",
            need_ack=True,
        ))
        print("posted:", msg_id)

        pending = box.collect()
        print("pending:", [m.title for m in pending])

        box.claim(msg_id)
        box.done(msg_id)
        print("after done, pending:", [m.title for m in box.collect()])

        # Task ledger: register, run, finish with evidence.
        ledger = TaskLedger(root / "tasks.json")
        task_id = ledger.register(Task(
            title="Produce weekly summary",
            owner="agent-a",
            done_by="summary file exists and passes check",
        ))
        ledger.transition(task_id, "doing")
        ledger.transition(task_id, "done", evidence="summary.md@2026-01-01")
        print("active tasks:", [t.title for t in ledger.active()])

        # Heartbeat classification.
        print("classify fresh:", classify(5))
        print("classify quiet:", classify(120))
        print("classify offline:", classify(300))

        # File lock around a critical section.
        lock = root / "run.lock"
        held, age = acquire(lock, stale_seconds=300)
        if held:
            try:
                print("critical section holds the lock")
            finally:
                release(lock)

        # Event stream.
        events = EventLog(root / "events.jsonl")
        events.record("mailbox.done", end="supervisor", mail_id=msg_id, trace_id="demo")
        print("events:", len(events.read()))

        # Log rotation helper (no-op below threshold).
        rotate_if_needed(root / "run.log")


if __name__ == "__main__":
    main()

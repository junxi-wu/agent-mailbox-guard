# agent-mailbox-guard

A local-first, dependency-free Python skeleton for coordinating several
autonomous agents over an **asynchronous file-based mailbox**, with a task
ledger, heartbeat health checks, atomic file locks, log rotation and an
append-only event stream.

It is a reference implementation of the patterns used in a small multi-agent
ops setup: agents exchange messages through files (no broker), a supervisor
routes and escalates work, and a watchdog layer reports health and failures.
The package uses only the Python standard library and ships no hard-coded
paths, credentials or environment-specific data.

## Why this exists

Most multi-agent frameworks assume a single in-process runtime and a cloud
control plane. This skeleton targets the opposite shape:

* **Local-first** — messages and tasks live on disk; no Redis, RabbitMQ or
  hosted service is required.
* **Async by file** — each message is one file that moves between states.
* **Auditable** — state transitions, events and task evidence are persisted
  as plain files you can inspect.
* **Plug-driven** — the scheduler can run an internal polling loop or be
  driven by an external cron / scheduled-task entry.

## Features

- **Mailbox** — `new → doing → done`, with a `deadletter` archive; priority
  ordering, acknowledgment flag, thread / reply-to / trace linkage, delivery
  attempts; non-message banners are ignored during collection.
- **Roster** — active / dormant / retired agents with alias convergence;
  health alerts fire only for active agents.
- **Task ledger** — registration requires title, owner and done-by criterion;
  `done` requires evidence; `blocked`/`failed` record a reason; retry
  attempts are tracked.
- **Health checks** — heartbeat age classification plus a three-signal health
  model (process, channel, progress) so a busy long task is not mistaken for a
  crash.
- **Concurrency** — atomic `O_CREAT|O_EXCL` file lock with stale-age fallback.
- **Log rotation** — size-based rotation that keeps N archives and never blocks
  the main flow on rotation failure.
- **Event stream** — append-only JSONL with a shared `trace_id`.
- **Scheduler** — periodic jobs with retry budget and constant / linear /
  exponential backoff.

## Quick start

```bash
# from the repository root
export PYTHONPATH=src
python examples/demo.py
```

Minimal use:

```python
from mailbox_guard.mailbox import Mailbox, Message
from mailbox_guard.tasks import TaskLedger, Task

box = Mailbox("./data/mailbox")
box.post(Message(frm="agent-a", to="supervisor", title="hello", priority="P1"))

ledger = TaskLedger("./data/tasks.json")
tid = ledger.register(Task(title="Ship report", owner="agent-a",
                            done_by="report file exists"))
ledger.transition(tid, "done", evidence="report.md@2026-01-01")
```

## Layout

```
src/mailbox_guard/
  mailbox.py    file-based message mailbox and state machine
  roster.py     active / dormant / retired agent roster + aliases
  tasks.py      evidence-based task ledger
  health.py     heartbeat classification and layered health signals
  filelock.py   atomic file lock with stale fallback
  logrotate.py  size-based log rotation
  events.py     append-only JSONL event stream
  scheduler.py  periodic jobs, retry budget, backoff
docs/
  architecture.md     design notes and module responsibilities
  privacy-and-scope.md what was stripped before publication
examples/
  demo.py             minimal end-to-end walkthrough
```

## Requirements

- Python 3.10+ (standard library only; no third-party packages).

## License

Apache License 2.0. See [LICENSE](LICENSE).

## Status

Reference skeleton. The modules are deliberately small and readable; wire
them to your own storage root, agent channels and scheduling entry points.

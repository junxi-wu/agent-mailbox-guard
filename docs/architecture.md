# Architecture Notes

## 1. Overview

The system is a set of cooperating agents supervised by a coordinator.
Communication is asynchronous and mediated by a file mailbox; work items are
tracked in a ledger; a watchdog layer observes heartbeats and produces alerts.

```
                ┌──────────────┐
                │  Supervisor  │  routes, aggregates, escalates
                └──────┬───────┘
                       │ mailbox messages
        ┌─────────────┼─────────────┐
        ▼             ▼               ▼
   ┌─────────┐  ┌─────────┐   ┌─────────┐
   │ worker A│  │ worker B│   │ worker C│  autonomous agents
   └─────────┘  └─────────┘   └─────────┘
        │             │               │
        └───────┬──────┴───────┬───────┘
                ▼             ▼
         ┌──────────┐  ┌──────────┐
         │ mailbox  │  │  ledger   │  persisted on disk
         └──────────┘  └──────────┘
                ▲
         ┌──────┴──────┐
         │  watchdog   │  roster, heartbeats, health, events
         └──────────────┘
```

All storage roots are injected by the caller; the package does not assume a
fixed directory layout.

## 2. Mailbox model

### 2.1 Envelope

Each message carries:

| Field | Purpose |
|---|---|
| `id` | stable message identifier |
| `frm` / `to` | sender and recipient canonical names |
| `priority` | `P0` / `P1` / `P2`, drives collection order |
| `mtype` | message category (report, request, alert, …) |
| `title` / `body` | content |
| `need_ack` | whether a reply / completion is expected |
| `thread` | conversation chain id; replies reuse the parent thread |
| `reply_to` | parent message id |
| `trace_id` | joins messages, tasks and alerts in one trace |
| `attempts` | delivery attempts |

### 2.2 State machine

```
new ──claim──▶ doing ──done──▶ done
 │              │
 └──deadletter──┴──deadletter──▶ deadletter
```

* `new` — posted, not yet claimed.
* `doing` — claimed and being handled.
* `done` — completed.
* `deadletter` — retry budget exhausted or unprocessable; kept for replay.

State changes move the file, so a crash leaves the message in its last
committed state rather than a half-written record.

### 2.3 Collection rules

Only files with a valid `id` and `to` are treated as messages. Helper checklists
or banners written into the mailbox folder without an envelope header are
ignored, so they do not inflate the pending count.

### 2.4 Back-pressure and threading

A production deployment can extend collection with per-recipient depth limits
and oldest-age warnings. The `thread` field lets a chain of forwards and
replies stay grouped instead of appearing as unrelated messages.

## 3. Roster and identity

Agents are registered in a roster with one of three states:

* `active` — eligible for heartbeat alerts and new work.
* `dormant` — present but not scheduled.
* `retired` — archived; stale heartbeats must not be read as a hang.

Aliases converge to the canonical roster name before routing. This keeps
addresses stable across renames and avoids duplicate entries for the same
agent.

## 4. Task ledger

### 4.1 Registration contract

A task cannot be registered without:

* `title` — what is being done;
* `owner` — accountable agent;
* `done_by` — a checkable completion criterion.

### 4.2 States and guards

| State | Guard |
|---|---|
| `todo` | registered, not started |
| `doing` | in progress |
| `blocked` | must record what it waits on (`blocker`) |
| `done` | must carry `evidence` (artifact pointer or reading) |
| `cancelled` | withdrawn by the requester |
| `failed` | retry budget exhausted; records reason and keeps a snapshot for replay |

Terminal states (`done`, `cancelled`, `failed`) are excluded from the active
work list. Every transition is appended to the task history.

## 5. Health model

### 5.1 Heartbeat age

Age in minutes maps to a coarse status:

| Age | Status |
|---|---|
| < 30 min | `online` |
| 30–60 min | `stale` |
| 60–180 min | `quiet` |
| ≥ 180 min | `offline` |

Thresholds are constants and can be tuned per agent.

### 5.2 Layered signals

A heartbeat alone cannot distinguish a busy task from a dead one. Health is
read from three signals:

1. **process** — the OS process still exists.
2. **channel** — the reachable channel answers a probe.
3. **progress** — there is recent evidence of work (message, log write,
   artifact mtime).

Verdict:

* process down → `CRIT`
* channel down or no progress → `WARN`
* all three present → `INFO`

Alerts carry a title, an optional evidence note and a stable key for
deduplication.

## 6. Concurrency and locking

The lock is acquired with an atomic `O_CREAT | O_EXCL` create, removing the
check-then-create race. A lock older than `stale_seconds` is treated as crash
residue and reclaimed; if the file cannot be removed it is treated as held,
never force-taken.

A production hardening step is a **fencing / epoch number** stored with the
lock, so a stalled holder whose lease was reclaimed cannot overwrite the new
holder's result.

## 7. Log rotation

Logs rotate by size: when the active file reaches the threshold, archives are
shifted `.1 → .2 → …`, the oldest beyond the keep count is deleted, and a
fresh file starts. Rotation failure degrades silently to appending; it never
blocks the running task.

## 8. Event stream and observability

An append-only JSONL records events with a shared `trace_id`. Recommended
fields: timestamp, endpoint, actor, action, result, latency, related message
id, related task id, trace id. Keeping events in one line-per-record format
makes them easy to filter, replay and feed into a dashboard later.

## 9. Scheduling and retry

A job has an interval, a retry budget and a backoff strategy:

* `constant` — fixed delay;
* `linear` — delay grows by a factor per attempt;
* `exponential` — delay doubles per attempt, capped at a maximum.

The scheduler is decoupled from the OS: an internal polling loop can drive
jobs, or an external scheduler can call `run_once` per entry. When the retry
budget is exhausted the job moves to `failed` rather than looping forever.

## 10. Role orchestration

The coordinator (supervisor) classifies incoming work, routes it to a
specialist, collects the result and decides whether to escalate. It does not
attempt the specialist's domain work itself. Escalation follows a defined
path: worker → supervisor → owner, with per-level timeouts and conditions.

Context is kept per role so the coordinator does not accumulate every
worker's transcript.

## 11. Design trade-offs and limits

* **File persistence** is simple and auditable but not a high-throughput
  broker; it suits a single host or small number of agents.
* **Standard library only** keeps the skeleton portable; heavier durability
  (SQLite lease, outbox, checkpoint resume) can be layered on where needed.
* **No built-in LLM calls**: this package handles coordination and state, not
  model invocation.
* **No authentication** in the skeleton; place any channel behind your own
  access control.

## 12. Patterns borrowed from the broader ecosystem

This skeleton distills ideas that are established in open-source agent and
workflow systems:

* **Actor mailbox** — private state, ordered message handling, message-only
  coordination.
* **Durable execution / checkpointing** — committed state survives a crash;
  long tasks can resume from their last step instead of rerunning wholesale.
* **Supervisor tree** — restart budget and backoff, escalation upward when
  the budget is spent.
* **Lease and fencing** — reclaim expired leases; guard against stale holders
  overwriting results.
* **Layered health** — process, channel and progress checked separately.
* **Structured tracing** — shared trace id across messages, tasks and alerts.

These are referenced as design influences; the implementation here is
original and dependency-free.

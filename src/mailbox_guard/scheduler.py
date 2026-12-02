"""Periodic job skeleton with retry budget and backoff.

This is intentionally decoupled from any OS scheduler: the same job can be
driven by a built-in polling loop here, or by external cron / scheduled-task
entries that invoke ``run_once``.

Backoff strategies:

* ``constant``   - fixed delay between attempts
* ``linear``     - delay grows by ``factor`` each attempt
* ``exponential``- delay doubles each attempt, capped at ``max_delay``
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Optional

CONSTANT = "constant"
LINEAR = "linear"
EXPONENTIAL = "exponential"


def backoff_delay(
    strategy: str,
    attempt: int,
    initial: float,
    factor: float = 1.0,
    max_delay: float = 300.0,
) -> float:
    if attempt <= 1:
        return min(initial, max_delay)
    if strategy == LINEAR:
        delay = initial + factor * (attempt - 1)
    elif strategy == EXPONENTIAL:
        delay = initial * (factor ** (attempt - 1))
    else:
        delay = initial
    return min(delay, max_delay)


@dataclass
class Job:
    name: str
    handler: Callable[[], None]
    interval: float
    max_attempts: int = 3
    backoff: str = CONSTANT
    backoff_initial: float = 5.0
    backoff_factor: float = 2.0
    attempts: int = 0
    last_ok: bool = False
    history: list[str] = field(default_factory=list)


class Scheduler:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}

    def add(self, job: Job) -> None:
        self._jobs[job.name] = job

    def run_once(self, name: str) -> bool:
        """Run one job once. Returns True on success, False on failure."""
        job = self._jobs[name]
        try:
            job.handler()
            job.attempts = 0
            job.last_ok = True
            job.history.append("ok")
            return True
        except Exception as exc:  # noqa: BLE001 - record and budget retries
            job.attempts += 1
            job.last_ok = False
            job.history.append(f"error: {exc}")
            return False

    def retry_delay(self, job: Job) -> float:
        return backoff_delay(
            job.backoff,
            job.attempts,
            job.backoff_initial,
            job.backoff_factor,
        )

    def exhausted(self, job: Job) -> bool:
        return job.attempts >= job.max_attempts

    def run_forever(self, sleep: Callable[[float], None] = time.sleep) -> None:
        """Simple polling loop. External schedulers can replace this."""
        while True:
            for job in self._jobs.values():
                if not job.last_ok or job.attempts == 0:
                    self.run_once(job.name)
                delay = self.retry_delay(job) if not job.last_ok else job.interval
                sleep(delay)

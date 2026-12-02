"""Atomic file lock with stale-age fallback.

The lock is acquired with ``os.open(O_CREAT | O_EXCL | O_WRONLY)`` so the
"check existence" and "create" steps are a single atomic operation. A stale
lock left behind by a crashed process is reclaimed once it is older than
``stale_seconds``; if the lock file cannot be removed it is treated as held
rather than forcefully taken.

The lock itself never raises into the caller's critical section: lock
failure degrades to "treat as free" so a broken lock cannot block the main
flow.

This module uses only the standard library.
"""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Tuple


def acquire(path: str | Path, stale_seconds: float) -> Tuple[bool, float]:
    """Try to acquire the lock.

    Returns ``(held, age_seconds)``. ``held`` is ``True`` when this caller
    owns the lock; ``age_seconds`` is the lock's age (0 when freshly
    created).
    """
    p = Path(path)
    try:
        if p.exists():
            age = time.time() - p.stat().st_mtime
            if age < stale_seconds:
                return False, age
            # Stale residue: remove and recreate. If removal fails (held by
            # another process), treat as occupied and do not force-take.
            try:
                p.unlink()
            except OSError:
                return False, stale_seconds
        try:
            fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, str(os.getpid()).encode("utf-8"))
            finally:
                os.close(fd)
            return True, 0.0
        except FileExistsError:
            age = time.time() - p.stat().st_mtime if p.exists() else 0.0
            return False, age
    except Exception:
        # Locking failure must not abort the consumer.
        return True, 0.0


def release(path: str | Path) -> None:
    """Release the lock; missing or failing removal is ignored."""
    try:
        Path(path).unlink(missing_ok=True)
    except Exception:
        pass

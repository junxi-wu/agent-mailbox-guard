"""Size-based log rotation, standard library only.

When the active log reaches ``max_bytes`` the previous files are shifted
``.1 -> .2 -> ...`` and the oldest beyond ``keep`` is deleted. Rotation
failure degrades silently to appending to the current file; it never
blocks the running task.
"""
from __future__ import annotations

from pathlib import Path

DEFAULT_MAX_BYTES = 512 * 1024
DEFAULT_KEEP = 2


def rotate_if_needed(
    path: str | Path,
    max_bytes: int = DEFAULT_MAX_BYTES,
    keep: int = DEFAULT_KEEP,
) -> None:
    """Rotate ``path`` in place if it has reached ``max_bytes``.

    The parent directory is expected to exist; this function does not create
    it. Any exception during rotation is swallowed so the main flow survives.
    """
    try:
        p = Path(path)
        if not p.exists() or p.stat().st_size < max_bytes:
            return

        stem = p.name
        # Push the oldest archive forward first, freeing up ".1".
        for i in range(keep, 0, -1):
            src = p.with_name(f"{stem}.{i}")
            dst = p.with_name(f"{stem}.{i + 1}")
            if src.exists():
                if dst.exists():
                    dst.unlink()
                src.rename(dst)

        overflow = p.with_name(f"{stem}.{keep + 1}")
        if overflow.exists():
            overflow.unlink()

        old = p.with_name(f"{stem}.1")
        if old.exists():
            old.unlink()
        p.rename(old)
    except Exception:
        # Race, lock, or permission issues: keep appending to the current log.
        return

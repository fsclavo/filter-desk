"""Atomic text-file writes with a single backup copy.

Project files are the only copy of a user's work, so a failed write must never
truncate the previous file.  The helper writes a temporary file in the target
directory, fsyncs it, copies the previous content to ``<name>.bak`` and then
atomically replaces the target.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path


def atomic_write_text(
    path: Path | str,
    text: str,
    *,
    backup: bool = True,
) -> Path:
    """Write ``text`` to ``path`` atomically, keeping one previous copy.

    The temporary file lives in the destination directory so ``os.replace`` is
    atomic on the same filesystem.  When ``backup`` is true and the target
    already exists, its previous content is copied to ``<name>.bak`` before the
    replacement.  Existing permissions are preserved; a brand-new file keeps
    the temporary file's owner-only mode.
    """
    target = Path(path)
    directory = target.parent
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=directory,
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temp_path = Path(handle.name)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())

        assert temp_path is not None
        if target.exists():
            if backup:
                shutil.copy2(target, target.with_name(target.name + ".bak"))
            shutil.copymode(target, temp_path)

        os.replace(temp_path, target)
        temp_path = None
        _fsync_directory(directory)
    except BaseException:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        raise
    return target


def _fsync_directory(directory: Path) -> None:
    """Best-effort directory fsync so the rename survives a power loss."""
    if os.name != "posix":
        return
    try:
        fd = os.open(directory, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


__all__ = ["atomic_write_text"]

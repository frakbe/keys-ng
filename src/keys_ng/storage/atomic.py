from __future__ import annotations

from pathlib import Path
import os
import secrets


def atomic_write_bytes(path: Path, data: bytes, mode: int = 0o600) -> None:
    """Atomically replace ``path`` with ``data``.

    The temporary file is created with ``O_EXCL`` and ``mode`` (``0600`` by
    default), flushed and fsynced before ``os.replace``; on POSIX the parent
    directory is fsynced as well.  Callers decide what the bytes are: vault
    storage only ever passes ciphertext or non-secret configuration.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    fd = os.open(tmp, flags, mode)
    try:
        with os.fdopen(fd, "wb", closefd=True) as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
        if os.name != "nt":
            dir_fd = os.open(path.parent, os.O_DIRECTORY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def atomic_write_ciphertext(path: Path, data: bytes) -> None:
    """Atomically replace a ciphertext file. The temporary file contains ciphertext only."""
    atomic_write_bytes(path, data, 0o600)


def write_private_file(path: Path, data: bytes) -> None:
    """Create or truncate a file that is private from its first byte on POSIX.

    Used for explicit plaintext exports: the file is opened with mode ``0600``
    (and re-chmodded when it already existed) *before* any byte is written, so
    there is no window in which another local account can read it.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    fd = os.open(path, flags, 0o600)
    try:
        if os.name != "nt":
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb", closefd=False) as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    finally:
        os.close(fd)


def remove_stale_ciphertext_temps(directory: Path) -> int:
    """Remove abandoned atomic-write temp files. They contain ciphertext only."""
    if not directory.exists():
        return 0
    removed = 0
    for path in directory.glob(".*.*.tmp"):
        try:
            path.unlink()
            removed += 1
        except OSError:
            pass
    return removed

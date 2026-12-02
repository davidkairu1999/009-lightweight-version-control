"""Bounded reads, safe roots, and publication inside owned metadata only."""

import hashlib
import json
import os
import re
import stat
import tempfile
from pathlib import Path

HASH = re.compile(r"[0-9a-f]{64}")
FORMAT = b"mini-vcs format 1\n"


class VCSError(Exception):
    """An expected repository validation or operation error."""


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: object) -> bytes:
    return (
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")


def check_id(value: object) -> str:
    if not isinstance(value, str) or HASH.fullmatch(value) is None:
        raise VCSError(
            "Commit and object IDs must contain 64 lowercase hex characters."
        )
    return value


def check_directory(path: Path) -> None:
    """Inspect lexical components instead of resolving symlinks away."""
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current /= part
        info = current.lstat()
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
            raise VCSError(
                "Unsafe directory: every component must be a real directory."
            )


def scratch_root(value: Path) -> Path:
    path = Path(value)
    if ".." in path.parts:
        raise VCSError("Parent traversal is not accepted in the scratch root.")
    path = path.absolute()
    check_directory(path)
    if path == Path(path.anchor) or path == Path.home().resolve():
        raise VCSError(
            "Use an existing scratch directory, never home or filesystem root."
        )
    if (path / ".git").exists() or (path / ".git").is_symlink():
        raise VCSError(
            "Actual Git repositories are refused; use a separate scratch directory."
        )
    return path


def read_regular(path: Path, maximum: int) -> bytes:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise VCSError("Unsafe file: expected a regular file with exactly one link.")
    if info.st_size > maximum:
        raise VCSError("File exceeds the configured size limit.")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if (info.st_dev, info.st_ino) != (opened.st_dev, opened.st_ino):
            raise VCSError("File changed during inspection.")
        if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1:
            raise VCSError("Unsafe open file.")
        data = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    if len(data) > maximum:
        raise VCSError("File exceeds the configured size limit.")
    if (info.st_size, info.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise VCSError("File changed while reading; retry with a stable working tree.")
    return data


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def parse_canonical(data: bytes) -> dict:
    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
        if not isinstance(value, dict) or canonical(value) != data:
            raise ValueError("not canonical")
        return value
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise VCSError("Corrupt metadata: expected a canonical JSON object.") from exc


def publish_immutable(path: Path, data: bytes) -> None:
    """Publish a flushed completed file without replacing any existing destination."""
    if path.exists() or path.is_symlink():
        if read_regular(path, len(data)) != data:
            raise VCSError("Corrupt immutable object: existing content differs.")
        return
    fd, name = tempfile.mkstemp(prefix=".write-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        # No fallback to an overwriting rename when link publication is unsupported.
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def replace_head(path: Path, previous: bytes, data: bytes) -> None:
    """Only HEAD is replaceable; compare its expected state before publication."""
    if read_regular(path, 65) != previous:
        raise VCSError("HEAD changed; concurrent writers are not supported.")
    fd, name = tempfile.mkstemp(prefix=".head-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if read_regular(path, 65) != previous:
            raise VCSError("HEAD changed; concurrent writers are not supported.")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)

"""Read-only, bounded traversal of explicit synthetic working trees."""

import os
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .storage import VCSError, read_regular, scratch_root

GENERATED = frozenset({"__pycache__", "node_modules", "venv", "env", "dist", "build"})


@dataclass(frozen=True)
class Limits:
    max_depth: int = 16
    max_files: int = 500
    max_file_bytes: int = 2 * 1024 * 1024
    max_total_bytes: int = 20 * 1024 * 1024
    max_entries: int = 5000


def valid_name(value: object) -> str:
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 250
        or not value.isprintable()
    ):
        raise VCSError("Tracked paths must contain 1–250 printable characters.")
    path = PurePosixPath(value)
    if (
        not path.parts
        or path.is_absolute()
        or str(path) != value
        or "\\" in value
        or any(
            part in {".", ".."} or part.startswith(".") or part in GENERATED
            for part in path.parts
        )
    ):
        raise VCSError("Unsafe or excluded path in snapshot.")
    return value


def snapshot(root: Path, limits: Limits = Limits()) -> dict[str, bytes]:
    root = scratch_root(root)
    files = {}
    total = 0
    visited = 0

    def walk(directory: Path, depth: int) -> None:
        nonlocal total, visited
        if depth > limits.max_depth:
            raise VCSError("Working tree exceeds the traversal depth limit.")
        entries = []
        with os.scandir(directory) as listing:
            for entry in listing:
                visited += 1
                if visited > limits.max_entries:
                    raise VCSError("Working tree exceeds the directory-entry limit.")
                if entry.name == ".git":
                    raise VCSError(
                        "Nested Git repository refused; "
                        ".git is never inspected or modified."
                    )
                if entry.name.startswith(".") or entry.name in GENERATED:
                    continue
                entries.append(entry)
        for entry in sorted(entries, key=lambda item: item.name):
            info = entry.stat(follow_symlinks=False)
            path = Path(entry.path)
            if stat.S_ISDIR(info.st_mode):
                walk(path, depth + 1)
            elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                name = valid_name(path.relative_to(root).as_posix())
                if len(files) >= limits.max_files:
                    raise VCSError("Working tree exceeds the file-count limit.")
                if info.st_size + total > limits.max_total_bytes:
                    raise VCSError(
                        "Working tree exceeds the aggregate snapshot-size limit."
                    )
                content = read_regular(path, limits.max_file_bytes)
                total += len(content)
                if total > limits.max_total_bytes:
                    raise VCSError(
                        "Working tree exceeds the aggregate snapshot-size limit."
                    )
                files[name] = content
            # Links, sockets, FIFOs, devices, and multiply-linked files are skipped.

    walk(root, 0)
    return dict(sorted(files.items()))

"""Commit manifests, content objects, HEAD, and validated linear history."""

import re
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from .storage import (
    FORMAT,
    VCSError,
    canonical,
    check_directory,
    check_id,
    digest,
    parse_canonical,
    publish_immutable,
    read_regular,
    replace_head,
    scratch_root,
)
from .worktree import Limits, snapshot, valid_name

MAX_HISTORY = 1000
MAX_MANIFEST_BYTES = 512 * 1024
DEFAULT_LIMITS = Limits()


def utc_now() -> datetime:
    return datetime.now(UTC)


def message_text(value: object) -> str:
    if (
        not isinstance(value, str)
        or not 1 <= len(value.strip()) <= 500
        or not value.isprintable()
    ):
        raise VCSError("Commit message must contain 1–500 printable characters.")
    return value.strip()


def timestamp_text(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z", value
    ):
        raise VCSError("Commit timestamp must be a UTC datetime with microseconds.")
    try:
        datetime.fromisoformat(value)
    except ValueError as exc:
        raise VCSError("Invalid commit calendar date or time.") from exc
    return value


def file_manifest(files: dict[str, bytes]) -> dict:
    return {
        name: {"sha256": digest(data), "size": len(data)}
        for name, data in files.items()
    }


class Repository:
    def __init__(
        self,
        root: Path,
        *,
        clock: Callable[[], datetime] = utc_now,
        limits: Limits = DEFAULT_LIMITS,
    ):
        self.root = scratch_root(root)
        self.metadata = self.root / ".mini-vcs"
        self.clock = clock
        self.limits = limits

    def init(self) -> None:
        snapshot(self.root, self.limits)
        if self.metadata.exists() or self.metadata.is_symlink():
            raise VCSError(
                "Metadata already exists; initialization never overwrites it."
            )
        self.metadata.mkdir(mode=0o700)
        (self.metadata / "objects").mkdir(mode=0o700)
        (self.metadata / "commits").mkdir(mode=0o700)
        publish_immutable(self.metadata / "format", FORMAT)
        publish_immutable(self.metadata / "HEAD", b"")

    def _head(self) -> str | None:
        scratch_root(self.root)
        for path in (
            self.metadata,
            self.metadata / "objects",
            self.metadata / "commits",
        ):
            check_directory(path)
        if read_regular(self.metadata / "format", len(FORMAT)) != FORMAT:
            raise VCSError("Unrecognized mini-vcs metadata format.")
        raw = read_regular(self.metadata / "HEAD", 65)
        if raw == b"":
            return None
        try:
            value = raw.decode("ascii")
        except UnicodeError as exc:
            raise VCSError("Corrupt HEAD reference.") from exc
        if not value.endswith("\n"):
            raise VCSError("Corrupt HEAD reference.")
        return check_id(value[:-1])

    def _read_commit(
        self, commit_id: str, verified_objects: set[tuple[str, int]]
    ) -> dict:
        check_id(commit_id)
        raw = read_regular(self.metadata / "commits" / commit_id, MAX_MANIFEST_BYTES)
        if digest(raw) != commit_id:
            raise VCSError("Corrupt commit: content hash mismatch.")
        value = parse_canonical(raw)
        if (
            set(value) != {"version", "parent", "timestamp", "message", "files"}
            or type(value["version"]) is not int
            or value["version"] != 1
        ):
            raise VCSError("Invalid commit manifest fields or version.")
        if value["parent"] is not None:
            check_id(value["parent"])
        timestamp_text(value["timestamp"])
        if message_text(value["message"]) != value["message"]:
            raise VCSError("Commit message is not normalized.")
        files = value["files"]
        if not isinstance(files, dict) or len(files) > self.limits.max_files:
            raise VCSError("Invalid snapshot file list.")
        names = set(files)
        for name in names:
            valid_name(name)
            if any(
                parent.as_posix() in names
                for parent in Path(name).parents
                if parent != Path(".")
            ):
                raise VCSError("Conflicting file and directory paths in snapshot.")
        total = 0
        for name, entry in files.items():
            valid_name(name)
            if len(Path(name).parts) - 1 > self.limits.max_depth:
                raise VCSError("Snapshot path exceeds depth limit.")
            if not isinstance(entry, dict) or set(entry) != {"sha256", "size"}:
                raise VCSError("Invalid file manifest entry.")
            object_id = check_id(entry["sha256"])
            size = entry["size"]
            if type(size) is not int or not 0 <= size <= self.limits.max_file_bytes:
                raise VCSError("Invalid snapshot file size.")
            total += size
            if total > self.limits.max_total_bytes:
                raise VCSError("Snapshot exceeds aggregate size limit.")
            if (object_id, size) not in verified_objects:
                content = read_regular(
                    self.metadata / "objects" / object_id, self.limits.max_file_bytes
                )
                if len(content) != size or digest(content) != object_id:
                    raise VCSError("Corrupt content object: size or hash mismatch.")
                verified_objects.add((object_id, size))
        return value

    def history(self, start: str | None = None) -> list[dict]:
        head = self._head()
        current = check_id(start) if start is not None else head
        seen = set()
        verified_objects = set()
        result = []
        while current is not None:
            if current in seen:
                raise VCSError("Cyclic commit history refused.")
            if len(seen) >= MAX_HISTORY:
                raise VCSError("History exceeds the supported commit-count limit.")
            seen.add(current)
            value = self._read_commit(current, verified_objects)
            result.append({"id": current, **value})
            current = value["parent"]
        return result

    def status(self) -> dict[str, list[str]]:
        history = self.history()
        before = history[0]["files"] if history else {}
        after = file_manifest(snapshot(self.root, self.limits))
        return {
            "added": sorted(after.keys() - before.keys()),
            "modified": sorted(
                name
                for name in after.keys() & before.keys()
                if after[name] != before[name]
            ),
            "deleted": sorted(before.keys() - after.keys()),
        }

    def commit(self, message: str) -> str:
        message = message_text(message)
        history = self.history()
        if len(history) >= MAX_HISTORY:
            raise VCSError("History reached the supported commit-count limit.")
        parent = history[0]["id"] if history else None
        files = snapshot(self.root, self.limits)
        manifest = file_manifest(files)
        if history and manifest == history[0]["files"]:
            raise VCSError("No changes to commit.")
        now = self.clock()
        if now.tzinfo is None or now.utcoffset().total_seconds() != 0:
            raise VCSError("Commit clock must return a timezone-aware UTC datetime.")
        value = {
            "version": 1,
            "parent": parent,
            "timestamp": now.isoformat(timespec="microseconds").replace("+00:00", "Z"),
            "message": message,
            "files": manifest,
        }
        timestamp_text(value["timestamp"])
        raw = canonical(value)
        if len(raw) > MAX_MANIFEST_BYTES:
            raise VCSError("Commit manifest exceeds the size limit.")
        for name, content in files.items():
            publish_immutable(
                self.metadata / "objects" / manifest[name]["sha256"], content
            )
        commit_id = digest(raw)
        publish_immutable(self.metadata / "commits" / commit_id, raw)
        replace_head(
            self.metadata / "HEAD",
            (parent + "\n").encode() if parent else b"",
            (commit_id + "\n").encode(),
        )
        return commit_id

    def show(self, commit_id: str) -> dict:
        return self.history(commit_id)[0]

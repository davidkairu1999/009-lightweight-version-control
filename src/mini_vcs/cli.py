"""Explicit-root CLI; every operation preserves working files."""

import argparse
import sys
from pathlib import Path

from . import __version__
from .repository import Repository
from .storage import VCSError


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        prog="mini-vcs", description="Educational local content-addressed snapshots."
    )
    result.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    result.add_argument(
        "--root",
        type=Path,
        required=True,
        help="Explicit existing synthetic scratch directory",
    )
    commands = result.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Initialize owned metadata without overwriting")
    commands.add_parser("status", help="List added, modified and deleted files")
    command = commands.add_parser("commit", help="Create an immutable full snapshot")
    command.add_argument("-m", "--message", required=True)
    commands.add_parser("log", help="Display validated history, newest first")
    command = commands.add_parser(
        "show", help="Display a validated commit and filenames"
    )
    command.add_argument("commit_id", help="Full 64-character commit ID")
    return result


def describe(commit: dict, *, include_files: bool = False) -> list[str]:
    lines = [
        f"commit {commit['id']}",
        f"Parent: {commit['parent'] or '(none)'}",
        f"UTC: {commit['timestamp']}",
        f"Message: {commit['message']}",
    ]
    if include_files:
        lines.append(f"Files: {len(commit['files'])}")
        lines.extend(
            f"  {name} ({entry['size']} bytes; {entry['sha256']})"
            for name, entry in sorted(commit["files"].items())
        )
    return lines


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    try:
        repository = Repository(args.root)
        if args.command == "init":
            repository.init()
            output = "Initialized .mini-vcs format 1; working files unchanged."
        elif args.command == "status":
            changes = repository.status()
            rows = [
                f"{kind}: {name}" for kind, paths in changes.items() for name in paths
            ]
            output = "\n".join(rows) if rows else "Working tree clean."
        elif args.command == "commit":
            output = f"Created commit {repository.commit(args.message)}"
        elif args.command == "log":
            history = repository.history()
            output = (
                "\n\n".join("\n".join(describe(commit)) for commit in history)
                if history
                else "No commits yet."
            )
        else:
            output = "\n".join(
                describe(repository.show(args.commit_id), include_files=True)
            )
        print(output)
        return 0
    except VCSError as exc:
        print(f"mini-vcs: {exc}", file=sys.stderr)
    except OSError:
        print(
            "mini-vcs: Filesystem operation failed; "
            "check permissions, metadata and path existence.",
            file=sys.stderr,
        )
    return 1

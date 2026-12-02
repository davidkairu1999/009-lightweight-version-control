"""Capture actual installed entry points against a newly created synthetic tree."""

import argparse
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path


def demonstrate(workspace: Path) -> str:
    workspace = workspace.resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix="demo-tree-", dir=workspace))
    (scratch / "notes.txt").write_text("Synthetic first note\n")
    (scratch / "copy.txt").write_text("Synthetic first note\n")
    console = Path(sys.executable).parent / "mini-vcs"
    environment = {
        key: value
        for key, value in os.environ.items()
        if key not in {"PYTHONPATH", "PYTHONHOME"}
    }
    transcript = [
        "PROJECT 009 — ACTUAL INSTALLED CLI / SYNTHETIC SCRATCH DEMONSTRATION",
        "Only newly created synthetic files are used. "
        "No real Git repository is modified.",
        "Commit IDs and UTC timestamps below are captured from this run.",
        "",
    ]

    def run(args: list[str], *, module: bool = False) -> str:
        prefix = [sys.executable, "-I", "-m", "mini_vcs"] if module else [str(console)]
        result = subprocess.run(
            [*prefix, "--root", str(scratch), *args],
            capture_output=True,
            text=True,
            check=True,
            env=environment,
        )
        assert result.stderr == ""
        command = "python -I -m mini_vcs" if module else "mini-vcs"
        transcript.extend(
            [
                f"$ {command} --root <synthetic-scratch> {shlex.join(args)}",
                result.stdout.rstrip(),
                "",
            ]
        )
        return result.stdout

    original = {path.name: path.read_bytes() for path in scratch.iterdir()}
    run(["init"])
    run(["status"])
    first = run(["commit", "-m", "Synthetic initial snapshot"]).split()[-1]
    assert original == {
        path.name: path.read_bytes() for path in scratch.iterdir() if path.is_file()
    }
    assert len(list((scratch / ".mini-vcs" / "objects").iterdir())) == 1
    transcript.append("Verified: two filenames share one immutable content object.\n")
    (scratch / "notes.txt").write_text("Synthetic revised note\n")
    (scratch / "copy.txt").unlink()
    (scratch / "new.txt").write_text("Synthetic new file\n")
    status = run(["status"])
    assert (
        "added: new.txt" in status
        and "modified: notes.txt" in status
        and "deleted: copy.txt" in status
    )
    second = run(["commit", "-m", "Synthetic second snapshot"], module=True).split()[-1]
    log = run(["log"], module=True)
    assert first in log and second in log
    shown = run(["show", first])
    assert "copy.txt" in shown and "notes.txt" in shown and "new.txt" not in shown
    assert run(["status"]).strip() == "Working tree clean."
    assert (scratch / "notes.txt").read_text() == "Synthetic revised note\n"
    assert not (scratch / "copy.txt").exists()
    transcript.append(
        "PASS: both installed entry points; deduplication; "
        "added/modified/deleted status; two-commit history; "
        "historical manifest; working files preserved."
    )
    return "\n".join(transcript) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    transcript = demonstrate(args.workspace)
    if args.output:
        args.output.write_text(transcript)
    print(transcript, end="")

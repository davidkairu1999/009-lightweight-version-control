import subprocess
import sys
from pathlib import Path

import pytest

from mini_vcs.cli import main


def test_cli_end_to_end(root, capsys):
    prefix = ["--root", str(root)]
    assert main([*prefix, "init"]) == 0
    assert "Initialized" in capsys.readouterr().out
    assert main([*prefix, "log"]) == 0
    assert "No commits" in capsys.readouterr().out
    (root / "a.txt").write_text("fixture")
    assert main([*prefix, "status"]) == 0
    assert capsys.readouterr().out == "added: a.txt\n"
    assert main([*prefix, "commit", "-m", "Synthetic snapshot"]) == 0
    commit_id = capsys.readouterr().out.strip().split()[-1]
    assert len(commit_id) == 64
    assert main([*prefix, "status"]) == 0
    assert "clean" in capsys.readouterr().out
    assert main([*prefix, "show", commit_id]) == 0
    output = capsys.readouterr()
    assert "a.txt" in output.out and "Synthetic snapshot" in output.out
    assert output.err == ""
    assert main([*prefix, "log"]) == 0
    assert commit_id in capsys.readouterr().out


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["--root", "x"],
        ["--root", "x", "export"],
        ["--root", "x", "commit"],
        ["--root", "x", "show"],
    ],
)
def test_parser_failures(args):
    with pytest.raises(SystemExit) as error:
        main(args)
    assert error.value.code == 2


@pytest.mark.parametrize("args", [["--help"], ["--version"]])
def test_help_and_version(args):
    with pytest.raises(SystemExit) as error:
        main(args)
    assert error.value.code == 0


def test_expected_errors_use_stderr_only(root, capsys):
    assert main(["--root", str(root / "missing"), "status"]) == 1
    result = capsys.readouterr()
    assert result.out == "" and "Filesystem" in result.err
    assert main(["--root", str(root), "init"]) == 0
    capsys.readouterr()
    assert main(["--root", str(root), "show", "../bad"]) == 1
    result = capsys.readouterr()
    assert result.out == "" and "64 lowercase" in result.err


def test_installed_console_and_module(root):
    console = Path(sys.executable).parent / "mini-vcs"
    result = subprocess.run(
        [str(console), "--version"], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "mini-vcs 1.0.0"
    result = subprocess.run(
        [sys.executable, "-m", "mini_vcs", "--root", str(root), "init"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Initialized" in result.stdout and result.stderr == ""

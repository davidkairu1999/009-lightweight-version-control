"""Install a clean wheel, prove import isolation, and exercise real CLI commands."""

import os
import subprocess
import tempfile
import venv
from pathlib import Path

root = Path(__file__).resolve().parents[1]
qa = root / ".qa"
qa.mkdir(exist_ok=True)
wheels = list((root / "dist").glob("*.whl"))
assert len(wheels) == 1, "Expected exactly one built wheel"
environment = Path(tempfile.mkdtemp(prefix="wheel-env-", dir=qa))
venv.EnvBuilder(with_pip=True).create(environment)
python = environment / "bin" / "python"
outside = (
    Path(os.environ["RUNNER_TEMP"]) if os.environ.get("RUNNER_TEMP") else root.parent
)
assert not outside.resolve().is_relative_to(root)
subprocess.run(
    [str(python), "-I", "-m", "pip", "install", "--no-deps", str(wheels[0])],
    check=True,
    cwd=outside,
)
subprocess.run([str(python), "-I", "-m", "pip", "check"], check=True, cwd=outside)
subprocess.run(
    [
        str(python),
        "-I",
        "-c",
        "import sys,mini_vcs; from pathlib import Path; "
        "from importlib.metadata import requires; "
        "assert Path(mini_vcs.__file__).resolve().is_relative_to(Path(sys.prefix)); "
        "assert not requires('project100-mini-vcs'); "
        "print('PASS: isolated wheel import and zero runtime dependencies')",
    ],
    check=True,
    cwd=outside,
)
subprocess.run([str(python), "-I", "-m", "mini_vcs", "--help"], check=True, cwd=outside)
subprocess.run(
    [
        str(python),
        "-I",
        str(root / "scripts" / "demo.py"),
        "--workspace",
        str(qa),
        "--output",
        str(qa / "wheel-demo.txt"),
    ],
    check=True,
    cwd=outside,
)
print("PASS: clean wheel installed and exercised outside source checkout.")

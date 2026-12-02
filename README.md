# Project 009 — Lightweight Version Control

`mini-vcs` is an educational Python 3.12 CLI for immutable local snapshots of an
explicit scratch directory. It teaches SHA-256 content addressing, deduplication,
canonical commit manifests, parent histories and change detection. It has no
third-party runtime dependencies and does not implement the Git file format.

Implementation and release evidence belongs in [verification](docs/verification.md)
and the [project report](docs/project-report.md). Personal documentation review,
code walkthrough and independent practice remain **pending**. Implementation does
not mean learning completion.

## Installation

Use Python 3.12 and a project-local virtual environment:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation -e .
mini-vcs --help
python -m mini_vcs --version
```

Development tools are version pinned. Build and verify a clean wheel with:

```sh
python -m build --no-isolation
python scripts/verify_wheel.py
```

The verification script creates its environment and synthetic files under `.qa`,
uses an external working directory and isolated Python, and asserts the import
comes from the installed wheel. Normal installation of the resulting wheel needs
no runtime dependencies. The project targets macOS and Linux; exact verified
environments are recorded below. Hard-link publication support is required from
the local filesystem.

## Try a synthetic scratch tree

Use a directory you own containing only files intended for this exercise:

```sh
mkdir -p .qa/sandbox
printf 'First synthetic note\n' > .qa/sandbox/notes.txt
mini-vcs --root .qa/sandbox init
mini-vcs --root .qa/sandbox status
mini-vcs --root .qa/sandbox commit -m "Initial snapshot"
mini-vcs --root .qa/sandbox log
mini-vcs --root .qa/sandbox show COMMIT_ID
```

Replace `COMMIT_ID` with the full 64-character lowercase hash printed by commit
or log. Modify, add or remove your synthetic working files yourself, then run
status and commit again. The application never changes those working files.
Status lists added, modified and deleted paths in deterministic order. Log shows
newest commits first; show includes the message, UTC timestamp, parent, filenames,
sizes and content hashes. A repeated commit with no changes is rejected. An
initial empty snapshot is permitted.

Exit status **0** means success, **1** means a repository/filesystem failure, and
**2** means an argument-parser error. Errors go to stderr; reports go to stdout.
Help/version do not require a scratch directory. No JSON report mode is included
in this focused MVP.

## Storage and safety

```text
scratch/
├── your-working-files
└── .mini-vcs/
    ├── format            # exact version/ownership marker
    ├── HEAD              # empty, or one full commit ID
    ├── objects/<sha256>  # immutable file contents
    └── commits/<sha256>  # canonical JSON manifests
```

Initialization exclusively creates `.mini-vcs` and never adopts or overwrites an
existing namespace. Working contents are hashed; identical bytes share one
object even across filenames and commits. A manifest records every tracked path,
content hash, size, message, UTC timestamp and parent. Its canonical JSON bytes
determine the commit ID. Identical inputs, parent and timestamp produce the same
ID; different timestamps intentionally produce different commits.

Objects and manifests are flushed to temporary files inside the owned metadata
namespace and published with exclusive hard links. Existing objects must match
the expected bytes; there is no overwriting fallback. HEAD is atomically replaced
only after all referenced data is stored. A failed commit can leave unused
immutable objects or a manifest, but preserves the previous HEAD. No garbage
collection deletes those files.

Reads validate metadata versions, canonical form, hashes, sizes, safe filenames,
parents and bounded history. Missing objects, altered content, malformed records,
cycles and unsafe metadata links fail closed. Metadata files must be regular,
single-link files. Unknown extra files are left alone. Only owned temporary files
from the current operation are cleaned up.

The root must already exist and be a real directory. Home, filesystem root,
parent-traversal paths and symlinked root components are rejected. A `.git` entry
at the root or encountered within a traversed visible subtree causes refusal;
`.git` is never opened or changed. An ancestor's `.git` does not authorize writes
to it and does not prevent a separate scratch tree under `.qa` from being used.
Ignored subtrees are not inspected, including for nested `.git` entries.

Hidden entries (including `.mini-vcs`), symbolic links, special files, hardlinked
working files, and generated directories `__pycache__`, `node_modules`, `venv`,
`env`, `dist`, and `build` are skipped. Executable bits, empty directories and
other filesystem metadata are not tracked. Paths require 1–250 printable
characters and cannot name the root (`.`) or contain traversal or backslashes. Excluded files should
not be mistaken for backed-up files.

Default application limits:

| Limit | Value |
| --- | --- |
| Nested directory depth | 16 |
| Tracked files per snapshot | 500 |
| Entries encountered per traversal | 5,000 |
| Single file | 2 MiB |
| Aggregate snapshot content | 20 MiB |
| Commit manifest | 512 KiB |
| Linear history | 1,000 commits |
| Commit message | 1–500 printable characters |

These limits are fixed CLI policy; tests can inject smaller limits. Operations
validate reachable history and referenced objects, so cost grows with history.
Objects are deduplicated, but accumulated storage is not capped or collected.

This is a **single-operator** educational tool, not a transactional filesystem
snapshot or a security boundary against another process modifying paths during
an operation. Per-file change checks detect some races; files can still change
between reads. Atomic HEAD replacement is not a complete crash-durability
guarantee: parent directories are not fsynced. Stop other writers before using it.
Snapshots are plaintext and retain deleted-file contents in metadata. Use only
synthetic, nonsensitive data. It is not a backup service or a replacement for Git.

No checkout, reset, deletion, branching, merging, remote synchronization or
export command is implemented.

## Verification and learning

```sh
ruff check .
ruff format --check .
pytest --cov=mini_vcs --cov-branch --cov-report=term-missing --cov-report=json
python -m pip check
pip-audit --disable-pip --no-deps -r requirements-dev.txt
python -m build --no-isolation
python scripts/verify_wheel.py
```

Tests use synthetic filesystem trees and controlled failure injection. CI performs
the same quality and packaging checks without any external application-service
dependency. Dependency auditing consults a vulnerability database. Exact counts
and coverage are recorded in [verification.md](docs/verification.md).

The [actual terminal demo](docs/demo.txt) contains synthetic content only. Reproduce
it with `python scripts/demo.py --workspace .qa --output .qa/demo.txt`; it creates
a new scratch tree on every run. See [architecture.md](docs/architecture.md) and
[learning-guide.md](docs/learning-guide.md) for the code map and exercises.

The independent challenge is an **export** command that reconstructs a verified
snapshot only into a new destination directory. It remains unimplemented.

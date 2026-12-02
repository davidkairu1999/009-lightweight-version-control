# Verification — Project 009

Local checks ran on macOS arm64 with Python 3.12.2, with the final path-validation
regression run on 2026-12-02 (America/New_York). Tests use synthetic working trees,
real local filesystem
operations, fixed clocks and controlled failure injection. No private files or
actual Git repositories were snapshotted.

| Check | Actual result |
| --- | --- |
| `ruff check .` | Passed |
| `ruff format --check .` | Passed |
| `pytest --cov=mini_vcs --cov-branch --cov-report=term-missing --cov-report=json --cov-report=xml` | 99 passed, zero skips |
| Statement coverage | 341 / 352 = 96.875% |
| Branch coverage | 123 / 132 = 93.1818% |
| Combined coverage | 464 / 484 = 95.8678% |
| `python -m pip check` | No broken requirements |
| `pip-audit --disable-pip --no-deps -r requirements-dev.txt` | No known vulnerabilities found |
| `python -m build --no-isolation` | Source distribution and wheel built |
| `python scripts/verify_wheel.py` | Clean wheel, isolated import, zero runtime dependencies, console/module commands and synthetic end-to-end scenario passed |

The coverage report measures in-process execution. Real subprocess entry points
are exercised separately, so `__main__.py` is not credited by this measurement.
Other uncovered branches are defensive file-change checks and metadata-limit
guards. No arbitrary test-count or coverage target was used. Dependency versions
are pinned, not hash locked; the audit describes known database findings at check
time and is not a guarantee of vulnerability absence.

## Behaviors verified

- Exclusive initialization, empty initial snapshot, unchanged-commit rejection,
  content hashing, deduplication, canonical determinism and UTC timestamps.
- Added/modified/deleted status, parent history, historical metadata and filenames,
  and preservation of working-file bytes.
- Invalid messages/IDs, malformed HEAD, unsupported format, missing or altered
  objects, tampered manifests, unsafe paths and file/directory manifest conflicts.
  Direct path validation and a corrupted-manifest regression both reject `.`:
  a tracked file cannot name the scratch root itself.
- Real symlink, hardlink and FIFO cases; hidden/generated exclusions; bounded
  depth, entries, files, file size and aggregate snapshot bytes.
- Direct/nested encountered `.git` refusal without modifying Git data; explicit
  scratch roots remain usable under an ancestor repository.
- Failed object publication and HEAD replacement preserve the previous snapshot;
  only the operation's own temporary files are cleaned up.
- History capacity and cycle refusal. Cycle traversal is tested with an injected
  loader; this does not claim to construct a real cryptographic hash cycle.
- Parser/application exit codes, stderr errors, help/version, installed console
  and module behavior.

## Clean installation and actual demonstration

The wheel verification creates a fresh environment under `.qa`, installs only the
built wheel with `--no-deps`, and checks the imported module is inside that
environment. Python runs with `-I`; its working directory is the parent Project100
directory locally or `RUNNER_TEMP` in CI, both outside the source checkout.
All generated environments, synthetic trees and outputs remain under this
project's `.qa`. The external working directory is not modified.

[demo.txt](demo.txt) is actual captured installed-wheel output. Two files initially
share one object; a second snapshot demonstrates all three change categories;
log and show verify parent history and the original filenames. The script checks
working bytes remain as supplied by the fixture. Only synthetic contents appear.
UTC timestamps in the transcript correspond to execution, not fabricated evidence.

Reproduce with:

```sh
python scripts/demo.py --workspace .qa --output .qa/demo.txt
```

Each run creates a new synthetic scratch tree. There are no external network
requests in the application, tests or demonstration. Dependency installation and
auditing are separate network-enabled development steps.

## Publication handoff

The application is locally verified. The batch release controller records the
exact public commit, matching GitHub Actions run and shared portfolio/index
synchronization in [project-report.md](project-report.md) after verifying them.
Until then, no remote release or deployment success is claimed. Personal review,
walkthrough and independent practice remain pending.

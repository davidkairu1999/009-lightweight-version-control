# Project 009/100 — Lightweight Version Control

Prepared for the 2026-12-01 (America/New_York) implementation batch and future
Google Docs/résumé evidence synchronization. This file has not been uploaded to
another document service.

## Current mission status

**PARTIAL — local implementation and verification passed; publication and shared
integration are pending the batch release controller.** Do not mark the project
Implemented until public publication and the matching CI run are verified.
Documentation review, personal walkthrough and independent change remain pending;
the project is not Completed.

Intended authorized repository:
[davidkairu1999/009-lightweight-version-control](https://github.com/davidkairu1999/009-lightweight-version-control).
Final published SHA and matching workflow URL must be added after verification.
Portfolio deployment and master-index synchronization are batch-level follow-ups.

## Implemented features

An installable Python 3.12 package provides `mini-vcs` and `python -m mini_vcs`
entry points. Explicit existing scratch roots support init, status, commit, log
and show. Full snapshots use SHA-256 content objects, deduplication, deterministic
canonical manifests, messages, UTC timestamps, parent IDs and HEAD. Status
detects added, modified and deleted files; log validates linear history; show
lists commit metadata and tracked filenames.

The application never changes working files. Only its owned `.mini-vcs` metadata
is written. Objects and manifests use exclusive hard-link publication; HEAD is
atomically replaced last. Invalid metadata, missing content, hash mismatches,
path conflicts and cyclic/overlong histories fail closed. Direct/encountered
nested Git repositories, home, filesystem root and symlink roots are refused.
Ignored hidden/generated subtrees are not inspected. Traversal and snapshot sizes
are bounded. No destructive restore, reset, deletion, branching, merge, remote
synchronization or export command was implemented.

## Architecture and actual evidence

Modules separate argument handling, bounded traversal, safe storage primitives
and repository orchestration. Clock/limit injection and controlled storage
failures make deterministic behavior and preservation testable. There are zero
runtime dependencies.

99 tests passed with no skips. Statement coverage was 341/352 (96.875%); branch
coverage 123/132 (93.1818%); combined coverage 464/484 (95.8678%). Ruff lint and
format checks, dependency consistency, known-vulnerability auditing, source/wheel
builds and clean installed-wheel verification passed. The wheel is exercised from
outside the source checkout with isolated Python and an asserted import origin.

[verification.md](verification.md) records exact commands and limitations.
[demo.txt](demo.txt) contains the actual installed-wheel synthetic demonstration,
including both entry points, deduplication, changed status and validated history.
[architecture.md](architecture.md) explains design choices and boundaries.
[learning-guide.md](learning-guide.md) provides source reading, prediction,
debugging and interview exercises.

## Independent challenge and learning gates

Reserve `mini-vcs --root DIRECTORY export COMMIT_ID --to NEW_DIRECTORY` for the
learner. It must validate commit paths/hashes and reconstruct bytes only into a
newly created destination without overwriting any existing files. Focused tests
must preserve current behavior. This feature was not implemented.

- documentationReviewed: false / pending
- personalWalkthrough: false / pending
- independentChange: false / pending

## Draft résumé evidence

Built a Python snapshot CLI using SHA-256 content addressing, deduplicated
immutable objects, canonical commit histories and atomic HEAD publication;
verified 99 synthetic tests, 96.875% statement coverage and 93.1818% branch coverage
with clean-wheel installation checks.

This describes measured implementation evidence, not independently demonstrated
personal mastery. Add publication evidence only after release verification.

## Limitations and safeguards

Single operator and a stable trusted working tree are required. Reads are not a
transactional filesystem snapshot; checks do not defeat an adversary racing path
changes. Parent directories are not fsynced, so atomic publication is not a full
power-loss durability guarantee. Hard-link publication must be supported; there
is no overwriting fallback. Failed commits can retain unreachable objects.
History verification costs and total retained disk usage grow over time. Hidden,
generated, linked/special files, permissions and empty directories are not tracked.
Snapshots are plaintext, including old deleted-file contents. This is not a
backup service, security sandbox, Git-compatible repository or production VCS.

All development and demonstrations used newly created synthetic trees under
Project 009. No Projects 001–005, ancestor Git metadata, global identity,
authentication, profile repository or unrelated project was modified by this
implementation subtask. Shared publication is serialized by the batch controller.

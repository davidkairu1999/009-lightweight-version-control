# Architecture — local content-addressed snapshots

The application reads a selected scratch tree and writes only its owned
`.mini-vcs` metadata. It has four focused modules:

| Module | Responsibility |
| --- | --- |
| `cli.py` | Explicit arguments, readable output and exit codes |
| `worktree.py` | Bounded read-only traversal and tracked-path policy |
| `storage.py` | Safe paths, bounded reads, SHA-256, canonical JSON, publication |
| `repository.py` | Snapshot comparison, manifests, history and HEAD |

## Content addressing and deduplication

A content object is the original file's bytes. Its filename is their SHA-256
digest. Hashes are identifiers and integrity checks, not encryption. Equal bytes
at two paths produce the same ID and need only one stored object. Changed bytes
produce a different object; old data remains available to earlier commits.

This arrangement separates a file's name from its contents. A manifest connects
a relative path to an object ID and byte count. It records the complete snapshot,
not a patch. Renames therefore appear as one deletion and one addition in status,
while equal contents can still reuse the same object.

## Canonical manifests

Each commit manifest contains exactly `version`, `parent`, `timestamp`, `message`
and `files`. Serialization uses sorted JSON keys, compact separators, UTF-8 and
one trailing newline. This removes dictionary insertion order and whitespace as
accidental sources of different IDs. The hash covers the entire serialized
manifest, including its parent and timestamp.

Determinism means that *the same full inputs* produce the same ID. Two commits
with the same files but different times or parents do not have identical inputs.
An injected UTC clock makes this distinction directly testable.

Parsing validates both JSON syntax and the schema, then checks that serialization
exactly reproduces the stored bytes. Duplicate keys, unknown fields, unsafe paths,
invalid sizes or timestamps, root-path (`.`) entries, inconsistent file/directory paths and incorrect
versions are rejected. File content is read again and compared with its expected
length and digest before a snapshot is trusted.

## Commit publication order

1. Validate the owned namespace, HEAD, history and referenced objects.
2. Read the working tree subject to depth, count and byte limits.
3. Compare the new manifest against HEAD; reject a redundant noninitial commit.
4. Publish missing content objects without replacing existing entries.
5. Publish the canonical commit manifest without replacing an existing entry.
6. Replace HEAD atomically, after checking it still has the expected prior value.

Immutable publication writes a private temporary file, flushes and fsyncs it,
then uses a hard link to create the final name exclusively. Removing the temporary
name leaves the final file with one link. Unsupported hard-link publication fails
instead of falling back to an overwriting move. HEAD alone uses `os.replace`.

An interrupted or failed commit can leave unreferenced objects and manifests.
They are harmless to the previous reachable history and are deliberately retained.
There is no garbage collector. Initialization may leave an incomplete owned
namespace if storage fails partway through; later commands reject missing format
or HEAD files rather than adopting unrelated content. No automated repair deletes
that namespace.

## History and status

HEAD points to the newest commit. Each manifest identifies one parent or `null`
for the initial commit. History follows those references newest first, tracks
visited IDs to detect cycles, and stops at a 1,000-commit safety bound. Every
referenced object is checked; repeated object/size pairs are verified once per
history operation. Hash-addressed cycles are not realistically constructible
without defeating the hash, but explicit cycle detection still protects the
traversal contract and is tested with an injected loader.

Status compares paths and hashes in the current snapshot with HEAD. Set
differences yield additions and deletions; shared paths with different hashes or
sizes yield modifications. Lists are sorted for repeatable reports. Log and show
display metadata and filenames, not file contents. Show accepts a full commit ID
and validates its parent chain, including safely stored orphan commits after a
failed HEAD update.

## Filesystem boundaries

Root components are inspected lexically with `lstat` so symlinks cannot disappear
through eager path resolution. Direct Git roots, home, filesystem root and parent
traversal are refused. A `.git` encountered in an included visible subtree also
stops traversal; its contents are never inspected. Ignored hidden/generated
subtrees are not traversed. Ancestor Git metadata remains untouched.

Working symlinks, hardlinks, special files, hidden entries and documented generated
directories are skipped. A regular file is opened without following its final
symlink when supported, checked against the inspected inode, read with a byte
bound, and checked for size/mtime changes. Metadata reads require regular files
with exactly one link. This protects ordinary accidental misuse; it is not a
race-proof hostile-filesystem design.

The limits cap depth, entry count, file count, individual bytes, aggregate bytes,
manifest bytes and history length. Traversal counts entries before collecting a
bounded list for sorting. A snapshot is held in memory within the aggregate
limit. History verification and total retained object storage grow over time;
the README lists the fixed CLI limits and storage limitation.

## Dependency injection and verification

The repository accepts a clock and traversal limits. Tests use a fixed clock for
deterministic IDs and small bounds to exercise boundary behavior without large
fixtures. Failure injection replaces storage operations to verify preservation of
HEAD and working files. Actual filesystem tests cover content deduplication,
symlinks, hardlinks, FIFOs, corruption and incomplete publication.

A clean-wheel script installs the built artifact into a new local environment,
uses isolated Python from a working directory outside the checkout, verifies
the import path is under that environment, and runs the actual console/module
entry points against a synthetic tree. This detects packaging failures that an
editable install could hide.

Concurrency, transactional filesystem snapshots, crash-complete durability,
encryption, remote synchronization and destructive restore operations are outside
this MVP. Export into a new directory is reserved for independent practice.

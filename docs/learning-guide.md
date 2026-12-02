# Learning guide — content-addressed storage

Personal review, walkthrough and independent work are pending. Passing automated
tests establishes software behavior; it does not establish your understanding.

## New concepts and reading order

1. Read `worktree.py` to understand which files belong to a snapshot and why the
   walker bounds directory entries before sorting.
2. Read `storage.py`: follow `digest`, `canonical`, `read_regular`,
   `publish_immutable` and `replace_head`.
3. Read `repository.py`: trace one initial commit and one changed snapshot.
4. Read `cli.py`, then the tests for status, corruption and failed publication.
5. Inspect an actual synthetic manifest and its referenced object in `.qa`.

A content hash names bytes rather than a filesystem location. A commit manifest
names the files in one snapshot, and a parent ID connects snapshots into history.
HEAD is a small mutable reference to otherwise immutable data. These distinctions
explain why a failed HEAD update can preserve old history while leaving unused
objects behind.

Canonical serialization is a byte-level agreement. Sorting dictionary keys alone
does not settle encoding, separators or line endings; all of these influence the
hash. The implementation defines them explicitly. SHA-256 detects unexpected
changes when compared with a trusted ID, but it does not encrypt private data or
authenticate who created a commit.

Atomic replacement gives readers a complete old or new HEAD. It does not turn
many file reads into one instantaneous filesystem snapshot, coordinate competing
writers, or guarantee survival after every possible power failure.

## Prediction exercises

- Two files have identical contents but different names. Predict object count,
  manifest file count and status output before running the commands.
- Change a file and then restore its original bytes. Predict whether status
  considers the timestamp change meaningful.
- Rename a file without changing its bytes. Predict status categories and how
  many new content objects are needed.
- Make the same commit in two fresh roots with identical clocks. Which inputs
  must match for commit IDs to match?
- Add `.hidden`, a symlink and a file under `build/`. Which are tracked, and what
  risk does that create if you wrongly treat the tool as a backup service?
- Interrupt a commit after its manifest is stored but before HEAD changes.
  Predict what log shows and what unused metadata can remain.
- Read a historical manifest after changing a working file. Why should the old
  object still contain the original bytes?

Write predictions first, then record observed results and explain disagreements.

## Debugging exercises

Use only newly created synthetic trees under `.qa`:

1. Alter one stored object and run status. Locate the integrity check that stops
   the command before a corrupted snapshot is trusted.
2. Modify JSON whitespace while retaining the old commit filename. Explain the
   difference between a hash mismatch and a canonical-schema failure.
3. Inject a failure in HEAD replacement. Confirm the previous history still
   works and that working contents are unchanged.
4. Use smaller injected limits to test one byte below, exactly at, and one byte
   above the snapshot-size boundary.
5. Read the cycle test. Explain why the synthetic loader tests traversal logic
   without pretending a real SHA-256 circular manifest was generated.
6. Install the wheel and verify its module path from outside the source checkout.
   Explain why `-I` helps expose accidental source-import dependencies.

Restore deliberately damaged fixtures by creating a new scratch tree; there is
no repair/reset feature. Never experiment on real Git metadata or personal files.

## Interview questions

1. How do content-addressed objects enable deduplication?
2. Why is a commit ID different from a single file's hash?
3. Why can equal file sets produce different commit IDs?
4. Why must HEAD be updated last?
5. What is the difference between immutable publication and atomic replacement?
6. Which failure can leave an orphan object, and why is that safer than pointing
   HEAD at missing content?
7. Why are symlink roots and hardlinked metadata rejected?
8. What does checking an inode before and after opening protect against, and what
   race conditions remain?
9. How would a delta-based design differ from full manifests?
10. Why is this tool not a transactional backup system or a replacement for Git?

## Reserved independent challenge: export

Do not implement during the initial mission:

```text
mini-vcs --root DIRECTORY export COMMIT_ID --to NEW_DIRECTORY
```

Acceptance criteria:

- Verify the selected commit, safe relative paths, expected sizes and hashes.
- Exclusively create a new destination; refuse any existing destination or unsafe
  parent path instead of overwriting files.
- Reconstruct the exact committed bytes, including binary and empty files, and
  nested directories without changing the original working tree.
- Bound work and preserve existing metadata and unrelated data on failure.
- Test invalid IDs, corrupt/missing objects, traversal paths, destination
  collisions, partial failures and successful reconstruction.
- Preserve existing init/status/commit/log/show behavior and run quality checks.

Retain your design notes, independent commit, actual tests and a short explanation
of one implementation tradeoff. Documentation review, a personal code walkthrough
and this independently verified change are separate learning gates; all remain
pending until you complete them.

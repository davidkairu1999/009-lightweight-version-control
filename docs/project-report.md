# Project 009/100 — Lightweight Version Control

**Result: PASS. Curriculum status: Implemented. Personal learning: pending.**

This report records verified application publication and the consolidated 006–010 portfolio/index integration. It does not claim personal mastery or completion. Verification timestamps are recorded in UTC; the live check occurred at 2026-12-02T05:23:42.445Z.

## Repository and verified release

- Public repository: [009-lightweight-version-control](https://github.com/davidkairu1999/009-lightweight-version-control). Owner: `davidkairu1999`; default branch: `main`.
- Application release SHA: `5cb38350afc0c3e06f433e64c05b47d75b8858ef`.
- Matching successful application CI: [run 46815326427](https://github.com/davidkairu1999/009-lightweight-version-control/actions/runs/46815326427).
- Published file hashes matched the local release tree; the release working tree was clean and synchronized.

This report is an evidence-only follow-up to that verified application release. The consolidated batch handoff records the final report commit and its own matching CI after publication; the application evidence above remains tied to its exact tested revision.

## Implemented features

`mini-vcs` and `python -m mini_vcs` initialize owned metadata in an explicit synthetic scratch directory, detect added/modified/deleted files, store deduplicated SHA-256 objects, create canonical parent-linked commits, atomically update HEAD, show history and inspect historical manifests without changing working files.

## Architecture and safety decisions

A bounded read-only working-tree walker hashes eligible files. Owned .mini-vcs metadata stores immutable SHA-256 objects and canonical commit manifests with parent IDs, timestamps and messages. Every history read validates hashes, object contents and paths; HEAD changes atomically only after snapshot objects and commit metadata are stored.

- Require an explicit existing scratch root; refuse actual Git roots, home/filesystem roots and unsafe symlinks without touching .git.
- Skip hidden entries, symbolic links, special files and documented generated directories; write only inside owned metadata.
- Omit checkout/reset/branching/merging/remotes and document single-operator, nontransactional snapshot limits.

## Observed verification

| Check | Actual result |
|---|---|
| Python / packaging | Python 3.12; src package; console and module entry points |
| Automated tests | 99 passed |
| Statement coverage | 341/352 = 96.88% |
| Branch coverage | 123/132 = 93.18% |
| Combined coverage | 95.87% |
| Ruff lint and formatting | Passed |
| Dependency consistency | Passed |
| Pinned dependency vulnerability audit | Zero known findings at execution time |
| Source distribution and wheel builds | Passed |
| Clean installed wheel outside source checkout | Passed, including both entry points |
| Synthetic end-to-end demonstration | Passed; intentional negative outcomes were checked |

Peer review identified and fixed a dot-path manifest-validation gap before release. The first CI run failed because pytest expected an absent ignored parent directory; a normal configuration fix changed the temporary directory and the matching subsequent CI passed. This resolved setup failure is not counted as a successful run.

Actual installed-wheel synthetic scratch-tree transcript: shared-content deduplication, two commits, added/modified/deleted status, history, historical manifest and clean final status. The version-control tool preserves working-file contents.

The [actual terminal transcript](demo.txt) and [rendered demonstration](demo.png) use only synthetic fixtures. No personal credentials, private downloads or unknown external test suites were used. The dependency audit is a time-specific advisory check, not a guarantee of future vulnerability absence.

## Shared publication evidence

- Portfolio commit: `195cc2d3bdaebe972f72e868933df8a25dd3e2d9`.
- Matching successful validation/deployment: [run 46816537109](https://github.com/davidkairu1999/davidkairu1999.github.io/actions/runs/46816537109).
- Local portfolio checks: npm ci, lint, TypeScript, 73 unit/component tests, production build and 20 browser/accessibility tests passed.
- [Live portfolio](https://davidkairu1999.github.io/#project100): this record rendered Implemented with its verified source link and matching demonstration-image hash. All five new records passed; no browser errors or external browser requests were observed.
- Master index commit: `e8eb56ba9d22a6866e10edc38d0f10492d5e7558`. [Published index](https://github.com/davidkairu1999/project100-index): remote README bytes matched the local file.
- Curriculum totals: **10 Implemented / 100; 0 Completed / 100**. Project 000 is excluded.
- All original IDs, titles, levels and ordering were preserved, along with prior progress records and learning flags. Projects 001–005, the home/profile repositories, global Git/authentication configuration and unrelated projects were not modified by this batch.

## Learning artifacts and independent practice

Read [architecture.md](architecture.md), [learning-guide.md](learning-guide.md), [verification.md](verification.md) and [demo.txt](demo.txt). The learning guide includes source-reading order, explanations, prediction/debugging exercises and interview questions.

Reserved independent change: **`mini-vcs --root DIRECTORY export COMMIT_ID --to NEW_DIRECTORY`: validate hashes and paths and reconstruct only into a new directory without overwrites.** This feature is deliberately not implemented.

Documentation review, personal code walkthrough and independently implemented change remain **pending**. All corresponding portfolio completion flags remain false.

## Draft résumé evidence

Built a Git-inspired Python snapshot CLI with content-addressed storage, deduplication and canonical commit history; verified 99 synthetic tests covering corruption, change detection and failure preservation.

Review this draft against personal understanding before using it. It describes implemented evidence, not independent mastery or production service experience.

## Limitations and blockers

Single-operator educational storage, without a transactional filesystem snapshot guarantee. Hidden/generated entries, symlinks and special files are skipped. Traversal, individual file and snapshot sizes are bounded; retained object storage can grow without garbage collection. Objects retain plaintext, including deleted content. Parent-directory entries are not fsynced, so crash-complete durability is not guaranteed. No checkout, reset, garbage collection, branches, merges or remotes. An ancestor Git checkout may contain the synthetic scratch directory; actual Git roots and encountered nested Git repositories are refused.

No implementation, publication or shared-integration blocker remains. Personal learning and the reserved challenge remain pending. Project 011 was not started.

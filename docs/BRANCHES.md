# Branch-local deletion and schema changes

A branch owns a difference from a retained revision. The pinned base stays
unchanged. Branch edits update the named reference durably without advancing
the main journal. Branches created from another branch copy the parent's
current difference and can then diverge.

## Edit and inspect

```blood
db.name_snapshot("before")?
db.branch("proposal", "before")?
db.remove_branch("proposal", obsolete_id, .Cascade)?
db.migrate_branch("proposal", next_catalog)?
let proposed = db.view("proposal")?
let changes = db.branch_delta("proposal")?
let issues = db.conflicts("proposal")?
if issues.is_empty() { db.merge("proposal")? }
```

Use `.Restrict` to refuse deletion while the vertex has incident edges.
`.Cascade` removes those edges in both directions, including self-loops.
Deleting a branch-only insertion cancels it. Recreating a deleted base ID
clears its tombstone and leaves previously removed edges absent. A snapshot
is read-only. Drop a branch with `drop_reference` to abandon the experiment.

For a migration that needs data repairs, submit both together. The example
assumes a prepared replacement batch and a catalog for the next version.

```blood
db.revise_branch("proposal", vein.BranchDelta {
    deleted: [obsolete_id], batch: replacements, schema: .Some(next_catalog),
}, .Cascade)?
```

A candidate schema advances the pinned base version by one. Another proposal
at that same next version replaces it. Each call checks required columns,
indexable fields, uniqueness and edge endpoints before replacing the
reference. An ID cannot appear in both deleted and replacement records.
Restriction is evaluated against the current branch before applying the
other edits in that call.

Read a branch using `view`, `AS OF proposal` or `VALID AT ... AS OF proposal`.
The view exposes the candidate catalog and uses detached scans. Use
`branch_delta` for the complete difference, including deleted IDs and the
candidate schema. The original `diff` API returns its batch portion.
`compare_main` and SQL DIFF compare both heads and include conflicts.

## Publish and recover

Merging refuses competing edits to touched rows or edges, a newly attached
edge that a cascade would erase, incompatible catalog changes, and current
main data that would violate the proposed schema. Matching changes can
converge. A conflict leaves both main and branch work intact.

A merge with deletions or a new catalog materializes the main image and
rebuilds names and derived index keys. This takes memory proportional to
the state and rebuilt keys. One stable write publishes all changes, consumes
the branch reference and records exactly one main revision. Existing
upsert-only merges keep the original incremental write path. Consumers of
`changes` should iterate `event.deleted_ids()` for both single deletes and
multi-record branch merges.

Ordinary archives retain their B03 and D03 layouts. Extended branch
references use EH04, and merge entries use EJ04 within the existing journal
compression envelope. Full archives containing either extension use B04.
Differentials targeting such an archive use D04. Restore checks the version,
checksum, complete history, reference consistency and final state before
creating a destination. Retention can fold older merge events into a
standard checkpoint after the references pinning their base have gone.
Use a reader supporting these extensions for stores and backups containing
the new operations.

Run `blood --frozen test graph/branch_tests.blood` for deletion, conflict,
migration, incremental reader and archive cases.

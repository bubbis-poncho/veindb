# Checking optional API boundaries

Run `scripts/modularity-check` from the workspace root. It builds the
minimal consumer and the eight [individual consumers](../profiles/FEATURES.md)
one at a time through the guarded Blood command. A focused check such as
`scripts/modularity-check sql vector` always includes minimal. Focused
reports set `complete_matrix` to false.

## Evidence

For each entry the script asks the pinned compiler to emit its LLVM IR.

```sh
blood --frozen build profiles.minimal.main --emit=ir -o /path/to/temporary-output
```

Blood writes several LLVM shards. A function can appear in more than one
shard and a single source method can have several compiled specializations.
The script collects actual function definitions and deduplicates symbol IDs.
Blood 0.0.27 can give several specializations distinct IDs while sharing one
source name in `.blood_blame`. For a direct ID match the package and name
must agree. For a specialized symbol the checker requires a 64-byte
package-qualified stem, a hexadecimal suffix of at least 16 digits and an
exact metadata entry for the complete name preceding that suffix. It
rejects ambiguous matches, unknown definitions and leftover metadata.
Declarations alone cannot satisfy the positive checks.

Every consumer must emit core database operations including publication,
migration, field selection and native queries. Minimal must exclude every
gated feature API. Each individual consumer must emit positive controls
for its own feature and exclude all APIs gated for the other seven.
The gate combines public definitions from dedicated source files with
explicit methods from files shared across features.

| Consumer | Required public definitions |
|---|---|
| SQL | Select preparation, binding and execution |
| Graph | Dynamic projection, automatic walk and direct walk |
| Full text | Persistent posting search |
| Vector | Projection creation and current-revision search |
| Geospatial | Spatial index construction and current-revision lookup |
| History | Snapshot creation, branch creation, editing, reading and merging |
| Columnar | Integer analytical scan |
| Reactive | Watch construction and polling |

The JSON report lists the precise API groups, positive controls and every
identified public function emitted per consumer. It records compiler
version and a digest over the workspace definition, lockfile, database
sources and profile sources. A changed input digest fails the run. The
script removes its isolated IR directory between builds. Progress goes to
standard error and a successful report goes to standard output. Exit 75
from a guarded build defers the run.

## Scope

This checks compiler reachability for the supplied entry points. The
workspace still contains all sources. Shared validators and lower-level
helpers can remain reachable when their optional public API is absent.
For example, publishing an indexed record can validate dimensions and
generate postings. Retained-history metadata, transaction code and native
query evaluation also occur in minimal. `SearchIndex.search` serves both
word and vector consumers and is outside the exclusive API groups.

Use `scripts/feature-check` separately to execute each release consumer
on fresh data and measure file sizes. IR inventories cannot establish
final linker sizes, runtime memory consumption or workload correctness.
When adding feature modules, update the gate's module inventory or
explicit API assignments and include a positive consumer for the new
boundary.

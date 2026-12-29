# Individual embedded consumers

Each `profiles/feature_*.blood` file is a standalone entry point. Every client
uses `profiles.minimal.seed` to create, migrate, edit, flush, close, reopen and
query the same small store. It adds one use case, checks the answers and
closes the store before reporting success. Consumers never call each other.

| Feature | Behavior checked after the shared seed |
|---|---|
| `sql` | Bind the same prepared join twice, verify a computed purchase total of 60 and exclude the row at a strict quantity threshold. |
| `graph` | Add an author and edge after building a projection. Compare insertion-aware and cached walks with direct traversal, including endpoint and depth. |
| `full_text` | Maintain a catalog full-text index, check a positive case-insensitive BM25 hit and replace a document. Confirm disappearance of the old posting and two hits for the new word. |
| `vector` | Find the same nearest neighbor with a flat scan and packed HNSW and check the returned cosine. |
| `geospatial` | Query an inclusive box against points and a rectangle. Verify both boundary intersections and exclusion of a point outside the box. |
| `history` | Change a price in a branch, check isolation, merge it and re-read the unchanged named snapshot. |
| `columnar` | Verify row, cache-build and cached execution, with a sum of 34, an average of 17 and zero row reads on reuse. |
| `reactive` | Watch a price filter through one atomic replacement and insert. Check exit, entry, the projected price and an empty repeat poll. |

Run these commands from the workspace root. The first runs all eight clients.
The second is a focused run for two named clients.

```sh
scripts/feature-check
scripts/feature-check graph vector
```

The script builds minimal first and compiles each selected release entry point
one at a time through the guarded Blood command. Every executable gets a fresh
directory. The script removes its temporary outputs on exit. A failing build,
probe or source digest comparison stops the run, including queue deferral on
exit 75. Progress goes to standard error. JSON on standard output contains
source and executable SHA-256 digests, toolchain, platform, on-disk bytes and
signed byte differences from minimal.

For a single retained consumer, choose one entry by feature name.

```sh
blood --frozen build profiles.vector.main --release -o ./vein-vector
trial=$(mktemp -d)
./vein-vector "$trial/vector"
```

These measurements cover what the compiler links for a particular program.
The minimal consumer already reaches common storage, SQL value handling and
batch validation. Some feature APIs also share implementation, including text
and vector scoring. Deltas include the client code and optimizer decisions,
can overlap, and should not be added together to predict an application size.
The [three profile targets](README.md) remain separate.

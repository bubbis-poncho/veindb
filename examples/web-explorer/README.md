# `web-explorer` — Single-Binary Hybrid Web Explorer & Query Playground

Zero Node.js. Zero Docker. Zero external database server. One **~2 MiB** native Blood binary serving an interactive browser playground straight from an embedded VeinDB store over `std.sys.Net`.

## What It Demonstrates

1. **Live SQL, Cypher `MATCH`, Historical `AS OF`, and `EXPLAIN ANALYZE`:** Run queries interactively in the browser with microsecond execution timers.
2. **2D Spatial R-Tree + Temporal Interval Explorer:** Adjust bounding boxes and year ranges to visualize real-time bitmap intersections across the pre-seeded ecosystem atlas.
3. **Unified Hybrid SQL:** Query relational predicates + BM25 full-text + HNSW vector similarity + graph distance in one snapshot.
4. **Copy-on-Write Branch & Live Diff Lab:** Fork `launch_snap`, edit records on a CoW branch, inspect the exact diff JSON, and either merge or discard from the UI.

## Run

```sh
cd examples
blood pkg fetch
blood --frozen test web-explorer/explorer_tests.blood
blood --frozen run web_explorer.main -- --db "$(mktemp -d)/atlas" --port 8080
```

Then open **http://127.0.0.1:8080**.

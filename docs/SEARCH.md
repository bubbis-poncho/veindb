# Search projections

Build a search projection under the database owner's exclusive borrow. The result is a detached, point-in-time in-memory index. `db.search_current(index, request)` checks the open instance and revision. It refuses to use a projection from another handle or an earlier commit. `index.search(request)` deliberately reads the detached state. Call [refresh_search](REFRESH.md) to apply retained changes or build a new projection.

```blood
let index = db.search_index(vein.SearchOptions {
    kind: "Article", text_field: "body", vector_field: "embedding",
    dimensions: 3, storage: .HnswPacked,
})?
let ranked = db.search_current(index, vein.SearchQuery {
    text: "storage engine", vector: [0.7, 0.1, 0.2], limit: 5,
    ids: .Some([12, 21, 33]),
})?
```

Omit either field to enable one modality. Use dimensions zero when vector search is disabled. Missing and null values are sparse. Invalid types, inconsistent dimensions, zero vectors and nonfinite components fail the build. Missing both fields omits the row entirely.

- `.Words` builds an inverted token index with ascending vertex IDs. Matching uses the union of query terms, BM25 k1 = 1.2 and b = 0.75. Duplicate query terms count once.
- `.Substring` takes the shortest required trigram posting and verifies the literal match. `.Fuzzy` ranks by the Jaccard similarity of distinct UTF-8 byte trigrams. Both use a literal fallback for fewer than three bytes. Case folding is ASCII only. Token characters are ASCII alphanumeric, underscore or non-ASCII bytes.
- `.Flat` keeps normalized f64 vectors for exhaustive cosine search. `.Packed` stores a byte per dimension and a per-vector rescaling factor. It saves component space at the cost of precision. The document source is unchanged.
- `.Hnsw` and `.HnswPacked` construct hierarchical navigable small-world links with deterministic geometric levels, configurable construction and degree bounds. For unfiltered vector-only queries, set ef at least as large as limit to traverse the graph. The default ef of zero scans all vectors. Detached queries on quantized modes score the compressed representation. Use an owner-checked policy query for full-precision reranking.
- Set `ids` to restrict the query to allowed IDs. An explicitly empty list yields no results. A text filter or ID restriction scores all eligible vectors, even when ef is nonzero.
- For hybrid queries a candidate must satisfy both modalities. The score interpolates the lexical signal and cosine mapped onto [0, 1]. BM25 uses x / (1 + x) for this combination. The lexical weight defaults to 0.5. Single-modality scores are unscaled. SearchHit exposes component scores and ties favor lower IDs.

Building the projection reads all vertex records. It retains normalized text, term and trigram postings, vector components and optional graph links in memory. Group and validate input size accordingly. A deterministic recall test compares top-five nearest neighbors for twenty held-out 8-dimensional queries over 256 rows against uncompressed exhaustive cosine. Its threshold is 90 of 100 neighbor positions as unordered top-five intersections with ef 32. Accuracy on other workloads needs separate measurement.

## Tuning approximate search

`SearchOptions.hnsw` and `SearchCachePolicy.hnsw` accept `HnswOptions`. The defaults use 16 neighbors, a base layer degree bound of 32 and a construction beam of 128. Choose 2–64 neighbors, a base degree between the neighbor count and 128, and a construction beam between the neighbor count and 4,096. Larger graphs usually take more build time and memory. Inspect `index.hnsw_stats()` outside the timed path for reachable and indexed node counts, total links, a base degree histogram, buffered updates, retired nodes and estimated projection bytes.

Insertion prefers neighbors in different directions and fills unused slots with the nearest remaining candidates. Pruning keeps a bidirectional chain in insertion order at layer zero. Retired nodes remain available for routing until [bounded refresh](REFRESH.md) rebuilds the graph. The exact recent tail remains outside that graph.

For independent recall and speed measurements use `index.search_analyze(query, mut work)`. Compare positive `ef` against exhaustive `ef = 0` on uncompressed vectors. Distinguish the raw graph path from owner-checked policies, which may perform additional work.

### Owner-checked vector policies

```blood
let work = vein.SearchWork {}
let policy = vein.SearchPolicy { mode: .Auto, max_ef: 512, audit_every: 64, min_recall: 0.99 }
let hits = db.search_with_policy(mut index,
    vein.SearchQuery { vector: [0.7, 0.1, 0.2], limit: 5 }, policy, mut work)?
```

Pass a vector-only query with `ef = 0`. A foreign or stale projection fails with `Conflict`. For approximate modes the policy selects the beam. An ID filter, unlinked storage or a result limit larger than the beam budget makes those modes use exhaustive full-precision scoring. The database recovers original vectors before returning packed candidates. An exhaustive packed query can require a database lookup for each eligible vector.

| Mode | Initial live beam | Behavior |
|---|---:|---|
| `.Exact` (default) | — | Exhaustive full-precision scoring |
| [`.BoundedExact`](PACKED_BOUNDS.md) | — | Full-precision results with conservative pruning on packed indexes, including ID filters |
| `.Fast` | 32 | Explicit best effort without audits |
| `.Auto` | 64 | Audited, adaptive beam |
| `.Balanced` | 128 | Audited, larger starting beam |
| `.HighRecall` | 256 | Audited, largest starting beam |

The initial beam is at least the requested limit and at most `max_ef` (1–65,536). This bound covers live graph candidates. Retired routing slots, the recent tail, graph traversal and exact audits add work. An audited mode checks its first query and then every `audit_every` calls against exhaustive full-precision results. When recall falls below `min_recall`, it doubles the beam up to the cap and remembers it. A remaining miss returns the exact answer and keeps exhaustive scoring for that calibration. A successful refresh to another revision or a change to the graph policy, result limit or threshold starts a new calibration. The next refresh consolidates buffered nodes after rejection. Sampling cannot guarantee the quality of each unaudited result.

`SearchWork` exposes the delivered `strategy`, `fallback` reason, final `effective_ef` including retired slots, expanded nodes (`visited`), `candidates`, `reranked`, `expansions` and `cosines`. Work includes retries and audits. Check `source_reads` for the number of original vectors fetched. In bounded exact scoring, `bounded` counts packed intervals evaluated and `pruned` counts lookups avoided. Read `recall` only when `audited` is true. It measures the final approximate shortlist before any exact fallback.

## Choosing an exact vector operation

| Need | Blood operation | Guarantee |
|---|---|---|
| One conventional search | `db.search_with_policy` with `.Exact` | Exhaustive binary64 scores |
| Up to 32 requests on one current projection | [`db.search_batch`](SEARCH_BATCH.md) or `db.cached_search_batch` | Same ordered scores and threshold counts as the exhaustive policy for each input |
| A decision at a sensitive threshold or a mathematical tie | [`db.certified_cosine`](CERTIFIED_COSINE.md) | Exact order and count on decoded binary64 coordinates, returning IDs without rounded scores |

The last two are explicit native operations on main. They work with all four vector storage modes. Supply vector-only queries with `ef = 0`. The two guarantees can produce different IDs near a rounding boundary. Existing SQL, client bindings and approximate search retain their behavior. The [retrieval pilot](WAVES-21-23.md) compares alternatives on disposable stores.

## Reusing a declared search index

Create a cache once per named [search projection](INDEX_STORAGE.md) and storage mode. Pass it by mutable reference across requests. The [Web Explorer](../examples/web-explorer/main.blood) keeps its cache for the lifetime of the server.

```blood
let cache = vein.SearchCache.new("article_rank", .HnswPacked, vein.SearchCachePolicy {
    max_bytes: 67108864,
    max_pending: 256,
})
let hits = db.cached_search(mut cache, request)?
let result = db.cached_hybrid(mut cache, query, budget)?
let rows = db.cached_hybrid_sql(mut cache, statement, args, budget)?
let stats = cache.stats()
cache.clear()
```

Use `db.cached_search_with_policy(mut cache, request, policy, mut work)` for the same vector-only policy contract. Construction is lazy. Repeated reads at the same revision on the same handle reuse one projection. After a commit, the next request checks the catalog definition and calls [bounded refresh](REFRESH.md) for a compatible index. The cache rebuilds from covered fragments after an owner change, a changed definition or a gap in retained history. Dropping the declaration makes the next request fail. A failed refresh never serves the stale projection as current.

Each cache retains one index. Its retention estimate charges for text, vector widths, documents, nodes, postings and posting lists. An estimate above `max_bytes` triggers eviction after the request, including query failures. Zero disables retention. The estimate excludes allocator capacity and transient build, refresh and query memory. Monitor actual process memory separately. `stats()` reports hits, builds, refreshes, evictions and estimated retained bytes. `clear()` evicts only the in-memory projection.

### Optional HNSW topology file

Set `SearchCachePolicy.topology_dir` to an existing, dedicated, trusted directory outside the database. Reserve a separate directory per cache. The implementation atomically replaces `vein-hnsw-v2.cache` there. An empty directory setting disables file I/O. Both HNSW modes support this option.

On a cold load, the cache reads authoritative covering fragments and normalizes vectors. It checks the file format, revision, fingerprint of the declaration, mode, construction options and ordered fragments, node count, checksum, link degrees, layer membership and the layer-zero insertion spine. A matching file avoids HNSW link construction. Reopening still loads text and vectors. A malformed, oversized, stale or missing file triggers reconstruction. The optional file contains link ordinals and metadata only. Its checksum detects accidental damage. Treat the directory as trusted.

Writes to the database never depend on the file. The cache saves a topology after a cold reconstruction. Incremental refreshes stay in memory, so a later reopen at a newer revision may reconstruct once. The default `max_topology_bytes` is 64 MiB. A failed or over-limit save increments `topology_save_failures` and leaves the working projection usable. `topology_hits` and `topology_builds` track cold loads with persistence enabled.

### Measuring selective work

```blood
let work = vein.SearchWork {}
let hits = index.search_analyze(request, mut work)?
```

`search_analyze` resets its counters for each request. An explicit, deduplicated vector allowlist shorter than the number of graph nodes uses direct ID probes. Dense filters scan nodes. Check `id_probes`, `scanned_nodes`, `lexical_matches`, `cosines` and `qualified` to distinguish traversal cost from scoring. The cosine count includes HNSW routing. For text, restricted scoring keeps corpus-wide BM25 statistics and exact fuzzy and substring semantics. A word query probes the smaller of the posting and allowed slot sets for each term.

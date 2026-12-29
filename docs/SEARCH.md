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
- `.Substring` intersects trigram candidates and verifies the literal match. `.Fuzzy` ranks by the Jaccard similarity of distinct UTF-8 byte trigrams. Both use a literal fallback for fewer than three bytes. Case folding is ASCII only. Token characters are ASCII alphanumeric, underscore or non-ASCII bytes.
- `.Flat` keeps normalized f64 vectors for exhaustive cosine search. `.Packed` stores a byte per dimension and a per-vector rescaling factor. It saves component space at the cost of precision. The document source is unchanged.
- `.Hnsw` and `.HnswPacked` construct hierarchical navigable small-world links with deterministic geometric levels, at most eight neighbors per layer and construction beam 32. For unfiltered vector-only queries, set ef at least as large as limit to traverse the graph. The default ef of zero scans all vectors. Quantized modes always score the compressed representation.
- Set `ids` to restrict the query to allowed IDs. An explicitly empty list yields no results. A text filter or ID restriction scores all eligible vectors, even when ef is nonzero.
- For hybrid queries a candidate must satisfy both modalities. The score interpolates the lexical signal and cosine mapped onto [0, 1]. BM25 uses x / (1 + x) for this combination. The lexical weight defaults to 0.5. Single-modality scores are unscaled. SearchHit exposes component scores and ties favor lower IDs.

Building the projection reads all vertex records. It retains normalized text, term and trigram postings, vector components and optional graph links in memory. Group and validate input size accordingly. A deterministic recall test compares top-five nearest neighbors for twenty held-out 8-dimensional queries over 256 rows against uncompressed exhaustive cosine. Its threshold is 90 of 100 neighbor positions as unordered top-five intersections with ef 32. Accuracy on other workloads needs separate measurement.

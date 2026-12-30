# Durable search and filter indexes

Declare the fields during a versioned catalog migration. Each declaration adds a sparse, covering index. The engine validates existing records before it publishes the new catalog. Later commits, branch merges, removals and restores use the same path as ordered and full-text keys.

```blood
let catalog = db.catalog()?
catalog.version += 1
catalog.indexes.push(vein.Index.spatial("locations", "Doc", "point"))
catalog.indexes.push(vein.Index.interval("periods", "Doc",
    vein.IntervalFields { begin: "start", end: "end" }))
catalog.indexes.push(vein.Index.search("rank", vein.SearchOptions {
    kind: "Doc", text_field: "text", vector_field: "vec", dimensions: 2,
}))
db.migrate(catalog)?
let places = db.stored_spatial("locations")?
let periods = db.stored_intervals("periods")?
let ranking = db.stored_search("rank", .HnswPacked)?
let active = db.interval_current(periods, 8, 12)?
let ids = db.substring_ids("rank", "energy", 10000)?
let hits = db.search_current(ranking, vein.SearchQuery {
    vector: [1.0, 0.0], ids: .Some(active.intersection(ids).ids()),
})?
```

The [full consumer](../profiles/full.blood) combines these indexes with a graph restriction, a join, SQL ranking, a branch and differential recovery.

## Write contract

- The binary fragment contains the ID, kind and exact selected property tokens. Null and missing properties are sparse. Spatial coordinates must be finite ordered points or rectangles. An interval needs both integer endpoints with start less than end, or neither. Vectors require the declared dimension and a nonzero norm. Text must be a string. A bad contribution rejects the entire batch before publication.
- Each covered fragment uses the existing length-framed secondary prefix, byte 6 and the big-endian ID. Byte 7, a four-byte trigram code and the ID form each distinct folded trigram posting. Both families share one stable write with the record, journal, graph adjacency, scalar keys and any declared BM25 postings. Replacing a record removes obsolete keys. A record with no selected values has no fragment.
- Use the typed constructors. The catalog reserves an empty first field, previously disallowed for every scalar key, to distinguish the three projection types. Existing scalar and full-text catalog JSON keeps its original encoding for checksums and differential restore. Use the new engine for stores with these declarations. The scalar planner and range API exclude them.
- Full verification and paged scrubbing check the derived keys and values against live records. A logical restore regenerates them. This costs storage and extra writes per distinct trigram. Avoid a text projection for a collection that only needs the [BM25 index](POSTINGS.md).

## Read contract

The stored loaders scan only the named covering prefix in ID order. They build the R-tree, interval search structure or vector topology in memory for that revision. Index declarations persist across reopen. Packing and graph topology are reader choices. An optional [search cache](SEARCH.md#reusing-a-declared-search-index) persists validated, rebuildable HNSW links separately from the store. Exact values remain available even if a reader selects quantization. Reuse an existing search cache through [refresh](REFRESH.md) or reload it. After writes [advance affected entries](FILTERS.md) or reload the spatial and interval caches before asking for current results.

`substring_ids` uses one trigram prefix and verifies the entire folded needle against covered text. This prevents posting collisions from creating false hits. One- and two-byte needles inspect the named covering prefix. The limit bounds candidate IDs before text verification. Excess returns TooLarge with no partial result. A very frequent trigram may need a higher limit. The fold is ASCII case-insensitive. See [the index regressions](../graph/index_storage_tests.blood) for rollback, type errors, absent values, merge, reopen, restore, deletion and agreement with fresh indexes.

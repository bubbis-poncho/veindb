# Refresh a search projection

A projection built by `db.search_index(options)` stays at its original
revision until explicitly refreshed. Pass it by mutable reference to
advance it to the latest committed revision.

```blood
let options = SearchOptions {
    kind: "Doc", text_field: "title", vector_field: "embedding",
    dimensions: 2, storage: .Packed,
}
let index = db.search_index(options)?
db.commit(Batch { vertices: [
    Vertex { id: 9, kind: "Doc", props: r#"{"title":"Green tree","embedding":[1,2]}"# },
] })?
let report = db.refresh_search(mut index)?
let hits = db.search_current(index, SearchQuery { text: "tree" })?
assert report.revision == index.revision()
```

Refreshing requires the owning database handle. A foreign handle or
history retention gap returns `Conflict`. Rebuild from `db.search_index`
after either. An invalid final document also rejects the refresh. Correct
the record and retry. The old projection remains searchable via
`index.search` after any returned error. All database reads, conversions
and fallible validation finish before publication. Keep a clone if you
need both revisions after success.

The separate [persistent word cache](POSTINGS.md) created by
`db.word_index(name)` remains immutable. Reload it from postings or use
`db.search_postings` for direct BM25 lookups.

## Work per refresh

The refresh reads up to 32 journal events at a time, deduplicates vertex
IDs and point-reads each touched vertex at the current head. Intermediate
versions can be invalid for this projection if the final value is valid.
Edge-only and schema-only commits advance the revision without reading
vertices. There is no vertex prefix scan during refresh.

An ID map locates the old document. Replacement preserves its slot.
Deleting a document moves at most one other document into the gap and
redirects its postings. Only the affected words and trigrams are visited.
Word frequencies are keyed by document slot and each trigram stores a set
of slots. Removing or redirecting a contribution uses a hash lookup even for
a common term. This trades posting memory for expected constant work per
affected word or trigram. Empty lists are reused. The BM25
document count distinguishes empty text from absent text even when the
document has a vector.

Flat and packed vectors update in memory. HNSW insertion proceeds
incrementally when new vector IDs sort after every existing vector and no
existing vector-bearing document is touched. Otherwise the refresh
reconstructs links in ascending ID order to reproduce a fresh build.
Ordinary HNSW reuses normalized vectors already in memory. Packed HNSW
must read each surviving unchanged vector by ID during reconstruction
because its original floating-point insertion vector was discarded.
This can approach the cost of a new build. Temporary memory includes the
distinct changed IDs, staged documents with full normalized vectors and,
when required, the replacement graph.

`SearchRefresh` reports the old and new revisions, distinct IDs touched
across all kinds, documents inserted or replaced, documents removed,
whether the graph was rebuilt, its rebuilt node count and additional
packed-vector reads. An up-to-date projection returns zero work.

Run `blood test graph/search_refresh_tests.blood` for score, ranking and
filter comparisons against fresh builds, repeated updates, removals,
invalid records, retention and owner checks.

## Bounded HNSW changes

Use `db.refresh_search_bounded(mut index, 256)?` to allow a combined allowance of 256 retired and recent vector slots. Ordered append-only changes can still update the graph in place. With replacements or removals, the previous topology remains usable for routing. Search excludes retired slots, expands approximate candidate selection to allow for retired nodes and checks every recent vector. Packed storage still uses quantized scores. Text, hybrid queries and exact scans see only the live generation.

When the allowance is exceeded, refresh builds a fresh graph. The regular refresh method uses a zero allowance and can consolidate an existing tail. Check the returned retired, recent, rebuilt_graph and vector_reads counters. The cap bounds retained slots between calls. It excludes staging memory and the cost of consolidation. [Regression tests](../graph/search_refresh_tests.blood) compare searches after repeated deletion and insertion with exhaustive results on the same small fixture.

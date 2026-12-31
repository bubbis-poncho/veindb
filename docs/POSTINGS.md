# Persistent word search

Declare a single string property on a vertex kind. The example assumes an
open database and an existing catalog whose schema you want to keep.

```blood
let next = db.catalog()?
next.version += 1
next.indexes.push(Index {
    name: "terms", kind: "Doc", fields: ["body"], full_text: true,
})
db.migrate(next)?

let q = SearchQuery { text: "tree storage", limit: 10 }
let direct = db.search_postings("terms", q)?
let cache = db.word_index("terms")?
let same_revision = db.search_current(cache, q)?
```

`search_postings` reads current corpus totals. A single distinct term uses
pages of 128 postings with gap-encoded IDs, frequencies and lengths.
Sorted allowlists and conservative score bounds can skip entire pages.
Each database handle retains up to 16 lists within a 4 MiB logical budget.
Writes invalidate that cache by KV sequence. An oversized list is counted
in full, then its uncached tail is streamed for exact ranking. Allow extra
space for the ID restriction, top results and allocator capacity.
Multiword requests still load their matching posting lists. See
[lexical search](LEXICAL.md) for bounded projections and explicit queries.

`word_index` loads all lists into an immutable `SearchIndex` for repeated
queries. Both paths avoid reading vertex records. `db.search_current`
checks the handle identity and revision. Recreate the cache after a write
to see current data. `cache.search(q)` keeps reading its original snapshot
even if the database closes.

The two paths reuse the [search projection](SEARCH.md) tokenizer, BM25
scorer and tie ordering. Matching is a union of query words. ASCII letters
fold to lowercase. Digits, underscores and non-ASCII bytes are word
characters. Repeating a query term has no effect. `SearchQuery.ids` filters
the candidates while preserving corpus-wide document frequencies and
average length. A missing field or JSON null contributes no document. The
empty string contributes one document and zero tokens. Other JSON types
reject the write or migration.

Only `.Words` queries are supported on these indexes. Use
`db.search_index` for substring, fuzzy, vector or hybrid retrieval. An
index with `full_text: true` rejects unique, partial, covering and compound
declarations. Existing catalog JSON without that flag decodes as a scalar
index. SQL scalar planning and `index_range` skip full-text indexes.

## Storage and recovery

The existing secondary namespace uses a length-framed name. A full-text
index stores the document and token counts at the bare prefix. Every
distinct word in a document appends a byte of value 5, the word bytes,
NUL and a big-endian u64 vertex ID to that prefix. The value holds the
word frequency and document length. Both count pairs are big-endian u64s.
The word byte limit is 65,522 minus the index name length in bytes.
Exceeding it rejects the entire publication. A longer query word cannot
match and is skipped.

A write stages posting additions and removals, net count deltas, vertex
data and the journal event in one stable batch. Replacing a record can
change term frequencies, vertex kind or field presence. Migration rebuilds
the declared indexes atomically, and restore derives them from the logical
image. Reopening reads the persisted keys. Verification recomputes every
expected posting and both counts from vertices, then checks the total
store cardinality for extras. Maintenance budgets include old and rebuilt
posting keys and corpus records.

Run `blood test graph/search_postings_tests.blood` for exact score and
ordering comparisons with a fresh projection, rejected writes and
migrations, restore, reopen, stale caches and deliberate corruption.

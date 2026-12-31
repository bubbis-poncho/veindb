# Native lexical search

Choose [persistent word search](POSTINGS.md) for a declared single-property index, especially when the store is large or queries are infrequent. Choose `vein_text` for repeated searches that need eligibility, field weights, required words, phrases or excerpts. It builds an in-memory projection of the selected kind on the first request. Use [`lexical` alone](../lexical/DEMO.md) when the application owns its documents.

Both packages are optional workspace members for Blood 0.0.28. A consumer of the bridge adds `Dep { name: "vein_text", caps: [.Fs] }` and `Dep { name: "lexical" }` alongside its existing `vein` and locked `kv` dependencies. Standalone `lexical` has no dependencies or host capabilities. No new store files or migration are needed.

## Search committed rows

Keep one cache per active configuration. The following example assumes an open database and handles errors from `vein` and `kv`.

```blood
let cache = vein_text.Cache.new()
let request = vein_text.Request {
    config: vein_text.Config {
        kind: "Note",
        options: lexical.Options {
            fields: [lexical.Field { name: "title", weight: 2.0 },
                     lexical.Field { name: "body" }],
            analyzer: .Unicode,
        },
    },
    query: lexical.Query {
        mode: .All, text: "harbor light", exclude: "draft",
        phrases: ["east pier"], ids: .Some([12, 42, 91]),
        limit: 5, snippet_bytes: 160,
    },
    filters: [vein_text.Equals { field: "status", value: "published" }],
}
let hits = vein_text.search(mut db, mut cache, request)?
let stats = cache.stats()
```

All string filters must match exactly on the same vertex. Missing, null and non-string values fail the filter. IDs restrict which documents can enter the result. An empty list denies all. An absent list searches the entire kind. Filters apply before admission to the top results, so an excluded winner cannot displace an eligible row. Provide the authorized IDs yourself. Global scores, statistics and execution cost can still reflect other documents.

[Client examples and limits](../bindings/WORKFLOWS.md#lexical-search) cover C, C++, Python, Go and Rust. Operation 41 requires an idle v2 writer session. The projection follows committed main. Continue to use the existing history and branch APIs for pinned or unmerged views.

## Ranking and excerpts

- The typed default is any distinct bare word. `.All` requires all of them. Terms may match across fields. Every phrase must match in order within one field. Any excluded term vetoes the document. Syntax is opt-in through [`lexical.parse`](../lexical/ANALYSIS.md). Ordinary text does not interpret operators.
- Each distinct positive term contributes BM25 once per matching field, including terms in phrases. Sum in field declaration order with the configured positive finite weights. Each field uses its own document count, document frequency and mean length, with k1 = 1.2 and b = 0.75. Larger scores win, then smaller unsigned IDs. Phrases have no extra boost.
- Missing and null indexed fields are absent. An empty string contributes a document of length zero. Other property types reject projection. A column with mixed types should be cleaned or omitted. Weights and analyzer selection belong to the projection.
- By default a phrase rechecks source text. Enabling `positions` stores a variable-length token ordinal stream per field. Adjacent words cannot cross fields. Excerpts are generated only for final winners. Their budget is per matching field, in UTF-8 bytes. See [tokenization and offsets](../lexical/ANALYSIS.md) before rendering. Escape text at display time.

## Cost and freshness

The standalone index starts with the rarest required term or the union of positive terms. A smaller list of allowed IDs can replace that scan. A heap retains up to `limit` winners. The optional `Index.search_where` predicate must give a stable answer. It can skip rows that cannot win. The bridge reads metadata only for competitive rows.

`Cache.stats()` reports builds, incremental refreshes, hits on an unchanged projection, indexed revision and estimated bytes. The bridge checks the open handle identity, configuration, retained history floor and committed revision. Changes to the same vertex coalesce before atomic application. A new owner, different configuration, lost history or excessive journal tail triggers a fresh bounded scan. A failed refresh never serves old results. Use `cache.clear()` to release the projection.

| Budget | What it bounds |
|---|---|
| `config.max_examined` | Each of journal revisions, changed rows before deduplication, vertices visited on build including other kinds, and metadata probes. A fallback can incur both enumeration and a build. |
| `options.max_docs`, `options.max_bytes` | Projected documents and estimated live index data including text, memberships and optional token positions. |
| `query.max_postings` | Planned posting entries or distinct direct ID probes. |
| `query.max_candidates` | Distinct existing candidates examined after ID restriction, including subsequent rejections. |
| `query.max_bytes` | Logical query data including plans, ID sets, heap, snippets, spans and token scratch during rescans. |

Exhaustion returns `TooLarge` without partial results. The engine can still allocate temporary storage for a journal event, source decoding, refresh staging, allocator slack and client serialization. Byte budgets do not cap process RSS. A large vocabulary or long documents can exhaust the 256 MiB default well before one million documents. Measure a representative projection before choosing limits.

For a separate in-memory index, use `Index.put`, `remove` and `apply`. A put replaces all fields at that ID. A document without values removes the ID. An atomic apply requires distinct IDs across both replacement and removal lists. The standalone caller owns change delivery and recovery.

See the [Wave 10 assessment and test plan](WAVE-10.md) and [lifecycle tests](../vein_text/cache_tests.blood).

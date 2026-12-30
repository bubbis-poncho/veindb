# Optional agent memory

An agent can correct a fact without losing the source of the original claim.
The application supplies the text, source, application time and optional
embedding. The engine keeps each claim and its graph links in one commit.
No provider or background service runs in the database.

## Remember a correction

Use one database-wide vertex ID for the stream and another for each memory.
Choose positive IDs outside those used by other data in the same store.

```blood
let original = db.remember(vein.Memory {
    stream: 100, id: 1, key: "location", body: "Meet in Oslo",
    source: "invitation", valid_from: 1, vector: [1.0, 0.0],
})?
let corrected = db.remember(vein.Memory {
    stream: 100, id: 2, key: "location", body: "Meet in Berlin",
    source: "correction", valid_from: 1, vector: [0.8, 0.6],
    supersedes: [1], long_term: true,
})?
let query = vein.MemoryQuery { stream: 100, at: 1, text: "meet", revision: original }
let before = db.recall(query)?
query.revision = corrected
let after = db.recall(query)?
```

The first report returns Oslo and its invitation. The second returns Berlin
and the correction. The revision is transaction time. A zero query revision
selects current state. The `at` value is application time in units chosen by
the caller. Validity includes `valid_from` and excludes `valid_to`, which
defaults to the maximum unsigned 64-bit value. [Retention](history.md)
limits the revisions that remain available.

The Python [wheel example](../bindings/python/recall.py) runs the same
correction across a close and reopen. C ABI sessions accept the fields of
`Memory` and `MemoryQuery` as JSON with a 1 MiB request cap. A write returns
its numeric commit revision. A read returns a report with `revision`,
`examined`, `bytes` and `hits`.

## Contradictions and consolidation

Use a key for a specific question with one expected answer, such as a
meeting's location. Distinct active bodies for that key within the selected
stream and context mark every such hit `disputed`. This is a literal
comparison. The application decides whether the difference is meaningful.

To consolidate multiple episodes, submit a new summary with `long_term`
set to true and list the earlier claim IDs in `supersedes`. The engine
requires all targets to share the same stream and key. Each target remains
addressable through a `Supersedes` edge. Every valid correction hides its
targets before text, vector and context filtering. Multiple corrections
can form chains. An expired correction no longer suppresses its targets.
The engine leaves authorship and source verification to the application.

A positive `context` on write creates a `MemoryContext` edge to an existing
vertex. Supply the target ID on recall to restrict results to that one-hop
neighborhood at the selected revision. Removing the target with a cascade
removes its edges. A retained revision still sees the former links.

## Scoring and budgets

- Text uses the engine's word tokenizer and BM25 on eligible bodies. The
  lexical contribution is `bm25 / (1 + bm25)`.
- The first embedding fixes the stream dimension, up to 16,384. Supply
  finite, nonzero vectors. Vector retrieval uses exact cosine with a
  contribution of `(1 + cosine) / 2`.
- Supply either input alone or both for a weighted union. The text share
  defaults to `text_weight = 0.5`. A missing component contributes zero.
  Each result includes raw lexical and cosine scores.
- `decay` is a time interval. A positive value multiplies episode scores by
  `1 / (1 + (at - valid_from) / decay)`. Long-term summaries and queries
  with zero decay keep their full scores. Ties use ascending claim IDs.
- The default `limit` is 10. Recall walks only the chosen stream from
  newest to oldest and must inspect the full chain to resolve corrections.
  `max_examined` defaults to 4,096 records and `max_bytes` to 16 MiB of
  serialized record properties. Both count hidden and expired records.
  Raising them is supported up to 65,536 records and 64 MiB. Exceeding
  either budget returns `TooLarge` without partial results. The counters
  exclude the head, optional edge probes and transient allocator overhead.
  The stream head stores the total record count and encoded bytes. Each
  append checks both totals before publication. Exactly 65,536 records or
  64 MiB are allowed. Crossing either ceiling returns `TooLarge` without
  changing the stream or advancing its revision. Choose another stream ID
  for new claims at that point. Consolidation preserves provenance, so it
  consumes one additional record. Queries with smaller budgets can fail
  earlier. Use larger budgets up to both ceilings to recall a full stream.

Reserve the `VeinMemoryStream` and `VeinMemory` vertices for this API.
Raw updates or deletions of those records can break the chain. Each stored
claim is limited to 1 MiB of encoded properties and 1,024 correction targets.
Use `blood --frozen test graph/memory_tests.blood` for the fixed corpus,
historical correction, graph, budget and invalid-input checks.

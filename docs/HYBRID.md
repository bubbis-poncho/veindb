# Prepared hybrid SQL

`HybridSql.prepare` accepts this query from P3. Keep the prepared statement and
bind new values for each execution. Search indexes belong to one open database
and revision. After any commit, refresh the index before reusing the statement.

```sql
SELECT d.id, d.title, a.name, hybrid_score(d) AS relevance
FROM documents d
JOIN authors a ON d.author_id = a.id
WHERE d.year >= 2024
  AND text_match(d.content, 'renewable energy')
  AND vector_similarity(d.embedding, $query) > 0.8
  AND graph_distance(a, $organisation) <= 3
ORDER BY relevance DESC
LIMIT 20
```

With the SQL above stored in `sql`, an open `db`, two-dimensional document
embeddings and `MemberOf` edges pointing from authors toward organisation 10,
use the native Blood API as follows.

```blood
let index = db.search_index(vein.SearchOptions {
    kind: "documents", text_field: "content", vector_field: "embedding", dimensions: 2,
})?
let stmt = vein.HybridSql.prepare(sql)?
let values: Map<str, vein.HybridValue> = Map.new()
values.insert("query", .Vector([1.0, 0.0]))
values.insert("organisation", .Scalar(.UInt(10)))
let args = vein.HybridArgs { values, label: "MemberOf", direction: .In }
let result = db.hybrid_sql(index, stmt, args, vein.QueryBudget {})?
```

Each row follows the projection order. Field cells are `.Scalar(SqlValue)`.
Scores are `.Score(f64)`. Unaliased fields retain their qualified column
names. Results include `columns`, `revision`, `start` and `candidates` from
the hybrid plan. Database reads, projected cells and requested limits use
the supplied budget. The byte budget applies separately to candidate IDs
and projected rows. It does not cover the resident search index.

## Supported statement

- One aliased document source and one aliased inner join, with a document
  field on the left and the related vertex's `id` on the right. Missing,
  non-unsigned or dangling keys do not match. Aliases and fields are
  case-sensitive. Identifiers are fixed at preparation.
- Qualified scalar projections and comparisons on both sides, including
  `IS NULL` and `IS NOT NULL`. Combine predicates with `AND`. Exactly one
  text, vector and graph predicate is required. Text and vector fields
  must match the supplied index configuration.
- `text_match` uses the index's BM25 word matching. At least one query
  term must match. `vector_similarity` accepts `>` and `>=`. The threshold
  is a finite decimal in [-1, 1]. Both comparisons run before top-k selection.
  The graph bound uses `<=` and counts edges. Traversal starts at the
  bound root, follows the caller's label in the supplied direction
  (incoming by default) and includes depth zero.
- Name parameters with `$name` and bind by name without the dollar sign.
  `stmt.parameters()` lists distinct names in first-use order. Use
  `.Vector` for the query vector, `.Score` for cosine thresholds and
  `.Scalar` for text, record predicates, root ID, depth and limit. IDs,
  depth and limit take unsigned integers. An extra, missing or mistyped
  control parameter fails execution.
- Project `hybrid_score(document_alias) AS alias` once and order by that
  alias descending, followed by a positive `LIMIT`. Optional projections
  `text_score(document_alias) AS alias` and `vector_score(document_alias)
  AS alias` expose raw BM25 and cosine. The combined score uses
  `w * BM25 / (1 + BM25) + (1 - w) * (1 + cosine) / 2` with
  `HybridArgs.text_weight` defaulting to 0.5. Equal scores sort by document
  ID ascending.

This entry point takes an explicit search index and graph traversal options.
It is separate from the generic SQL dispatcher. Run
`blood test graph -k 'prepared hybrid SQL'` for the exact query, boundary
ordering, argument reuse and rejection cases.

## Candidate planning

The planner takes a primary, named or unique lookup first when available. It otherwise compares a capped ordered-index range probe, the number of matching graph IDs for a direct ID join, text posting lengths and vector count. Word and fuzzy estimates sum posting lengths up to the document count. Substring estimates take the shortest required trigram list. These estimates can differ from actual cardinalities. The query checks every residual predicate and cutoff before the final top-k selection. A non-ID graph join first builds the allowed target set for the foreign key. Its traversal work is additional to the reported document candidate count.

Search projections capture one revision and can be [explicitly refreshed](REFRESH.md) from the journal. Scalar and BM25 indexes declared in the catalog are maintained at publication. Spatial and interval projections must be rebuilt for new writes. A stale projection fails a current read.


For native `HybridQuery`, the planner can also start from `ranking.ids`. It counts distinct IDs present in the search index and selects the `.Ids` route when that set fits the candidate budget and beats or ties the estimated cost. A scalar probe that stopped at its cap gives only a lower bound, so a known, bounded ID set can win even above that count. Missing IDs and duplicates contribute no candidates. An empty list returns no hits. If another route wins, the executor intersects the smaller candidate set with the allowlist. It still checks scalar predicates, joins and thresholds before selecting the top results.

After a selective graph, scalar, vector or ID route, lexical scoring probes only the surviving documents using global corpus statistics. Inspect `HybridResult.work` for the execution counts described in [hybrid EXPLAIN](HYBRID_EXPLAIN.md). Use [SearchCache](SEARCH.md#reusing-a-declared-search-index) to keep the projection current across requests.

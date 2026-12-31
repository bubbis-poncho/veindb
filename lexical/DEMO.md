# Search without a database

Run the [two executable examples](demo_tests.blood) from the workspace root with Blood 0.0.28. They use the public API of the standalone `lexical` package and need no database, files or host capabilities.

```sh
blood --frozen test lexical/demo_tests.blood
```

## Require every word within an eligible set

The first example indexes three notes. The application computes which IDs it may return. Note 1 is a short exact match outside that set. Note 2 repeats one word. Note 3 contains both words and is eligible.

```blood
let hits = notes.search(lexical.Query {
    text: "harbor light", mode: .All, ids: .Some([2, 3]), limit: 1,
})?
```

The first hit is note 3. Apply the ID constraint and all-word requirement before taking the best hit. This avoids repeatedly fetching a wider result window and splitting source text to check missing terms. An empty allowlist returns no results. An absent list searches all indexed documents. Scoring uses corpus-wide statistics, so this filter alone does not isolate statistics across tenants.

## Weight two fields and show an excerpt

The second example places title and body in the same index with a 2× title weight and Unicode analysis. Each guide has a stable ID and both text values. The query returns one ranked list and excerpts from matching fields.

```blood
let hits = guides.search(lexical.Query { text: "CAFÉ", snippet_bytes: 12, limit: 2 })?
```

The title match in guide 2 ranks above the body match in guide 1. Each excerpt contains the original text. Slice the excerpt at a match's half-open byte range to recover `Café`. The bound is 12 bytes per matching field. See [offset semantics](ANALYSIS.md) before rendering.

The example demonstrates one ranking policy. The [synthetic comparison](RELEVANCE.md) measures the effect of this weight separately from the query syntax. Each application still determines which rows are visible and keeps the in-memory index current.

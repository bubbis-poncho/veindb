# Adaptive cosine search

Use this caller-owned projection for one vector field on one vertex kind.
The database retains the original full-precision values. The projection
can keep normalized floats, compress them to one byte per dimension, or
scan the current records when an exact cache would exceed the budget.

```blood
let options = SearchOptions {
    kind: "Doc", vector_field: "embedding", dimensions: 3,
}
let policy = VectorPolicy {
    max_bytes: 1048576,
    min_samples: 8, min_comparisons: 1024, min_saving: 4096,
    min_recall: 0.98, max_error: 0.01, audit_every: 64,
    extra_candidates: 8, max_candidates: 256,
}
let cache = db.adaptive_vectors(options, policy)?
let query = SearchQuery { vector: [0.2, 1.0, -0.5], limit: 10 }
let result = db.adaptive_search(mut cache, query)?
let hits = result.hits
let next = result.stats.plan
```

Leave `SearchOptions.storage` at its default `.Flat` and omit text and
HNSW parameters. `VectorPolicy.control` chooses the behavior.

| Control | Behavior |
|---|---|
| `.Auto` | Starts exact. Packs after measured workload and quality checks. Audits subsequent queries. |
| `.Exact` | Always searches exhaustively. Retains floats when they fit and streams otherwise. |
| `.Packed` | Explicitly accepts approximate candidate selection. Skips automatic sampling and fails if packed storage exceeds the budget. |

## Choosing and checking a representation

The planner computes the logical payload of both representations while
reading the projection. It skips experiments when packed storage exceeds
`max_bytes` or saves less than `min_saving` bytes against a full cache.
While sampling, every request gets the exhaustive answer. The same
request also runs through simulated quantization and candidate reranking.
Sampling uses the caller's actual filters and limit. Only samples with a
nonempty exact result contribute toward `min_samples` and
`min_comparisons`. The latter counts eligible vectors in those samples.

`worst_recall` is the minimum fraction of exact top results also present
in a reranked sample. `peak_error` is the largest absolute difference
between raw quantized cosine and exact cosine over all sampled eligible
vectors. Both must meet the configured limits. Until the first nonempty
sample, `worst_recall` has the initial value 1 and `samples` is zero.

After promotion, every `audit_every`th query by total call count checks
both paths and returns the exhaustive result. A failed quality check
selects exact search for the rest of that projection generation. Repeated
similar samples cannot establish recall for unseen requests. Choose
`.Exact` for guaranteed top-k membership.

Each ordinary packed request scores eligible vectors using quantized
components and keeps at most
`min(limit + extra_candidates, max_candidates)` IDs. It rereads those
vectors from the authoritative records, normalizes them, recomputes
cosine, applies inclusive or strict minimum cosine and orders by score
then ID. The returned cosine and threshold decisions are exact for the
selected IDs. A shortlist can omit a better ID and can yield fewer than
the requested number of hits. Increasing `extra_candidates` trades more
point reads for better coverage.

## Limits, telemetry and recovery

- `max_bytes` defaults to 8 MiB of retained logical payload. With d
  dimensions each flat row uses 8 + 8d bytes and each packed row uses
  16 + d bytes, including the ID and packed scaling factor. Streaming
  retains zero payload. Allocator capacity, the query, filters, top-k
  buffers and temporary conversions are extra. A replacement can coexist
  with the previous buffer until it succeeds.
- `max_examined` limits vertex records per source pass and the number of
  supplied filter IDs. `max_record_bytes` bounds one encoded source record.
  `max_candidates` also limits the requested result count. A streaming
  promotion performs a second pass. An audit of packed data point-reads
  all eligible vectors. No latency improvement is implied by compression.
- `result.used` is the representation at query start. `result.stats.plan`
  is the next one. `sampled` indicates an exhaustive check, `compared`
  counts eligible vectors and `point_reads` counts vector lookups for
  reranking or auditing. `cache.stats()` returns the last published
  measurements and decision.
- Foreign owners and changed revisions return `Conflict`. Rebuild on the
  same handle with `db.refresh_vectors(mut cache)?` after a write. This
  resets measurements and reruns the policy. A failed rebuild leaves the
  old cache unchanged. `db.undo_vectors(mut cache)?` rebuilds from the
  current records and pins exact control, including across future
  refreshes. To re-enable adaptation, construct a new cache with `.Auto`.

Run `blood --frozen test graph/adaptive_vectors_tests.blood`. The tests
include a near tie where quantization discards the winner, an audit that
detects the miss, and a wider shortlist that restores the correct result.

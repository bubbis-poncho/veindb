# Integer analytics

Use a caller-owned `ColumnCache` for repeated range aggregates over signed integer fields. A query chooses one measure and an optional independent filter column from the same vertex kind. Adaptation is local to this cache. It never rewrites authoritative records.

```blood
let cache = vein.ColumnCache.new()
let q = vein.ColumnQuery {
    kind: "Sale", measure: "amount", filter: "time",
    low: .Some(100), high: .Some(200),
}
let budget = vein.ColumnBudget { batch_rows: 512, cache_bytes: 8388608 }
let stats = db.analyze_int(mut cache, q, budget)?
```

Bounds are inclusive at low and exclusive at high. With no filter key, bounds apply to the measure. A missing or null predicate fails a bounded comparison. Absent bounds include every row of the selected kind. `matched` counts all passing rows, `count` counts non-null measures and `sum` uses checked i64 arithmetic. An empty aggregate has sum zero and absent minimum, maximum and average. The average uses f64. Wrong types and overflowing running sums return errors.

## Physical plans

- **Rows.** Decode the needed fields and reduce in vertex ID order.
- **Streaming.** Fill fixed-size column batches with the measure, filter and validity bits. Filter minimum and maximum skip irrelevant batches. Apply a 64-lane selection mask and sum matching lanes in order. Streaming bounds the additional query buffers even if the full projection would exceed memory. It still needs to read each vertex and encode each batch.
- **Build.** Execute the streaming plan and retain batches if the entire scan succeeds.
- **Cached.** Reuse retained columns and zone maps under the same open database instance and revision. Bounds can change between calls. Look at `row_reads` to distinguish source reads from `examined`, which counts the selected kind before range pruning.

The default mode is Adaptive. Start with one Rows scan to observe cardinality. A second matching query with at least 128 selected-kind rows uses Build if the estimated projection fits. Later queries use Cached. Changing projection, revision, owner, batch size or lowering the budget below this cost evicts the old representation. The policy uses observed cardinality and storage cost, without timing predictions. Force Rows or Streaming for a one-off scan. Use `cache.clear()` to release all pages.

## Budgets

A batch holds 1–65,536 rows. The cache charges 17 bytes per reserved row and 192 bytes per page for metadata. This is a projection accounting budget. Allocator behavior, query strings, one temporary working batch, decoding buffers and storage-engine memory are additional. Set `cache_bytes` to zero to disable retention. More than `max_examined` vertex reads on a source scan or selected-kind rows during cache reuse fail the request. `max_record_bytes` restricts individual vertex payload sizes after the storage engine returns them. Row shape, ID order, record sizes and query selectivity affect caching and pruning.

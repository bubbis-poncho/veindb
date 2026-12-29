# Typed analytical pages

`Database.analyze_numeric` computes count, sum, minimum, maximum and
average for one numeric field, optionally filtered by a second field.
It uses the selective [vertex reader](CODEC.md) and the existing
[columnar budgets](COLUMNAR.md).

```blood
let cache = NumericCache.new()
let q = NumericQuery {
    kind: "Measurement", measure: "temperature", datatype: .Float,
    filter: "observed", filter_type: .Timestamp,
    low: .Some(.Timestamp(1700000000000000)),
    high: .Some(.Timestamp(1700086400000000)),
}
let budget = ColumnBudget { batch_rows: 512, cache_bytes: 1048576, promote_rows: 2048 }
let result = db.analyze_numeric(mut cache, q, budget)?
let .Float(total) = result.sum else { fail Error.InvalidRecord }
```

Measures accept `.Integer`, `.Unsigned` and `.Float`. Filter fields also
accept `.Timestamp` in epoch microseconds and `.Bool` with false ordered
before true. Use `low: .Some(.Bool(true))` to select true rows. Bounds
match the filter type exactly, include the low end and exclude the high
end. Omit the filter name to apply the bounds to the measure. A repeated
measure name also uses the measure type. The default type is float.

`matched` counts rows passing the predicate. `count` counts non-null
measures among those rows. An absent or null filter fails a bounded
predicate. A non-null field of the wrong type rejects the query. Empty
inputs have a typed zero sum with no minimum, maximum or average.

## Representation and precision

Pages hold two contiguous 64-bit columns and validity flags. Signed
integer lanes compare directly. Unsigned lanes use a sign-bit bias,
preserving all 64 bits for comparisons, minimum, maximum and sum. Floats
map finite binary64 values into numeric order, with the two zeros equal.
Zone maps skip disjoint pages. Each matching group of up to 64 lanes
produces a bit mask for aggregation.

Integer addition is checked at each row. Float reduction uses Neumaier
compensation in source order across pages. Overflow or a nonfinite sum
rejects the result. Average uses floating point even for integer input,
so very large integer averages can round. Use integer minor units with
checked sums for exact fixed-scale totals.

## Choosing a plan

- `.Rows` decodes selected fields and reduces directly. `.Streaming`
  builds one bounded page at a time and discards it. Both explicit modes
  clear the retained cache on success.
- `.Adaptive` starts with direct reads. `prior_rows` tracks cumulative
  observations of the requested kind across successful source scans
  for the same handle, revision, projection, types and batch size.
  Once that count reaches `promote_rows` and the projected pages fit,
  the next call uses `.Build`. Later calls use `.Cached`, including
  requests with different bounds. A write starts a new observation
  period. Call `cache.clear()` to discard the projection and measurements.
- The budget charges 17 bytes per lane plus 192 bytes per page, including
  unused lanes on the final page. The limit covers retained logical
  storage. A replacement can coexist with the old pages until success.
  Temporary decoding, allocator capacity and storage-engine buffers are
  additional. The page size must be in 1 through 65,536.
- The original source row count and largest encoded record are checked
  before cache reuse. Tighter scan limits remain effective even when
  unrelated vertex kinds account for some of the source reads. Failed
  scans and reductions leave the previous cache unchanged.

Run `blood --frozen test graph/column_numeric_tests.blood graph/columnar_tests.blood`
to compare paths and exercise typed bounds, numeric precision, overflow,
promotion, budgets and revision changes.

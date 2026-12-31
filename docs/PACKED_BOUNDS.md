# Exact cosine search with packed bounds

Use `.BoundedExact` when you have a current packed projection and source
lookups are expensive. It visits every eligible packed vector. Only the
original record can supply a returned score. A row is skipped if its entire
score interval proves it cannot change the result or the count of rows
passing the cosine threshold. The default `.Exact` policy and graph recall
audits retain their independent exhaustive path.

```blood
let options = vein.SearchOptions {
    kind: "Doc", vector_field: "vec", dimensions: 384, storage: .Packed,
}
let index = db.search_index_bounded(options, vein.QueryBudget {})?
let query = vein.SearchQuery { vector: embedding, limit: 5 }
let work = vein.SearchWork {}
let policy = vein.SearchPolicy { mode: .BoundedExact }
let hits = db.search_with_policy(mut index, query, policy, mut work)?
```

The same policy works with `db.cached_search_with_policy` on a declared
search index. Use a vector-only query with `ef = 0`. The usual owner and
revision checks run first. An ID allowlist deduplicates IDs before lookup.
Both `.Packed` and `.HnswPacked` support the bounds. No approximate graph
walk runs. Flat and full-precision HNSW projections, and vectors longer
than 65,536 components, use exhaustive search. Missing or unusable bounds
cause individual authoritative reads.

## Work and storage

- `work.strategy == .BoundedExact` means the interval scan ran.
  `bounded` counts evaluated packed dot products, `pruned` counts saved
  lookups and `source_reads` counts full-vector record fetches. In this
  strategy, `source_reads + pruned` equals the number of eligible vectors.
  `cosines` includes the packed and authoritative scores. `qualified`
  includes every vector passing the threshold before top-k truncation.
- The [packed builder](../graph/search_bounds.blood) retains a single f64
  upper bound on the reconstruction error. The estimated cost includes
  eight additional bytes per packed node, also for retired routing nodes.
  A topology hit restores links only. It repacks current normalized
  vectors and recomputes their bounds. Replacements, unlinked recent rows
  and full rebuilds use the same code. No new disk data or cache version
  is required.
- Prefer exhaustive scoring if near ties dominate, k approaches the
  eligible population, or lookup and decoding costs are low. With equal
  scores a top-k tie cannot be pruned by rank. Scoring both representations
  can cost more than a single exhaustive pass.
- Exactness assumes an intact database and matching projection. A source
  record skipped by the interval test is never loaded, so an otherwise
  detectable read error or latent corruption of that record may go
  unobserved. Use the existing exhaustive path or a scrub for verification.

## Why the interval contains the exhaustive score

The target is the **same binary64 score as VeinDB's exhaustive search**.
Let x and q be the stored and query vectors after the existing deterministic
scale-first normalization. The source and declared fragment use the same
numbers and normalization, including their rounding. Let p be the binary64
reconstruction of the signed packed bytes times their per-row gain.
The real dot products of those represented numbers satisfy

```text
|x·q − p·q| ≤ ‖x − p‖₂ ‖q‖₂.
```

Using the actual reconstructed vector avoids assuming a particular
quantizer error or exact unit norm. The remaining bounds account for
floating-point evaluation. They assume IEEE binary64 with round to nearest,
correctly rounded square root, and no unsafe floating-point reassociation.

For dimension d in [1, 65,536], set E = 2⁻⁵² and G = 256d²E.
The integer square fits exactly and the division by 2⁴⁴ is exact.
For a result of magnitude at most M, M ≥ 1, use the conservative absolute
rounding allowance ME. This also covers cancellation and subnormal results.

1. Scaling by the largest absolute input yields components of magnitude at
   most one, including an exact magnitude one. Their sum of squares is at
   least one, so |xᵢ| and |qᵢ| are at most one. A peak code has magnitude
   127 and the squared integer codes sum exactly at these dimensions.
   Consequently |pᵢ| ≤ 2, allowing for gain and reconstruction rounding.
2. A rounded residual component differs from xᵢ − pᵢ by at most 4E and has
   magnitude at most four. The difference between its rounded square and
   the ideal square is bounded by (4 + 3)4E + 16E ≤ 48E. Each partial
   sum of squared residuals stays below 32d, since each summand is at
   most 16 and each addition incurs at most 32dE. Thus the absolute error
   in the sum is at most 48dE + 32d²E ≤ 80d²E. This also bounds the
   simpler squared query norm.
3. For either sum s, the code computes `sqrt(s + G) + G`. The first
   addition can round down by at most 32dE, leaving its argument above
   the true squared norm. The root and final addition each err by at most
   8dE, so the second G ensures an upper bound. Each resulting upper
   norm is at most 8√d.
4. Either dot product has products of magnitude at most two and partial
   sums below 4d. Its total error is at most 4dE + 4d²E ≤ 8d²E.
   Clamping to [−1, 1] cannot increase the distance between two scores.
   The product of the two upper norms incurs at most 64dE rounding
   error. Adding 4G and computing either interval endpoint each cost
   at most 128dE. The allowance 4G exceeds 16d²E + 320dE, covering
   both dot products and all interval arithmetic. A radius of two or
   more is discarded and the original row fetched.
5. The upper endpoint can reject a row below the minimum, or equal to
   the minimum for a strict comparison. A rank rejection additionally
   requires a full result, an upper endpoint **strictly below** the
   current kth score, and a lower endpoint proving qualification. It
   increments `qualified` exactly once. All ambiguous rows take the
   original full-precision path with the same score and ID tie breaker.

The numeric argument is an analytical bound. The [differential tests](../graph/search_bounds_tests.blood)
compare ordered IDs, scores, qualification counts and work counters with
both exhaustive policies and cover the lifecycle of the packed projection.

```sh
blood --frozen test graph/search_bounds_tests.blood graph/search_policy_tests.blood
```

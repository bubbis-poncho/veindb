# Certified cosine decisions

Use `db.certified_cosine` to obtain ordered IDs and a threshold count for the
mathematical cosine of the **original decoded binary64 coordinates**. This is a
separate opt-in Blood API. All existing search policies keep their binary64
score contract, including [bounded exact](PACKED_BOUNDS.md).

```blood
let index = db.search_index(vein.SearchOptions {
    kind: "Doc", vector_field: "vec", dimensions: 2, storage: .Packed,
})?
let query = vein.SearchQuery { vector: [1.0,0.0], limit: 1, min_cosine: 1.0 }
let result = db.certified_cosine(index,query,vein.QueryBudget {})?
```

If ID 1 stores [134217728,1] and ID 2 stores [134217728,0], the ordinary
normalization gives both a cosine score of 1.0. The mathematical cosine of ID 1
is strictly less than 1. The call above returns `ids == [2]` and
`qualified == 1` for this pair.

## Contract

- Supply a current index owned by the database. Flat, packed, HNSW and packed
  HNSW projections all participate. The search traverses every active vector,
  including the recent tail. It skips retired nodes and uses no approximate
  routing or packed screening. It rereads each eligible original record.
- Each query and source vector has 1 to 65,536 finite coordinates and at
  least one nonzero entry. Pass an empty text query and `ef = 0`. Decimal
  text goes through the normal VeinDB decoder before the guarantee begins.
- `ids` contains at most `limit` qualifying IDs, ordered by decreasing
  mathematical cosine with increasing ID on ties. The result omits scores.
  It makes no promise about rounding the cosine to a display value or
  recovering precision lost during ingestion.
- `qualified` counts all qualifying vectors before truncation. Equality
  qualifies unless `strict_cosine` is set. `refined` counts all exact
  candidate evaluations, including rows below the cutoff. This implementation
  always uses the exact arithmetic path. There is no floating-point prefilter.
- `examined` counts all visited projection nodes, including retired ones,
  or every allowlist input, including repetitions, missing IDs and IDs
  without vectors. Only the first occurrence of an eligible ID is evaluated.
  An empty allowlist returns an empty answer after query validation.
- `peak_bytes` is the maximum logical reservation described below. An
  insufficient budget fails the entire request with `Error.TooLarge`.
  Wrong owner and stale generation produce `Error.Conflict`. Invalid vectors
  or text fail with `Error.InvalidRecord`, invalid thresholds, zero limit and
  nonzero beam with `Error.InvalidLimit`. Oversized dimensions produce
  `Error.TooLarge`. Missing indexed records and inconsistent source shapes
  fail with `Error.Corrupt`. Codec and storage failures propagate.
- `db.certified_cosine_until(index,query,budget,cancel)` additionally
  accepts a `(QueryStats) -> bool` callback. It polls during traversal,
  every 1,024 coordinates, while ordering output and before returning.
  `QueryCancelled` reports examined and matched counts. A call either returns
  a complete answer or fails, so the callback's `returned` count stays zero.

## Numerical argument

The [integer routines](../graph/certified_math.blood) use the bit pattern of
each input. Define S = 2¹⁰⁷⁴ and let Q = S q and X = S x denote the integer
vectors. For exponent field E and fraction field F the unsigned magnitude
of a scaled coordinate is F when E = 0, and (2⁵² + F) × 2^(E−1)
otherwise. The sign bit gives the sign except that either signed zero is
zero. This is the binary64 representation identity, including subnormal
values. S itself never needs to be represented as a float.

Write A = Q·Q, B = X·X and D = Q·X. Since A and B are positive, the cosine
s has the sign of D. The function s ↦ s |s| is strictly increasing on the
entire real line. Multiplication by the common positive A preserves order.
A candidate therefore has the signed rational order key

```text
A s |s| = D |D| / B.
```

For t = min_cosine let T = S t using the same bit decomposition. Its
comparison key is A T |T| / 2²¹⁴⁸. The denominator of this key is a single
bit at position 2,148. A zero numerator has positive sign for ordering.
Signs decide comparisons first. Within a sign, integer cross-products
compare absolute values, reversing the order for negative values. Exact
equality leaves the strict cutoff and smaller-ID tie rules unambiguous.
No square root, normalized vector, floating-point dot product or rounding
mode is involved in this comparison.

### Carry and allocation bounds

1. A finite binary64 coordinate scaled by S has magnitude strictly below
   2²⁰⁹⁸. A sum of at most 2¹⁶ absolute products is strictly below 2⁴²¹².
   This bounds the two nonnegative accumulators for positive and negative
   dot contributions separately, including every prefix. Each fits 132
   little-endian 32-bit words. Cancellation subtracts the smaller sum from
   the larger after the last term.
2. Products of 53-bit mantissas use four products of at most 32 bits per
   factor. Each fits an unsigned 64-bit word. To place a product, split it
   into two 32-bit pieces before shifting each by at most 31 bits. The
   low part of a carry plus a destination word is below 2³³. The remaining
   shifted high part is below 2⁶³, so adding the carry from that sum and
   the upper part of the shifted low piece stays below 2⁶⁴. Propagation
   cannot reach a word outside the accumulator by the preceding bound.
   Subtraction adds one radix unit before removing the subtrahend and
   borrow, so the temporary is in [0, 2³³).
3. Long multiplication uses an unsigned 64-bit temporary. For radix
   R = 2³², one digit times another plus the current result digit and
   incoming carry is at most (R−1)² + 2(R−1) = R²−1. The outgoing carry is
   at most R−1. The final carry of row i occupies an unused word at
   i + length(second factor). Leading zero words are stripped before
   length-first unsigned comparison. Skipping zero factors changes no sum.
4. A squared dot takes at most 264 words. The squared threshold before
   multiplication by A takes at most 68 since |t| ≤ 1. Its product with A
   takes at most 200. A denominator takes at most 132. No cross-product
   allocation exceeds 396 words. Zero uses an empty vector after trimming.

### Ordering invariant

The [executor](../graph/certified_cosine.blood) checks qualification first,
incrementing the count once per qualifier. The heap orders slots by the
reverse of the total output order. After any input prefix, the heap holds
the best min(limit, qualifying count) candidates in that prefix. An
incoming qualifier enters an unfilled heap. In a full heap it replaces the
worst occupant only when it precedes that occupant in the total order.
This proves the invariant by induction, including ties at the truncation
boundary. Removing the worst repeatedly and filling the result from the end
gives the requested order.

## Limits and costs

Let d be the dimension, n the number of projection nodes, f the raw number
of filter entries (zero for a full scan), and c the number of examinations
(f when filtered, n otherwise). Reserve r = min(limit, n, c) rank slots.
Admission checks c against `max_examined` and f + r against
`max_buffered_rows`. Both tests use the worst case, even if some entries
will be duplicates or will fail the threshold.

The logical byte reservation is

```text
16,384 + 16 d + 32 f + 2,048 r + 8 m
```

where m is the largest encoded source record read so far, initially zero.
The per-slot allowance includes up to 396 32-bit words of numerator and
denominator payload, both vector headers, an ID, sign, heap bookkeeping
and output ID. Arithmetic scratch covers the cutoff, one candidate, the
accumulators, two temporary cross-products and bookkeeping. The dimension
allowance covers coordinate payloads. Filter entries and source decoding
receive separate allowances. The dimension has an explicit bound. Every
other size product is checked against remaining capacity before multiplying.
The storage layer supplies the raw record before its length can be checked.
The check runs before decoding that record. Index storage, caller-owned
inputs, allocator capacity and metadata, runtime stack, parser internals and
storage-layer buffers lie outside this logical accounting. It is not a
resident-memory limit.

This is an exhaustive reference path for callers who need the stronger
decision contract. Each eligible vector costs one original record read
and linear coordinate work, plus bounded integer products and up to
logarithmic heap work per qualifier. A packed projection does not
accelerate the arithmetic. [Focused tests](../graph/certified_cosine_tests.blood)
exercise signed cutoffs, maximal carry, subnormal residuals, threshold
neighbors, ties, budget failures, cancellation, stale owners and active
rows after refresh.

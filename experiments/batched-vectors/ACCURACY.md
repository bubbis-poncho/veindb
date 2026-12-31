# Which cosine is exact?

**There are two useful promises.** VeinDB currently promises agreement with the exhaustive binary64 calculation. A separate capability could order results by the mathematical cosine of the finite binary64 coordinates received by the engine. A user who saves the top hit, or gates a match on a hard threshold, can observe the difference.

The [documented target](https://github.com/bubbis-poncho/veindb/blob/c7d6010/docs/PACKED_BOUNDS.md#L53-L69) includes scale-first [normalization and the ordered dot product](https://github.com/bubbis-poncho/veindb/blob/c7d6010/graph/search_vectors.blood#L45-L87), clamping, and [smaller ID for a score tie](https://github.com/bubbis-poncho/veindb/blob/c7d6010/graph/search.blood#L125-L138). The packed residual encloses this calculation. Kamome's [Theorem 3.1](https://arxiv.org/html/2612.43440v1#S3.SS5) orders squared Euclidean distances exactly over the original finite binary32 inputs. Even where all inputs fit binary32, the operations and specification differ. Converting to unit vectors in floating point can already lose the decisive information.

## Three small fixtures confirmed in native Blood

Let A = 134,217,728. Store two vertices, IDs 1 and 2, in that order. The first query in each fixture returns both in score order. Another asks for one. The two remaining queries exercise inclusive and strict thresholds. The reported orders below use the no-threshold query.

| Case | Query | ID 1 | ID 2 | Engine order | Mathematical order |
|---|---|---|---|---|---|
| False tie | (1,0) | (A,1) | (A,0) | 1, 2 | 2, 1 |
| Real tie broken by rounding | (1,1,1) | (3,1,1) | (1,1,3) | 2, 1 | 1, 2 |
| Strict reversal | (1,1,1,0) | (A,A,3A,1) | (3A,A,A,0) | 1, 2 | 2, 1 |

In the first case, ID 1 scores A / √(A² + 1), which is strictly below 1. ID 2 scores exactly 1. VeinDB computes 1.0 for both. With an inclusive minimum of 1, the engine count is two, the mathematical count is one. In the second case the two dot products and norms agree exactly before rounding. In the third case both dot products are 5A and ID 1 has a strictly larger norm. The engine's top pair in each of the last two examples has scores 0.8703882797784892 and 0.8703882797784891.

The agreement of exhaustive and bounded policies is good evidence for the existing compatibility promise. These constructed examples give no estimate of the prevalence of such differences in applications. Inspect [the native summary](results.txt) and the [independent exact calculations](cosine_oracle.json).

## An opt-in path to stronger decisions

For a nonzero vector x and query q, put d = q·x. The order and ties of cosine s are exactly those of

```text
s |s| = d |d| / ((q·q)(x·x)).
```

The transformation is strictly increasing on the full signed interval. Apply it to the minimum too. Without the sign, negative cosines would rank incorrectly. Each finite binary64 number is a dyadic rational. Exact comparisons can therefore avoid computing a square root. They must start from the original decoded coordinates, before normalization.

[The candidate](certified_cosine.py) uses outward rounding to bound every operation. A weak, underflowed or overflowing enclosure forces a wider interval. Only ambiguous membership and ranking comparisons request rational arithmetic. The top-k scan resolves ambiguity **before dropping a row**, including displacement at the kth position. A rerank of the ordinary top k would miss a discarded winner. It uses a different representation from [the reference](cosine_oracle.py), which scales each vector to integers with a common power-of-two denominator and ranks every row. The harness also checks interval containment candidate by candidate. Both use Python exact integers and fractions.

| Probe | Queries | Candidates | Candidates needing exact refinement | Reference disagreements |
|---|---:|---:|---:|---:|
| Explicit examples | 9 | 18 | 17 | 0 |
| Permutation ties | 648 | 1,296 | 1,296 | 0 |
| Ordinary generated integers | 64 | 3,072 | 0 | 0 |
| Powers from underflow to overflow ranges | 80 | 400 | 268 | 0 |
| Repeated identical rows | 1 | 1,024 | 1,024 | 0 |
| **Total** | **802** | **5,810** | **2,605** | **0** |

[Counts](certified_cosine.json) are for an isolated Python prototype. Few fallbacks on ordinary data say little about the cost of constructing intervals. The ordinary probe uses dimension 32. The native performance study uses the current binary64 contract throughout.

For a first native experiment, offer ordered IDs and a qualification count through a separate explicit API for valid nonzero inputs. State that the decisions refer to decoded coordinates. Exact decimal source text and correctly rounded score presentation each require another specification. Require a reviewed bound on arithmetic workspace, proof of compiler rounding assumptions, a slow path or typed resource error for every ambiguous comparison, and independent exhaustive validation. Do not reuse the existing packed pruning argument for this new contract without bounding normalization error as well. Keep the existing APIs stable.

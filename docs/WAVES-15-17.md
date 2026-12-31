# Endpoint counts, live graphs and sparse projection builds

The [assessment](../experiments/graph-layout/ASSESSMENT.md) and [original experiments](../experiments/graph-layout/REPRODUCE.md) are frozen at [3a73bc8](https://github.com/bubbis-poncho/veindb/commit/3a73bc8edd08f0c5936cd62888ca8c1f5eaf6e9a). They cover the OpenAI manuscript and Lean result, RadixGraph v2 and its implementation, 51 synthetic cases, 24 file pairs from repository history and a finite model of watch updates. Those results describe research prototypes. This roadmap requires separate evidence for the implementation users receive.

## Delivery plan

| Stage | Scope | Acceptance |
|---|---|---|
| 15A | Count trails with two known endpoints. Choose a bounded intersection or point lookups. Allow reuse of a matching projection. | Match ordinary rows and the general scalar executor. Check both orientations, same-edge exclusion, kinds, filtering, limits, stale projections, cancellation and skew. Aim for ≥2× over the faster existing path on large and history cases. Reject more than 5% median loss on small controls. |
| 15B | Keep small per-source edits against compressed sparse rows. | Avoid a source reread after one edit on a 100,000-edge hub with 64 KiB of overlay space. Require ordered parity after every update, including retractions and deletion followed by reuse. Preserve the old view on failure. |
| 15C | Reuse dense visitation marks after changes and bound compaction by the update and read workload. | Exercise 1, 8 and 128 walks per refresh, sparse IDs, unrelated roots, new vertices, multi-hop order, broad churn, fallback and rebasing. Target ≥20% total improvement on the hot hub and ≤5% median regression on low-degree controls. |
| 16 | Maintain exact counts for the two named endpoints on committed revisions. | Seed the 4,096-file Imports pair under the default cap. Match independent results through simultaneous edits, coalescing, cascades, merges, failed pages and retention loss. |
| 17 | Narrow sparse destination lookups during projection construction. | Compare 8, 12 and 16 bits, hashing and binary search. Verify complete CSR equality. Require ≥15% median build-time gain on held-out sparse workloads before enabling automatic selection. Skip dense or concentrated layouts. Account for temporary storage. |
| G | Validate the combined revision against independent controls. | Preserve filesystem-only capabilities, dependency lock, format, logical work and error contracts. Run paired benchmarks, validator controls, all core and example tests, lint, type checking, smoke, capacity, descriptors, five clients, binary sizes, feature consumers and IR exclusions. Verify both main branches. |

Performance targets apply to the stated fixtures on the qualification host. No production service latency or write throughput follows from isolated traversal and build timings. If a target is missed, retain its measurements, investigate and repeat with the same controls. Broader automatic routing needs representative consumer traces.

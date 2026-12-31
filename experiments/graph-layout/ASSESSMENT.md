# The next graph experiments for VeinDB

**Decision memo · 31 December 2026 · VeinDB [3a73bc8](https://github.com/bubbis-poncho/veindb/commit/3a73bc8edd08f0c5936cd62888ca8c1f5eaf6e9a) · research only**

## Recommendation

Build two changes against the existing ordered edge indexes. Give a query with two known endpoints a way to count shared neighbors directly. For a changing hub, keep a short ordered list of edits and retain dense traversal marks. Both can work over the current storage format. A small optional ID lookup table deserves a separate trial. Replacing the whole storage engine with a radix tree has a much weaker case.

The product opportunity is to ask the same dependency question on a fresh store, a reused projection and a live subscription, with matching answers at a named revision. For example, a code intelligence service can ask which files are repeatedly changed together, then track the count as commits arrive.

## What the sources establish

I checked [the linked OpenAI manuscript](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/preprints/The-Exponential-Time-Hypothesis-is-False-October-25-2026/paper.pdf) against the earlier assessment. The repository head and PDF digest are unchanged. Its [source](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/preprints/The-Exponential-Time-Hypothesis-is-False-October-25-2026/build/main_full_version.tex#L45-L86), [Lean scope](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/docs/378.md), [comparator configuration](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/ComparatorChallenges/SubexponentialSAT.json) and [solution theorem](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/OAI/Algorithms/SubexponentialSAT/SqrtLogSpace/Final.lean#L74) concern exact counting on bounded-width Boolean formulas. The size variable counts Boolean variables. The formalized bound is weaker than the paper's sharpest bound. [OpenAI's announcement](https://openai.com/index/building-scientific-understanding-with-academic-communities/) leaves practical applications open. No Lean build or solver evaluation was performed. The PDF SHA-256 is `5b1612dc2eebb2cad5b4cbe62d1fed2982f01ab1908c26f70010a651487e8123`.

The useful transfer is methodological. Specify which ordered trails count independently, then check every optimized execution against that specification. Ordinary equality joins, adjacency intersection and local updates already have direct database algorithms. None of the numbers below comes from SAT. [Waves 12–14](https://github.com/bubbis-poncho/veindb/blob/3a73bc8/docs/WAVES-12-14.md) already implemented global join and trail counts, their watches, grouped polling and bounded exact search.

[RadixGraph v2](https://arxiv.org/abs/2601.01444v2), revised 22 January 2026, has the stronger engineering connection. It uses a vertex directory whose layer widths depend on the input, dense destination offsets and [per-vertex snapshots with an edit log](https://arxiv.org/html/2601.01444v2#S3.SS3). Its amortized update bound covers the in-memory edge structure after finding the vertices. [The study](https://arxiv.org/html/2601.01444v2#S4.SS1) typically used 64 threads on a dual-socket machine with 250 GB of RAM. Those throughput figures cannot predict VeinDB's durable commit times.

The authors' [C++ project](https://github.com/ForwardStar/RadixGraph/tree/9feba538841c000364b07117c2494646ab0b0740) targets weighted graphs. Its [ID type and edge layout](https://github.com/ForwardStar/RadixGraph/blob/9feba538841c000364b07117c2494646ab0b0740/src/utils.h#L39-L47) and [insert, update and delete calls](https://github.com/ForwardStar/RadixGraph/blob/9feba538841c000364b07117c2494646ab0b0740/src/radixgraph.cpp#L61-L96) use 32-bit IDs, distinct operations and a zero weight for deletion. [Reading a log](https://github.com/ForwardStar/RadixGraph/blob/9feba538841c000364b07117c2494646ab0b0740/src/radixgraph.cpp#L161-L179) resolves newest entries by destination. VeinDB needs stable 64-bit IDs, direction, labels, properties, explicit tombstones, ordered traversal, owner and revision checks, and durable publication. We inspected the authors' implementation without linking or executing it. All prototypes here use the existing VeinDB dependency lock.

There is relevant prior work on adaptive graph layouts in [GraphTango](https://arxiv.org/abs/2212.11935) and graph processing through joins and intersections in [EmptyHeaded](https://arxiv.org/abs/1503.02368). A claim of algorithmic priority would require different evidence.

## 1. Count shared neighbors when both endpoints are known

```cypher
MATCH (a:Project)-[:Uses]->(h:Tech)<-[:Uses]-(b:Project)
WHERE a.id = 0 AND b.id = 1
RETURN COUNT(*)
```

[The scalar executor](https://github.com/bubbis-poncho/veindb/blob/3a73bc8/graph/trail_count.blood#L128-L187) scans every vertex and the selected labels. This is productive for a global total. With both endpoint IDs supplied, it does work unrelated to the requested pair. [The ordinary row plan](https://github.com/bubbis-poncho/veindb/blob/3a73bc8/graph/pattern.blood#L332-L351) can start with one primary lookup. We timed both the scalar count and the number of rows returned by the same pattern with `RETURN h.id`.

We tried four specific alternatives. The merge reads two sorted adjacency prefixes. The probe reads the first prefix and calls the existing edge lookup for each candidate. The adaptive version reads at most 65 IDs per arm initially, merges two complete short lists, probes from the complete side if only one is short, and restarts a full merge when both are long. The projection uses two rows of an already built immutable compressed sparse row index (CSR). Every alternative checks the endpoint and matching hub kinds on valid input and excludes reuse of the same stored relationship. An ordinary breadth-first walk would collapse repeated visits and mishandle some self-loops.

**Microseconds per query.** Each cell is the median across three independent store medians. Each store has one warm-up and 18 measured rotations per method. The last column excludes initial projection construction. Full default budgets were tested separately. Timed reference queries used higher limits so both could finish.

| Workload | Degrees | Current count | Current rows | Merge | Probe first | Adaptive | Reused CSR |
|---|---:|---:|---:|---:|---:|---:|---:|
| Small | 32 / 64 | 35.1 | 146.3 | 24.1 | 41.2 | 24.1 | 4.74 |
| 2,048 unrelated edges | 32 / 64 | 400.7 | 431.4 | 39.3 | 47.8 | 39.2 | 5.03 |
| 32,768 unrelated edges | 32 / 64 | 5,927.6 | 697.8 | 54.5 | 54.6 | 54.2 | 3.23 |
| 32,768 extra edges into hot hubs | 32 / 64 | 5,799.0 | 13,602.7 | 55.1 | 55.2 | 54.1 | 3.26 |
| Wide second arm | 32 / 32,832 | 6,767.6 | 699.8 | 1,554.4 | 53.8 | 79.2 | 3.30 |
| Wide first arm | 32,832 / 32 | 7,010.3 | 672,930.0 | 1,582.7 | 3,855.0 | 80.0 | 4.11 |
| Both exceed sample | 160 / 192 | 93.7 | 1,427.9 | 39.3 | 50.8 | 62.0 | 5.03 |
| Existing Imports pilot | 3 / 3 | 1,797.3 | 82.2 | 38.8 | 21.4 | 38.3 | 0.88 |

The Uses workloads share 16 targets. One is deliberately the wrong kind, leaving 15. A separate same-ID control returned zero. On [VeinDB's 4,096-file fixture](https://github.com/bubbis-poncho/veindb/blob/3a73bc8/pilot/measure.blood#L3-L24), files 1 and 3 share just one importer, file 0. The current count examined 16,384 records, while its ordinary row counterpart examined 13. The existing trail watch exceeded its default state limit on this pair. Both wide cases exceeded the default scalar count budget. No production query budget was implemented in the experimental routes.

The 32,768-unrelated-edge case illustrates a meaningful control. The adaptive method took about **one thirteenth** the time of the faster existing request. The much larger ratio against the scalar count alone would overstate the opportunity. Building the projection took 3.60 ms. At those medians its reuse starts to pay after about 71 similar queries without intervening edits. This is a calculation, not a measured mixed-workload crossover.

### Repository history as an independent workload

We extracted 262 Blood file paths and 97 non-merge commits affecting them from the pinned repository, with 601 file-to-commit links. Renames count by path. Among 34,191 file pairs, 20,303 shared no commit, 12,690 shared one and 1,198 shared several. We sampled eight pairs spanning combined degree from each group. This stratified sample intentionally gives rare overlaps more weight. It is a real graph with a designed query mix, not production traffic.

Across three fresh stores, every result matched the Git-derived intersection. The median of the per-pair timings was **104.0 µs** for scalar count, **72.4 µs** for returned rows, **21.5 µs** adaptive, **12.2 µs** probing from the first side, and **0.52 µs** using a built projection. Building the projection took 73.0 µs. First-side probing was the fastest unprojected option on all 24 sampled pairs, with a median **6.17×** advantage over each pair's faster existing path. Degrees in this sample were 1–11. The reversal in the wide-arm trial explains why always probing from the first side is unsafe as a performance policy. Test a tiny-first-list shortcut before sampling both sides.

## 2. Keep a small ordered edit list for high-degree sources

[DynamicProjection](https://github.com/bubbis-poncho/veindb/blob/3a73bc8/graph/dynamic.blood#L171-L223) already has an immutable baseline plus changes. It collects the IDs of edited sources, scans **every current neighbor of each dirty source**, then gap-encodes a replacement row. [One changed row](https://github.com/bubbis-poncho/veindb/blob/3a73bc8/graph/dynamic.blood#L233-L277) also moves traversal to a general visited set.

The prototype reads the same committed journal. It keeps an ordered list of final additions and removals against the original row, dropping an edit when it restores the baseline. A read merges the two streams. We tested the ordinary visited set and the existing dense mark approach. No new persistent index, WAL change or background process was needed.

**Microseconds.** Refresh and traversal are timed separately. Combined figures sum measured phases for each revision before taking medians. A full walk returns the root and every live neighbor. The direct option queries the database without updating a projection. A previously built projection is assumed for all other paths.

| Starting degree | Current refresh | Edit list refresh | Current refresh + full walk | Edits + set walk | Edits + dense marks | Direct full walk |
|---|---:|---:|---:|---:|---:|---:|
| 3 | 8.93 | 1.43 | 9.19 | 1.63 | 1.55 | 5.64 |
| 32 | 10.31 | 1.34 | 11.20 | 2.18 | 1.61 | 20.84 |
| 1,024 | 70.83 | 1.36 | 79.99 | 12.10 | 4.79 | 99.63 |
| 100,000 dense IDs | 5,897.52 | 2.56 | 7,133.65 | 1,283.80 | 290.24 | 7,766.41 |
| 100,000 spaced IDs | 6,180.34 | 3.32 | 7,444.93 | 1,280.56 | 282.82 | 7,682.71 |

The dense hub showed **24.62×** median paired improvement for refresh plus a full walk. The three run-level ratios were 24.87×, 24.62× and 24.13×. In contrast, the full walk *alone* with the simple edit list and ordinary visited set took 1.278 ms versus 1.175 ms today. Keeping dense marks reduced that stage to 0.287 ms. A query returning at most nine visits took 3.14 µs including delta refresh versus 71.73 µs direct. The first dense projection build took a median 17.72 ms. For infrequent short walks, going directly to the live index remains a strong choice.

Each store used one hub and 24 single-edge revisions. The sequence interleaved removals and insertions, updated an existing edge's properties eight times, then restored the starting topology. An independent Python set model checks degrees and patch sizes. All 360 revisions produced identical rows, order, depths and truncation for both limits across direct, current and both experimental walks. A single removal on either 100,000-edge hub failed today's 64 KiB refresh budget and preserved the old revision. The successful unrestricted dense refresh retained 100,039 logical bytes for that row. The edit-list experiment charged a model of 128 bytes plus 16 per old and staged edit. It held at most eight edits and passed its modeled cap. These charges are estimates of logical payload. Resident memory was not measured.

**Scope matters.** The helper handles one source, a single outgoing label, existing vertex IDs, one change per revision, a one-hop walk and a read-only baseline. Its sorted vector takes work linear in the number of pending edits. No general compaction, concurrency or constant-time guarantee is implied. The dense-mark path benefits from warmed scratch. Commit, synchronization and load time are excluded. [Cascading a delete](https://github.com/bubbis-poncho/veindb/blob/3a73bc8/graph/write.blood#L139-L178) currently scans forward keys and may record only the deleted vertex. A production overlay must suppress old edges after deletion and ID reuse, even when individual unlinks are absent.

## 3. Narrow the search window for sparse IDs

VeinDB [already resolves dense IDs directly](https://github.com/bubbis-poncho/veindb/blob/3a73bc8/graph/projection.blood#L5-L21). We first modeled full pointer-array radix layers over 65,536 keys. On the seeded sparse 32-bit sample, the optimized five-level-or-shallower model used 24,636,160 bytes for pointer slots alone. The reverse ID vector is 524,288 bytes and remains necessary. The model uses actual occupied prefixes, uniform widths per layer and eight-byte slots. It excludes allocator and node overhead. Its 64-bit extensions are hypothetical. It does not measure RadixGraph memory.

We then measured a smaller alternative inside a copy of the real CSR builder. It strips shared high bits and uses the next 12 to index 4,097 temporary 32-bit boundaries into the sorted IDs. The range is checked before probing. Every tested ID, adjacent lookup, maximum ID miss and resulting CSR array agreed with the ordinary builder. Tested shapes use 32,768 vertices, 98,304 directed edges, three new stores each and ten alternating pairs after warm-up.

| ID layout | Current build | With directory | Median paired ratio |
|---|---:|---:|---:|
| Dense | 7.47 ms | 7.63 ms | 0.98× |
| Widely spaced | 12.33 ms | 8.06 ms | 1.50× |
| 64 widely separated tenants | 11.85 ms | 11.68 ms | 1.01× |

Use the existing dense path unchanged. Prefer an optional 16,388-byte build-time directory when enough destination lookups spread across buckets. The tenant trial barely moved. Before enabling automatic selection, compare 8, 12 and 16 bits, hash maps, and a sample of bucket occupancy. Charge temporary storage to the caller's budget.

## 4. Keep a live shared-neighbor count

A specialized watch for the two named endpoints can retain membership for the two incident rows and the qualifying hub flags. Another option stores only contributing hubs and rechecks both directions for every affected candidate at the delivered revision. Each changed hub replaces its previous contribution once. A root deletion invalidates a whole arm. Recreating an ID must never restore old relationships. For a merge or multi-commit page read the state at the delivered revision. Reading the latest head could leak future edits into a lagging watch.

The separate Python model compared localized replacement against ordered enumeration of distinct stored edges on **6,272 three-vertex states and 149,120 transitions**. Both orientations of each arm, repeated endpoints, two labels, self-loops, simultaneous changes, hub eligibility, cascades and reuse were included. All agreed. This model has access to the final graph. It validates the rule for identifying affected contributions. It establishes neither a native watch implementation nor its cost. It excludes arbitrary property predicates, history retention and I/O errors.

## Proposed roadmap and stop conditions

These are proposed acceptance criteria. No production wave has been authorized or qualified by this study.

| Stage | Build | Decide using |
|---|---|---|
| 15A | Add an internal plan for two bound endpoint IDs, same label and fixed one-hop arms. Select a tiny prefix plus probes, a sorted merge, or reuse a matching projection. | Match the current scalar and row plans and an independent enumerator on valid data. Check both orientations, wrong kinds, equal IDs, loops and misses. Target ≥2× over the faster current path on representative large and history cases. Reject more than 5% regression on small controls. |
| 15B | Keep bounded per-source changes over the current CSR, start with high-degree rows. Retain the current full-row fallback. | Stage under existing limits and publish all rows and cursor together. On the single hub unlink require zero adjacency rereads within 64 KiB. Match ordered direct and rebuilt walks across every tested revision and limit. |
| 15C | Reuse dense marks and a small overflow set for new vertices. Compact a row using observed edit density and reads per refresh. | Compare 1, 8 and 128 walks per refresh, touched and untouched roots, cold and warm scratch, incoming and outgoing, multi-root, multi-hop, broad churn, delete and relink. Measure memory high water and p95/p99 latency. Aim for ≥20% total gain on hub workloads with ≤5% loss on low degree. |
| 16 | Specialize the existing absolute trail-count watch for known endpoints. | Fit the 4,096-file Imports pair under the default state cap. Compare every delivered boundary to an independent historical result. Inject failed pages, simultaneous changes, owner mismatch, merges and lost retention. Require unchanged state on failure. |
| 17 | Evaluate a temporary prefix directory for sparse projection builds. | Keep the 16 KiB-scale table only where total build time including selection wins ≥15% across held-out sparse workloads. Skip dense and concentrated inputs. |
| G | Integrate the accepted slices in order. | Require checked arithmetic, unchanged capabilities and lock, cancellation, typed errors, supported work counters, byte limits, compatible APIs, size and modularity, five bindings and independent paired CI measurements. Test real consumer distributions before enabling defaults. |

A subtle compatibility issue is [independent predicate evaluation](https://github.com/bubbis-poncho/veindb/blob/3a73bc8/docs/TRAIL_COUNTS.md). A shortcut can skip an unrelated malformed property or damaged record that the current scan would reject. Start with ID and kind tests. Preserve the general path where error visibility or cancellation depends on observing each input. Consider a separate explicitly scoped operation if the existing contract requires a full scan.

## Evidence and limits

The [reproduction guide](REPRODUCE.md) describes the harness, data and checks. Measurements were collected on shared Linux x86-64, Ryzen 7 7800X3D, 16 logical CPUs visible, Blood 0.0.28 `de7e0ab5`, store vintage `b6a0044a`, using release builds from isolated archives and fresh database directories. All numbers are exploratory. Three stores give a useful signal and do not establish service tail latency or production throughput. The prototypes have no public ABI, migration or release. No writes to the VeinDB checkout, CI pushes, tags, or cloud changes were made for this assessment.

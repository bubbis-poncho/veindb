# Let the data choose how VeinDB answers a join

**Research decision · 31 December 2026 · [VeinDB c50be2e](https://github.com/bubbis-poncho/veindb/commit/c50be2e9d8ecb71fecfc33c7586ec17d780cb465)**

Start with two features users can call through existing queries. Return the actual shared neighbors for two named objects and compute grouped counts without constructing every matching row. Then test a more ambitious capability, choosing which part of a path or cycle to evaluate first using evidence from the query itself. An application could ask which tests changed with the same code, then inspect the intermediate files that connect two modules.

These are isolated experiments. The checked-out package, persisted format and public branches did not change. The [reproduction guide](REPRODUCE.md) includes the raw results, controls and implementation limitations.

## What the sources establish

**The OpenAI item is unchanged since the last study.** The [PDF](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/preprints/The-Exponential-Time-Hypothesis-is-False-October-25-2026/paper.pdf) has SHA-256 `5b1612dc2eebb2cad5b4cbe62d1fed2982f01ab1908c26f70010a651487e8123`. I checked the [source](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/preprints/The-Exponential-Time-Hypothesis-is-False-October-25-2026/build/main_full_version.tex#L45-L75), [scope](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/docs/378.md), [comparator configuration](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/ComparatorChallenges/SubexponentialSAT.json) and [Lean theorem](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/OAI/Algorithms/SubexponentialSAT/SqrtLogSpace/Final.lean#L71-L85). This concerns exact counting on fixed-width Boolean formulas, with a weaker time bound formalized than the strongest one in the manuscript. Its variable count supplies no database runtime forecast. We took the discipline of defining the answer independently, then checking each shortcut against it. We did not rebuild the proof or use a solver.

**The direct lead is [Instance-Sensitive Query Evaluation Algorithms](https://arxiv.org/abs/2612.09217v2)** by Mahmoud Abo Khamis, Xiao Hu, Hung Q. Ngo and Dan Suciu, v2 dated 14 December. The [Tornado plan](https://arxiv.org/html/2612.09217v2#S5.SS2) exploits how many combinations of selected variables actually participate in a join. It can use information about internal variables even when the answer omits them. [Theorem 5.5](https://arxiv.org/html/2612.09217v2#S5.Thmthm5) bounds data complexity for fixed conjunctive queries with set semantics. Its size exponent can improve when more projected constraints are available. Query-dependent planning cost and constants still matter.

A critical detail in [equation 59](https://arxiv.org/html/2612.09217v2#S5.E59) is where the information comes from. At a given layer the plan uses already reduced intermediate relations to compute a local normalization value. That value is **at most** the corresponding projection size of the full join. Treating it as a global upper bound could drop valid answers. No sample or estimate in our proposals can authorize dropping a row, skipping required validation or admitting an unbounded allocation.

We found no public implementation linked from the paper or [coauthor's publication entry](https://github.com/hung-q-ngo/hung-q-ngo.github.io/blob/dfb447bcb268b41461f295be7a882b002449dff3/_pages/about.md#L33-L35), or in searches by title, arXiv identifier and plan name. The authors give a theory result. We inspected separate prior art including [Yannakakis+ semijoin code](https://github.com/hkustDB/Yannakakis-Plus/blob/f98465a8fdd7d04be66402c4d494325f3f6f7cc9/generateYaIR.py#L21-L205), [nested column weights](https://github.com/UHasselt-DSI-Data-Systems-Lab/code-reproducability-yannakakis-vldb2025/blob/2d75c9670cd693378dc5f4fc72edc359dd4bb6d1/yannakakis-join-implementation/src/yannakakis/data.rs#L174-L245) and [grouping before a join](https://www.microsoft.com/en-us/research/publication/performing-group-by-before-join/). We wrote the prototypes locally. None implements the complete Tornado plan or inherits its theorem. The opportunity for differentiation lies in combining these ideas with ordered trails, revision consistency and small explicit budgets in an embedded engine. Priority over other systems is unproven.

## An experiment that directly tests the paper's example

The paper's [Q3](https://arxiv.org/html/2612.09217v2#S1.SS2) asks for distinct opposite corners of a four-cycle. We used 121 non-merge commits affecting 281 Blood paths, with 649 distinct path–commit incidences. Our question was which non-test file and test file changed in a common commit **and** share a path attribute. One join connects each file to the commit. The other connects each file to the attribute. The output keeps only the two paths.

| Attribute | Join witnesses | Distinct output pairs | Distinct commit–attribute pairs | Expand by commit | Group on commit and attribute | Start with attribute, probe commit |
|---|---:|---:|---:|---:|---:|---:|
| Directory | 4,699 | 4,385 | 63 | 13,870 | **5,426** | 21,833 |
| Filename word | 376 | 251 | 149 | 17,170 | 1,541 | **998** |
| Filename stem | 103 | 75 | 102 | 13,870 | 925 | **164** |

**The first and last rows have identical input sizes** of 476, 173, 107 and 174. A planner looking only at relation sizes cannot distinguish them. The desirable strategy reverses. On the first 24 commits in topological log order, directory grouping lost at 76 events against 30 for a commit-first probe. A simple choice using input degrees matched the lowest modeled event count for 362 of 363 overlapping log prefixes. The miss was 14 versus 13. These prefixes reuse the same data and the rule is a diagnostic.

The last three columns count generated candidates, membership checks and group emissions. They omit index construction, sorting, hash allocation, duplicate removal and result copies. They provide no timing claim. [Five Python plans](cycle.py) agreed on the outputs. A [separate SQLite join](verify_cycle.py) matched all six principal results, including the witnesses and both diagonal counts. See [model results](cycle.json) and [SQL checks](sqlite.json).

Today [Select](https://github.com/bubbis-poncho/veindb/blob/c50be2e/graph/relational.blood#L25-L34) permits one join. [MATCH](https://github.com/bubbis-poncho/veindb/blob/c50be2e/graph/pattern.blood#L101-L154) rejects repeated aliases and emits a row per qualifying trail. A cycle returning distinct pairs needs an explicit result contract. Silently deduplicating existing rows would break callers.

## Native results against the current engine

Each comparison below uses two or more paths inside the same release-mode Blood executable built from an isolated archive. The baseline uses the unmodified query entry points. All timings exclude setup and preparation, include result construction, and use three independent fresh stores per case. Speedups for a workload of queries are medians of per-query ratios. These are exploratory measurements on a shared Ryzen 7 7800X3D, Linux x86-64, 16 CPUs visible, Blood 0.0.28 de7e0ab5. See [raw trials](native.jsonl) and [summary](summary.json).

### Return shared neighbors as rows

```cypher
MATCH (a:Project)-[:Uses]->(h:Tech)<-[:Uses]-(b:Project)
WHERE a.id=$a AND b.id=$b RETURN h.id
```

[Wave 15A](https://github.com/bubbis-poncho/veindb/blob/c50be2e/graph/pair_shape.blood#L8-L26) already accelerates the scalar count. A row projection still uses [root-first expansion](https://github.com/bubbis-poncho/veindb/blob/c50be2e/graph/pattern.blood#L332-L374). The [prototype](rows.blood) emits each eligible shared ID from [the same bounded intersection](https://github.com/bubbis-poncho/veindb/blob/c50be2e/graph/pair_common.blood#L85-L141). It preserves the complete row vector and order on the tested queries.

| Workload | Current µs | Prototype µs | Speedup |
|---|---:|---:|---:|
| 24 historical file pairs | 77.86 | 12.86 | 6.08× |
| Imports, 4,096 files | 101.36 | 26.86 | 3.77× |
| Small shared-neighbor case | 177.22 | 30.22 | 5.86× |
| Both arms populated | 1,408.45 | 59.88 | 23.52× |
| 16,384 added unrelated vertices | 624.30 | 51.88 | 12.03× |

All 24 history pairs improved. A deliberately reversed skew case was much more extreme and should stay a stress test. Less time can still mean more charged work. In the small case the old path examined 79 inputs versus 114 for the shortcut. A caller allowed only 79 examinations could lose a previously successful query. Plan admission must address that before a default switch.

### Count matching rows by group

```sql
SELECT A.g, COUNT(*) AS n FROM A JOIN B ON A.k=B.k GROUP BY A.g
```

The [scalar helper](https://github.com/bubbis-poncho/veindb/blob/c50be2e/graph/relational_count.blood#L1-L39) uses multiplicities. [Grouped execution](https://github.com/bubbis-poncho/veindb/blob/c50be2e/graph/relational_exec.blood#L345-L379) constructs the matching pairs first. The [prototype](group.blood) keeps typed right-key frequencies, visits left rows in encounter order and adds the matching frequency to the left group with checked arithmetic. NULL join keys do not match. NULL groups do participate. Only a first successful match establishes group order.

| Workload | Matched pairs | Ordinary ms | Frequency ms | Speedup |
|---|---:|---:|---:|---:|
| VeinDB history, tests joined to other files by commit | 6,935 | 1.077 | 0.366 | 2.94× |
| Unique keys | 2,048 | 2.879 | 2.705 | 1.06× |
| Empty join | 0 | 4.530 | 4.488 | 1.01× |
| Skewed keys | 67,328 | 9.235 | 2.767 | 3.34× |
| Repeated keys | 65,536 | 8.064 | 1.406 | 5.73× |
| Mixed types and NULLs | 55,296 | 10.655 | 1.675 | 6.36× |
| 10,000 rows per side, one key | 100,000,000 | TooLarge | 13.350 | No ratio |

The last case returned ten groups of ten million each under the default budget. Current grouped execution rejected the intermediate, while the existing scalar count confirmed the total. The run did not enumerate 100 million pairs. Small differences around parity are inconclusive. The [ordered model](sql_model.py) also checked 371,365 tiny inputs. The native controls check whole results, column names, statistics and an insufficient examination budget. The prototype uses stage-local logical charges. A production gate must account for simultaneously resident tables, keys and output rows.

### Four hops without losing trail identity

```cypher
MATCH (a:Project)-[:Uses]->(l:Tech)<-[:Uses]-(x:Project)
      -[:Uses]->(r:Tech)<-[:Uses]-(b:Project)
WHERE a.id=$a AND b.id=$b RETURN x.id
```

Here a project represents a file, and a technology represents a commit. For this single-label bipartite graph, exclude bridge files x equal to either endpoint. Let L and R be commits that x shares with a and b respectively. Each x contributes **|L| × |R| − |L ∩ R|**. When the commits coincide, the trail would reuse an edge. On the 24 historical pairs the uncorrected product yielded 3,244 rows and the exact answer was 1,108. Deduplicating x would have left only 504 rows across the queries. The native paths preserve the l, x, r traversal order. The formula is specific to this shape.

The [independent model](bridge.py) compared all 68,644 ordered pairs including equal endpoints and 4,608 tiny cases. On the 34,191 ascending distinct pairs, the two-arm method traversed fewer adjacency keys than ordinary expansion on 32,573, tied on 28 and lost on 1,590. In the worst case it read 316 versus 2 keys. A simpler approach preloads the right commits and ends expansion before the fourth hop. That addresses most of the redundant work, so we measured it too.

For the 24 preselected pairs, building a right-side index by bridge file took a median 83.69 µs versus 5,431.04 µs for today's executor. The median paired speedup was 65.44× against current expansion, 17.05× against the simpler final-hop membership test and 1.88× against a cached point-probe alternative. The probes won five individual comparisons against the two-arm method. In an additional sparse counterexample, file IDs 69 → 144, indexing both sides took 112.08 µs against 20.49 µs for ordinary traversal. We must account for the work required to discover a small answer.

## Test on different pairs

We carried the sparse loss forward as a control. The [adaptive prototype](adaptive.blood) first records the left witnesses in order. With no eligible bridge it skips the other side. With up to eight distinct bridge IDs, it probes those IDs against the right commits. Otherwise it scans their incoming adjacencies, retaining only IDs that appeared on the left. It replays the left witnesses in order and excludes equal commit IDs. Eight is an experimental threshold taken from the existing endpoint engine. It has no general optimality guarantee.

We then used the merged revision's 281 files, 121 commits and 649 incidences. We ranked ordered file pairs by a stable digest of their paths and took 64, excluding both orientations of the previous sample and the sparse diagnostic. These queries are new. Their repository and much of its history overlap the original fixture. Three extra cases tested the earlier loss in each direction and a repeated endpoint. [Measurements](holdout.jsonl) cover all 67 queries in each of three fresh stores.

| Strategy | Median µs | Median speedup vs current | Faster than current | Fastest of five |
|---|---:|---:|---:|---:|
| Existing depth-first execution | 5,159.07 | 1× | — | 0 |
| Check membership at the last hop | 952.42 | 3.44× | 59/64 | 0 |
| Cache point lookups | 90.49 | 17.73× | 61/64 | 4 |
| Build the right index | 91.53 | 37.91× | 60/64 | 20 |
| Filter by the reachable bridge IDs | 64.66 | 37.29× | 64/64 | 40 |

The adaptive path cut time by over 5% on 61 pairs, won narrowly on three, and won 42 comparisons against building the right index. It stopped before the right side twice, probed 24 times and scanned 38 times. The 43 nonempty answers represented 1,455 legal trails with a median 43.38× speedup. The median for 21 empty answers was 6.23×. On the additional sparse loss, the corresponding paths at this revision took 21.13 µs for ordinary traversal, 117.75 µs for the right index and 21.18 µs for the adaptive plan.

**Avoiding expansion accounts for most of the gain.** The median paired advantage for the adaptive plan was 1.054× against the right index, and 1.012× against whichever of three fixed shortcuts was fastest for that query in hindsight. These small differences call for independent qualification. Ratios of column medians differ from medians of paired ratios because the queries vary so much. Favor predictable resource use and robust sparse performance over an extra percentage point.

## Proposed delivery roadmap

The suggested thresholds below are future gates. They have not been qualified on a release candidate.

| Wave | Deliverable | Acceptance and reasons to stop |
|---|---|---|
| 18A | Shared-neighbor ID rows through the existing MATCH syntax. Start with two fixed one-hop segments, both IDs bound, kind tests and one middle ID. | Compare ordered rows, columns, work and errors against the general path for all directions, two labels, equal IDs, loops and misses. Target ≥2× on history, ≤5% median loss on controls. Keep the general path for sorting, limits, arbitrary fields, properties, cancellation and unsupported budgets. |
| 18B | Frequency-weighted left-group COUNT(*) in the common relational finisher. | Match live and historical row order, null semantics, mixed types, duplicate counts and overflow behavior. Reuse typed keys and the existing sort and limit code before extending eligibility. Require the 100M result under default limits and ≥2× on file history. Compare against a streaming aggregate as well as today's implementation. |
| 19A | Internal four-hop trial for this fixed bipartite shape. Use an exact first frontier, bounded scratch and a simple right-index control. | Prove ordered parity for every admissible trail including equal endpoints. Reconcile all witness lists, map entries, pages and result bytes under one budget. Remove fixture constants, add paging, cancellation and a plan choice before any result is emitted. Require ≥2× over the simple last-hop check on independent consumers and ≤5% regression on tiny controls. |
| 19B | Developer-facing plan observations for the above shapes. | Report actual distinct keys, witness counts, input work, peak live bytes and fallback reason separately. Bound the effort to obtain statistics. Never use estimates as correctness filters. Compare with fixed plans on a second codebase and changing data. Default to the simplest plan meeting correctness, time and space gates. |
| 20 | Prototype an explicit distinct-pair operator for the projected four-cycle. | Compare all five alternatives with measured build cost, hash and dedup memory, skew, sparse misses, result ordering and spill against SQLite DISTINCT. Require a real consumer and a stable set-valued contract before adding syntax. Defer general query decomposition until those simple alternatives are beaten. |
| G | Integration and publication decision. | Preserve the filesystem-only package, lock, storage and ABI. Exercise five clients, examples, cancellation, typed failures, memory/descriptor limits, binary size and IR exclusions. Require fresh paired CI measurements, replayable raw evidence and a reviewed candidate. |

### Two reasons to keep the first release narrow

1. **Budgets and validation are observable.** The prototype builds per-query scratch for known small fixtures. Its raw adjacency paths rely on valid keys. Sampling can inspect more records than DFS. Charge all exploratory work and coexistence of temporary structures. Ensure a previously admissible bounded request can stay on the original executor. A retry must respect remaining budgets and avoid duplicated output or callback events.
2. **Live state requires its own design.** A new link from a file to a commit may expose arbitrarily many old links to bridge files. The [current two-hop poller](https://github.com/bubbis-poncho/veindb/blob/c50be2e/graph/trail_pair.blood#L98-L158) can recheck known keys at a delivered revision. Four hops require revision-matched incidence data or a bounded historical rebuild to discover new keys. Today's head adjacency is invalid for a lagging page. Any future watch must stage changes, preserve the old result on failure, and publish its result and cursor together. A single [directional projection](https://github.com/bubbis-poncho/veindb/blob/c50be2e/graph/pair.blood#L57-L70) does not supply both directions.

The recommended next investment is the two existing-query features plus a bounded four-hop experiment. Reserve a general Tornado compiler and new subscription semantics for a later decision.

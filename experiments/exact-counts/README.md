# Exact counts and live updates for VeinDB 0.5.0

Research assessment • 31 December 2026 • VeinDB `6889aa7` • OpenAI Math `0364b3e0`

This is the original assessment of 0.5.0. The [native follow-up](../../docs/WAVES-12-14.md) records the implementation, roadmap, acceptance criteria and measurements.

**Recommendation.** Prototype a native scalar count over duplicate-key joins, then test one fixed two-hop graph count. Use the same exact semantics for a snapshot and for changes through a named revision. Offer a way to inspect logical matches, rows actually buffered, and distinct keys. A separate client improvement to subscription scheduling is available today. All experiments here used synthetic data. The VeinDB repository was left unchanged.

## What transfers from the release

The [25 October manuscript](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/preprints/The-Exponential-Time-Hypothesis-is-False-October-25-2026/paper.pdf) reports a deterministic subexponential exact count for fixed-width Boolean formulas using polynomial space. The relevant size is declared Boolean variables. It is not the number of records, edges or vector components. The paper does not establish a polynomial running time or a crossover against a database operator. [OpenAI's announcement](https://openai.com/index/building-scientific-understanding-with-academic-communities/) distinguishes the result from future practical applications.

The assessment covered the [manuscript source](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/preprints/The-Exponential-Time-Hypothesis-is-False-October-25-2026/build/main_full_version.tex#L45-L86), [scope note](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/docs/378.md), [comparator configuration](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/ComparatorChallenges/SubexponentialSAT.json) and [solution theorem](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/OAI/Algorithms/SubexponentialSAT/SqrtLogSpace/Final.lean#L74). The comparator challenge is the specification. It intentionally leaves the proof to the solution module. The formal bound has a squared log-log factor in the exponent where the manuscript's general bound has one log-log factor. Both are subexponential. Independent Lean verification was outside this assessment. The reviewed artifacts did not include a benchmarked production solver. PDF SHA-256 `5b1612dc2eebb2cad5b4cbe62d1fed2982f01ab1908c26f70010a651487e8123`.

Two useful prompts come from the release. Section 3 asks what information must be shared to recover a count. In VeinDB an equality key already gives a simple answer. The Lean project also keeps the problem statement separate from the proposed solution. For the database, freeze an independent specification of what counts as a match, then check every optimized execution against it. Tests alone provide empirical evidence. They do not prove equivalence.

The concrete techniques below have independent precedents in [groupjoin planning](https://link.springer.com/article/10.1007/s00778-022-00765-x) and [factorized incremental view maintenance](https://arxiv.org/abs/2303.08583). None of the measurements used the ETH algorithm. The prospect for differentiation is one embedded engine answering the same question over current, historical and live data, under observable memory budgets. No priority claim is warranted.

The review also covered [family 121](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/docs/121.md). Approximating edit distance would change what [VeinDB fuzzy search](https://github.com/bubbis-poncho/veindb/blob/6889aa7/docs/SEARCH.md#L19) means. It currently uses Jaccard similarity over byte trigrams. Keep this out of the default ranker.

## 1. Count before building the join

Consider a dashboard asking how many pairs of records share a key. The current [SELECT executor](https://github.com/bubbis-poncho/veindb/blob/6889aa7/graph/relational_exec.blood#L89-L119) clones and buffers each pair. [Grouping happens later](https://github.com/bubbis-poncho/veindb/blob/6889aa7/graph/relational_exec.blood#L338-L350). The [default limit](https://github.com/bubbis-poncho/veindb/blob/6889aa7/graph/query.blood#L33-L37) is 10,000 rows per buffered relation. The observed refusal is consistent with the resource contract. Disk spill and larger explicit budgets are other baselines.

```sql
SELECT COUNT(*) AS n FROM A JOIN B ON A.k = B.k
```

[Functional samples](probe.jsonl) and [timing samples](count_cost.jsonl) compare this query to two grouped calls on a stationary writer. Python sums the product of left and right frequencies for each non-null typed key. The frequencies preserve duplicate rows. Booleans and numeric keys remain distinct. All 40 generated mixed-key cases agreed with ordinary SQL. The larger cases use independent counts from the fixture because the ordinary call stops early.

| Rows on each side | Distinct keys per side | Exact count | Ordinary median | Grouped + Python median |
|---:|---:|---:|---:|---:|
| 100 | 1 | 10,000 | 795 µs | 116 µs |
| 100 | 10 | 1,000 | 167 µs | 129 µs |
| 100 | 100 | 100 | 116 µs | 192 µs |
| 101 | 1 | 10,201 | TooLarge | Correct, untimed |
| 1,000 | 100 | 10,000 | 1.55 ms | 0.96 ms |
| 1,000 | 1,000 | 1,000 | 0.89 ms | 1.57 ms |
| 1,000 | 1 | 1,000,000 | TooLarge | 0.84 ms |
| 10,000 | 1 | 100,000,000 | TooLarge | 8.22 ms |

One warm-up per successful path, then 21 samples with alternating order per shape. Python, ABI transfer and result decoding are included. Each method uses one live session. No commits intervene. These are local observations from one process on a shared machine. A failed operation has no speed ratio. Two statements require a common pinned revision if writes can intervene. The prototype still buffers each input and its grouped output.

**First native experiment.** Only a plain, global COUNT(*) on one inner equality join. Keep source selection, access paths and filters. Store frequencies on the right, then add a single frequency for each eligible left row. Reuse typed keys and NULL handling. Check arithmetic, account for the map and report the full logical matched count. Expected hash work after input selection scales with the two input sizes. Extra entries scale with distinct right keys. The existing input buffers remain. No storage format change is necessary.

Preserve the current path for row output, callback cancellation, windows, membership and unsupported forms. The [cancellation test](https://github.com/bubbis-poncho/veindb/blob/6889aa7/graph/relational_window_tests.blood#L64-L69) can stop at exactly three matches. Adding a large group at once can skip that point. Ensure empty inputs yield zero and source budgets still apply. Exercise historical reads, indexed and scan paths, 64 and 65 distinct probes, overflow and highly skewed distributions. Compare to the original with enough memory and to spill. Reject any incorrect result. Aim for at least 2× on duplicate-heavy completed joins, no more than 5% regression for unique inputs, and bounded memory at 100 million logical pairs. These are proposed gates.

## 2. Carry counts through a revision

The existing [JoinWatch](https://github.com/bubbis-poncho/veindb/blob/6889aa7/graph/join_watch.blood#L23-L48) already maintains grouped foreign-key-to-ID totals. Its right key is unique. The new opportunity is duplicate keys on both sides.

[The live experiment](live.py) uses two existing row watches on one writer. At each shared revision, it subtracts each affected key's old product and adds its final product once. Moving one row on both sides of a single 1,000 by 1,000 bucket into a new bucket gives 999² + 1 = **998,002**. Applying changes independently against stale counts would miss simultaneous effects.

[All 50 delivered pages](live.jsonl) agreed with grouped SQL at their specific historical revision. Ordinary historical join counts also ran where the result fit. This covers two sizes, mixed keys, simultaneous edits and pages of one to three commits. The client keeps both row watches, so memory includes their per-ID state. It aborts on a polling error. Production needs a single atomic publication boundary or explicit recovery if the second watch fails. Test retractions, delete/recreate, retention loss, merges, restart and budget failures before exposing it.

## 3. Count graph trails without listing them

```cypher
MATCH (a:Person)-[:Works]->(o:Org)<-[:Works]-(b:Person)
RETURN a.id, o.id, b.id
```

This returns ordered trails, and the same stored relationship cannot occur twice. With d eligible workers at one organization the count is d(d−1). With different filters on the two arms, use |A| × |B| − |A ∩ B| per organization, where the sets refer to stored edges. A pair connected through two organizations contributes twice. Multiple labels or a different traversal require their own edge-identity check. This says nothing about distinct people, arbitrary paths or shortest distances.

[Static tests](probe.jsonl) matched full enumeration at 9,900 rows, 7,880 rows across two organizations and 54 for asymmetric filters. At 1,000 workers one-hop rows and Python yielded **999,000** ordered trails, independently checked by enumerating the fixture. The full MATCH reached TooLarge. This is a proposed count-only operation. It cannot replace a caller's request for the rows themselves.

[Live tests](graph_live.jsonl) used one incoming neighbor watch per test with a fixed hub, fixed endpoint kinds, one label and no property filters. All 36 pages matched an independent enumeration. For the smaller fixture each page also matched native MATCH. The 1,000-edge case ended with 794 edges and 629,642 trails. A general version must handle vertex and edge property changes, cascades and group membership. A neighbor watch alone misses property changes. Start with a typed count for this exact shape and compare with [existing trail semantics](https://github.com/bubbis-poncho/veindb/blob/6889aa7/graph/pattern.blood#L217-L263).

## 4. A scheduling improvement available today

For readers aligned on a single handle at a fixed head, poll one existing page for every reader before advancing to the next page. Keep each reader's page size unchanged. [The journal](https://github.com/bubbis-poncho/veindb/blob/6889aa7/graph/watch_journal.blood#L3-L8) has 64 slots and 4 MiB of logical capacity. A page can be too large for sharing even below 64 revisions.

[Five paired runs per configuration](watches.jsonl) alternate which schedule goes first. In each block of 16 commits, 15 add 128 unrelated documents each and one replaces 64 products. At 256 commits this means 30,720 documents and 1,024 product edits. Each reader has a different bound price predicate. Timing covers polls and Python delivery, excluding setup and validation. Every reader's complete delta sequence and cursor matched both the other schedule and an independent formula.

| Readers | Commits | Revisions/page | Finish one reader first | One page for all first | Median paired ratio |
|---:|---:|---:|---:|---:|---:|
| 32 | 64 | 16 | 7.44 ms | 7.73 ms | 0.97× |
| 32 | 256 | 16 | 178.97 ms | 30.78 ms | 5.85× |
| 32 | 256 | 64 | 169.70 ms | 22.95 ms | 7.46× |
| 32 | 256 | 128 | 166.83 ms | 166.43 ms | 1.00× |
| 8 | 256 | 16 | 45.18 ms | 12.18 ms | 3.71× |

The trial changes inter-reader delivery order. It does not shorten each individual page. A moving head, unequal lag, slow consumers and failures need separate evaluation. Splitting an existing large page can change coalesced deltas. This fixture is distinct from [Wave 11](https://github.com/bubbis-poncho/veindb/blob/6889aa7/docs/WAVE-11.md#L111-L138). No acceleration factor should be extrapolated to that benchmark.

## 5. Higher-risk vector experiment

[Packed exact policy](https://github.com/bubbis-poncho/veindb/blob/6889aa7/graph/search_policy.blood#L33-L74) fetches original records for eligible IDs. Consider retaining the norm of the error between the normalized original and decoded packed vector. In real arithmetic, the packed dot product plus that norm times the query norm bounds the original dot product from above by Cauchy–Schwarz. Fetch ambiguous contenders. Never prune on equality. This needs one extra f64 per vector, 32 KiB at 4,096 rows. [Certified Cosine](https://arxiv.org/abs/1910.02478) is related prior work on exact membership.

[Simulation only](vectors.jsonl). Two seeds, four varying synthetic distributions, 16 queries each, 4,096 vectors of dimension 384 and k=5. All 128 top-five lists and scores matched exhaustive Python. Mean modeled original fetches ranged from 35.5 to 50.1 per shape and seed. All 32 identical-vector controls needed 4,096. Every packed vector was visited. No engine speed or production recall claim follows.

The script uses Python sumprod and a heuristic numerical margin. Before advertising exactness, bound all floating-point errors including normalization and accumulation, handle ambiguous threshold qualification and ties, and specify whether skipping a corrupt losing source is acceptable. Keep independent exhaustive audits. Benchmark filtered and unfiltered, warm and cold against both packed exact and full in-memory flat search. Stop if the extra scan costs more than the saved reads.

## Reproduction

Start at the root of a checkout containing this document. The commands run the probes against the archived source of 0.5.0. Supply both original 0.5.0 Linux x86-64 artifacts under `dist` or set `VEIN_DIST` to their absolute directory. The probes validate both SHA-256 hashes, the archive revision, wheel library parity and Python binding parity. Each run creates and closes disposable stores. No installation or build is required. Leave Python assertions enabled. Use Python 3.12+ for the vector model.

```bash
set -euo pipefail
assessment="$PWD/experiments/exact-counts"
export VEIN_DIST="${VEIN_DIST:-$PWD/dist}"
base=$(mktemp -d)
trap 'rm -r -- "$base"' EXIT
git archive 6889aa7ab23d192cece822a75bf6a47de1c05fcf | tar -xf - -C "$base"
cd "$base"
for probe in probe count_cost live graph_live watches vectors
do
    PYTHONPATH="$PWD" python3 -B "$assessment/$probe.py" || exit 1
done
```

Measured with Python 3.15.2, Blood 0.0.28 de7e0ab5 release artifacts, Linux 6.8.0-155-generic, Ryzen 7 7800X3D, shared local machine. JSONL headers record load at startup for the database probes. The vector simulation uses no database. These are exploratory observations. No production trace, new engine binary, full gate, independent Lean check or release qualification was produced.

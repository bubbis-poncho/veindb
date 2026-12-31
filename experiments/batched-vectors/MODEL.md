# VeinDB batch overlap experiment

This study models the number of source records needed after screening and the number of exact scores computed across a batch. All input files are read with Git at VeinDB `c7d6010073e4307986e300bbff0bd5964b039714`. Run from a checkout containing that commit, with the downloaded experiment as `LAB` and Python 3.11+ with assertions enabled. The original host used Python 3.15.2. No external Python packages or database build are needed.

```sh
out=$(mktemp -d)
for name in batch_overlap deferred width
do
  python3 -B "$LAB/$name.py" > "$out/$name.jsonl" || exit 1
done
cp "$LAB/summary.py" "$out/"
python3 -B "$out/summary.py" > "$out/summary.jsonl"
```

The Python version is part of each run header. Other platforms may also differ in binary64 function results. `summary.py` combines the first two files. The width experiment has a separate output.

## Inputs and observations

The primary inputs match [the Wave 14 generator](https://github.com/bubbis-poncho/veindb/blob/c7d6010/scripts/exact-fixture.blood#L177-L230), including seed 400009. Each shape has 4,096 rows of dimension 384 and 16 queries, alternating full scans and allowlists of 512 IDs. The simulator checks every one of the 80 original full-record counts against [the earlier native receipt](https://github.com/bubbis-poncho/veindb/blob/c7d6010/evidence/wave-12-14/paired.jsonl). Those runs used d1cc6e5. The fixture, generator, bounds, cosine and policy files are byte-identical across those revisions. For each additional strategy the model checks ordered IDs, binary64 scores and pre-limit qualified counts against a separate exhaustive loop.

The code input is a retrieval proxy from the actual VeinDB tree. It extracts 1,023 function fragments from non-test Blood files in graph/ and pilot/, uses the 384 words appearing in the most documents, and weights positive term frequencies with log frequency and smoothed inverse document frequency. The 16 query fragments are tests selected by hashing the path and declaration, independent of timings. The extraction uses regular expressions. These are source-term vectors, with no neural embedding model or relevance judgments. Call `code_workload(raw=True)` for the unnormalized vectors before ingestion.

The oracle computes every score and interval ahead of time so many strategies can use identical inputs. That full score matrix is test scaffolding. None of the logical read counts measures traffic through DRAM, cache misses, decompression latency, elapsed query time or speedup. Any native implementation must remeasure the cost of masks, decoding, verification, sorting, filters, bound maintenance and buffering. The model assumes correct current packed vectors and finite scores obtained through the existing VeinDB arithmetic.

## Strategies

- The batch overlap file reports a sequence of batch sizes. The first is independent queries. Sharing means each distinct surviving slot is fetched once per batch. Only queries that need the slot receive its original score. The packed-code row count is a count of distinct eligible rows per batch under ideal reuse. It leaves the number of eligible dot products unchanged.
- Under `fetches`, 0 denotes current live-kth screening. A numbered tile uses the kth largest qualifying lower endpoint from the prefix through that many additional eligible slots, while rechecking against the live exact kth. The global control sees all intervals before verification. A separate `stale256` control demonstrates the cost of using a block-start threshold for every candidate without rechecking. The [Kamome paper §3.3](https://arxiv.org/html/2612.43440v1#S3.SS3) does recheck candidates. Fixed eligible-row tiles from different filters can have different physical boundaries. Their coalesced counts are opportunities that may require staging across boundaries.
- The deferred simulation uses a single ordered scan of the union of eligible IDs. Each query keeps a heap of the highest k certified lower scores seen. Only distinct, valid, qualifying IDs contribute. A rank skip requires a score upper bound strictly below a full kth floor. Any interval crossing the user qualification threshold requires an authoritative check, even below kth. Time of counting matters. A proven qualifier increments the count once during screening. An ambiguous row increments only on verification if it qualifies.
- The buffer retains one slot per pending source and per-query upper endpoints and masks. At capacity, it compacts away certified losers. If more than three quarters of its slots are still occupied it verifies the remainder in order. Verification rechecks current floors, fetches the source once for all survivors, and updates each corresponding heap. An exact tie remains eligible. Capacity overflow never silently truncates answers.
- Modeled extra logical bytes for B queries and C slots are 8Bk + C(24 + 8B), with a slot ID, two 64-bit masks, dense upper endpoints and B heaps of k lower scores. This assumes B at most 64 and in-place compaction. Query normalization, index state, filters, final hits, original decoding, object headers, allocation slack and host runtime are extra. At B=16, k=5 and C=256 this amounts to 39,552 extra bytes. The width experiment controls the cap in slots or this extra payload across different widths.

## Interpretation

Across the four varying shapes, mixed B=16 modeled 2,320 source reads for independent scalar queries, 1,409 after coalescing survivors only, and 596 for the deferred buffer with 256 slots. The 596 lookups support 618 exact scores. The workload still has 147,456 packed score evaluations. At a strict zero threshold, qualified counts force many reads. Across eight queries per shape exact reads fell only from 7,648 for immediate coalescing to 7,460 with buffering. At k=100 the analogous numbers are 7,750 and 7,525. Identical vectors gain no additional savings from deferred verification. Disjoint filter sets offer no sharing at all. For the source-fragment proxy, mixed B=16 gives 496, 193 and 64 lookups respectively.

The key comparison is a scalar implementation with the same lower-floor optimization. Deferred verification can improve one query even when cross-query reuse is low. A production trial should compare current and deferred scalar, both batched variants, flat and packed exhaustive, and a weak-screening fallback. Separate logical full-record demand per query from physical get calls and decoded rows across queries. Keep the owner, revision, current live slots, recent tail, filter order and ID tie breaker explicit. This fixture uses sorted allowlists without duplicates and does not model failures, overlays, hybrid lexical ranking or stale revisions.

### Width control

Keeping the same mixed queries and a 256-slot cap, the numbers of modeled fetches are as follows. Changing the cap to hold the extra payload approximately constant at 39.5 kB yielded the same fetch totals in these cases. The logical scratch excludes query vectors and final hits.

| Workload | B=1 | B=2 | B=4 | B=8 | B=16 |
|---|---:|---:|---:|---:|---:|
| Four varying synthetic shapes | 587 | 586 | 581 | 580 | 596 |
| Source-term retrieval | 96 | 96 | 90 | 77 | 64 |
| Identical | 36,864 | 32,768 | 16,384 | 8,192 | 4,096 |

The largest batch regresses slightly against optimized scalar on the four varying shapes. Sharing the bounded list forces an early flush. Most of the synthetic fetch reduction comes from stronger scalar screening. The code workload has more overlap and the tied case benefits from sharing even when rank screening cannot help. This is a reason to compare small widths and the stronger scalar control before choosing automatic dispatch.

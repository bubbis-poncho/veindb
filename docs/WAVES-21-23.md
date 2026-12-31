# Waves 21–23 · exact vector retrieval across queries

The [assessment](../experiments/batched-vectors/ASSESSMENT.md), [plan and decision criteria](../experiments/batched-vectors/ROADMAP.md), [accuracy study](../experiments/batched-vectors/ACCURACY.md) and [original reproduction guide](../experiments/batched-vectors/REPRODUCE.md) preserve the starting point on c7d6010. Those four lab builds predate production validation, budgets and mutable index handling.

## Frozen comparison plan

Measure an explicit batch against repeated owner-checked requests and also against independent groups of one using the same new engine. Keep existing API defaults and graph calibration unchanged. Use medians of **within-round** baseline time divided by candidate time, three fresh stores and processes per fixture, one warmup, eight rotated pairs per process and per strategy. Measure the complete group. Validation after retrieval compares every ID in order, every score field and all pre-limit counts with flat exhaustive search. Check packed exhaustive on all cases, refresh both projections after a replacement and compare to an exhaustive fresh rebuild. The separate [mathematical contract](CERTIFIED_COSINE.md) uses its own integer reference.

Freeze the following decision cells before running the production comparison.

- For 21A, require at least 1.5× for flat batches against the current flat policy on each of code8, code16, words8 and words16.
- For 21B, require at least 1.5× for one packed request against current bounded exact on code1 and single.
- For 22A, require at least 2× against the current bounded policy and 1.25× against the optimized one-query groups on each of the four 21A cells. The controls include both 512 and 2,048 pending targets under the same byte and row budgets.
- For 22B, use unseen GloVe rows 10,000–108,303 and the following eight queries (zero-based). The flat coordinate payload alone is 75 MiB. Record visible host cache size, interference limitations, real build, first use after reopen, warm group time, output encoding, refresh plus retrieval, fresh rebuild plus retrieval, and whole-process high-water RSS. No speed floor is imposed on the holdout. Include near duplicates, strict and inclusive cutoffs, identical vectors, disjoint and common allowlists, a scalar remainder, 128–1,536 dimensions and k through 100.
- For 23, require no decision discrepancies against independent integer arithmetic, with explicit ties, signs, cancellation, scale extremes, strict/inclusive cutoffs, zero budget, wide dimensions and dense duplicates. Report the cost and number of exact evaluations.
- The 5% control rule in the original plan applies before automatic switching of existing APIs. No such change is proposed. All adverse controls and any missed targets belong in the report.

The code inputs are 1,023 source fragment vectors and fixed test queries extracted at c7d6010. The independent language corpus uses the first 8,192 Stanford GloVe rows and the next 16 as queries. [Gensim's data catalog](https://github.com/piskvorky/gensim-data) lists the [Stanford Wikipedia 2014 and Gigaword 5 vectors](https://nlp.stanford.edu/projects/glove/) as glove-wiki-gigaword-100 under PDDL. The workflow downloads the checksum-pinned data archive only. It never imports dataset code. Neither the vocabulary nor the vectors are committed. The source and derived hashes are fixed in the [benchmark](../scripts/vector-bench).

## Running a retrieval evaluation

The [pilot](../pilot/vector_batch.blood) creates a disposable store, checks eight paths, returns the ordered flat reference hits for every query and tests refresh. A full query with no filter scores each indexed record on the standalone packed exhaustive control. Plan for that cost. Use the same pinned compiler and locked dependency as the rest of VeinDB.

```sh
blood pkg fetch &&
blood --frozen build pilot.main --release -o ./vein-pilot
work=$(mktemp -d)
./vein-pilot vector-batch "{\"path\":\"$work/db\",\"file\":\"\",\"shape\":\"uniform\",\"n\":1024,\"dims\":128,\"width\":8,\"k\":5,\"seed\":400009,\"rotation\":0}" > "$work/result.json"
```

Use a new store path each time. For a trusted input file, supply its path in `file` and set `shape` to `external`. Supply exactly n corpus vectors followed by width query vectors as row-major big-endian finite binary64 values, without a header. IDs run from 1 through n. Every vector needs a nonzero norm. Keep n between 1 and 250,000, dimensions between 1 and 1,536, n times dimensions at most 32 million, width between 1 and 32, k between 1 and 100, seed up to 100 million and rotation between 0 and 7. The driver reads the complete file into memory. Run this research workload only on inputs sized for the machine. The library APIs use their own documented limits.

`truth` contains the reference answers before the update. Each row has eight elapsed nanosecond samples for the complete group. Modes 0–7 are repeated bounded packed, repeated one-query packed groups, packed batch, repeated flat exact, flat batch, repeated one-query flat groups, packed with 512 and packed with 2,048. The two one-query controls get preconstructed inputs. The maintained groups include per-query validation. Build, first group, source ingestion, opening a flushed store, encoding the hit lists, exhaustive packed comparison and post-edit refresh or rebuild with retrieval have separate timers. The refresh comparison replaces vertex 1 with the first query. Both indexes share one process and store. OS caches remain intact. Summing a different subset of stage timers or comparing cold and warm columns changes the question being measured.

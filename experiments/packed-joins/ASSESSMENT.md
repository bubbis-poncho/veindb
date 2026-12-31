# Faster projected joins in VeinDB

**Research decision · 31 December 2026 · [VeinDB c10cf22](https://github.com/bubbis-poncho/veindb/commit/c10cf22053584157fc57a2fe686d6b544c385743)**

**Prototype a packed, opt-in execution plan for the existing distinct-pair query.** On the VeinDB source/test workload the prototype returned all 10,334 ordered answers in 688 µs versus 2,352 µs with Auto. Peak logical payload fell from 480,496 to 64,336 bytes. The strongest evidence is for a different representation of the joins. Per-source plan selection adds value under particular kinds of skew. The case for a general query optimizer remains open.

This is an isolated study, using native Blood release builds on the same host and independent Python models. The [roadmap](ROADMAP.md) suggests what to promote and what to stop. The [reproduction guide](REPRODUCE.md) covers the raw results, inputs and assumptions. No production API, repository change, CI result, release or priority claim follows from this work.

## What the sources establish

| Source | Result and relevant code | Decision for VeinDB |
|---|---|---|
| OpenAI, [The Exponential Time Hypothesis is False](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/preprints/The-Exponential-Time-Hypothesis-is-False-October-25-2026/paper.pdf) | The paper gives a deterministic subexponential exact counting result at fixed formula width. The [Lean scope](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/docs/378.md) and [formal endpoint](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/OAI/Algorithms/SubexponentialSAT/SqrtLogSpace/Final.lean) cover canonical inputs with a weaker time bound than the paper's sharpest result. | Keep an independent answer specification, distinguish proved scope from measured behavior and charge output. The theorem supplies no crossover or implementation for a fixed relational query with callbacks. Avoid a solver dependency or a speed claim from ETH. |
| Abo Khamis, Ngo and Suciu, [PANDAExpress v3](https://arxiv.org/html/2512.10217v3#S3.SS2) | Uses observed skew and general cuts to distribute work across plans. [Corollary 7.2](https://arxiv.org/html/2512.10217v3#S7.SS3) states O(N^subw log N + output) with degree constraints. The remaining logarithm matters. [Section 9](https://arxiv.org/html/2512.10217v3#S9) explicitly raises adaptation to the actual distribution. | Compare costs on each source, bound scoring work, separate grouping from probing. Our local choices are heuristics. They do not execute the proof sequence or inherit its guarantee. |
| Abo Khamis and Chen, [Jaguar v2](https://arxiv.org/html/2603.13624v2#S5.SS2) | Guided joins, calibration of bounds and degree splits. [Theorem 6.1](https://arxiv.org/html/2603.13624v2#S6) covers fixed set queries including projections under satisfied statistics, with O(N^(subw+ε) + output) time for fixed ε > 0 and constant delay after preprocessing. The relevant decompositions account for free variables. | Test multiple independent common-witness conditions. [Overlapping recursive answers](https://arxiv.org/html/2603.13624v2#S5.SS1) rule out simply adding branch counts. [Section 7](https://arxiv.org/html/2603.13624v2#S7) leaves general counting at that width open. The enumeration guarantee carries no VeinDB ordering or budget contract. |

Both arXiv versions are dated 6 April 2026. The OpenAI GitHub revision was pinned during the investigation. The 67-page PDF had SHA-256 `5b1612dc2eebb2cad5b4cbe62d1fed2982f01ab1908c26f70010a651487e8123`. We inspected the statements and source, without rebuilding the Lean proofs or independently certifying the manuscripts.

The search covered the linked versions, author pages and public repository searches by title and identifier. We found [PANDAExpress pseudocode](https://arxiv.org/html/2512.10217v3#S5.SS2) and [Jaguar pseudocode](https://arxiv.org/html/2603.13624v2#S5.SS2). We did not locate runnable author implementations of the two evaluators. Coauthor Ngo's DBLib supplies related Lean proofs of [bound duality](https://github.com/DatabaseTheory/DBLib/blob/f4991d7dc4b122129b78b7a0ea7089fcdbcd7c50/DBLib/Polymatroid/BoundDuality.lean#L294-L305) and [proof-sequence existence](https://github.com/DatabaseTheory/DBLib/blob/f4991d7dc4b122129b78b7a0ea7089fcdbcd7c50/DBLib/Polymatroid/ProofSequenceExistence.lean#L324-L335). Those proofs do not cover the evaluator here.

The team also checked neighboring implementations. [Differential Dataflow](https://github.com/TimelyDataflow/differential-dataflow/blob/f9ccd506f45f0802bebee17c806bcbba19c221d5/dogsdogsdogs/src/lib.rs#L91-L118) selects an extender per prefix. [MaskedSpGEMM](https://github.com/PASSIONLab/MaskedSpGEMM/blob/9f22c29688630788b40548e7e5c287c0c7a9e212/spgemm-blocks/masked-spgemm-poly.h#L60-L80) selects an accumulator per row. The [earlier Tornado investigation](https://github.com/bubbis-poncho/veindb/blob/c10cf22053584157fc57a2fe686d6b544c385743/docs/WAVES-18-20.md) already introduced the four-cycle, global scoring and spill. The opportunity here is to make the embedded query substantially cheaper while preserving its exact semantics. The prototype uses VeinDB code and independent additions. It incorporates no external evaluator.

## Why this operator

A pair (A,C) qualifies if both endpoints point to a common B and both point to a common D. For example, a source and a test changed in the same commit and share a path property. Return each pair once, in unsigned lexicographic order. A hundred ways to witness a pair still produce one answer. A single loop can fill every role with repeated labels. See the [API contract](https://github.com/bubbis-poncho/veindb/blob/c10cf22053584157fc57a2fe686d6b544c385743/docs/CYCLE.md).

Current [Auto](https://github.com/bubbis-poncho/veindb/blob/c10cf22053584157fc57a2fe686d6b544c385743/graph/cycle.blood#L132-L181) builds eight adjacency maps, scores the first expansion and picks ProbeB, ProbeD or Group for everybody. [The probe paths](https://github.com/bubbis-poncho/veindb/blob/c10cf22053584157fc57a2fe686d6b544c385743/graph/cycle_plans.blood#L46-L99) construct the full candidate set. Sorted output requires more work. This experimental Blood API has a narrower contract than edge-unique MATCH trails or SQL bag results. A benchmark win here says little about application latency until there is an actual consumer.

### Three changes tested separately

1. **Keep one source's candidates.** Sum reverse C degrees for A's B neighbors and for its D neighbors. Stop scoring the second as soon as it cannot beat the first. Driving from the smaller generates Σ min(bₐ,dₐ) raw candidates, at most min(Σ bₐ, Σ dₐ). This says nothing about total probes, planning or Group. Deduplicate C within A and stage sorted successes. A second variant removes both unused reverse A indexes.
2. **Represent sets of targets with words.** Scan the C→B relation in unsigned C order. Assign compact ranks only to observed IDs, including very large IDs. Build a sparse list of (word index, bits) per B. Build the D lists using those same ranks. A C missing from the first relation cannot qualify. Per A, union the B postings, then accumulate the D postings masked by the first union. By distributivity this is exactly the intersection of the two witness sets. Every set bit represents one unique C. This indexing and word representation is our engineering experiment.
3. **Stage words in output order.** Sort the source IDs and visit occupied words in ascending order, counting bits before the first callback. Deliver by repeatedly taking the lowest remaining bit. The rank dictionary maps back to ordered original IDs. The full answer count survives early consumer stop. A control instead materializes each pair before delivery. Partial delivery on cancellation remains observable.

The packed Adaptive variant scans all words for at most 512 ranked targets. Above that it tracks affected words, scores both sides by posting-word counts, starts from the smaller and switches a closing list to binary lookups when it has at least eight times as many words as the touched set. Both thresholds are experimental. Only the chosen physical path changes. [Native source](native/lab.blood) and [independent accounting](native/audit.py) give the details.

## Native four-edge results

Each call reads the committed database, builds its own indexes and verifies every callback against a precomputed SQLite ordered DISTINCT result. Timing includes index construction, planning, joining, ordering and checked delivery. Store creation, commit, flush and SQLite are outside. The balanced run used three separate stores and processes for each of 40 cases, with one warmup and 14 measured rounds per mode per store. Every mode occupied each execution position once per store and followed every other mode once within measured rounds. **23,520 measured calls plus 1,680 warmups** passed. Six focused Blood tests passed, including two new ones. The team independently checked the ordered hashes, witness counts and logical memory model.

Times are median microseconds across 42 warm observations per mode. Fixed is the best median of the five forced in-memory plans with hindsight. Local uses the original indexes and picks B or D per source. Thin also removes two unused maps. Words scans all rank words. Touched visits only occupied first-side words. The ratio is the median of Auto time divided by Adaptive time in the same round. [Every mode and repeat](native/metrics.csv) is available.

| Workload | Pairs | Auto | Fixed | Local | Thin | Words | Touched | Adaptive | Paired ratio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| History, directory | 4,385 | 495.0 | 491.0 | 326.6 | 309.8 | 138.9 | 140.2 | 139.3 | 3.56× |
| History, filename word | 251 | 184.4 | 180.5 | 176.1 | 157.5 | 133.5 | 132.9 | 132.0 | 1.39× |
| History, basename | 75 | 141.3 | 136.3 | 142.3 | 125.9 | 116.7 | 117.3 | 116.2 | 1.22× |
| Recent directory | 10 | 32.0 | 31.9 | 32.5 | 31.6 | 30.4 | 30.6 | 30.5 | 1.05× |
| Blood kv token pairs | 5,520 | 935.3 | 931.4 | 982.2 | 944.9 | 295.9 | 300.4 | 298.8 | 3.15× |
| VeinDB file pairs | 10,334 | 2,352.0 | 2,343.0 | 1,897.5 | 1,782.2 | 685.2 | 684.4 | 688.3 | 3.42× |
| Same graph, token pairs | 7,024 | 2,157.7 | 2,152.3 | 1,618.8 | 1,498.4 | 688.3 | 694.4 | 687.0 | 3.14× |
| Names, 830 targets | 18,716 | 4,947.6 | 4,946.1 | 3,637.4 | 3,542.7 | 1,301.9 | 1,306.4 | 1,289.3 | 3.83× |
| Names, transposed | 18,716 | 4,904.8 | 4,878.6 | 3,556.3 | 3,293.3 | 1,257.5 | 1,269.0 | 1,254.9 | 3.91× |
| Alternating broad side | 128 | 2,374.6 | 2,312.2 | 1,969.0 | 1,949.7 | 2,005.3 | 2,024.3 | 1,785.2 | 1.33× |
| Unique 16,385 | 16,385 | 10,702.5 | 10,068.6 | 11,765.8 | 9,571.5 | 12,514.6 | 6,836.1 | 6,956.1 | 1.53× |
| All 256 × 256 | 65,536 | 1,424.8 | 1,431.6 | 1,901.6 | 1,910.0 | 460.8 | 462.9 | 461.1 | 3.11× |

**What explains the gain.** The 10,334 file pairs occupy only 220 output words. Staging each as a pair with the same packed inputs took 713.8 µs and 224,400 logical bytes. Keeping words took 685.2 µs and 64,336 bytes. The timing difference includes per-pair work charging in the staged control. Most of the time saving versus Auto already appears before this change. Auto used 770 µs building indexes and Words 583 µs. That leaves index construction as the largest cost on the fast path. For the 65,536-pair output, keeping words reduced the measured time from 630 to 461 µs versus packed inputs with staged pairs.

**What adaptation buys.** The directory, kv, file and token workloads have at most 512 ranked C values. Adaptive executes the Words kernel there. In the 830-target case it starts on D for 135 rows and B for 121. It makes no binary probes and yields just 1.009× paired over Words. On the deliberately alternating case, the modeled starts split 256 each. There are 512 binary probes and a 1.129× paired gain over Touched. On the largest one-to-one case, Touched alone beats Adaptive, while scanning every word loses to Auto. Even the 513-target random case gives only 0.975× Adaptive versus Words. A general-purpose learning or search layer would need stronger evidence.

**Where scalar planning fails.** On mixed skew Local took 306 µs, versus 600 µs for either fixed row direction. On disjoint groups Local took 117 µs versus 79 µs for Group. On the fully disjoint opposite graph the gap was 1,479 versus 213 µs. Group remains a useful control. The [separate Python model](projection/PANDA.md) reproduced 96 historical candidate/probe counter pairs and checked 516 databases. Exact repeated-neighborhood grouping reduced 4,385 directory results to 771 accepted class pairs before expansion. An alternative that switches from costly closure probes to the other stream bounded modeled work and improved a miss case. Both ideas still need native cost evidence against the stronger packed comparison.

**Limits matter.** The timings use 100 million work units and 128 MiB of logical payload so every control can finish. At 2,433 work units Auto can finish the basename case and Adaptive needs 2,904. The opposite graph needs 3,846 versus 9,983. At default one million units the simple Words path would reject the largest one-to-one input at 4,374,794 required units. Touched or Adaptive avoids the full scan. Work counts represent different operations. One word can represent 64 targets. Packed candidate and probe counts cannot be interpreted as scalar rows. Logical payload excludes allocation overhead, map capacity, engine buffers and caller memory. No process-memory, cold-storage, multi-host or production-traffic claims are made.

**Scope of the examples.** The [frozen Wave 20 inputs](https://github.com/bubbis-poncho/veindb/blob/c10cf22053584157fc57a2fe686d6b544c385743/scripts/instance_fixtures.py) and [code fixtures](native/code_cases.py) include history, a second codebase sampled from Blood kv, and two projections of the same 247,386 VeinDB witnesses. One projection pairs files sharing a dotted call-like token and a capitalized token. The other pairs those token types occurring in both file classes. [Two extra orientations](native/extra.py) use more general lower- and upper-initial words. These lexical proxies share source data. Assessing code coverage or customer performance requires separate evidence. Controls include skew, disjointness, absent arms, repeated witnesses, block boundaries, empty inputs and dense outputs.

## Native six-edge follow-up

**Start with composition.** A code index can ask which source/test pairs share at least one commit, path attribute and identifier-like word. Every condition has a separate existential witness. This is a fixed projected set query with six stored edge roles. The [Python study](three/NOTES.md) checked 12 strategies on 200 cases. On the constructed rotating hub the per-source strategy reduced raw expansions from 98,432 to 384. On the directory history it reduced 6,956 to 4,980, but its extra indexing made the best fixed order faster in Python. A second native experiment compared 16 choices including the new four-edge plan composed with an ordinary third check.

**Selectivity matters.** Here all history and the current 204 non-test and 115 test files come from c10cf22. With the directory condition, the first two predicates yield 4,401 pairs. Adding any shared token of at least six characters removes just 16. Restricting that predicate to tokens appearing in two through eight files leaves 784 pairs. The filename-word case goes from 264 to 179 under the same restriction. This changes the question and must be requested by the caller. The rare input is filtered before loading the graph. Preprocessing time is excluded. Shared words can come from strings or comments. No relevance or coverage labels were used. The four-edge history table uses a different, earlier freeze.

The table reports median microseconds per complete call over 48 measured repetitions. Each family shows the lowest median across the fixed alternatives in hindsight. Fixed builds one reverse and the necessary forward maps and checks the other two predicates. Auto+check and Packed+check each choose among three possible four-edge subqueries with an explicit remaining check. Fused stages ordered three-way intersections. Short chooses its intersection order by each source's forward list lengths. [All 16 columns](six/metrics.csv) and [raw observations](six/observations.jsonl) accompany the study.

| Workload | Pairs | Fixed | Auto+check | Packed+check | Fused | Short |
|---|---:|---:|---:|---:|---:|---:|
| Directory | 4,385 | 1,960.1 | 2,262.0 | 1,826.3 | 1,956.7 | 1,960.9 |
| Directory, rare | 784 | 868.6 | 1,182.1 | 797.7 | 777.2 | 773.8 |
| Filename word | 264 | 1,724.5 | 1,782.3 | 1,718.2 | 1,955.9 | 1,959.8 |
| Filename word, rare | 179 | 717.1 | 777.6 | 718.1 | 764.5 | 765.9 |
| Rotating hub | 384 | 1,840.7 | 6,024.2 | 828.9 | 374.6 | 376.9 |
| Uniform | 384 | 342.4 | 397.0 | 352.4 | 364.3 | 365.7 |
| Duplicate trap | 1,024 | 447.7 | 624.0 | 350.6 | 335.2 | 338.3 |
| All pairs | 16,384 | 507.0 | 535.3 | 287.9 | 140.7 | 141.6 |
| Sparse | 4,096 | 2,308.1 | 2,665.5 | 2,307.2 | 2,397.5 | 2,413.6 |

All 7,680 timed and 480 warmup calls in the completed experiment matched ordered SQLite answers. Packed composition was competitive across the history cases. The dedicated fused plan beats the best packed composition by about 2.2× on rotating hubs, yet costs more on both filename workloads. On rare directory queries, packing the token and commit conditions first took 798 µs versus 1,143 µs for commit and directory first. That scheduling question deserves a fair test on another workload. The six-edge timing controls do not implement a common production work, memory or cancellation contract. A new public operator needs stronger evidence.

One engineering trap emerged. I stopped the initial attempt during the large sparse input after nine completed fixture runs. The fused loop selected whole maps through conditional expressions. Moving the branch before the borrowed calls and rerunning from the start restored practical performance. The uniform Fuse012 median was about 16.5 ms in that first process and 0.364 ms in the final study. The [partial evidence](six/first/observations.jsonl) is separate. This suggests an ownership or copying cost. We did not inspect compiler IR or allocator traces to establish the cause.

## Recommended priority

1. Advance packed four-edge execution with sparse protection, exact ordering and explicit caller choice.
2. Keep the existing Group and simple fixed plans as controls. Evaluate adaptive direction and binary probes on independently selected skew before changing defaults.
3. Build the first three-condition use case from the four-edge plan and an additional predicate. Promote a specialized operator only after a realistic consumer and independent measurements justify it.
4. Defer a general optimizer, automatic conversion of MATCH or SQL, and claims of paper-level complexity. The [proposed gates](ROADMAP.md) keep these decisions reversible.

# A fixed six-edge query for VeinDB

**Decision.** Keep a fixed plan with a small index as the production comparison. Test a per-source choice between two candidate generators. Reserve a third condition for checking survivors when its index is expensive. A different selective condition on each row can reward all three indexes. The current evidence supports a native experiment with an explicit choice of plan.

## Source and limits

Mahmoud Abo Khamis and Hubie Chen, [Jaguar, v2](https://arxiv.org/html/2603.13624v2), 6 April 2026. See also the [publication record](https://www.cs.ox.ac.uk/publications/publication17211-abstract.html). I found algorithms in the paper and no author implementation through searches for title, authors and arXiv identifier with GitHub and implementation terms.

[Sections 4–5](https://arxiv.org/html/2603.13624v2#S4) show why different degree regions can deserve different join plans. Jaguar maintains logarithmic upper bounds over variable subsets. Calibrate enforces monotonicity and supplied degree constraints by adding projections or joins backed by a relation witnessing each constraint. Before a free-connex decomposition is covered, the algorithm selects a violated submodularity inequality with smallest implied bound. It splits by extension degree, adds bounded joins on light chunks and restricts heavy separator values by a projection before restarting calibration there. At a covered decomposition, it reduces bags and applies an acyclic join algorithm.

[Theorem 6.1](https://arxiv.org/html/2603.13624v2#S6) gives a data-complexity bound for fixed set conjunctive queries, including projected queries. For valid degree statistics and fixed positive epsilon the bound is O(N^(subw(Q,Δ,n)+epsilon) + OUT), with constant-delay enumeration after preprocessing. It gives no unsigned lexical delivery order. [Equation 16](https://arxiv.org/html/2603.13624v2#S5.SS1) allows overlapping branch answers, so simply adding local counts can overcount. [Section 7](https://arxiv.org/html/2603.13624v2#S7) identifies general counting at that width as open in this paper. Applying the theorem to the heuristic below, SQL multiplicities, or edge-unique MATCH trails would be unsupported.

## The query

Return distinct ordered pairs (A,C) for which all three sets of witnesses overlap. Each arm has two relations, A→W and C→W. In the history workload A is any tracked Blood file except *_tests.blood and C is a *_tests.blood file. Witnesses are a shared non-merge commit, a shared path attribute, and a shared identifier-like token of six or more characters. Attributes are parent directories or individual filename words after removing the test suffix. Tokens include words in comments and strings. They indicate lexical overlap and do not establish that a test exercises code. The two workloads use the same history and files.

[VeinDB's cycle implementation](https://github.com/bubbis-poncho/veindb/blob/c10cf22053584157fc57a2fe686d6b544c385743/graph/cycle.blood) scores a global first expansion and builds both directions. [Its probe strategy](https://github.com/bubbis-poncho/veindb/blob/c10cf22053584157fc57a2fe686d6b544c385743/graph/cycle_plans.blood) deduplicates all candidate pairs before testing the second overlap. For the six-edge query, process sorted A one at a time. For each arm i, sum the lengths of its C posting lists over A's witnesses. Score only until the subtotal ties or exceeds the current best. Every remaining term is nonnegative, so this preserves the minimum first expansion. Choose the cheapest driver, union its C lists, then verify both remaining overlaps for each distinct C in order. Any valid C must occur in every driver's union. Each A is owned by one iteration and each successful C is emitted once. Per-row evaluation bounds candidate scratch. The existing cycle contract also needs complete cardinality and admission before delivery, so it requires staging or another pass. The Python study accumulates output for checking.

Choosing independently gives sum of row minima at most the minimum of global sums. This bounds raw candidate generations only. Summing degrees ignores repeated Cs, closure cost, index construction and output. In the duplicate trap a 128-event arm has 128 distinct Cs, while a 192-event arm has eight. Degree minimization chooses the expensive probe path. Bit masks instead OR postings per arm, AND across arms and enumerate set bits. Dense right postings cost 8 × ceil(C/64) bytes per distinct (arm,witness), excluding maps, ID dictionaries and scratch. A sparse 4,096 by 4,096 case would require 6 MiB against 96 KiB for 12,288 right neighbor IDs alone. Python arbitrary precision integers have a different layout.

## Reproduction and observations

From a checkout with complete history, run these scripts with Python 3.10+ and Git. The scripts read Git objects at c10cf22053584157fc57a2fe686d6b544c385743. No database or package installation is needed.

```sh
PYTHONHASHSEED=0 python3 -B witnesses.py > replay.json
PYTHONHASHSEED=0 python3 -B minimal.py > replay-minimal.json
```

The recorded runs used shared AMD Ryzen 7 7800X3D hardware and CPython 3.15.2. All times are medians of one warm process per script, with a checking pass then rotating plan order. They include building right indexes, scoring, constructing candidates, ordering and collecting output. They exclude loading Git data, grouping the inputs into rows and SQLite oracle time. Python sets and integer operations differ from Blood's sorted adjacency arrays. This exercise cannot predict native latency or live bytes.

In `final.json`, 12 plans agree with independent ordered SQLite INTERSECT of three projected joins on 64 singleton relation subsets, 128 seeded random cases, two history cases and six synthetic controls. Every timed repetition checked full output. The history covers 204 non-test and 115 test files. Digits 0,1,2 identify commit, path attribute, token. Each permutation puts the driver first and orders checks thereafter. Fixed orders build one posting index and two probe sets per test. Dynamic plans build all three index directions and probe sets on the test side. Global and local use full degree scores. Global_cut and capped use an early cutoff globally or per source. Short uses left degree only. Mask is the bitset comparison. The following times are microseconds over 12 timed rotations. Best fixed is a hindsight control across all six orders.

| Workload | Pairs | Global to local expansions | Best fixed | Global_cut | Capped | Mask |
|---|---:|---:|---:|---:|---:|---:|
| Directory | 4,385 | 6,956 → 4,980 | 1,754 | 2,447 | 2,427 | 2,064 |
| Stem word | 264 | 539 → 409 | 528 | 1,206 | 1,325 | 1,506 |
| Rotating hub | 384 | 98,432 → 384 | 9,830 | 10,318 | 988 | 623 |
| Uniform | 384 | 384 → 384 | 439 | 749 | 975 | 591 |
| Empty arm | 0 | 0 → 0 | 346 | 559 | 770 | 409 |
| Duplicate trap | 1,024 | 16,384 → 16,384 | 620 | 5,773 | 5,832 | 306 |
| All pairs | 16,384 | 16,384 → 16,384 | 2,305 | 2,395 | 2,476 | 2,267 |
| Sparse | 4,096 | 4,096 → 4,096 | 4,824 | 7,988 | 10,325 | 7,319 |

In `minimal.json` a separate 16-rotation comparison builds C probe sets lazily and restricts eligible drivers to arms 0 and 1, or allows all three. Both use a fixed remaining arm order. All eight input and output fingerprints match the first study. The cheaper two-driver alternative indexes 306 vs 8,492 right entries on directory and 367 vs 8,553 on stem words. Times in microseconds for two drivers, three drivers and best lazy fixed are 1,630 / 2,196 / 1,660 on directory, 567 / 1,124 / 439 on stem words, and 6,385 / 589 / 9,510 on rotating hub. The latter loses whenever only the omitted arm has small fanout. The slight difference on directory against best fixed is inconclusive.

A native experiment should compare the best fixed variants, a composed two-condition cycle followed by a third check, a globally scored choice, a per-source capped choice and bounded bitsets. Include a second independent consumer and skew with duplicates. Charge source scans, scoring, index builds, deduplication, masks, sorting and output. Test cancellation, near-budget and zero limits, repeated labels, self-loops, empty arms, duplicate witnesses and unsigned maximum IDs against ordered independent answers. Keep this explicit set contract separate from ordinary MATCH and SQL. Neither the general Jaguar recursion nor its theorem is implemented here.

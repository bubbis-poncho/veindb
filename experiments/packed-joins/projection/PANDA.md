# Where skew-sensitive joins could help VeinDB

[Abo Khamis, Ngo and Suciu, PANDAExpress v3](https://arxiv.org/html/2512.10217v3), 6 April 2026, is listed as a [PODS 2026 distinguished paper](https://2026.sigmod.org/pods_program_detailed.shtml). [§3.2](https://arxiv.org/html/2512.10217v3#S3.SS2) compares two quantities to choose data partitions. [Algorithm 1](https://arxiv.org/html/2512.10217v3#S5.SS2) follows a Shannon-flow proof, propagates sub-probability measures and uses a reset rule for heavy branches. [Theorem 6.4](https://arxiv.org/html/2512.10217v3#S6.SS2) bounds disjunctive rule evaluation by O((N+B) log N) given the requisite inequality and degree constraints. [§9](https://arxiv.org/html/2512.10217v3#S9) identifies adaptation to observed distributions as future work. I found pseudocode and no matching author repository in the paper, [author index](https://hung-q-ngo.github.io/publications.html) or focused code searches. This independent fixed-query experiment makes no claim to the paper's bound.

VeinDB at [c10cf22](https://github.com/bubbis-poncho/veindb/commit/c10cf22053584157fc57a2fe686d6b544c385743) has [global selection](https://github.com/bubbis-poncho/veindb/blob/c10cf22/graph/cycle.blood#L132-L181) and [probe/group execution](https://github.com/bubbis-poncho/veindb/blob/c10cf22/graph/cycle_plans.blood#L46-L146) for distinct ordered A,C pairs with both common B and common D witnesses. Start with this API. Keep [disk execution](https://github.com/bubbis-poncho/veindb/blob/c10cf22/graph/cycle_spill.blood#L126), MATCH edge uniqueness and SQL multiplicity separate.

## Choices tested

- For each A compute b and d, the sums of reverse C degrees over its B and D neighbors respectively. Choose the smaller expansion and deduplicate C within that source. This generates exactly Σ min(b,d) candidates, at most either fixed probe total. Scoring costs one reverse degree read per source adjacency.
- A weighted variant adds an upper bound on closure probes per driving middle. For fanout f add min(f × closing degree of A, sum of closing degrees of the f targets). Each lookup scans at most the shorter list and duplicates can only lower this sum. Target sums take another pass. A first-hit success can make the bound loose.
- A more robust variant starts from the smaller expansion s. If the next closure lookup would exceed the opposite raw count t for this A, stream the other side against the stored C set, deduplicating successes. The first side is complete and the opposite stream tests every remaining possible hit. For candidates plus probes, a switch costs at most s+t+2t ≤ 4t, where either fixed probe would cost at least t on that row. Without switching, the cost equals the initial probe and is at most 2t. Hence this metric is bounded by four times the cheaper fixed probe cost, even if the comparator can choose per row. Group, index creation, scoring, output preparation and runtime fall outside this statement.
- Independently collapse each A and C role by exact equality of **both** adjacency vectors. Equal degrees or hash equality alone cannot establish equivalence. Membership is constant on each class product. Deduplicate accepted class pairs, sort matching C IDs once per A class, and iterate original A IDs in order, replaying their C lists. This also handles interleaved class members.

## Replay and decision

Run from the checkout root with Python assertions enabled.

```sh
work=$(mktemp -d)
python3 -B /path/to/cycle_probe.py "$PWD" > "$work/results.jsonl"
```

The optional checkout argument loads [frozen inputs](https://github.com/bubbis-poncho/veindb/blob/c10cf22/scripts/instance-history.json) and checks 96 candidate/probe counter pairs against [Wave 20 receipts](https://github.com/bubbis-poncho/veindb/blob/c10cf22/evidence/wave-18-20/paired.jsonl) across Auto, Group and both fixed probes, eight workloads, three repeats. Every variant before and after folding matched an independent ordered SQLite DISTINCT join across these eight cases, eight controls and 500 seeded random databases. Python 3.15.2 and SQLite 3.54.1. The script runs the controls and random suite alone without a checkout.

Each JSON plan array contains candidate count, probe count, accepted class pairs, retained C IDs across output lists, matching A IDs and maximum distinct first-side C keys per A. For Group the last field is null. The first two metrics exclude all scoring, class formation, sorting, dedup overhead, expansion for delivery and callbacks. Source and target reads show adjacency counts for the scores. The probe models logical memberships, with Python tuple membership in place of Blood binary search.

| Input | Auto candidates + probes | Per-source | With switch | Weighted |
|---|---:|---:|---:|---:|
| Full directory | 5,348 + 78 | 4,956 + 4,663 | 5,052 + 4,735 | 4,960 + 4,617 |
| Full word | 463 + 535 | 380 + 428 | 394 + 441 | 381 + 428 |
| Mixed synthetic | 3,456 + 1,152 | 144 + 144 | 144 + 144 | 144 + 144 |
| Disjoint groups | 256 + 66 | 2,048 + 2,048 | 2,048 + 2,048 | 2,048 + 2,048 |
| Closure miss | 16 + 512 | 16 + 512 | 33 + 34 | 17 + 17 |
| Early closure | 16 + 16 | 16 + 16 | 16 + 16 | 216 + 216 |

The mixed control costs 1,296 source degree reads and the full-word case costs 730. Full directory folds 174 × 107 endpoint IDs to 124 × 54 classes. Folded Group uses 1,526 candidates and 78 probes. Its 771 accepted class pairs yield 2,514 C IDs across lists and 118 matching A IDs for 4,385 ordered answers. Skew compresses 206 answers to five class pairs and 32 C IDs across lists. Full word retains all 251 class pairs. No wall-time gain is established.

This independent model recommends testing class grouping and ordered replay. The combined assessment prioritizes the measured packed plan. Preserve Group, charge all work and memory before delivery, test overflow, cancellation, hash collisions, maximum IDs and stability on low repetition. Compare end-to-end including class construction and delivery against existing Auto and forced plans on held-out workloads before changing any default.

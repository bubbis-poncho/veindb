# Waves 18–20 · choosing a plan from the data

The [assessment and original acceptance criteria](../experiments/instance-sensitive/ASSESSMENT.md)
and [reproduction guide](../experiments/instance-sensitive/REPRODUCE.md) preserve
the research on c50be2e. Those prototype numbers apply to that revision only.
The study covers both papers, their implementation status, prior art, counterexamples
and why the projected four-cycle is the useful database experiment.

## Delivery plan

| Wave | Change | Evidence required to promote |
|---|---|---|
| 18A | Answer eligible shared-neighbor ID queries directly in MATCH. | Ordered differential tests, direction, labels, loops, misses and budgets. At least 2× median speedup on history and at most 5% median time loss on controls. |
| 18B | Count joined rows per left group using typed right frequencies. | Match the ordinary executor and a streaming aggregate. Check live and historical images, order, nulls and overflow. Answer the 100M join under default limits and reach 2× on history against the ordinary executor. |
| 19A | Try both index and point lookup execution for four hops behind a native opt-in. | Compare complete ordered trails to traversal and two fixed strategies. Account for all live payloads and cancellation. Target 2× against the last-hop check on independent consumers and at most 5% tiny-control loss against traversal. |
| 19B | Expose the physical plan, actual work, keys, witnesses, peak logical bytes and fallback reason to native developers. | Check changing inputs and a second codebase. Use observations for cost decisions only. |
| 20 | Add an explicit native projected four-cycle with set semantics. | Compare five strategies, automatic choice and spill against ordered SQLite DISTINCT. Include index building, hash, sort, deduplication, disk, skew and sparse inputs. |
| G | Integrate and decide which paths can ship by default. | Paired release builds on Poncho, replayable raw evidence, review, five bindings, examples, cancellation, typed failures, resource and binary-size checks, LLVM exclusions, unchanged storage, capability set, lock and C ABI. |

Work proceeds in parallel on MATCH, SQL and the explicit cycle API. Unmet speed
targets keep experimental paths opt-in. Any wrong answer, budget violation or
unexplained integration failure blocks promotion. The cycle API has a separate
set-valued contract. General query decomposition, new grammar and incremental
four-hop subscriptions remain outside this roadmap.

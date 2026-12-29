# Embedded database completion checks

The [approved plan](../PLAN.md) and [eight extension goals](BEYOND.md) define the scope. This fourth iteration closes the gaps identified in the third iteration. The [workspace log](../evidence/check.log), [client log](../evidence/abi-check.log), [compiler inventory](../evidence/modularity.json) and [measurements](../evidence/README.md) cover the integrated workspace.

| Area | What to exercise | Scope |
|---|---|---|
| Native records | [EV03](CODEC.md) and [mixed-format tests](../graph/codec_scalar_tests.blood) | Scalar tags, ordered offsets and preservation of decimal spelling. Nested containers keep JSON encoding. |
| Readers | [Snapshots, read images and cursor tests](../graph/session_tests.blood), [concurrent readers](../bindings/smoke.py) | MVCC pins on the owner and independent committed vertex copies for parallel readers. Capture is bounded and synchronous. |
| Queries | [Ranking and indexed joins](RELATIONAL_UPGRADE.md), [Cypher chains](pattern.md), [intermediate filtering and cancellation](../graph/pattern_chain_tests.blood) | One equality join, one partition key, up to 64 directed hops. Cancellation is cooperative. |
| Beyond memory | [Spill SQL](SPILL.md), [as-of replay](HISTORY_SPILL.md), [capacity checks](../pilot/capacity.blood) | Ordered results, joins and grouped reductions can use scratch storage. Windows and IN subqueries use bounded memory. One journal event must fit memory. |
| Graph churn | [Budgeted overlay, direct fallback and CSR consolidation](dynamic.md) | Dirty sources advance incrementally. A replacement CSR has its own payload limit. |
| Search | [Incremental trees](FILTERS.md) and [HNSW updates](REFRESH.md) | Declared keys commit with records. Read projections advance explicitly. The overlay limit can trigger consolidation. |
| Branches | [Schema changes and deletes](BRANCHES.md), [atomic merge tests](../graph/branch_tests.blood) | A mixed migration and deletion uses a single stable publication and rebuilds affected state in memory. |
| Analytics | [Typed pages](NUMERIC.md) and [precision tests](../graph/column_numeric_tests.blood) | Signed, unsigned and compensated floating sums with typed range predicates and zone maps. |
| Tuning | [Cost limits](advisor.md) and [trial tests](../graph/advisor_tests.blood) | Logical work, time and observed write fan-out feed an opt-in keep or rollback decision. |
| Bindings | [ABI v2](../bindings/README.md) | Persistent handles, multi-call transactions, ordered pages and independent reader lifetimes in five languages. The bridge uses Linux pthreads. |
| Optional features | [Compiler inventory](MODULARITY.md) and [size profiles](../profiles/README.md) | Detects unwanted public API inclusion and missing positive controls. Shared storage helpers and format validation remain. |
| Recovery | [Independent receipt](SALVAGE.md) and [crash tests](../graph/salvage_tests.blood) | Recover a recorded prefix into a fresh sibling. The source stays untouched. Later bytes are excluded. |

The scope is embedded operation on trusted local storage. Production qualification, physical device power-loss behavior and a matched run against a future Rust release require separate evidence.

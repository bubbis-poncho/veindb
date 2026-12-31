# Wave 11 assessment and qualification plan

## When a subscription pays off

A UI showing a total by team can read one seed, apply a small set of changes
and skip refreshes when the result stays equal. Moving one owner can affect
thousands of records. A subtotal per owner makes that edit proportional to
the changed keys. This is the strongest reason to add [grouped join
watches](JOIN_WATCH.md).

A change processor that needs *every* transition should read
`db.changes(after, limit)`. A two-commit poll can turn 10 → 11 → 10 into an
empty result. A tenant service already distributing one change feed has
a different opportunity. Retaining a bounded set of prior rows can save
historical reads. The [benchmark](../scripts/watch-fixture.blood) measures
both approaches separately. Time-based expiry still needs an application
clock. A subscriber advances only on database revisions.

The [DBSP paper](https://arxiv.org/html/2203.16684v1) describes how to
derive changes to an output from changes to its inputs. For a join, a
single revision changing both sides requires three terms, including the
product of the two changes. A direct implementation for each affected
foreign key subtracts its old subtotal under the old parent, then adds its
final subtotal under the final parent. Consider an amount changing from
3 to 5 while the parent moves from A to B. A loses 3, B gains 5, and
neither group sees an intermediate pairing. The same rule covers insertion,
orphaning, reparenting, filtering and deletion.

The existing planner, committed journal and explicit polls already provide
query resolution, logical time and scheduling. Keep the operators in
Blood, with the locked KV and existing `vein/4` format. A general DBSP
compiler, durable query catalog, background scheduler and arbitrary
recursive SQL need separate evidence. A native row checkpoint gives
applications a specific restart option with an explicit acknowledgment
boundary.

## Stages

| Stage | Deliverable | Verification |
|---|---|---|
| A | Wide intermediate signed sums, narrowed at the result boundary | Exercise both limits, cancellation, real overflow, retry, historical SELECT and scratch cleanup. |
| B | [Shared journal decoding](WATCH.md#shared-journal-reads) and reusable group values | Check different filters, cache collisions, oversized changes, expiration and independent cursors. |
| C | [Filtered foreign-key join](JOIN_WATCH.md), grouped count and optional sum | Compare each delivered revision with historical SQL, fresh seeding and replayed differences. Include both-side changes, NULLs, duplicates, deletes, merge and malformed inputs. |
| D | [Session join mode](../bindings/WORKFLOWS.md#grouped-joins) | Exercise C, C++, Go, Python and Rust. Compare mixed pages against six independent models. Keep existing session operation numbers. |
| E | [Paired subscription benchmarks](../scripts/watch-bench) | Use the procedure below, retain raw samples and report misses. |
| F | [Native row checkpoint](RESUME.md) | Verify acknowledged restart, unacknowledged edits, retention, identity, malformed input, resource limits and simulated power cuts. |
| G | [Bounded recursive experiment](RECURSIVE_WATCH.md) | Check membership against fresh walks through cycles, cuts, cascades and root changes. Keep this experiment in tests. |

## Benchmark contract

Run `scripts/watch-bench-test` for the offline validator. Run
`scripts/watch-bench` in a clean checkout with the pinned compiler,
dependencies and full Git history available. The runner archives the
baseline v0.4.0 and candidate HEAD and overlays the same measurement
entry point. Only the candidate executes the join and restart scenarios.
Every process uses a disposable store. Linux VmHWM covers the whole child
through its final measurement, including initialization, verification and
any reference queries. Logical retained bytes have separate accounting.

At 100,000 and 1,000,000 rows, run three pairs, reversing order in the
middle pair. Apply thresholds to the median of paired ratios at each size.

- Measure commit calls in 500-record batches with no watchers and with
  cohorts of 1, 8 and 32 open. The writes add unrelated documents. Polling
  is separate. Allow up to 2% idle and 10% active write regression.
- Measure 32 subscribers catching up the whole backlog. For steady state,
  edit 256 distinct products or unrelated vertices across 16 commits per
  round. Each cohort uses distinct bound lower limits on price. Check all
  current counts, sums and cursors. Rotate the first cohort over 30 rounds.
  Compare medians of its ten first-reader samples per case. Require at
  least 3× at 32 subscribers on both kinds of edit and at most 10% single
  regression. Report eight readers for context.
- Compare one shared feed reading the previous version of each product
  with one retaining its 256 prior images in memory. Both distribute
  signed changes for 32 thresholds. The fixture has unique edited IDs
  per page and a stable group. It excludes general view maintenance,
  eviction, authorization and delivery. A resident feed runs second.
- On 16 parents, change one line's foreign key and amount, then move one
  parent responsible for half the input. Verify the two changed groups
  and all totals against a fresh SQL read after each poll. Require 10×
  for the sparse poll. Report the hot-key case separately. Timings
  exclude commits, seed, validation and application delivery.
- Checkpoint a row watch matching one in ten vertices. Close after 16
  additional commits. Reopen, restore, poll four pages of four revisions
  and compare every row with a new seed. Report acknowledgment, file
  size, reopen, restore, replay and reseed separately.

A result applies only to these fixtures. Check working sets, churn, lag,
checkpoint frequency and delivery costs before adopting any new path.

## Results on the qualification host

[Raw samples](../evidence/wave-11/paired.jsonl) cover the 36 processes
specified above. Replay them with
`scripts/watch-bench evidence/wave-11/paired.jsonl`. Blood 0.0.28
(`de7e0ab5`) compiled both engines in release mode on a Linux 7.0.0-31
x86-64 runner with an AMD Ryzen 9 5900X. The header records the exact
revisions, compiler, lock and fixture hashes. Timings are process-local
on a shared host. Ratios use the paired method above. Times and sizes
are medians per configuration. Positive commit percentages mean slower
writes. Small differences can reflect host variability.

| Measurement | 100K | 1M |
|---|---:|---:|
| Single reader, matching | 1.04× | 1.07× |
| Eight readers, matching | 2.95× | 3.10× |
| 32 readers, matching | 4.30× | 4.64× |
| 32 readers, unrelated | 9.58× | 9.85× |
| Idle commit time | +0.65% | -3.82% |
| Active commit time | -2.62% | -1.22% |
| 32 readers, backlog, baseline → candidate | 0.55 → 0.56 s | 5.63 → 5.76 s |
| Active process peak, baseline → candidate | 19.6 → 22.5 MiB | 57.0 → 59.2 MiB |
| Feed, historical → resident before images | 3.66 → 0.10 ms | 30.43 → 0.09 ms |
| Join seed | 45.7 ms | 478.6 ms |
| Join logical state | 3.05 MiB | 30.52 MiB |
| Join process peak including fresh SQL | 51.7 MiB | 411.1 MiB |
| Sparse join, fresh SQL → poll | 80.9 ms → 12.1 µs | 817.2 ms → 17.7 µs |
| Hot join, fresh SQL → poll | 66.6 ms → 17.4 µs | 822.2 ms → 20.2 µs |
| Row checkpoint file | 329,019 B | 3,389,019 B |
| Acknowledge | 1.37 ms | 17.02 ms |
| Store reopen | 19.76 ms | 21.31 ms |
| Reseed → restore plus replay | 8.88 → 0.40 ms | 109.68 → 4.30 ms |

The speedup is strongest for subscribers reading the same recent revisions.
At 1M, 32 readers collectively took 1.21 ms for a matching page, down from
5.62 ms. A long backlog exceeds the shared cache. Its median rose by
about 0.13 s. Avoid using more independent watches as a catch-up strategy.
A service with one shared feed and a bounded set of known previous images
can do less work, provided it can reconstruct missing state after eviction
or restart. Its signed transition fixture has much narrower semantics.

The join results apply to a warm materialized view. The initial scan,
roughly 31 MiB of logical state at 1M and additional allocation overhead
matter for short-lived queries. A single query should generally use
ordinary SQL. For restart, account for the full cost of every acknowledgment
as well as the replay savings. Reopening the database is a separate cost
common to both restart choices. The experiment gives no estimate of
application latency, network delivery or the probability of a crash.

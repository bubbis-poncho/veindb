# Valid time and transaction history

A correction entered today can change what a record says about last month.
Use the record's **valid time** to choose the date being described and the
database's **transaction revision** to choose when the answer was known.
The two clocks are independent.

For example, a rate initially had price 25 and applied over `[-8, 8)`.
A correction changes the price to 35 and the interval to `[-10, -2)`.
At instant -2 a snapshot from before the correction still returns 25.
The corrected version is already out of force. At instant -9 only the
corrected version applies.

## Read a SELECT

```sql
SELECT price FROM Fact WHERE id = 1 VALID AT -2 AS OF before_correction;
SELECT price FROM Fact WHERE id = 1 VALID AT -2;
SELECT price FROM Fact WHERE id = 1 VALID AT -9 AS OF REVISION 7;
SELECT id, price FROM Rate ORDER BY price DESC LIMIT 1
  VALID AT ? USING (start, end) AS OF proposal;
```

Append these clauses to the complete SELECT, after any WHERE, GROUP BY, ORDER BY
and LIMIT. Their position keeps the existing trailing AS OF grammar. Time
selection runs before predicates, ranking and limits.

- `VALID AT instant` uses top-level JSON integer properties `valid_from` and
  `valid_to`. Use `USING (begin_field, end_field)` to name another pair.
  Both endpoints and the instant are signed 64-bit integers in one
  application-defined unit. The interval includes its start and excludes
  its end. No conversion to wall-clock time occurs.
- `AS OF REVISION n` reads a retained main revision, including its commit.
  Zero, negative, expired or future revisions fail. Use `AS OF name` for a
  saved snapshot or a branch. A branch reads its pinned base plus its own
  edits. Its base revision is shared by all edits to that branch.
- With just `VALID AT`, the current main revision supplies transaction time.
  With just `AS OF`, all records are eligible regardless of valid time.
  The original bare `AS OF revision` still means a reference named
  `revision`.
- Bind positional arguments in SQL order. Use signed or in-range unsigned
  integers for valid time, a positive revision number for `AS OF REVISION ?`
  and a string for `AS OF ?`. An extra or missing argument fails. Reference
  names passed as values never become SQL tokens.

```blood
let budget = vein.QueryBudget {}
let result = db.read("SELECT price FROM Fact WHERE id=? VALID AT ? AS OF REVISION ?",
    [.UInt(1), .Int(-9), .UInt(seq)], budget)?
let other = db.read("SELECT price FROM Fact VALID AT ? AS OF ?",
    [.Int(-9), .Text("proposal")], budget)?
```

Use `db.read` for the full SQL syntax. The same dispatcher serves the
single-query ABI. A [relational SELECT](relational.md) can aggregate,
group, join, filter with IN and compute window ranks over one historical
view. Use the same interval fields across every input when combining
VALID AT with a join or subquery. Each source validates intervals for its
own kind. Temporal EXPLAIN and temporal suffixes inside subqueries remain
unsupported. For repeated native queries, prepare the scalar or relational
part separately and reuse an immutable historical view.

```blood
let history = db.view("proposal")?
let q = vein.Query.prepare("SELECT price FROM Fact WHERE id=?")?
let at = vein.ValidTime { instant: -9 }
let rows = history.query_at(q.bind([.UInt(1)])?, at, budget)?
```

For a scalar `SELECT` with `WHERE id = ? AS OF REVISION ?`, the engine
[seeks one retained version](history.md#point-reads-at-retained-revisions).
A named `AS OF` can also read a branch edit directly. Detached views use
their own ID map. With `VALID AT` the full interval validation still runs,
even if ID equality or a limit would otherwise skip malformed records.

## Experiment with a migration

`Historical.experiment` validates the next catalog version together with
a batch of proposed data corrections. For example, before adding a unique
index you can repair duplicate values in the same experiment. Two calls on
the same input produce independent detached views.

```blood
let base = db.view("proposal")?
let first = base.experiment(next_catalog, corrections_a)?
let second = base.experiment(next_catalog, corrections_b)?
let a = first.query_at(q.bind([.UInt(1)])?, at, budget)?
let b = second.query_at(q.bind([.UInt(1)])?, at, budget)?
```

The views keep the source revision. Discarding an experiment leaves the
original data, references and catalog untouched. It creates no on-disk
indexes. Calling `preview(next_catalog)` checks the same rules without
corrections and returns counts. Neither operation publishes a migration.
Persistent branch changes still use `edit_branch` and `merge`, and persistent
catalog changes use `migrate`. Concurrent conflicting edits block merge.
Live references pin history. Detached results remain usable after the
reference is dropped and that revision expires.

## Cost and validation

The historical reader materializes retained journal state, including for
current valid-time queries. It scans this detached view without using newer
indexes. A positive LIMIT validates **all** intervals of the selected kind,
even for rows later excluded by WHERE. Missing, null, non-integer, empty or
reversed bounds fail the whole query. LIMIT 0 skips a simple scan.
A relational SELECT applies its LIMIT after evaluating the inputs. Use one
record per interval when several versions of a business key must coexist.

The examined-row budget covers the detached vertex scan, including other
kinds. The shared query evaluator accounts for output and sorting budgets.
Journal replay, the detached view and the list of matching IDs are outside
the output byte budget. Reuse an existing view to avoid repeated replay.
The feature adds no persistent fields or store-format changes.

Run `blood --frozen test graph/bitemporal_tests.blood` for retroactive
corrections, ordering, signed bounds, error handling, branch conflicts,
reopen, retention and reversible migration experiments.

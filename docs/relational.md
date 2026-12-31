# Relational SELECT

Use `Select.prepare` to compile relational SQL or construct a typed `Select`. The inputs use the [same scalar fields, comparisons, bindings and access paths](query.md) as Query. Each selected kind compiles to an ordinary Query, including its applicable predicates. Only referenced columns and ID cross into the relational operators.

```blood
let stmt = vein.Select.prepare("SELECT Product.name, SUM(Order.qty) AS total FROM Order JOIN Product ON Order.sku = Product.id WHERE Order.qty >= ? GROUP BY Product.name ORDER BY total DESC LIMIT 10")?
let result = db.select(stmt.bind([.UInt(1)])?, vein.QueryBudget {})?
```

Other supported forms include

```sql
SELECT Product.name, Order.qty * Product.price AS amount
FROM Order JOIN Product ON Order.sku = Product.id
WHERE Order.qty > ? AND Product.id IN
    (SELECT sku FROM Sale WHERE active = ?)
ORDER BY amount DESC LIMIT 10

SELECT name, ROW_NUMBER() OVER
    (PARTITION BY dept ORDER BY price DESC) AS position
FROM Product ORDER BY position
```

## Current scope

- Explicit projections with optional AS aliases, one equal-key inner JOIN over distinct kinds and one uncorrelated single-column IN subquery as the final WHERE term. Unqualified columns belong to the first source. Both indexed probes and the hash join preserve duplicates. NULL keys never join or match an IN set.
- Field-to-field addition, subtraction and multiplication use checked signed 64-bit arithmetic. SUM uses the same range. NULL propagates through arithmetic. An invalid type or overflow fails the query.
- One optional GROUP BY field. COUNT(*), COUNT(field), SUM, MIN and MAX. COUNT(*) counts all rows. Other aggregates skip nulls. Empty global groups yield zero for COUNT and NULL for the other aggregates.
- ROW_NUMBER, RANK and DENSE_RANK with optional single partition key and required single order key. Equal sort keys use the original row position. Windows and aggregates belong in separate statements.
- Optional ORDER BY references a result field or alias. Optional LIMIT is a literal. For a single source, SELECT * and streaming callbacks use Query directly.

A single [global join count](COUNT_JOIN.md) can skip the intermediate
pairs. The same scalar count can follow committed changes through
`watch_count_join`. For [counts grouped by a left-side field](GROUP_COUNTS.md),
the engine can use right-key frequencies with the same ordering and
limits as ordinary SELECT. Other projections still expand matching pairs.

## Execution

Inputs share the maximum examined row count. The buffered row and logical byte limits apply separately to input and intermediate relations. This path materializes bounded relations in memory. For larger relations use [the disk-backed executor](SPILL.md). See [rank semantics, indexed probes and cancellation](RELATIONAL_UPGRADE.md). Results report the first input's access path, total examined candidates across inputs, matched rows before grouping and returned row count. General expressions, arbitrary SQL nesting, outer joins and cost-based join reordering remain future work.

## Query a snapshot, retained revision or branch

Use one [temporal suffix](BITEMPORAL.md) after the complete statement
in `db.read`, the pilot reader or the single-query ABI.

```sql
SELECT SUM(value) AS total FROM Item AS OF measured

SELECT dept, COUNT(*) AS n, SUM(price) AS total
FROM Product WHERE price >= ?
GROUP BY dept ORDER BY total DESC LIMIT 10 AS OF REVISION ?

SELECT Product.name, SUM(Order.qty) AS n
FROM Order JOIN Product ON Order.sku = Product.id
GROUP BY Product.name VALID AT ? AS OF proposal
```

Name and revision bindings follow the other arguments. A single immutable
view supplies every source, including the right side of a join and the
input to an IN subquery. All scans share the examined-row budget, each
counting the vertices in that view. No live index participates. A missing
name or expired revision fails the read.

A prepared `Select` omits the suffix. Choose the receiver explicitly to reuse
the same detached state across several statements.

```blood
let history = db.view("measured")?
let stmt = vein.Select.prepare("SELECT SUM(value) AS total FROM Item WHERE id >= ?")?
let totals = history.select(stmt.bind([.UInt(0)])?, vein.QueryBudget {})?
```

The view and journal replay require memory outside the query's per-table
limits. For larger retained main revisions use the
[disk-backed history executor](HISTORY_SPILL.md). The [regression tests](../graph/relational_history_tests.blood)
exercise the mapped reader, retention, valid time, grouping, joins and limits.

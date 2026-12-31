# Counting joined rows by a left-side group

Suppose a code index stores a test-file change in `TestEdit` and every
other file change in `SourceEdit`. A commit can touch several files on
both sides. This query counts pairs of files changed together, grouped by
the test file's directory.

```sql
SELECT TestEdit.folder, COUNT(*) AS pairs
FROM TestEdit JOIN SourceEdit ON TestEdit.rev = SourceEdit.rev
GROUP BY TestEdit.folder
ORDER BY pairs DESC LIMIT 10
```

If two tests in the same folder and three source files change together,
that folder gains six pairs. The executor counts three source edits once
and applies that weight to each test edit. One frequency lookup replaces
an entire chain of matching rows. The two input tables must still fit in
memory. A small final result alone cannot guarantee a fast query.

## Eligibility and semantics

Use `db.select`, `db.read` or a [historical SELECT](relational.md). The
operator accepts one inner equality join between distinct kinds, one
grouping field from the left source and the two terms in the order shown
above. The equality may be written either way. Bound predicates, result
aliases, ordering and limits use the existing SELECT rules.

- Matching keys preserve duplicate multiplicity. Signed and unsigned
  representations of the same integer compare equal. Text and Boolean
  keys stay distinct from integers.
- A missing or NULL join key never matches. A missing or NULL grouping
  field participates in the single NULL group.
- The first left row with a partner establishes each group's position.
  A group with no matching pair has no output row. The usual sort and
  limit run after counting, including when a limit hides every row.
- A count outside the unsigned 64-bit range fails with `Error.TooLarge`.
  Source validation and [indexed probes](RELATIONAL_UPGRADE.md) are
  unchanged. Historical inputs come entirely from the chosen view.

The [scalar count](COUNT_JOIN.md) has its own operator. A right-side
grouping field, an IN subquery, COUNT of a field and other aggregate
combinations use ordinary SELECT. Use `select_until` to observe or cancel
at individual pair boundaries. Its pair expansion can exceed a budget
that admits the grouped operator. [Disk-backed execution](SPILL.md) and
[foreign-key grouped watches](JOIN_WATCH.md) retain their own contracts.

## Understanding work and memory

`QueryStats` keeps the left input's access plan and cumulative source
examinations. `matched` counts all qualifying pairs, including duplicates.
`returned` counts output groups after LIMIT.

On a successful native `GroupCount` path, `result.observation` exposes
the following additional measurements. They are outside the JSON result.

| Field | Meaning |
|---|---|
| `distinct_keys` | Distinct non-NULL join keys in the selected right input, including unmatched keys if the access path read them |
| `witnesses` | Left rows with at least one match, before grouping |
| `examined` | Source examinations, identical to `stats.examined` |
| `peak_bytes` | Combined logical payload of both selected inputs, the two maps and all grouped rows before LIMIT |

The buffered-row cap applies to each relation or map. The specialized
stage charges its simultaneously live tables against one `max_bytes`
allowance. It charges 32 bytes per projected cell plus its text length.
Each right frequency and group lookup costs another eight bytes plus its
encoded key. An output group owns its two cells and any group text.
Columns retained for joins include source IDs. Map capacity, allocator
overhead, transient expression values, ordering scratch, query metadata
and storage buffers are separate.

For example, one matched integer key `7` and a group named `x` need 253
logical bytes when the inputs carry `(id, k, g)` and `(id, k)`. The two
inputs need 97 and 64 bytes, the frequency costs 13, the group lookup 14
and the output 65.

If this combined limit would be exceeded, the executor drops its scratch
and reuses the already selected inputs under the ordinary per-relation
budgets. The caller can still receive a complete answer through that path.
No scan repeats and the tentative count never contributes to the final
statistics. The general executor reports fallback `Budget` for this case,
`Cancellation` for interruptible SELECT and `Shape` for unsupported grouped
queries. A failed ordinary execution still returns its typed error.

The [regression cases](../graph/relational_group_tests.blood) compare
complete ordered results and counters against ordinary execution. They
also cover the 64-key probe cutoff, historical snapshots, exact byte limits
and ten groups of ten million pairs under the default budget.

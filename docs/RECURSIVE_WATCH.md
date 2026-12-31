# Maintaining reachability after graph edits

The [executable experiment](../graph/recursive_watch_tests.blood) asks which
vertices are reachable from one root along outgoing `Imports` edges. It
includes the root when present and returns an empty set while it is absent.
The result records membership only. Distances, path counts and visit order
are outside this experiment.

Run the three tests with the locked Blood toolchain.

```sh
blood --frozen test graph/recursive_watch_tests.blood
```

## What changes with each commit

The fixture starts at revision 1 in an empty store. Each step reads at most
one complete revision with `db.changes` and stages the adjacency changes.
The caller can change the root even when the revision stays the same.

- For insertions, an edge from a reachable source makes its destination
  a candidate. Expand only previously unseen candidates until the set stops
  growing. Staging all edges first handles a chain inserted in reverse order.
- On deletion of a reachable vertex or removal of an existing edge from a
  reachable source, recompute from the root using the updated adjacency.
  Do the same for a new root. A vertex deletion clears both its outgoing
  row and its incoming column because cascade removals can be implicit.
- Publish the new state, cursor and membership differences together.
  The tests check that a failed step leaves the entire state unchanged.

**Why simple predecessor counts fail.** A chain reaches a cycle
`32 → 33 → 34 → 32` with an exit to 35. After the last edge from the chain
is cut, all four vertices still have a predecessor in the previous reachable
set. A rule that removes only vertices with zero support would keep all
four. A fresh traversal correctly loses them. The test also removes a
different edge while an alternate route remains, which loses no vertices.

## Work observed in the fixtures

At each delivered head the tests compare membership with an independent
[`db.walk`](../graph/walk.blood) over the live store. The table counts
adjacency rows expanded in the experiment and vertices visited in the
fresh walk. These are logical counts. They exclude journal decoding and
the fixed staging copy, so they cannot establish a latency or CPU gain.

| Edit | Rows expanded | Fresh visits | Membership change |
|---|---:|---:|---|
| Insert the bridge from 31 to 32 | 4 | 36 | 4 added |
| Add a second route to 34 | 0 | 36 | None |
| Remove the first bridge | 36 | 36 | None |
| Remove the last route into the cycle | 32 | 32 | 4 removed |
| Select 33 as the root | 4 | 4 | 32 removed, 4 added |
| Cascade-delete root 33 | 0 | 0 | 4 removed, 64 adjacency rows checked separately |
| Recreate 33 with an edge to 63 | 2 | 2 | 2 added |

Another test rewires a 16-vertex ring for 64 commits and switches the root
every five steps. Each commit removes one selected edge, adds another and
writes an edge of a different label. Excluding the seed, 41 steps required
recomputation. The experiment expanded 366 rows across all steps and the
fresh walks visited 497 vertices. Both agreed after every commit, with
108 additions and 108 removals.

## Limits and decision

The test uses 64 unsigned 64-bit adjacency words (512 bytes) plus presence
and reachability masks. IDs must be in `0..64`, allowing at most 4,096
directed edges for the selected label. Each step copies the fixed state
before applying changes. A work unit covers one journal edit, one incoming
row checked for a cascade or one reachable row expanded. The bound excludes
the decoded journal event, allocator overhead, the staging copy and the
reference walk. Budget exhaustion or an out-of-domain ID returns `TooLarge`.
Changing owners or losing retained history returns `Conflict`.

This stays test-only. Insertion-heavy workloads with a stable root deserve
further measurement if an application repeatedly needs the same membership
set. Frequent cuts and root changes can cost a full traversal even when
the answer stays unchanged. Before adding an API, compare end-to-end cost
and memory against [dynamic projections](dynamic.md) on sparse 64-bit IDs,
including reseeding, large cascades and many roots.

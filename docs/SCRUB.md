# Resumable integrity checks

Use a scrub to inspect a live store one page at a time. The cursor holds
the current continuation key, two catalogs, one counter pair per text
index and progress counters. It retains no table of vertices, edges,
posting lists or past events.

```blood
let cursor = db.scrub()?
let budget = ScrubBudget { max_keys: 512, max_bytes: 8388608, max_probes: 16384 }
while !cursor.done() {
    let page = db.scrub_page(mut cursor, budget)?
    assert page.keys <= budget.max_keys
    assert page.bytes <= budget.max_bytes
    assert page.probes <= budget.max_probes
}
let checked = cursor.counts()
let keys = cursor.keys()
```

All counts are provisional until `done()` returns true. An exact multiple
of the key limit may require an empty final page. A completed cursor
returns zero additional work on the same unchanged handle.

## Scheduling and limits

- Each call scans forward from the byte immediately after the previous
  key, preserving keys with a common prefix. It stops at the key limit or
  before adding a pair that exceeds the byte limit. To avoid a nested
  storage scan, point lookups run after the source page closes.
- A page can end early before another journal event would risk exhausting
  the remaining probes. After the last journal entry, other key families
  resume on the next page. Only the verified prefix advances the cursor,
  contributes to returned counts and can be copied by `copy_to`.
- Defaults are 256 keys, 16 MiB of source key and value bytes and 65,536
  point probes per call. Probes include name and derived entry checks,
  retained version witnesses, branch headers and owners, both edge
  endpoints and the reverse adjacency. The constant metadata
  reads used to start or validate a cursor are outside those counters.
- A zero key or byte limit returns `InvalidLimit`. If one pair cannot fit,
  a compressed journal event declares a decoded length above the byte
  limit, or the page exceeds the probe allowance, the call returns
  `TooLarge`. A failed page leaves the cursor unchanged. Lower the key
  limit or increase the exhausted allowance and retry.
- Allow two probes per vertex, edge or deleted vertex in the largest
  journal event, one per explicit unlink and one per catalog change.
  For example, a 2,000-vertex update needs up to 4,000 probes. The
  default budget can accommodate at least 16 such events on an otherwise
  empty page. A 100,000-vertex checkpoint with a catalog can require
  200,001 probes and enough bytes for its entire decoded event.
  Lowering `max_keys` cannot split a single event. For thousands of
  large events, choosing a smaller `max_keys` near the expected event
  count per page limits rereading of unverified entries.
- These are logical work limits. The storage reader can fetch the next
  value to determine whether it fits. A catalog, each individual record
  and journal event, and temporary arrays for decoding or regenerating
  one row's derived entries or one event's versions must fit in memory. A retained checkpoint can
  be a single large event. The byte limit does not cap allocator overhead,
  storage buffers, decompression workspace or total resident memory.
- Pause between pages or cancel by dropping the cursor. It holds no
  snapshot pin. Read calls can interleave with pages. A foreign handle,
  changed revision or changed storage sequence returns `Conflict`.
  This catches writes to branch and retention metadata even when the
  revision stays the same. Start a new scrub after a write. Cursors live
  in this process and cannot resume after closing the handle.

## What a successful pass establishes

The scan checks the store version, revision and retention floor, catalog
shape, named reference identity and base bounds, and the contiguous
sequence of retained journal keys. Each event must decode, match its key,
and satisfy local batch and schema transition rules. The last journal
schema must equal the live catalog. Each event must match its current or
displaced records at the effective revision. The number of witnesses must
equal the total number of primary vertices, forward edges and history
index entries in a journaled store.
Each branch overlay entry must belong to a writable reference. The scrub
checks branch vertex encodings, columns, name and unique owners against
the applicable catalog, and reconciles the owner key count.

For each live vertex the scrub validates the ID, property JSON and
schema, recomputes the EV02, EV03 or EV04 checksum and field directory, resolves its
name and regenerates scalar, covering and full-text entries. It verifies
each expected key and value. For each forward edge it checks properties,
both endpoints and the reverse key with its empty value. Key counts for
names, reverse edges and index entries must equal the number of expected
witnesses. The scan reconciles each full-text corpus summary separately
and rejects unknown key families.

Use `db.verify()` for full historical replay, uniqueness and endpoint
checks at each revision, branch consistency and equality between replay
and the current image. That path materializes state. A scrub can miss a
well-formed, internally consistent change that only replay would expose.

Run `blood test graph/scrub_tests.blood` for direct corruption checks,
unchanged-cardinality substitutions, cursor drift, bounded retries,
compressed history, retention and old-format coverage.

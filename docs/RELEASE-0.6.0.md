# VeinDB 0.6.0 alpha

## Graph queries and exact vector search

- **Count matches and follow changes.** SQL can count an inner equality join
  from key frequencies. MATCH can count two-hop trails without enumerating
  every pair. Use [count_join and trails](../bindings/WORKFLOWS.md#scalar-count-watches)
  in C, C++, Go, Python or Rust to receive the absolute count on each poll.
  Blood also supports [polling aligned grouped subscriptions together](WATCH.md#coordinated-grouped-polls).
- **Read only the graph you need.** Bind [two endpoints](PAIR.md) to
  look up their shared neighbors. Blood adds [bounded walk refresh](dynamic.md),
  [adaptive four-hop traversal](BRIDGE.md) and [plan observations](QUERY_OBSERVATIONS.md).
  For distinct pairs sharing two witnesses, set `plan: .Packed` on
  [cycle_each](CYCLE.md#packed-execution). Auto remains the default.
- **Choose the vector guarantee.** [BoundedExact](PACKED_BOUNDS.md) can skip
  reads of original vectors when the packed bounds prove they cannot win.
  Blood applications can [submit 1–32 queries together](SEARCH_BATCH.md)
  for the same scores and counts as exhaustive search. Use
  [certified cosine](CERTIFIED_COSINE.md) for exact ordering and threshold
  decisions on decoded coordinates. This more expensive operation returns
  IDs and counts without rounded scores.

## Install or upgrade

Download both [Linux x86-64 packages and SHA256SUMS](https://github.com/bubbis-poncho/veindb/releases/tag/v0.6.0)
to one directory. Verify them before unpacking. Use a fresh Python 3.9+
virtual environment for the wheel.

```sh
sha256sum -c SHA256SUMS
tar -xzf veindb-0.6.0-linux-x86_64.tar.gz
./veindb-0.6.0-linux-x86_64/vein-pilot demo "$(mktemp -d)/demo"
python3 -m pip install --no-index ./veindb-0.6.0-py3-none-linux_x86_64.whl
```

The archive contains the pilot, library, C and C++ headers, licenses,
compiler version and source revision. The Python wheel includes the same
library. Update native libraries and bindings together. Source builds
use [Blood 0.0.28](BLOOD-0.0.28.md).

- The KV lock and `vein/4` store format are unchanged from 0.5.0. No
  format migration is required for 0.5.0 stores. Back up the store and
  preserve the matching old binaries before upgrading. Keep one owner
  per store on a trusted local filesystem. Rebuild older `vein/2`,
  `vein/3` and SST v3 stores and projections from source data in fresh directories.
- In Blood, handle `.BoundedExact` in exhaustive matches on `SearchMode`
  and `SearchStrategy`. If you followed development builds with the new
  cycle API, include `.Packed` when matching `CyclePlan`.
- Packed and Auto charge different work and memory. Compare both under
  your limits. The six-edge [source/test example](JOIN-SIX.md) is a
  research tool. It adds no automatic query routing or public six-edge API.

## Measurements and checks

In the [four-edge comparison](WAVES-24-26.md), Packed returned 10,334
ordered file pairs in 849.5 µs versus 2,709.9 µs for Auto. Logical peak
payload fell from 480,496 to 64,336 bytes. On `broad_b`, Packed took
2,812.2 µs versus 2,449.3 µs for Auto. In the [vector comparison](WAVES-21-23.md),
eight queries over 8,192 word vectors took 1.730 ms in a flat batch
versus 3.948 ms for separate flat calls. These compare plans within
the measured engines. The linked studies give the fixtures, machine
details, raw observations and limitations. Replay the frozen four-edge
study at [a3301ce](https://github.com/bubbis-poncho/veindb/commit/a3301ce68f9821e9acdea7782396cb1bf05365ca)
to match its package manifest.

For a direct comparison, extract the 0.5.0 and 0.6.0 Linux archives.
From the 0.6.0 source checkout, supply the two extracted directories
to [the release check](../scripts/release-compare).

```sh
python3 -IB scripts/release-compare ./veindb-0.5.0-linux-x86_64 ./veindb-0.6.0-linux-x86_64
```

It opens a disposable 0.5.0 store with 0.6.0, verifies both count
watches across a commit and reopens the store in a fresh process. Eight
pairs alternate the version run first. Each pilot reads 1,024 points
directly and through prepared SQL. Each native library runs a duplicate
join, a unique join and a shared-neighbor lookup on fresh data with
96 records per input kind and one hub. The library timings include
Python calls, result decoding and verification, with one warmup and
nine timed calls per query per store. Ratios divide the old median by
the new median within each pair, then take the median across pairs.

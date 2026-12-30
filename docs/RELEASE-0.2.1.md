# VeinDB 0.2.1 alpha

This release speeds up searching and editing a branch whose base still
matches the current revision and catalog. Deletion and merge load the
affected records and scan outgoing edges for incident links. Cold search
retains the requested kind, graph endpoints and records needed to check
the overlay. Diverged branches and pending schema changes can still need
a full reconstruction. See [branch semantics](BRANCHES.md).

## Install or upgrade

Download the [Linux x86-64 artifacts](https://github.com/bubbis-poncho/veindb/releases/tag/v0.2.1)
and the checksum file into one directory. The native archive includes
the pilot, C and C++ headers, shared library, licenses and build identity.
The Python wheel bundles the same library.

```sh
sha256sum -c SHA256SUMS
tar -xzf veindb-0.2.1-linux-x86_64.tar.gz
./veindb-0.2.1-linux-x86_64/vein-pilot demo "$(mktemp -d)/demo"
python3 -m pip install --no-index ./veindb-0.2.1-py3-none-linux_x86_64.whl
```

Use one writer on trusted local storage. Blood 0.0.27, the official KV
lock and the `vein/4` format are unchanged. Preserve existing directories
with their matching binaries. Rebuild stores and disk projections in
fresh directories from source data and verify the results before switching.

## Branch measurements

We compared v0.2.0 with [engine revision 788aab8](https://github.com/bubbis-poncho/veindb/commit/788aab82f403f72bd323e246991a4d770313a584)
in three alternating pairs on one million synthetic indexed items with a
small graph and vector population. Each column gives the median of three
runs. Both libraries used the same fixture and copy verifier.

| Operation or worker high-water mark | 0.2.0 | 0.2.1 engine |
|---|---:|---:|
| Cold branch search | 687.4 ms | 98.6 ms |
| Branch deletion edit | 1,100.8 ms | 0.638 ms |
| Branch merge | 651.3 ms | 0.799 ms |
| Peak through deletion | 508 MiB | 32 MiB |
| Peak through setup including checkpoint | 508 MiB | 487 MiB |

The high-water marks include preceding operations. The seed and copy
processes are separate. Checkpointing still constructs a complete image.
A single 10-million-item preflight verified journal replay and a scrubbed
copy. Its checkpoint took 44.23 seconds and the worker reached 4.56 GiB.
The [two-hour run](RELEASE-0.2.0.md) belongs to 0.2.0.

The branch trials used Linux x86-64 7.0.0-31-generic, XFS, AMD Ryzen 9
5900X, 11 CPU equivalents, a 16 GiB job limit, Blood 0.0.27 build
`b574eb11` and KV commit `635fdfc3`. Shared host load can affect timing.
See the [qualification guide](QUALIFICATION.md) for reproduction.

## Qualification limits

All 17 paired storage and latency gates passed with the official lock.
Separate recovery runs covered 1,000 controlled process kills and four
archive cases. Physical power loss remains untested. Exact retrieval
remains the default. The separate KV boundary experiment is disabled in
these binaries. Its 100-million-row results do not describe this release.

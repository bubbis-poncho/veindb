# VeinDB 0.3.0 alpha

Blood applications can use [`commit_with`](WRITE-V2.md#deletes-in-a-commit)
to delete vertices and write replacements in one revision. A replacement
can claim a name or unique key that the same commit releases. After a
duplicate error, [`last_clash()`](catalog.md#which-key-was-taken) identifies
the key and owner when available. A new attempt clears the previous result.

## Install or upgrade

Download both [Linux x86-64 packages](https://github.com/bubbis-poncho/veindb/releases/tag/v0.3.0)
and the checksum file into one directory. The native archive contains the
pilot, shared library, C and C++ headers, licenses, compiler version and
source revision. The Python wheel includes the same library.

```sh
sha256sum -c SHA256SUMS
tar -xzf veindb-0.3.0-linux-x86_64.tar.gz
./veindb-0.3.0-linux-x86_64/vein-pilot demo "$(mktemp -d)/demo"
python3 -m pip install --no-index ./veindb-0.3.0-py3-none-linux_x86_64.whl
```

Source builds use [Blood 0.0.28](BLOOD-0.0.28.md). The official KV package
has the same content as in 0.0.27. The `vein/4` layout and archive formats
are unchanged. Keep one process per store on trusted local storage.
Preserve existing data and matching binaries. Rebuild older `vein/2`,
`vein/3` and SST v3 stores and projections from source in fresh directories.

## Head checkpoint measurements

[Head retention](history.md#memory-during-retention) verifies the journal
one event at a time and emits current vertices in key order. One atomic KV
write publishes the checkpoint, advances the floor and prunes old history.
Older target revisions still use full reconstruction. Memory depends on
event size, displaced rows, edges, the encoded image and write buffers.

Each build ran one fresh indexed preflight with 10 million items and seed
7919. The worker retained revision 5,004. The scrubbed copy verified head
5,008, floor 5,004, 10,000,004 vertices and one edge. The peak includes
preceding setup in the same worker. Seeding and copying use separate processes.

| Blood 0.0.28 build | Worker peak through checkpoint | Checkpoint time |
|---|---:|---:|
| [Before the change](https://github.com/bubbis-poncho/veindb/commit/ded4655e886308a21b0e9a505c7380ed8ed4ef17) | 4.56 GiB | 48.85 s |
| [0.3.0 engine](https://github.com/bubbis-poncho/veindb/commit/4e28afe7258cd156278a4bf2feb52a6dbd7180e7) | 3.21 GiB | 33.82 s |

Peak memory fell 29.52%. Small checkpoints can cost more. On a separate
4,096-row indexed fixture, checkpoint plus flush took 39% longer in the
median of three paired ratios against `7b87aed` on Blood 0.0.27. That
comparison includes both compiler and engine changes.

The preflight and paired trials ran on shared AMD Ryzen 9 5900X hardware,
Linux x86-64 7.0.0-31-generic, with 11 CPU equivalents and a 16 GiB job
limit. The preflight used XFS, Blood build `de7e0ab5` and official KV
`c3b7430d`. See [qualification](QUALIFICATION.md) and
[paired benchmarks](SCALE.md) for reproduction.

## Qualification limits

All 17 paired storage and latency gates passed after secondary index
scans began reusing buffers. An earlier build missed the indexed latest-20
latency gate. Recovery tests covered 1,000 controlled process kills and
four archive cases. Simulated write and sync errors exercised head
retention. Physical power loss remains untested. The two-hour soak
belongs to [0.2.0](RELEASE-0.2.0.md). Exact retrieval remains the default.

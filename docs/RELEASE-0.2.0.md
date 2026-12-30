# VeinDB 0.2.0 alpha

VeinDB now keeps indexed history, branch edits and live query state in a
single embedded database. Use one writer on a trusted local filesystem.

**Rebuild existing stores.** Keep the old binary and its directories together.
Recreate the data and disk projections from source data in a new directory.
Verify counts, indexes and queries before switching. VeinDB uses `vein/4`
and Blood 0.0.27 with the locked KV dependency. Older SST v3 tables can
produce `Error.Corrupt` when opened with the new toolchain.

## Try the release

Download the [release files](https://github.com/bubbis-poncho/veindb/releases/tag/v0.2.0)
for Linux x86-64. The native bundle includes the pilot, C and C++ headers,
shared library, licenses, source revision and compiler version. The Python
wheel includes the same shared library. Use a compatible Linux system or
build from source. With both files and the checksum list in one directory,
run the following commands.

```sh
sha256sum -c SHA256SUMS
tar -xzf veindb-0.2.0-linux-x86_64.tar.gz
./veindb-0.2.0-linux-x86_64/vein-pilot demo "$(mktemp -d)/demo"
python3 -m pip install --no-index ./veindb-0.2.0-py3-none-linux_x86_64.whl
```

See the [Python examples](../bindings/python/README.md) and
[branch, search and watch APIs](../bindings/WORKFLOWS.md).

## What we measured

The [qualification suite](QUALIFICATION.md) ran on engine commit
[`abca565`](https://github.com/bubbis-poncho/veindb/commit/abca565a911b8d0021f14521eedecc6b9298d25d).
The release changes package metadata, the example server's reported version,
packaging and documentation. The database implementation is unchanged.

We used Blood 0.0.27 build `b574eb11`, locked KV commit `635fdfc3`, an
AMD Ryzen 9 5900X, Linux x86-64 kernel 7.0.0-31-generic and shared containers
with 11 CPU equivalents and 16 GiB of memory. The mixed workload used XFS.
The paired storage and retention tests used the container overlay filesystem.
All data were synthetic. Timings depend on the machine and other jobs.

| Test | Result |
|---|---|
| Two-hour mixed workload, 10M indexed items and a small graph in the same store | 116,781 cycles, 2,335,620 logical operations, 467,124 mixed commits and seven scheduled reopens |
| Final verification | Streamed all 10M indexed items, scrubbed the store and verified a copy at revision 472,128 |
| Live memory | Worker peak of 4.74 GiB including setup. Median RSS grew 7.16% from minutes 16–30 to minutes 106–120 |
| Recovery | 1,000 controlled process kills and 20 clean controls. Every acknowledged change survived. Four full and differential archive cases passed |
| 10M sequential ingest, including maintenance | 318,104 rows/s, 10.57 kernel bytes written per property byte, 30 peak managed descriptors |
| 100M sequential experiment | 128,556 rows/s and 35.62 kernel bytes written per property byte. This size missed the throughput and write targets |

The three [paired storage trials](SCALE.md) against `b265f6b` passed all
17 checks. The median p95 for the latest indexed query at 100K rows grew
from 41.8 to 44.2 µs. The gate permits a 10% increase.

### Where work was saved

* On 100K items, a short flat-index refresh after an edit took about 1/288
  of the time of a forced rebuild. This compares median latencies across
  three alternating pairs with 12 measured edits per path and pair.
  Same-revision cache hits were excluded.
* On 4,096 indexed rows, rejecting a checkpoint blocked by a live reference
  was 113× faster and merging a deletion was 3.27× faster than `7b87aed`.
  These are medians of three paired ratios. The initial deletion edit took
  2.8% longer.
* Budget for full images. During 10M setup the first branch search took
  9.47 seconds and the successful checkpoint took 41.22 seconds.

### Retrieval limits

For each 100K × 384 fixture we checked 10,000 probes against an independent
exact reference and compared p95 on 257 matched probes. Clustered recall
was 100% at both five and ten results. Overlapping clusters reached 99.578%
and 99.575%. Both exceeded 5× paired speedup over exhaustive search.

A separate uniform 4,096 × 384 fixture gave 97.198% and 96.783% recall with
about 1.1× paired speedup on 10,000 held-out probes. Exact search remains
the default. Check recall on your own distribution before opting into
approximate retrieval.

The process-kill tests leave the host filesystem running. Simulated disk
faults are a separate test. Physical power loss, replicated operation and
application-specific retrieval relevance remain outside these results.

# Two VeinDB storage layouts on Blood 0.0.27

Measured on 2026-12-30 with the [paired scale driver](../../scripts/scale)
and [consumer](../../pilot/scale.blood) at `73c93b2`. Both release binaries
used the same Blood compiler and locked KV dependency. The driver built
`4de3666` and `cd43e21` from their pinned Git trees. This experiment evaluates
the storage and query changes between those two revisions. It predates the
new client APIs and measures no client or network overhead.

The shared Linux runner used an AMD Ryzen 9 5900X, 22 logical CPUs in
the affinity mask, an 11 CPU quota, 16 GiB of cgroup memory and overlayfs.
Other workloads could run concurrently. One pass ran the older revision
first for each fixture. Read [methodology and limitations](../../docs/SCALE.md)
alongside the [full results](RESULTS.md). The [raw receipt](paired.jsonl)
includes all samples, compiler and binary identities, verification results,
and process counters. Its SHA-256 is
`07d3ff6058b733ed0b304033429afb3f19a8f5a436c27ae45cefeb1ca797ab3e`.

## What to use these numbers for

| Workload | vein/2 | vein/3 | Samples per layout |
|---|---:|---:|---:|
| Latest 20 of 100K notes, median | 82.69 ms | 18.65 µs | 10 |
| Historical point read, 4,096 rows, median | 2.155 ms | 27.63 µs | 10 |
| Edit one record on a branch, 4,096 rows, median | 3.775 ms | 456.2 µs | 10 |
| Initial load of 10M notes | 126,001 rows/s | 58,198 rows/s | 1 |
| Store after loading 10M notes | 749,876,492 bytes | 932,121,400 bytes | 1 |
| Maximum sampled open descriptors during 10M load | 609 | 1,064 | Every 250K rows |

Only the 100K latest-first test uses a composite index. The earlier engine
supports ascending keys. The new one can read the requested order directly,
examining 20 rows instead of 100,000. That explains the approximately 4,434×
median improvement on this query. The 10M unindexed comparison took 6.23 s
and 6.60 s respectively. First reads are cold to a newly opened handle.
The operating system can still cache file pages.

Every exact vector top-five result agreed with the independent reference.
Approximate HNSW recall at five with ef 32 was 16% for **both** layouts on
4,096 synthetic 384-dimensional vectors and ten distinct queries. Use exact
retrieval for this corpus. Reassess recall on application data before
choosing approximate search.

## Storage decision

Keep indexed history for its point-read and branch benefits. Address its
write cost before adding more stored copies. At 10M rows the kernel
accounted for 24.12 GB of writes on the old layout and 37.91 GB on the new
one. After retention and flush the small history fixture grew by 443,941
bytes on the new layout. This run cannot establish eventual reclamation
after compaction. Measure history payload sharing, file counts and
compaction separately before choosing another disk format.

An earlier run failed with a KV error during the new layout's 10M load.
The complete run raised the benchmark process's soft file limit from
1,024 to 8,192, keeping the hard limit unchanged. At 9.75M rows it already
held 1,037 descriptors. This is consistent with descriptor exhaustion in
the earlier run. The old error did not include an OS error code. Check file
limits and allow headroom for the surrounding application on large stores.
The library itself does not change process limits.

## Verify the receipt

From the checkout root, run the following command. The verifier regenerates
the independent vector rankings and checks the raw measurement records.

```sh
scripts/scale-report evidence/scale-0.0.27/paired.jsonl | diff -u evidence/scale-0.0.27/RESULTS.md -
```

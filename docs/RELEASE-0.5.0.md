# VeinDB 0.5.0 alpha

## What changes

- [Grouped join watches](JOIN_WATCH.md) follow one foreign-key join, with filters on either source, a group key on the parent, a count and an optional signed sum. Moving a parent moves its subtotal. Blood and [all five client bindings](../bindings/WORKFLOWS.md#grouped-joins) support this mode.
- [Watches on the same handle](WATCH.md#shared-journal-reads) reuse up to 64 decoded revisions with a 4 MiB logical payload budget. Each reader has its own cursor, filters and limits. Signed SUM now checks the final range after cancellation in subscriptions, ordinary SQL and spilled queries. Individual inputs must still fit in a signed 64-bit integer.
- [Native row checkpoints](RESUME.md) let Blood applications resume an explicitly acknowledged row view after reopening. Each acknowledgment writes the full view to a separate file. Use a private single-writer directory and a stable application-managed store identity. Rotate it when replacing or restoring the store. Retain the required journal history. Reconcile and reseed after expiry. A crash can redeliver changes.

Poll pages coalesce intermediate changes. Use `db.changes` when every committed transition matters. Join watches and session tokens remain in memory. [Recursive maintenance](RECURSIVE_WATCH.md) remains an experiment in the test suite.

## Install or upgrade

Download both [Linux x86-64 packages and SHA256SUMS](https://github.com/bubbis-poncho/veindb/releases/tag/v0.5.0) into one directory. The native archive includes the pilot, library, C and C++ headers, licenses, compiler version and source revision. The Python wheel bundles the same library.

```sh
sha256sum -c SHA256SUMS
tar -xzf veindb-0.5.0-linux-x86_64.tar.gz
./veindb-0.5.0-linux-x86_64/vein-pilot demo "$(mktemp -d)/demo"
python3 -m pip install --no-index ./veindb-0.5.0-py3-none-linux_x86_64.whl
```

Source builds use [Blood 0.0.28](BLOOD-0.0.28.md). Update bindings and the native library together. The KV lock and `vein/4` layout are unchanged from 0.4.0. No store migration is required from that version. Preserve backups and matching binaries. Rebuild older `vein/2`, `vein/3` and SST v3 stores and projections from source data in fresh directories.

## Costs and limits

Three alternating pairs compared 0.4.0 with the [qualified engine](https://github.com/bubbis-poncho/veindb/commit/a5e45e21b30a95aab80c896d96de71f03658d0bf). With 1M background documents and 256 matching edits across 16 commits, a cohort of 32 readers polled 4.64× faster by median paired ratio. One reader improved by 1.07×. Replaying a full backlog exceeded the shared cache and took 5.76 seconds versus 5.63 seconds. Peak active process memory rose from 57.0 to 59.2 MiB.

A separate 1M-line join took 479 ms to seed and held 30.52 MiB of logical state. A one-line change took 17.7 µs to poll versus 817 ms for fresh SQL. With 100,000 projected rows, checkpoint acknowledgment took 17 ms. After reopen, restore plus replay took 4.30 ms compared with 110 ms for reseeding. The workload, memory overhead and frequency of acknowledgments determine whether these options pay off.

See the [fixtures, host, timing boundaries and results](WAVE-11.md#benchmark-contract) and [raw measurements](../evidence/wave-11/paired.jsonl). These synthetic measurements exclude application delivery.

# Recovering an independently recorded WAL prefix

Use this opt-in recovery path for an offline store with an unreadable interior gap in the active write-ahead log. A normal open handles ordinary torn tails. If a valid backup already covers the desired state, restore that backup.

## Before a fault

Capture a receipt from the healthy, exclusively owned database after the last commit you want to preserve. Keep the encoded receipt in a separate trusted location with its own durable write and record which application acknowledgements it covers.

```blood
let receipt = db.wal_receipt(67108864)?
let encoded = std.json.encode(receipt)
```

The receipt records the revision, active WAL filename, sorted file lengths and xxh64 checksums, and the length and checksum of a canonical logical backup. It contains no row payload. The checksums detect accidental corruption. They do not authenticate a receipt. A store needs a new receipt after its WAL rotates or recorded immutable files change, including after a flush or compaction.

For a [prepared writer](WRITE-V2.md), capture checksums each complete frame through the active writer sequence. Only zero padding may follow. The receipt covers the logical WAL prefix, allowing later commits to reuse reserved space. The read budget must still cover the full physical length. The frame decoder also uses temporary space up to the size of the WAL for a contiguous copy without sector markers. The checked close of a prepared writer may flush and rotate the log, which expires its receipt.

## Recovery

Stop all access to the damaged source, preserve the original, and confirm the receipt covers the intended recovery point. Use a private, trusted parent directory without symlink aliases or concurrent writers. Specify a new, absent sibling as the destination.

```blood
let receipt = std.json.decode<vein.WalReceipt>(encoded)?
let report = vein.Database.recover_prefix(source, target, receipt, 67108864)?
let rescued = vein.Database.open(report.output)?
defer rescued.close_quiet()
```

Recovery reads the original files without opening the source database. Every recorded file must match, allowing only extra bytes after the recorded WAL prefix. The recovery probe opens a copy of the recorded files with the entire damaged WAL. It refuses to rewind the store if normal recovery succeeds or the open fails for any reason other than KV corruption. A second copy uses only the verified prefix. Its revision and logical backup must match the independent receipt. Recovery restores a fresh store and compares its full backup to the verified image before returning success.

Only use `report.output` (`target/store`) after a successful return. Keep `target/inspection`, `target/quarantine`, and any failed attempt's directory private. These working copies may contain sensitive records and may have changed during validation. Never use them as the replacement database.

**Later writes are excluded**, even valid records before or after a gap. The receipt cannot establish which later commits were acknowledged. Review the returned revision, retained and discarded WAL lengths, damaged WAL checksum and archive checksum before promoting the output. Preserve the original for any further investigation.

Both calls limit cumulative raw file input with `max_bytes`. Allow separate space for the inspection and prefix copies, restored store and in-memory logical backup. This approach suits small stores. It does not impose a physical disk or process memory ceiling.

Run `blood --frozen test graph/salvage_tests.blood` for the injected interior gap, 64 simulated crash schedules across commit and migration, and host-side refusal cases.

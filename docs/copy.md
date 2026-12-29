# Copy a store with bounded memory

Use `db.copy_to` to make an independent, directly openable database in a fresh directory. It copies live keys through the [paged integrity checker](SCRUB.md). The new store includes the catalog, declared indexes, retained journal and outstanding branch edits. It uses the same database format with newly written storage files. For an archive that rebuilds declared indexes or a differential backup use [logical archives](history.md).

```blood
let budget = vein.ScrubBudget { max_keys: 128, max_bytes: 1048576 }
let counts = db.copy_to(new_path, budget)?
let copy = vein.Database.open(new_path)?
{
    errdefer copy.close_quiet()
    if copy.counts()? != counts { fail vein.Error.Corrupt }
}
copy.close()?
```

The owner is borrowed throughout a copy. Source pages are checked before being staged into stable batches. After a flush, the writer scans the destination and checks an ordered rolling checksum and entry count against the source. It publishes the format marker as the last stable operation and closes the destination. An incomplete copy without that marker is refused. A failed operation can leave files in place. If the last acknowledgement is uncertain, reconcile by opening the destination and checking its contents. Retain the original and choose a new path for any retry.

The page budget applies to logical source bytes. Additional memory includes one output batch, record decoding and both storage engines. Set the byte budget to fit the largest record and decompressed journal event. A bounded copy checks structures and content transfer. Full historical reconstruction requires `verify()` and enough memory for the retained state. The checksum detects accidental damage. Only accept trusted directories.

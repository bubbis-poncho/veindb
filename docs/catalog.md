# Collections and declared indexes

A vertex kind serves as a collection. Flexible records can share a collection with required, typed properties. Unknown keys remain valid.

```blood
let next = db.catalog()?
next.version += 1
next.columns.push(vein.Column {
    kind: "Product", field: "price", datatype: "int", required: true,
})
next.indexes.push(vein.Index {
    name: "by_price", kind: "Product", fields: ["category", "price"],
    where_true: "active", include: ["sku"],
})
db.migrate(next)?
let hits = db.index_range("by_price", [r#""book""#], .Some("15"), .Some("21"), 100)?
```

Prefix components and bounds are JSON tokens. This lookup returns active books with a price of at least 15 and below 21. Results contain vertex IDs and the covered values as JSON tokens in declaration order. The query need not fetch the documents. A missing covered value returns JSON null.

Scalar components sort by false, true, signed and unsigned integers in numeric order, then UTF-8 bytes. Missing and null key fields omit the row. The optional partial condition requires a true boolean. Unique keys are scoped to one declaration and other keys append a big-endian ID to break ties. Index names are unique in the store. A [full-text index](POSTINGS.md) uses exactly one string field.

Each migration replaces the entire catalog and must advance its version by one. The database checks all rows and stages the catalog, index replacement and journal event together. Prepare for a write batch large enough to hold the rebuild. The operation has no online background phase. A failed validation leaves the old catalog and rows intact. Use a named view's [preview](history.md) to check data in advance.

Supported column types are int, uint, float, text, bool, array, object, decimal, timestamp, uuid, bytes and vector. See [field representations](CODEC.md). Required excludes both missing and null. Scalar ordered keys accept booleans, integers and strings. Schema constraints and direct typed value reads support more types than ordered scalar keys.

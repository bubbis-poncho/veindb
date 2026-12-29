# Spatial, temporal and bitmap filters

The spatial and interval indexes are in-memory projections over one vertex kind at a particular database revision. Their current-read methods check the open instance and revision. Detached methods deliberately answer at the captured state. Avoid combining IDs captured from different stores or revisions. Refresh or reload after writes for fresh answers. [Declared covering indexes](INDEX_STORAGE.md) let readers do this without a vertex scan.

```blood
let places = db.spatial_index("Event", "bounds")?
let times = db.interval_index("Event", "start", "end")?
let text = db.search_index(vein.SearchOptions { kind: "Event", text_field: "title" })?
let box = vein.Box2D { min_x: 3.0, min_y: 1.0, max_x: 18.0, max_y: 9.0 }
let nearby = db.spatial_current(places, box)?
let active = db.interval_current(times, 63, 180)?
let candidates = nearby.intersection(active)
let hits = db.search_current(text, vein.SearchQuery {
    text: "sample", ids: .Some(candidates.ids()), limit: 10,
})?
```

- **Spatial.** Set a property to a JSON array containing a point [x, y] or rectangle [min_x, min_y, max_x, max_y]. Coordinates must be finite and ordered. Bounding boxes are inclusive. This is a planar intersection test. Geographic projection, antimeridian handling and precise polygon geometry belong to the caller. Missing and null values are skipped. The packed R-tree tiles leaf records along x then y and stores 16-way bounding pages bottom-up. Queries skip disjoint pages. The detached method is `places.intersect(box)`.
- **Temporal.** Endpoints are signed 64-bit Unix epoch microseconds. A half-open interval includes its lower bound and excludes its upper bound. Endpoints must both be present in increasing order or both be absent or null. Entries sort by start and track a running maximum of end values. Lookup binary-searches the end of the possible start range then scans backward, stopping once no earlier entry can overlap. Long overlapping intervals can require a full scan. The detached method is `times.overlap(begin, end)`.
- **Bitmap.** `vein.Roaring.from_ids(ids)` accepts unordered 64-bit IDs, consolidates duplicates and groups by high 48 bits. Containers use ascending 16-bit integers up to 4,096 entries or 1,024 64-bit words above that threshold. `intersection`, `union` and `difference` produce new sets. Use `contains` to test a member, `len` for cardinality and `ids` for sorted output. This in-memory representation has no external serialization contract.

Regression cases exercise mixed container forms and 64-bit extremes, compare 600 spatial and temporal answers against independent predicates, pass the intersection to text ranking, and check stale reads, empty trees, invalid bounds and touching rectangles.

## Refreshing an existing tree

`db.refresh_spatial(mut space, 128)?` and `db.refresh_intervals(mut times, 128)?` coalesce changed identities since the captured revision. Each operation reads the current covered fragment or primary row for those identities. Missing values mask old entries. Queries combine the packed tree with pending changes. If the overlay grows past the requested entry count, the operation repacks in memory without another store scan. The returned report exposes touched IDs, buffered entries and repacking. A lost history window or changed index definition requires reloading. See [the incremental tree tests](../graph/tree_refresh_tests.blood).

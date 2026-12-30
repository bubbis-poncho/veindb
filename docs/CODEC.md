# Native vertex records and selective reads

New primary vertices use `EV04`. Covering fragments and branch overlays
use `EV03`. Both use the same sorted field directory. The primary
key supplies the vertex ID for EV04, freeing eight bytes for the originating
revision. The checksum uses that ID as the seed to detect a misplaced row.
EV03 stores the ID directly and uses a zero seed. Earlier EV02 bytes and
legacy primary JSON remain readable where supported by the [store
format](history.md). Logical archives retain their JSON representation.

## EV04 and EV03 layout

Lengths and offsets count bytes. Multi-byte integers use big-endian order.

EV04 saves nine header bytes when the kind fits in 127 bytes, JSON
punctuation is canonical and the compact record fits in 255 bytes before
its checksum. Byte 12 has its high bit set and the other seven bits give
the nonzero kind length. Bytes 13 and 14 give the name length and field
count. The kind begins at byte 15, offsets have width one and there is no
formatting area. The revision and key-bound checksum retain their full
width. Larger EV04 records and all EV03 records use this layout.

| Offset | Width | Meaning |
|---|---|---|
| 0 | 4 | ASCII `EV04` or `EV03` |
| 4 | 8 | EV04 nonzero revision or EV03 vertex ID |
| 12 | 2 | Kind length K |
| 14 | 2 | Name length N |
| 16 | 4 | Optional formatting area length G |
| 20 | 4 | Two high bits select width W. Low 30 bits give field count F. |
| 24 | K + N | UTF-8 kind and name |
| 24 + K + N | W × F | Absolute segment offsets sorted by decoded UTF-8 key |
| Following directory | variable | Field segments in original object order |
| Before checksum | G | Optional formatting area |
| Last 8 | 8 | XXH64 over all preceding bytes with the seed above |

Width codes 0, 1 and 2 select 1, 2 and 4 bytes respectively. The encoder
chooses the smallest width covering the end of the field segments. Each
segment holds its total byte length and decoded key length, each W bytes,
then the key, a one-byte tag and the body. Empty keys are valid. Repeated
decoded keys including escaped aliases reject the write.

| Tag | Body |
|---|---|
| 0, 1, 2 | No body. Null, false and true, respectively. |
| 3, 4 | Unsigned big-endian magnitude in 0–8 bytes. Tag 4 carries a minus sign, including negative zero. |
| 5 | UTF-8 string whose JSON encoding reproduces the original spelling. |
| 6 | Finite binary64 whose JSON encoding reproduces the original spelling. |
| 7 | Decimal lexeme packed two symbols per byte. Nibbles 0–14 refer to `0123456789.eE+-`. A final 15 pads an odd symbol count. |
| 8 | An exact JSON array, object or string with noncanonical escaping. |

For a compact object the field order and canonical key spelling reconstruct
the object without any formatting bytes. Otherwise each field contributes
a u32 length and the original bytes between the previous value and this
value, followed after the last field by the remaining suffix. These gaps
preserve whitespace, separators and key escapes without duplicating
scalar value bodies. Numeric spelling, arbitrarily precise decimal values
and exponent case survive logical round trips.

## Read and verification behavior

`db.field_json(id, key)` checks the complete record checksum then binary
searches the directory and renders just the matching field. Missing records
and missing keys return `.None`. JSON null returns `.Some("null")`.
`db.field(id, key, kind)` reads native tags directly when the requested
interpretation matches. The integer columnar engine uses the same lookup.
Other interpretations decode only the selected token. Nested containers
remain JSON and use recursive decoding on demand.

EV02 used a fixed 12-byte directory entry per key and retained the entire
property object. Integrity checks regenerate the original format of each
primary record and accept a covered fragment in EV02 only when it matches
the expected fragment encoded in EV02. Checksums detect accidental damage.
Use `db.verify()` for replay and `db.scrub_page` for bounded checks.

| FieldType | Accepted representation and result |
|---|---|
| Null, Bool, String | Matching JSON scalar, strings decoded |
| Integer, Unsigned | Signed or unsigned 64-bit JSON integer |
| Decimal | JSON number or string containing exactly one JSON number, preserving arbitrary precision and spelling as text |
| Timestamp | Signed 64-bit Unix epoch microseconds |
| Uuid | Hyphenated hexadecimal 8-4-4-4-12 string decoded into 16 bytes |
| Bytes | Array of integers in 0 through 255 |
| Vector | Nonempty array of finite f64 numbers |
| Float | Finite f64 |
| Array, Object | Recursive typed tree, with decoded duplicate object keys rejected |

Nested numbers use signed i64, unsigned u64 or an exact decimal. The caller
chooses any more specific top-level interpretation. Run
`blood --frozen test graph/codec_scalar_tests.blood` for native bodies,
formatting, bounds, old fragments and logical archive compatibility.

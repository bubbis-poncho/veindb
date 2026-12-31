# VeinDB 0.4.0 alpha

Existing word queries keep their meaning and gain a small cache for repeated single-term lookups. The optional [native search API](LEXICAL.md) adds all-word matching, exclusions, exact token phrases, field weights, Unicode analysis and excerpt offsets. An eligible result can win even when higher-scoring documents fail the filter.

Use [operation 41](../bindings/WORKFLOWS.md#lexical-search) from an idle writer in C, C++, Python, Go or Rust. The projection follows committed main. Use the existing branch and history APIs for other views. Blood applications can also use [the standalone library](../lexical/DEMO.md) without a database.

## Install or upgrade

Download both [Linux x86-64 packages and SHA256SUMS](https://github.com/bubbis-poncho/veindb/releases/tag/v0.4.0) into one directory. The native archive includes the pilot, library, C and C++ headers, licenses, compiler version and source revision. The Python wheel bundles the same library.

```sh
sha256sum -c SHA256SUMS
tar -xzf veindb-0.4.0-linux-x86_64.tar.gz
./veindb-0.4.0-linux-x86_64/vein-pilot demo "$(mktemp -d)/demo"
python3 -m pip install --no-index ./veindb-0.4.0-py3-none-linux_x86_64.whl
```

Source builds use [Blood 0.0.28](BLOOD-0.0.28.md). The KV lock and `vein/4` layout are unchanged from 0.3.0. No search migration is required. Update the bindings and native library together to use operation 41. Preserve backups and matching binaries. Keep one process per store on trusted local storage. Rebuild older `vein/2`, `vein/3` and SST v3 stores and projections from source in fresh directories.

## Direct word searches

The [qualified engine](https://github.com/bubbis-poncho/veindb/commit/4b538331b0c950be011bfeffcaa7dd203ed8aba1) and 0.3.0 ran three alternating pairs per size with fresh stores. The synthetic query requests ten results for a word in every document. All ordered hits and scores matched. Times are medians, in milliseconds. Peak memory is the search process's high-water RSS.

| Documents | Version | First after open | Repeated | Peak MiB |
|---:|---|---:|---:|---:|
| 100,000 | 0.3.0 | 32.29 | 20.65 | 25.83 |
| 100,000 | 0.4.0 candidate | 9.85 | 1.54 | 5.46 |
| 1,000,000 | 0.3.0 | 393.23 | 375.59 | 199.16 |
| 1,000,000 | 0.4.0 candidate | 88.39 | 9.08 | 27.41 |

Repeated queries favor caching. A unique word at one million documents took 1.11 ms on first lookup, up from 1.05 ms. Median ingestion through maintenance took 6.34 seconds versus 6.31 seconds. The shared Linux 7.0.0-31-generic runner used an AMD Ryzen 9 5900X, release builds of Blood 0.0.28 and the same KV lock. Each search used a fresh process. Filesystem caches were uncontrolled. See the [fixture, measurement protocol and limits](WAVE-10.md#reproduce).

## When to build a projection

On 100,000 synthetic documents, the first filtered all-word request took 280 ms and built about 100 MiB of logical index data. An application loop widening a word search and checking rows took 52 ms on its first call. With reuse, the median of three p95 measurements was 0.63 ms for the projection and 48.45 ms for the loop. Both paths loaded the winning rows. Logical data size excludes allocator overhead and temporary storage.

Use direct lookups for occasional searches. Reuse a projection when its features and repeated latency justify the build cost. Keep phrase matching and boosts opt-in. The [small relevance trial](../lexical/RELEVANCE.md) removed irrelevant hits but also lost a useful paraphrase.

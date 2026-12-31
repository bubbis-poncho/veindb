# Reproduce the VeinDB vector-search investigation

The folder is a research package. Use a VeinDB checkout with commit [c7d6010073e4307986e300bbff0bd5964b039714](https://github.com/bubbis-poncho/veindb/commit/c7d6010073e4307986e300bbff0bd5964b039714) available locally. There are no stores, compiled binaries, preprints or external search engines in the package. The overlays are specific to this revision. The adjacent license files accompany the VeinDB material.

## Read the captured data

Set `LAB` to the absolute path of this extracted folder. Use CPython 3.11+ with assertions enabled. The original host used 3.15.2 on x86-64 Linux. The combined check is `python3 -B "$LAB/verify.py"`. It also compares shared observations across builds. The individual commands below need only the Python standard library and checksum utilities. They work anywhere after setting `LAB`.

```sh
(cd "$LAB" && sha256sum --check SHA256SUMS)
python3 -B "$LAB/replay.py"
python3 -B "$LAB/fused/replay.py"
python3 -B "$LAB/paired/replay.py"
python3 -B "$LAB/sizing/replay.py"
python3 -B "$LAB/paired/compare.py"
```

Read the ten-mode comparison in paired/ first. Its [results](paired/results.txt) put the flat and packed alternatives under the same change to the inner loop. Each replay checks the frozen source digests, process schedule, observations per mode, stable work counts, selected result fields, qualification counts and mode-specific invariants. It regenerates the Python arithmetic probes and the model summary, and checks the width file. Printed time columns are **microseconds for the entire query group**. Ratios divide pooled medians. Additional paired comparisons are in [paired/comparisons.md](paired/comparisons.md). The [model guide](MODEL.md) explains how to rerun the model from Git.

Full ordered result comparisons occurred inside the executable after each timed call. Receipts retain the first query's IDs and scores and **all** qualification counts, plus counters and timing samples. The driver records the peak and pending counts during warmup and rechecks the read and full-score counters during each timed rotation. A receipt replay cannot re-execute the exhaustive comparisons for every query. Use the native rerun below for that. Floating-point environment and Python differences may affect bytewise replay on other hosts.

## Rebuild in a disposable archive

Run from the root of the VeinDB checkout. Prerequisites are Git, tar, Python, the pinned Blood 0.0.28 on PATH and its locked kv dependency available in the ordinary cache. Use the project's normal local job controls. On the original platform, the compilation commands ran under the Blood guard, then the measurement step ran under `heavy`. The single-script form below also works on a standalone machine with the toolchain. Do not send untracked overlays to a remote build service.

```sh
git cat-file -e 'c7d6010073e4307986e300bbff0bd5964b039714^{commit}'
work=$(mktemp -d)
python3 -B "$LAB/paired/study.py" "$work/trial.jsonl" &&
python3 -B "$LAB/paired/replay.py" "$work/trial.jsonl"
```

For the capacity experiment use `$LAB/sizing`. For the first or second experiment use `$LAB` or `$LAB/fused` in place of `$LAB/paired` and a fresh output name. The program refuses to overwrite a receipt. It exports the pinned commit in a temporary directory, copies `batch.blood` to `graph/lab_batch.blood` and substitutes `driver.blood` for the temporary `pilot/main.blood`. It runs `blood --frozen check`, `blood --frozen lint` and `blood --frozen build pilot.main --release -o ./batch-probe`. It generates vectors from the pinned source with `batch_overlap.py`, runs all cases twice in opposite order with a new process and store per case, and cleans the archive. The pilot entry is a research driver. Never install it as the product CLI.

On the shared development platform the equivalent split form keeps build and measurement admission separate. Set `trial` to a fresh temporary directory and use a new `work` as above. The temporary directory contains only exported and generated files. Remove it after verification.

```sh
trial=$(mktemp -d)
export PYTHONPATH="$LAB/paired"
python3 -B -c 'from study import archive,generate,Path,sys
root=Path(sys.argv[1])
archive(root)
generate(root)' "$trial" &&
compiler=$(blood --version) &&
heavy python3 -B -c 'from study import measure,Path,sys
measure(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])' "$trial" "$work/trial.jsonl" "$compiler" &&
python3 -B "$LAB/paired/replay.py" "$work/trial.jsonl"
```

## What each timing includes

A process commits vertices in batches of up to 256, flushes, builds packed and flat projections separately, constructs queries and builds the reference answer. The full flat reference always runs. Exhaustive packed search also runs outside timing on every case other than the 32-query uniform case and the 16-query high-k sizing case. Before measuring, the driver runs all modes once. It then rotates the starting position so each mode runs first exactly once. The timer wraps retrieval and result construction, including validation, query normalization, heap or sorted-list maintenance, and any source reads. It excludes store creation, index construction, generating the queries, checking answers, writing JSON and process launch. The two build times are recorded separately. Stores are freshly created but queries are warm. Both projections coexist during the experiment. No flush of OS caches, CPU pinning, hardware performance counters or isolation from other jobs was attempted.

The first run used six modes and six measured rounds per process. The second used nine and nine. The main paired study used ten and ten. The sizing follow-up used twelve and twelve on six fixtures. One value per mode per round permits within-round pairing. A row is a whole batch. No percentiles here estimate production tail latency. On the original host the intermediate compiler emitted an advisory for a four-value struct. The paired and sizing versions declare its copy behavior explicitly.

## Modes in the raw receipts

| ID | Name | Operation |
|---:|---|---|
| 0 | current | Repeat shipped `.BoundedExact` on packed storage. |
| 1 | row | Scan by vector with the existing cutoff, decode separately per surviving query. |
| 2 | shared | Same cutoff, one fetch and normalized source per surviving vector. |
| 3 | delayed | Maintain k proven lower bounds per query and defer verification with a 512-pair target. |
| 4 | flat | Repeat shipped `.Exact` on flat storage. |
| 5 | scalar_delay | Apply mode 3 to each query separately, including cloning the input query. |
| 6 | compact | Mode 3 with in-place removal of pending candidates already proven to lose. |
| 7 | scalar_compact | Mode 6 independently on each query, including cloning. |
| 8 | four | Mode 6 with groups of four independent dot products sharing each reconstructed coordinate. Scalar remainder. |
| 9 | flat_four | Four independent dot products sharing full-precision coordinates from flat storage. Scalar remainder. |
| 10 | split4 | Run mode 8 on successive groups of four. Includes query clones and merging answers. |
| 11 | larger | Mode 8 with a 2,048-pair target and flush if more than 1,536 remain after compaction. |

The primary workload uses 384 dimensions, k = 5, seed 400009. Each synthetic case uses 4,096 rows except the 256-row duplicate case. The `near`, `skew`, `overlap` and `uniform` variants use the pinned pilot generator. Other synthetic names use its ordinary clustered formula. The `threshold` case alternates strict and inclusive zero. The `filtered` case shares a list of 512 live IDs plus duplicates and an absent ID. The `wide_k` group sets k = 64. Each `code` case uses the first B of 16 fixed test fragments against 1,023 function fragments, without filters. Three small numerical cases are described in [ACCURACY.md](ACCURACY.md).

Treat source gets as calls to the database, including cache hits. The `scored` column counts full-resolution dot products in these modes. A lookup can serve multiple such products. The packed bound calculation still evaluates every eligible pair. Index sizes are VeinDB estimates. Do not interpret them as process footprint or measured memory bandwidth. The Python [overlap model](MODEL.md) uses a different, mixed-filter schedule and buffers distinct vector slots. The native studies buffer candidate-query pairs. Their figures are intentionally separate.

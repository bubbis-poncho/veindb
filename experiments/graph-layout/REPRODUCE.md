# Reproducing the graph experiments

Start with [the assessment](ASSESSMENT.md). All times in raw files and machine summaries are **nanoseconds**. The report converts units explicitly. The source archive used VeinDB `3a73bc8edd08f0c5936cd62888ca8c1f5eaf6e9a`. The two native builds passed Blood type checking and lint. These overlays include copies of VeinDB code under the accompanying licenses. No RadixGraph or OpenAI code is bundled.

## Replay without a compiler

From the extracted directory on Linux, using Python 3.11 or newer, run the following. The original host used Python 3.15.2.

```bash
set -euo pipefail
sha256sum -c SHA256SUMS
python3 -B analyze.py | cmp - results.json
python3 -B analyze_history.py | cmp - history-results.json
python3 -B watch_model.py | cmp - watch_model.json
python3 -B slots.py | python3 -c 'import json,sys; print(json.load(sys.stdin)["data"] == json.load(open("slots.json"))["data"])'
```

The last line compares the model data, excluding Python version metadata. Expect True. The native source checks, timing array checks and aggregated results are replayable. Comparisons of actual graph rows and order run inside the native processes. The log does not include those rows.

## Fresh native runs

Use an existing, full clone of [VeinDB](https://github.com/bubbis-poncho/veindb) containing the pinned revision and its history, Git, tar, Python and Blood 0.0.28 on PATH. The runner archives the pinned tree into a new temporary directory, uses the pinned package lock and fetches the dependency through Blood. It overlays three files on the disposable archive, builds a release pilot, and uses a new process and database directory for each case. The live working tree is never a build target. The original experiments used the same archived tree for both builds. The standalone history runner builds the base harness first for convenience.

```bash
set -euo pipefail
lab="$PWD"
cd /path/to/veindb
out=$(mktemp -d)
python3 -B "$lab/run.py" "$out/observations.jsonl"
python3 -B "$lab/analyze.py" "$out/observations.jsonl" > "$out/summary.json"
python3 -B "$lab/history.py" "$out/history.jsonl"
python3 -B "$lab/analyze_history.py" "$out/history.jsonl" > "$out/history-summary.json"
echo "$out"
```

## Contents

- `native.jsonl` contains one header and 51 case records. Three fresh rounds use forward, reversed and rotated order. The schedule covers nine endpoint pairs, five hub layouts and three vertex layouts. The header records the native binary digest, source digests, revision, compiler, host and lock. `results.json` is the output of `analyze.py`. A paired ratio uses the median of within-trial reference/candidate ratios in each store. A single reported ratio uses the median of the three store ratios. Combined phase costs sum the two measured phases per revision. They exclude validation, commit and scheduling.
- `main.blood` is the original pilot entry with a new graph-probe command. `lab.blood` generates fixtures. `probe.blood` contains the experimental helpers and checks, including a copy of the projection builder for the directory comparison. The production paths run unmodified alongside the alternatives. Timed pair calls exclude parsing, fixture creation and CSR construction, which is timed separately. The ascending adjacency assumption comes from the ordered edge keys. The timed graph is immutable for each pair run. For hub runs the experimental paths borrow only the immutable base plus owner and label metadata from the comparator. All methods share a writer, caches and warmed scratch. This is a shared-host test with short measurement windows.
- `history.py` extracts files by path and non-merge commit ID from the pinned Git history and emits a second isolated fixture. It maps files to Project and commits to Tech solely to reuse the same compiled query shape. Each case checks native counts against Python set intersection. The 24 queries run in the same order within each of three fresh stores. `history.jsonl` records the generated source digest and sampled paths. `history-results.json` contains the per-query summaries and medians across the sample. Timing ratios use the best existing plan separately for each file pair. The graph is public repository metadata. It has no production query trace or customer data.
- `watch_model.py` and `watch_model.json` cover an independent finite-state check. Candidate contributions consult the final graph for affected hubs. A separate enumerator visits ordered pairs of distinct edges. It uses no database engine.
- `slots.py` and `slots.json` compare logical pointer-slot costs and bisection counts using 65,536 keys. The timed directory experiment uses a different, smaller fixture. Directory memory and edit-list charges are logical estimates, excluding allocator and cache overhead.

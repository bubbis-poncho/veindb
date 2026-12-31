# Reproduce the VeinDB instance-sensitive query study

Use an unmodified full VeinDB checkout at `c50be2e9d8ecb71fecfc33c7586ec17d780cb465` with its parent history. Git archives or shallow source downloads alone lack the commits used to build the fixtures. The study also uses the older `3a73bc8edd08f0c5936cd62888ca8c1f5eaf6e9a` history so that the original 24 pairs stay fixed. All paths below assume the shell starts at the checkout root and `LAB` points to the extracted folder containing this file.

## Replay without building

Use Python 3.11 or later with SQLite, Git and tar. Leave Python assertions enabled. The original host used Python 3.15.2 and SQLite 3.54.1. Adjust the first line for the extracted path.

```sh
LAB="$HOME/Downloads/VeinDB-instance-research.6breS6Ob"
(cd "$LAB" && sha256sum --check SHA256SUMS)
python3 -B "$LAB/replay.py"
```

The replay reconstructs both archived source trees in disposable folders, compares the generated code and dependency digests with the native records, repeats the Python and SQLite model checks, and recomputes [summary.json](summary.json) from [native.jsonl](native.jsonl) and [holdout.jsonl](holdout.jsonl). It does not attempt to reproduce an exact CPU time. The SQL model's generated files go to a temporary directory. Running `sql_model.py` directly would instead rewrite its neighboring files.

## Repeat the native study

Use Linux with the locked Blood 0.0.28 toolchain and the repository's fetched kv dependency. Run with `blood` on PATH. The following commands build only inside temporary Git archives, run type checking and lint there, and create a fresh database directory for each process. Use a new result directory for each experiment. Preserve the original receipts.

```sh
RESULT=$(mktemp -d)
blood pkg fetch
python3 -B "$LAB/study.py" "$RESULT/native.jsonl"
python3 -B "$LAB/holdout.py" "$RESULT/holdout.jsonl"
cp "$LAB/bridge.json" "$RESULT/"
python3 -B "$LAB/summarize.py" "$RESULT" > "$RESULT/summary.json"
```

The original release builds passed frozen check and lint with zero findings. No CI, embedded package release or deployment is part of this research. The JSONL first records include executable and generated source digests, lock, time, compiler and CPU. All samples use wall-clock nanoseconds from `std.perf.now_ns`. Each mode has one untimed warm-up round followed by rotating path order, with fresh stores on three passes. The host was shared and CPU frequency was uncontrolled. No memory, tail latency, durability or concurrent writes were benchmarked.

## What was measured

- [study.py](study.py) assembles the experiment. [cases.blood](cases.blood) adds a pilot-only experiment command, leaving the ordinary entry points reachable. [rows.blood](rows.blood) implements two-hop ID emission and three four-hop controls. The original row executor and shortcuts are compiled into the same program. In the logs `dfs` means the current engine, `joint` means two-hop intersection or four-hop right-side indexing, `probes` caches right-side matches for each reached bridge, and `semi` checks the final endpoint via its preloaded commit set. `*_work` is a plan-specific counter, not a byte cost or a count of all machine operations.
- The two-hop synthetic cases extend a 98-vertex fixture with 96 edges, two endpoints and one ineligible common vertex. Added counts are zero for small and same, 256 for both, 2,048 for reverse and 16,384 each for large, wide and fan. Imports uses the 4,096-file pilot. History uses 262 files, 97 commits and 601 edges. The 24 queries inherited from the earlier study are separate from the additional 69/144 diagnostics. The runner compares columns, ordered row vectors, matched and returned counters. Timed calls have generous limits on both arms. Default admission is tested separately. Two-hop queries have six measured rounds per store, four-hop queries four.
- [holdout.py](holdout.py) adds [adaptive.blood](adaptive.blood), uses 281 files, 121 commits and 649 edges, and compares five strategies in five measured rounds per fresh store. The first 64 path pairs exclude the prior named sample and diagnostic in both directions. The three diagnostics use the earlier file names in both directions and one repeated endpoint. Python computes the expected trail count for each. The native runner compares complete ordered vectors to live MATCH at each timing. The summary first pools all timings per query and strategy, then takes the median of the per-query ratios.
- [group.blood](group.blood) is appended to the disposable relational executor to reuse private helpers. [sql_case.blood](sql_case.blood) and [real.blood](real.blood) compare grouped results to the existing executor and totals to the scalar helper, checking the work limit one unit below actual. The real case uses 173 test-file and 476 other file changes. Synthetic sides have 2,048 rows each except repeat (1,024), null (768) and hot (10,000). The timed SQL arms use equal budgets per case and eight measured rounds per store. The real and hot cases use the default limits. The other synthetic cases raise the row cap to 100,000 for both paths. Hot checks the original TooLarge error separately and times only the successful path.
- [bridge.py](bridge.py) counts on the historical graph, including comparisons, map probes and memory estimates reported separately from adjacency keys. [cycle.py](cycle.py) compares five exact physical alternatives for a projected four-cycle. [verify_cycle.py](verify_cycle.py) independently verifies the SQL joins. [sql_model.py](sql_model.py) compares tuple enumeration and weighted grouping on small ordered datasets and generates the real SQL example. All history fixtures use the public repository, with no customer data.

## Boundaries for implementation

The Blood experiments use lab-only helpers and controlled statement shapes. In particular the four-hop methods receive endpoint IDs from the fixture, assume the bipartite Uses schema, and cap a complete adjacency at fewer than 512 entries. They do not fully validate arbitrary query syntax or implement general memory accounting, continuation pages, skew-resistant cancellation, predicate error visibility or fallback. Timings exclude preparing the statement, creating the database, seeding, flushing and extracting the fixtures. There is no basis to claim full Tornado performance, a general graph speedup or a production-ready optimizer.

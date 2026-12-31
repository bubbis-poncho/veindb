# Reproduce the join assessment

Use a complete local checkout of [VeinDB c10cf22053584157fc57a2fe686d6b544c385743](https://github.com/bubbis-poncho/veindb/commit/c10cf22053584157fc57a2fe686d6b544c385743). Keep this folder outside it. Run from the checkout root. Supply the actual extracted directory as LAB. The first command checks the supplied evidence with Python, Git, gzip and standard Linux tools.

```sh
LAB=/absolute/path/to/VeinDB-join-research
bash "$LAB/replay" audit
```

To rerun the native measurements, use Blood 0.0.28 on PATH with the workspace's locked kv dependency available. Use `blood pkg fetch` if needed. The replay script builds in separate temporary Git archives, creates a fresh database for every case and repeat, removes its scratch source after a successful run and prints where new results were saved. It makes no Git changes. The timing scripts assume Linux and trusted, bounded experimental inputs. Python assertions must be enabled.

```sh
bash "$LAB/replay" native
bash "$LAB/replay" six
```

Each mode is independently runnable from the checkout root. The helper `prepare.py` files replace and augment files in a disposable archive. **Do not run a prepare script directly in a working checkout.** The wrapper applies the appropriate overlay. Site-specific queue policies still apply. The laboratory revision must be present locally. The complete history is needed for the three-witness fixtures.

## Environment

The recorded machine was a shared AMD Ryzen 7 7800X3D, 16 logical CPUs visible, Linux 6.8.0-155-generic x86-64. The run used Blood 0.0.28 de7e0ab5 with store vintage b6a0044a, the pinned lock, a release build, Python 3.15.2 and SQLite 3.54.1. No CPU pinning, cold-cache reset or isolated runner. Other work was active. Fresh timing values and executable hashes can vary. Compare within a build and report the repeat spread.

The archive contains additions and scripts based on VeinDB under the included project licenses. Referenced papers and third-party engines are linked in the assessment. They are unnecessary for replay. The lab installs no service and copies no existing database.

## Four-edge native evidence

- [Implementation](native/lab.blood), [overlay builder](native/prepare.py), [fixture and trial runner](native/run.py), [extra contract tests](native/contracts.blood) and [focused test log](native/focused.log). The tests append to the existing cycle tests in the scratch archive. No private checkout state is required.
- [Raw trials](native/observations.jsonl.gz) start with a platform, executable and source header. Each further line holds one fresh process, its fixture identifiers, input hash, ordered answer hash, exact counts and per-call measurements. Input hashes cover the big-endian vertex/edge counts and tagged source/target triples. Answer hashes cover the sorted big-endian pair stream. Rotation metadata is excluded from both. The generated pilot compares every pair and final length during each query and rejects a mismatch. The report checks rotation, cardinalities and stable counters, including the warmup.
- [Metrics](native/metrics.csv) come from [report.py](native/report.py). The 14 slots are Auto, Expand, Intersect, Group, ProbeB, ProbeD, RowB, RowD, Local, Thin, Words, Touched, Adaptive and Staged. The raw `slot` identifies the method. `plan` identifies the chosen existing engine plan for the first six and is a placeholder for other slots. `paired_wins` counts strict wins against Auto in the same fixture, process and turn. The three final columns are paired medians by process. Warmups are excluded from all time summaries.
- [audit.py](native/audit.py) builds independent Python posting sets, checks every projected answer against SQLite, matches native input and output hashes and recalculates candidate words, closing probes, input bytes and peak logical bytes in all four packed variants across every call. [Audit table](native/audit.csv) includes modeled routing counts. Adaptive routing counts are zero for the short scan at up to 512 targets. They describe the model validated against observed work, as inferred from data and counters.
- [First rotation](native/rotation/metrics.csv) covered 38 cases. It rotated the start position but kept adjacent plans in the same order. The main 40-case run replaced this schedule with balanced predecessors and added two name projections. The audit regenerates both reports from their respective raw observations. For a fresh replication of the earlier protocol, copy its three Python files over the corresponding native files in a separate copy of the kit and run the archived runner with three repetitions. Use its own report, which expects 38 inputs. Do not mix the two runs.

One input adjacency entry, map group or set element is distinct from a machine instruction. The packed model charges 24 bytes per ranked C (ID plus dictionary pair), 16 per A group plus 8 per forward neighbor, 16 per posting list plus 16 per occupied word, 8 per root to order, 16 per possible C word for the two scratch arrays, and 8 more for a reserved touched index in sparse mode. It stages 24 bytes per nonzero output word, or 16 bytes per output pair in Staged. The root vector stays live while a secondary sort runs. `sort_bytes` reports the largest single sort and `peak` accounts for both. The scratch reservation is conservative for sparse rows. The model omits allocator overhead and process memory. Binary search counts as one probe. The prototype adds a poll before delivery, so identical callback invocation counts are outside this result. Construction limits apply before the result callback.

## Independent investigations

[Projection model](projection/PANDA.md) describes the degree scores, switch bound, exact equivalence classes and limitations. [Three-witness study](three/NOTES.md) covers the Python search, the comparison with minimal indexes and the 200-case SQLite suite. The audit reruns both scripts and compares deterministic fields, ignoring clock and environment differences. The original measurements remain in [final.json](three/final.json) and [minimal.json](three/minimal.json). Additional Python timing noise is expected. Read those experiments separately from the native tables.


## Six-edge native evidence

The separate [six-edge implementation](six/extra.blood) uses [an overlay](six/prepare.py) applied on top of the four-edge laboratory archive. [run.py](six/run.py) rebuilds the two current history snapshots, two rare-token variants and six synthetic controls. The input and result fingerprints for the eight common cases must agree with the Python study. Each of three fresh stores per workload executes every mode once for warmup, then 16 measured balanced rounds. The native runner checks the stream against ordered SQLite INTERSECT results and rejects a different tuple, order or count. The first-two-only reference repeats the first predicate in a set intersection, which leaves it unchanged.

The [raw file](six/observations.jsonl) begins with a header. Following lines contain times as [turn, slot, nanoseconds]. [report.py](six/report.py) checks schedule and coverage and generates [the median table](six/metrics.csv). Predicate numbers 0, 1, 2 mean commit, attribute and identifier on the historical cases. For the six fixed slots the digits give driving arm and verification order. For Auto and Pack the two digits give the subquery, followed by verification of the remaining arm. Fuse gives the order of the prebuilt posting indexes and their application. Short keeps the first-arm rank dictionary and changes the application order using forward lengths. The 16 modes use slots 0 through 15 in CSV column order after the case metadata. The composed plans verify the remaining predicate inside the callback. Fixed orders can produce rows immediately. The fused prototype stages occupied result words but lacks production accounting in its inner loop. All calls include rebuilding six input indexes or their equivalents and consuming the entire answer.

The [first attempt](six/first/) has only nine complete measurements at the fixture/process level. Its report requires the full matrix and intentionally rejects the partial run. The updated loop passes references directly within each conditional branch. The first-two-only oracle also changed from a universal extra predicate to repeating the first, reducing untimed SQLite work. Ordered reference fingerprints and first-two counts are checked by [verify.py](verify.py). The interrupted observations do not contribute to any final median.

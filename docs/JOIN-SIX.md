# Finding pairs with three independent witnesses

Wave 26 compares six-edge strategies for a projected **set** query. The code
in [the comparison harness](../scripts/join-six) runs in a temporary archive.
The production API remains the [four-edge cycle](CYCLE.md). Use its ordered
pairs with an additional test for a third shared value. The comparison also
evaluates a specialized intersection under the same budgets.

## Two questions for a code index

A source file and a test file must occur in a common commit, have a common
path attribute, and contain a common identifier-like token appearing in two
through eight files. The path attribute can be a parent directory or any
word in the filename stem after removing the test suffix.

These commands export ordered **native VeinDB** results as JSON lines
from a clean, full checkout with the pinned Blood toolchain. Each
record identifies the engine, plan, pinned data revision, case, source
and test. Use the paths to find candidates for inspection.

```sh
scripts/join-six --native-pairs directory_rare
scripts/join-six --native-pairs stem_word_rare
```

The directory case uses Pack20, composing the token and commit conditions
before the directory check. The stem case uses Pack01, composing commit
and filename conditions before the rare-token check. Each command builds
the same release pilot as qualification in a disposable archive, creates
a fresh store and passes only input edges and the selected mode to the
pilot. Compiler messages go to stderr. The command checks the complete
ordered binary output against SQLite, validates counters and verifies the
file records before emitting any JSON on stdout.

For comparison, these commands export the **offline SQLite reference**
from the pinned Git history without compiling Blood.

```sh
scripts/join-six --pairs directory_rare
scripts/join-six --pairs stem_word_rare
```

The [frozen source](https://github.com/bubbis-poncho/veindb/commit/c10cf22053584157fc57a2fe686d6b544c385743)
has 204 non-test and 115 test files in the Blood corpus.
[The generator](../experiments/packed-joins/three/witnesses.py) reads Git
history without merges or renames and takes tokens of at least six characters
from the current files at that revision. Tokens include words in strings or
comments. A lexical match cannot establish test coverage. Restricting token
frequency changes the predicate. The caller must choose it explicitly.

| Path condition | Commit and path | Add any common token | Add a rare common token |
|---|---:|---:|---:|
| Directory | 4,401 | 4,385 | 784 |
| Stem word | 264 | 264 | 179 |

[The non-code holdout](../scripts/join_holdout.py) uses a deterministic
sample from the public-domain [OurAirports data](https://github.com/davidmegginson/ourairports-data/tree/13cebaa9724c14e46885eaf6892fc8e81e8fde2d).
Find pairs of airport records sharing a runway-end designator, a channel
number and a surface string. The 768 records on each side yield 1,897
matches. This exercises exact value matching on archived data. No
operational interpretation follows from these matches.

## Composing and measuring the query

Let arm numbers 0, 1, 2 represent the three conditions in order. A pair
qualifies exactly when, independently for each arm, the left and right
witness sets intersect. Several possible witnesses produce one pair.
Each answer belongs to exactly one ordered source/target pair. Summing
witness counts would give the wrong cardinality.

For a consumer already holding sorted third-condition lists, one useful
composition is to call `cycle_each` with `.Packed` for two arms and test
the shorter remaining list against the other list for each candidate pair.
The resulting order stays sorted. The cycle's reported count and budget
cover the inner query only. A consumer promising a complete three-condition
count on early stop must finish the final checks before exposing rows.

The [qualification-only Blood extension](../scripts/join-six-engine.blood)
uses a common work budget, result count and callback contract for all
methods. It uses the engine's internal staged cycle functions to include
the final condition in the same budget.

| Slots | Name | Evaluation |
|---|---|---|
| 0–5 | F012, F120, F201, F021, F102, F210 | Drive one arm, deduplicate targets for the current source, test the other two arms in the stated order, then sort and stage survivors. |
| 6–8 | Auto01, Auto12, Auto20 | Run existing Auto over the named arms. Verify the remaining condition with sorted lists. |
| 9–11 | Pack01, Pack12, Pack20 | Compose the standard packed cycle with the same final test. |
| 12–14 | Fuse012, Fuse120, Fuse201 | Rank targets on the first arm, then intersect three posting unions. Stage occupied result words in order. |
| 15 | Short | Rank from arm 0. For each source intersect in ascending forward list length, breaking ties by arm number. |

The fused methods assign one rank per target seen on the first indexed
arm. Every surviving target must occur there even if execution starts
elsewhere. Each new union is masked by its predecessor. Only the first
union can introduce a touched word. Sort these indices, record nonempty
result words and replay bits in ascending rank order. This avoids
materializing the Cartesian product of witnesses.

Every variant reads six labeled relations per call. The trial permits
128 MiB of logical payload and 100 million units of work before delivery.
Input scans, root ordering, candidate and membership operations, planning
comparisons, scratch initialization, touched-word clearing, sorting and
staging are charged. A fixed-size word operation can cover many targets.
Each binary search counts as one probe. The charge model excludes
allocator overhead, collection headers, storage buffers and caller-owned
memory. The separate RSS value is the whole child process high-water mark
across seeding and all modes. It cannot attribute a memory change to a
single mode.

Composed plans release input indexes before constructing the final two
maps. They retain the ordered pairs, or the rank dictionary's ordered IDs
and result words. Later reservations use the remaining budget and the
peak covers both phases. The fixed plans reserve eight bytes each per
seen target and per surviving target in a row before staging 16-byte
pairs. Fused methods reserve the three word vectors, a worst-case touched
list, the planning triples and 24 bytes per occupied output word. Each
method finishes staging before the first result callback. Construction
failures deliver no rows. Cancellation can stop delivery after an
observable prefix.

## Reproduce the comparison

Run from the root with the pinned Blood toolchain and locked dependency.
Measurement requires a clean tracked checkout with complete history and an
unused `six.jsonl` path. Offline validation uses the frozen incidences.

```sh
scripts/join-six --self-test
scripts/join-six
scripts/join-six --verify six.jsonl
```

Use `scripts/join-six --history` to print the numeric history inputs.
The runner regenerates and checks them before recording results.
[The pilot](../scripts/join-six-pilot.blood) checks every ordered pair and
the final count against SQLite's intersection of three projected joins.
Literal enumeration and an independent Python mask model must match the
oracle. Six synthetic controls cover rotating hubs, uniform lists, an
empty arm, duplicate witnesses, dense output and sparse ranks. The
first repetition of the rare-directory, rotating-hub and airport cases
checks exact and insufficient budgets, cancellation and early stop on
each mode outside the timer.

The normal run also exercises both native exports in separate stores,
reusing the measured executable. These calls are untimed. The schema 2
header records the plan, number of pairs, digest of ordered big-endian
64-bit ID pairs, peak logical bytes and work units. Replay requires the
exact counts and digests from SQLite and the same charges as the timed
variants. The receipts and logs omit paths, matched pairs and source text.
Use the matching earlier revision to replay a schema 1 receipt, which
predates these exports.

Each case uses three fresh processes and stores. Each process runs one
warmup per mode followed by 16 balanced rounds. Every mode occupies each
position once and follows every other mode once within measured rounds.
The report gives median microseconds across 48 measured observations.
Timing includes the six index scans, execution, staging, delivery and
comparison against the expected result. The generating scripts, SQLite,
database creation, commit and flush are outside the timer. The verifier
checks the source fingerprint, case metadata, schedule, controls,
cardinalities, inputs, resource limits and counter stability. Raw samples
include the warmups.

A restricted winner on a synthetic input alone cannot justify a new API.
Keep composition as the default engineering recommendation unless an
independent consumer benefits from the specialized method after accounting
for all six inputs, staging and error semantics.

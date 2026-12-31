# Waves 24–26 · Packed projected joins

The [assessment](../experiments/packed-joins/ASSESSMENT.md) connects the
papers and available code to a specific VeinDB query. The [original
plan and promotion criteria](../experiments/packed-joins/ROADMAP.md)
are preserved as proposed. This page records the decisions after testing.
See the [full measurements](../evidence/wave-24-26/RESULTS.md) for all
controls, including losses.

**Choose `plan: .Packed` explicitly in Blood** when the application
needs distinct, ordered endpoint pairs with two common neighbors.
[The cycle guide](CYCLE.md#packed-execution) explains how to set it and
budget a call. A caller that matches every enum variant must cover
`.Packed`. The compiler can remove the cycle code for consumers that
never call it.

## Wave 24 · Correctness and cost

- **24A** froze 40 research cases with ordered SQLite answers and
  witness counts. [The generator](../scripts/join_inputs.py) checks
  literal sets and records degree histograms, rank counts and input
  and answer digests. Seven new cases exercise 511–513 ranks, matched
  degrees with clustered or fragmented postings, and two intersections
  on [1,536 OurAirports records](../scripts/join_holdout.py). We selected
  the airport sample by a digest of each record ID before timing.
- **24B** builds [sparse postings](../graph/cycle_packed_index.blood)
  only for the current committed view. Ordered ranks preserve unsigned
  IDs. Intersecting two unions gives one bit per qualifying endpoint,
  irrespective of the number of witnesses. [The executor](../graph/cycle_packed.blood)
  stages nonempty result words before calling the consumer. It counts
  all qualifying pairs even if the consumer stops at the first one.
- **24C** scans at most eight words in the short path. Above 512
  targets it sorts and visits the touched positions. The release
  comparison keeps both forced orientations, both scan styles,
  per-source controls and the existing five forced plans.
- **24G passed.** The [tests](../graph/cycle_packed_tests.blood)
  include all 256 pairs of two-vertex relations, repeated labels,
  empty intersections, 63–65 and 511–513 ranks, maximum IDs, mutations
  and reopen, malformed input, overflow, exact and insufficient budgets,
  early stop and cancellation. The native harness checks ordered
  callbacks against SQLite on every timed query. It also checks
  reopening under default limits on the largest sparse case and
  exercises explicit disk spill on four cases. No order, count or
  budget discrepancies survived these checks.

The four-edge replay independently computes posting, scratch and output
charges and operations for seven packed variants across 47 cases. It
adds the measured comparator count for the in-place sort. Peak logical
bytes exclude allocator overhead, the storage engine and runtime.
Peak resident memory includes those costs. Each RSS comparison runs in
a fresh child opening the flushed store. OS caches remain intact.

## Wave 25 · Which plan to expose

**25A and 25B.** The comparison counts the extra reads for direction
selection and binary membership. Either orientation must compute the
same complete result. Automatic selection would change the admission
of tight budgets. The tests include a case where Auto's Group plan
fits and Packed exceeds the limit. The current Auto policy stays in
place. The API never retries a failed operation with fresh limits.

**25G passed for the opt-in representation.** The target was at least
2× the current Auto speed on each of three named workloads. The
first and second columns of ratios come from separate release builds
on Poncho. The second build is the combined comparison. Each cell is
the median of 48 paired time ratios. The input snapshots predate
the implementation. The airport workloads were held back from the
original study and are reported separately.

| Workload | First Auto / Packed | Combined Auto / Packed | Combined Auto µs | Combined Packed µs |
|---|---:|---:|---:|---:|
| Full directory history | 3.532× | 3.466× | 619.2 | 178.6 |
| VeinDB file pairs | 3.167× | 3.182× | 2,709.9 | 849.5 |
| Blood kv token pairs | 2.971× | 2.968× | 1,112.0 | 374.5 |
| Airport designator and channel | 1.793× | 1.773× | 2,079.3 | 1,172.1 |
| Airport designator and surface | 3.268× | 3.252× | 3,275.1 | 1,007.9 |

The additional router **missed** its separate target on both builds.
Binary beat the fastest fixed packed plan on fragmented postings by
1.165×, 1.170× and 1.165× across the combined run's three stores.
It lost to the best fixed strategy in every store on both airport
cases. It also took 6.90% longer than public Packed on `opposite`,
above the 5% control limit. See [the repeat and p95 table](../evidence/wave-24-26/RESULTS.md#independent-repeats).
The public plan therefore uses the simpler fixed direction. On 16,385
sparse targets its median was 8,355.7 µs versus 8,346.9 µs for forced
TouchedB and 19,453.0 µs for FullB.
The default-budget run used 213,261 work units and 2,758,848 logical
bytes.

Packed had a paired median advantage over Auto on 46 of the 47 cases
in both campaigns. For `vein_files` the 10,334
ordered pairs cost 64,336 logical peak bytes with Packed and 480,496
with Auto. The respective median RSS readings were 4,896 and 6,076 KiB.
On `broad_b`, however, the fixed first side is expensive. Packed took
2,812.2 µs versus 2,449.3 µs with Auto. This is a reason to compare
the caller's actual workloads and admission limits.

## Wave 26 · A third witness

**26A.** The [source/test example](JOIN-SIX.md) asks for files with
a common commit, a path property and a rare token. Of 4,401
commit-and-directory pairs in the pinned corpus, 4,385 share some
token and 784 share a token present in two to eight files. With a
filename word in place of directory, 179 of 264 survive the rare-token
condition. Both native exports matched SQLite in order, cardinality,
and digest. Their work and byte charges matched the corresponding
timed executions. Treat the results as review candidates. Inferring
coverage or test relevance would require labels or user feedback.

**26B.** Keep composition for the code consumer. The fastest fixed
fused order beat the best packed composition by 1.024× on rare
directory pairs, using 119,392 versus 115,192 logical bytes. On rare
filename pairs it lost all 48 rounds, took 967.9 versus 877.4 µs and
needed 121,640 versus 74,680 bytes. The entire directory and filename
queries also favored composition. Fusing won on independent airport
data (1.094×) and on synthetic rotating hubs (2.538×). A specific
consumer that benefits consistently enough to justify the extra API
remains unproven. The [specialized implementation](../scripts/join-six-engine.blood)
stays in the comparison harness.

Every plan pays for all six inputs, staging and ordering. The harness
tests exact limits, short limits, cancellation and early consumer
stop for all 16 modes on three cases. SQLite, a literal set calculation
and a Python word model agree on the answers. Six-edge charges are
checked for stability, bound enforcement and the export comparisons.
Only the four-edge packed variants have independent operation and
payload accounting.

## Qualification and replay

**26G.** The [full CI workflow](../.forgejo/workflows/ci.yml) checks
the engine and consumer profiles. Candidate run 192 passed 418 workspace
tests, 25 tests repeated in a standalone lexical package, type checking,
lint, pilot smoke, selective work, capacity and descriptor checks,
C, C++, Python, Go and Rust bindings, three release example builds,
size and feature profiles and LLVM exclusions. The packed helpers are
checked in the minimal and eight feature consumers. The dependency
lock, Fs-only capability, persistent format, C ABI, Auto selection,
spill contract, MATCH and SQL semantics are unchanged. The final gate
requires the same full workflow on the integration revision and
verification of both main branches after merge. The scope is the open
source repository.

During development, private runs 186–189 caught error propagation in
the pilot, private-method visibility and ownership in a test. They
stopped before producing usable timing series. We corrected those
issues and retained the checks. The [first measurements](../evidence/wave-24-26/initial)
come from run 190 at `30b46b6` (four edges) and run 191 at `b9ffac6`
(six edges, before native export). Run 193 measured both at
[5a06622](https://github.com/bubbis-poncho/veindb/commit/5a06622e060964f83303bf654b1e74dd4ca407ef).
Each saved raw file matched the SHA-256 printed by its producing job.
The [comparison workflow](../.forgejo/workflows/joins.yml) emits both
the digest and the compressed stream.

Both campaigns used Blood 0.0.28 de7e0ab5, store vintage b6a0044a,
the pinned lock, a shared AMD Ryzen 9 5900X runner with 22 CPUs visible,
Linux 7.0.0-31 and SQLite 3.40.1. The original study used a different
host. Each campaign includes 36,096 measured four-edge and 8,448
measured six-edge queries. There are 16 modes, three independent stores
per case, a warmup per mode per store, and 16 balanced measured rounds.
Each mode occupies each position once and follows every other mode once
within rounds. The timers include query-local construction and checked
delivery. They exclude fixture creation, commit, flush and SQLite.
These are warm query measurements on a shared machine.

An independent review compared the first and combined campaigns.
The ordered answers, work and logical charges agreed across all
47,328 queries per campaign including warmups, plus 289 reopen checks.
Elapsed time and RSS vary. The four-edge executable hashes were identical.
The second six-edge executable includes the two additional exports.

### Check the saved results

Use a full Git checkout containing the pinned history. Run from the
repository root with Python 3.11 or newer. The first command checks the
archived assessment and proposed roadmap. The report replays both
validators, requires a common measured revision, and records the
strongest controls selected with hindsight.

```sh
set -eu
(cd experiments/packed-joins && sha256sum -c SHA256SUMS)
evidence=evidence/wave-24-26
(cd "$evidence" && sha256sum -c SHA256SUMS)
out=$(mktemp -d)
trap 'rm -r -- "$out"' EXIT
scripts/projected-report > "$out/RESULTS.md"
cmp "$out/RESULTS.md" "$evidence/RESULTS.md"
```

To verify the first runs use each revision's validator. The archived
code needs access to the frozen graph tree via Git.

```sh
set -eu
repo=$(git rev-parse --show-toplevel)
objects=$(git rev-parse --absolute-git-dir)
tmp=$(mktemp -d)
trap 'rm -r -- "$tmp"' EXIT
for item in "30b46b6 join-bench joins" "b9ffac6 join-six six"; do
  set -- $item
  out="$tmp/$1"
  mkdir "$out"
  git archive -o "$out/tree.tar" "$1"
  tar -xf "$out/tree.tar" -C "$out"
  (cd "$out" && GIT_DIR="$objects" GIT_WORK_TREE="$out" \
    "scripts/$2" --verify "$repo/evidence/wave-24-26/initial/$3.jsonl")
done
```

For fresh native measurements, start at a clean full checkout with
Blood 0.0.28, the locked dependency and unused `joins.jsonl` and
`six.jsonl` paths. Run `scripts/join-bench`, `scripts/join-six` and
`scripts/projected-report .`. Both runners use disposable databases
and build temporary pilots from tracked source. For the earlier
research-only reproduction, follow the [separate instructions](../experiments/packed-joins/REPRODUCE.md)
with the archived study outside its pinned base checkout.

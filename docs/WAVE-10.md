# Wave 10 assessment and test plan

## Decision

Keep word search as the default. Add explicit query semantics and a reusable Blood library for the applications that need them. The original source review found callers widening a ranked window to recheck every term, combining results from separate indexes, and building excerpts. Those patterns justify offering a native option. They give no estimate of production query frequencies or user satisfaction.

[Tantivy's architecture](https://github.com/quickwit-oss/tantivy/blob/main/ARCHITECTURE.md), [tokenizers](https://docs.rs/tantivy/latest/tantivy/tokenizer/) and [query parser](https://docs.rs/tantivy/latest/tantivy/query/struct.QueryParser.html) informed the design. The initial comparison on short synthetic documents identified common words as the largest opportunity in VeinDB 0.3.0. The comparison used different clients and index layouts. It does not establish a performance ranking between engines.

The design keeps the existing KV pin, transaction boundary and `vein/4` recovery path. Durable text segments would introduce another publication, merge and recovery lifecycle. The new in-memory library remains optional. It has no separate writer, daemon or background synchronization.

## Stages

| Stage | Deliverable | How to check it |
|---|---|---|
| A | [Explicit matching, eligibility, weights and excerpts](LEXICAL.md), plus [five client bindings](../bindings/WORKFLOWS.md#lexical-search) | Compare exact scores and tie order, inspect empty ID sets and denied winners, exercise malformed requests and session conflicts. |
| B | [Paged persistent reads](POSTINGS.md), sparse probes, rare-term intersections, top-k pruning, optional token order and journal refresh | Force the oversized-list path. Check updates, deletions, merge, retention, verification, reopen and restore. Run paired benchmarks. |
| C | [Standalone library and two example adapters](../lexical/DEMO.md) | Run `scripts/lexical-check` in isolation and the [frozen relevance trial](../lexical/RELEVANCE.md). Check that unrelated consumers eliminate the bridge. |

The standalone core and bridge are separate packages. The database owns durable data. Historical, hybrid and vector queries keep their existing behavior.

## Reproduce

Run `scripts/check`, `scripts/abi-check`, `scripts/profile-check`, `scripts/feature-check` and `scripts/modularity-check`. The core check includes the isolated package. Blood 0.0.28 and the root lock apply. The private search workflow runs `scripts/text-bench` on a Linux builder with full Git history. Supply an existing JSONL as its argument to replay verification. Use a fresh checkout for a new run.

The [fixture](../scripts/text-fixture.blood) overlays an identical pilot entry point on 0.3.0 and the candidate. At each of 100K and 1M documents, the three pairs run old/new, new/old and old/new. Each side creates a fresh store, commits batches of 500, flushes, maintains and closes. Each of four query shapes starts a separate process. The first call measures a cold application cache after open. Filesystem caches are uncontrolled. The last 12 of 15 calls measure repeated latency. Each query reports its own Linux VmHWM. Compare ordered hits and scores on every iteration. Use medians of within-pair ratios.

At 100K, target at least 5× faster repeated common-word reads and 10× with a ten-ID allowlist. At both tiers require at least 50% lower search peak RSS on those two cases and at most 10% slower ingestion through maintenance. Report first requests and rare words separately. Repeating one cached term is a favorable workload.

The [adapter comparison](../scripts/text-adapter.blood) runs on the candidate's three 100K stores. It compares a widening any-word loop with an all-word request and a string filter. Both paths hydrate returned rows. The phrase variants compare reanalysis with stored positions on the same eligible documents. Verify the same ordered IDs, then delete a winner and compare the refreshed result against the widening loop. For each policy report the first call including any projection build and nearest-rank p95 of the last 20 of 23 calls. Target at least 2× lower repeated p95 for the conjunction. This comparison measures the combined effect of caching and the new query path.

## Adoption decision

The [12 synthetic relevance cases](../lexical/RELEVANCE.md) show that explicit intent can remove irrelevant hits and also lose useful paraphrases. Keep phrase matching, Unicode analysis and weights opt-in. Before changing an application's defaults, measure permitted queries and judgments, realistic working sets, edit rates and cold starts. The adapters demonstrate how to remove application workarounds. Production adoption needs separate confirmation from each team.

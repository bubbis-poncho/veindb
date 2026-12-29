# VeinDB Showcase Apps

Three standalone native [Blood](https://github.com/anomalyco/blood) applications demonstrating what becomes effortless when SQL, Cypher graphs, BM25 full-text, HNSW vectors, spatial R-trees, copy-on-write branches, bitemporal time travel, and reactive `SUBSCRIBE` live inside one ~2 MiB embedded binary.

All three live as workspace members in root `workspace.blood` (sharing the single locked `kv` dependency, zero extra external packages, while keeping `graph/`'s `caps: [.Fs]` sandbox and `profiles/` binary size gates pure).

## Quick Run (from repo root)

```sh
blood pkg fetch
blood --frozen test examples/agent-brain/brain_tests.blood examples/web-explorer/explorer_tests.blood examples/sbom-radar/radar_tests.blood

# 1. Local AI Agent Memory & Codebase MCP Server
blood --frozen run agent_brain.main -- --demo "$(mktemp -d)/brain"

# 2. Single-Binary Hybrid Web Explorer & Playground (open http://127.0.0.1:8080)
blood --frozen run web_explorer.main -- --db "$(mktemp -d)/atlas" --port 8080

# 3. Supply-Chain CVE Blast-Radius & Patch Time-Machine
blood --frozen run sbom_radar.main -- demo "$(mktemp -d)/sbom"
blood --frozen run sbom_radar.main -- scan "$(mktemp -d)/scan" bindings/rust/Cargo.lock
```

## Build Release Binaries

```sh
blood --frozen build agent_brain.main --release -o examples/agent-brain/agent-brain
blood --frozen build web_explorer.main --release -o examples/web-explorer/web-explorer
blood --frozen build sbom_radar.main --release -o examples/sbom-radar/sbom-radar
```

| App | Directory | Highlighted VeinDB Capabilities |
|---|---|---|
| **Agent Brain (MCP Server)** | [`agent-brain/`](agent-brain/README.md) | Stdio MCP JSON-RPC 2.0 server, 1-query Hybrid SQL (`BM25 + HNSW + Graph`), **CoW Agent Sandbox Branches** (`branch`/`diff`/`merge`), Bitemporal memory audit (`VALID AT ... AS OF`) |
| **Hybrid Web Explorer** | [`web-explorer/`](web-explorer/README.md) | Pure-`std` single-binary HTTP server + dark-mode browser UI, live SQL/Cypher/Hybrid/`EXPLAIN ANALYZE` runner, 2D Spatial R-tree + Interval canvas, live Branch & Diff UI |
| **SBOM CVE Radar** | [`sbom-radar/`](sbom-radar/README.md) | Real `package.lock`/`Cargo.lock`/`go.mod` parser, V2 `walk_into` + Cypher transitive CVE blast radius, Hybrid advisory triage, Bitemporal + V2 Historical SQL breach audit, CoW upgrade branches, Reactive `SUBSCRIBE` team risk budgets |

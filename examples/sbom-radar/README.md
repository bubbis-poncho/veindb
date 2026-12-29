# `sbom-radar` — Supply-Chain CVE Blast-Radius & Patch Time-Machine

A real-world DevSecOps & incident-response CLI in one **~2 MiB** native Blood binary backed by VeinDB.

## The Real Problem It Solves

When a zero-day CVE hits a shared transitive dependency (like `libcrypto@1.4.2`):
1. **Which services depend on it transitively?** — Answered in microseconds via V2 `Projection.walk_into` + Cypher `MATCH`.
2. **Which internet-facing packages match the raw advisory text?** — Answered in one snapshot via **Unified Hybrid SQL** (`BM25 + HNSW + graph_distance`).
3. **What was actually exposed during Tuesday's breach window, even after Wednesday's emergency hotfix?** — Proven via **Bitemporal SQL (`VALID AT ... AS OF`)** + **V2 Historical Relational SQL (`SELECT SUM(risk) AS OF before_hotfix`)**.
4. **Is the emergency upgrade safe before merging?** — Tested inside a **Copy-on-Write VeinDB Branch** (`branch`/`edit_branch`/`diff`/`merge`).
5. **Did any team's live risk budget cross a threshold?** — Streamed incrementally via **`SUBSCRIBE SELECT team, SUM(risk) ... GROUP BY team`** + **Columnar rollups**.

## Run

```sh
cd examples
blood pkg fetch
blood --frozen test sbom-radar/radar_tests.blood

# Run the full end-to-end CVE incident drill
blood --frozen run sbom_radar.main -- demo "$(mktemp -d)/sbom"

# Or scan a real lockfile on disk (package.lock, Cargo.lock, go.mod)
blood --frozen run sbom_radar.main -- scan "$(mktemp -d)/scan" ../bindings/rust/Cargo.lock
```

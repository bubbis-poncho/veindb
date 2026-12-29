# `agent-brain` — Local AI Agent Memory & Codebase MCP Server

Give Claude Code, OpenCode, Cursor, or Antigravity a **local, zero-daemon multi-model brain** in one ~2 MiB Blood binary.

## What It Demonstrates

1. **1-Query Hybrid Recall (`hybrid_recall`):** Combines BM25 keyword search + HNSW vector similarity + 2-hop graph distance from a root architectural topic in a single consistent MVCC snapshot (`vein.HybridSql`).
2. **CoW Agent Sandbox Branches (`branch_sandbox`):** Agents open a copy-on-write VeinDB branch from a named snapshot, commit speculative notes/refactors, inspect the exact `db.diff(...)`, and either `merge` or `drop_reference` cleanly without polluting `main`.
3. **Bitemporal Recall (`recall_at`):** Queries `VALID AT ? USING (valid_from, valid_to) AS OF <snapshot>` so agents can distinguish what they believed earlier from newly revised facts.
4. **Stdio MCP JSON-RPC 2.0:** Plugs straight into any MCP client over newline-delimited stdin/stdout.

## Run

```sh
cd examples
blood pkg fetch
blood --frozen test agent-brain/brain_tests.blood
blood --frozen run agent_brain.main -- --demo "$(mktemp -d)/brain"
```

## Plug Into an MCP Client

Build the native release binary:
```sh
cd examples
blood --frozen build agent_brain.main --release -o agent-brain/agent-brain
```

Then register in your MCP config (`claude_desktop_config.json`, OpenCode, Cursor, etc.):
```json
{
  "mcpServers": {
    "veindb-brain": {
      "command": "/path/to/veindb/examples/agent-brain/agent-brain",
      "args": ["--stdio", "/tmp/my-agent-brain"]
    }
  }
}
```

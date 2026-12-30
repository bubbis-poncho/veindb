# `agent-brain` — Local AI Agent Memory & Codebase MCP Server

Give Claude Code, OpenCode, Cursor, or Antigravity a **local, zero-daemon multi-model brain** in one ~2 MiB Blood binary.

## What It Demonstrates

1. **1-Query Hybrid Recall (`hybrid_recall`):** Combines BM25 keyword search + HNSW vector similarity + 2-hop graph distance from a root architectural topic in a single consistent MVCC snapshot (`vein.HybridSql`).
2. **Sandbox branches** let agents fork a named snapshot, stage a memory and relationship, search the proposed state, inspect the diff, and merge or discard. The one-call `branch_sandbox` workflow is also available.
3. **Bitemporal Recall (`recall_at`):** Queries `VALID AT ? USING (valid_from, valid_to) AS OF <snapshot>` so agents can distinguish what they believed earlier from newly revised facts.
4. **Stdio MCP JSON-RPC 2.0:** Plugs straight into any MCP client over newline-delimited stdin/stdout.

## Run

```sh
cd examples
blood pkg fetch
blood --frozen test agent-brain/brain_tests.blood
blood --frozen run agent_brain.main -- --demo "$(mktemp -d)/brain"
```

## Search before merging

The demo previews a memory about adjacency before publishing it. In stdio mode,
send each JSON-RPC request on a separate line. The first call forks
`v1_beliefs` and returns the staged vertex and its `About` edge. The next
two calls compare hybrid search on that branch with main. Only the branch
should return the new memory. The final request discards it. Set `merge`
to `true` to publish the change instead. Competing edits return a comparison
and leave the branch open.

```jsonl
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"branch_stage","arguments":{"branch":"draft","id":201,"name":"recovery-note","body":"Verify the journal checkpoint"}}}
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"hybrid_recall","arguments":{"query":"checkpoint","branch":"draft"}}}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"hybrid_recall","arguments":{"query":"checkpoint"}}}
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"branch_finish","arguments":{"branch":"draft","merge":false}}}
```

Branch recall uses exact vectors in the detached view. Main uses the stored
packed index. This example uses fixed four-dimensional vectors. Applications
provide their own embeddings. Requests are limited to 1 MiB per line.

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

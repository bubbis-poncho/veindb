# `opencode-vein-memory`

A crisp ~100-line reference **OpenCode** plugin powered directly by [`@veindb/bun`](../../bindings/bun/README.md), demonstrating embedded local agent memory inside a Bun process with zero external servers or sidecar databases.

## What It Demonstrates

Inside one local `.opencode/vein-memory` directory:

- **Versioned Agent Memory (`remember` / `recall`, ops 33–34)**: records project decisions with provenance (`source`), supports corrections via `supersedes`, preserves historical `revision` recall, persists `long_term: true` compaction summaries, and flags conflicting active claims with `[DISPUTED]`.
- **Native BM25 Lexical Search (`lexicalSearch`, op 41)**: indexes every note for `Unicode` phrase/term search with exact `Equals` `tag` filters and highlighted UTF-8 snippets.
- **OpenCode Hooks**:
  - `tool.vein_remember` — persist a decision, correction, or fact.
  - `tool.vein_recall` — query both versioned memory and BM25 lexical snippets.
  - `"experimental.session.compacting"` — persist a `long_term` compaction summary and inject recalled decisions into compacted context.
  - `"chat.message"` — enrich system prompt context with matching decisions and `[DISPUTED]` contradiction callouts.

## Run the End-to-End Test

From the VeinDB repository root (after building `./libvein.so`):

```sh
blood --frozen build vein_abi --release --emit cdylib -o ./libvein.so
VEIN_LIB_PATH="$PWD/libvein.so" bun test examples/opencode-vein-memory/
```

## Usage in OpenCode

```ts
import createVeinMemoryPlugin from "./examples/opencode-vein-memory";

export const VeinMemory = async (ctx: { directory: string }) => {
  return createVeinMemoryPlugin({ directory: ctx.directory });
};
```

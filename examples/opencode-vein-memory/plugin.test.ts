import { afterEach, describe, expect, test } from "bun:test";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createVeinMemoryPlugin } from "./index.ts";

const tempDirs: string[] = [];

function makeProjectDir(): string {
  const dir = mkdtempSync(join(tmpdir(), "opencode-vein-"));
  tempDirs.push(dir);
  return dir;
}

afterEach(() => {
  while (tempDirs.length > 0) {
    rmSync(tempDirs.pop()!, { recursive: true, force: true });
  }
});

describe("examples/opencode-vein-memory", () => {
  test("end-to-end remember, supersession, contradiction detection, lexicalSearch & compaction across reopen", () => {
    const projectDir = makeProjectDir();

    let firstMemId = 0;
    let firstRevision = 0;

    {
      using plugin = createVeinMemoryPlugin({ directory: projectDir });

      // 1. Record an initial architecture decision via the OpenCode tool.
      const saved1 = plugin.tool.vein_remember.execute({
        key: "storage-engine",
        body: "Store local session state in embedded VeinDB with BM25 lexical search",
        tag: "architecture",
        source: "adr-001",
      });
      firstMemId = saved1.id;
      firstRevision = saved1.revision;
      expect(saved1.revision).toBeGreaterThan(0);

      // 2. Supersede the decision with a refined long-term decision.
      const saved2 = plugin.tool.vein_remember.execute({
        key: "storage-engine",
        body: "Store local session state in VeinDB v0.6.0 with Packed BoundedExact vectors and BM25",
        tag: "architecture",
        source: "adr-002",
        supersedes: [firstMemId],
        longTerm: true,
      });
      expect(saved2.revision).toBeGreaterThan(firstRevision);

      // 3. Record two contradicting claims for the same key to verify dispute detection.
      plugin.tool.vein_remember.execute({
        key: "retry-policy",
        body: "Use exponential backoff capped at 30 seconds",
        tag: "ops",
        source: "agent-a",
      });
      plugin.tool.vein_remember.execute({
        key: "retry-policy",
        body: "Use fixed 5 second retries with jitter",
        tag: "ops",
        source: "agent-b",
      });

      // 4. Recall via tool with tag filter (exercises both op 34 recall and op 41 lexicalSearch!).
      const recalled = plugin.tool.vein_recall.execute({
        query: "VeinDB BM25",
        tag: "architecture",
      });
      expect(recalled.memories.map((m) => m.id)).toEqual([saved2.id]);
      expect(recalled.memories[0]?.long_term).toBe(true);
      expect(recalled.snippets.length).toBeGreaterThan(0);
      expect(recalled.contextBlock).toContain("Packed BoundedExact");

      // Historical revision still recalls the superseded ADR-001.
      const historical = plugin.tool.vein_recall.execute({
        query: "VeinDB",
        revision: firstRevision,
      });
      expect(historical.memories.map((m) => m.id)).toEqual([firstMemId]);

      // Contradicting claims surface [DISPUTED] in chat.message prompt enrichment.
      const promptOutput = { system: [] as string[] };
      plugin["chat.message"]({ prompt: "retries backoff", tag: "ops" }, promptOutput);
      expect(promptOutput.system.length).toBe(1);
      expect(promptOutput.system[0]).toContain("[DISPUTED]");

      // Compaction hook persists a long-term summary and injects recalled context.
      const compactionOutput = { context: [] as string[] };
      plugin["experimental.session.compacting"](
        {
          topic: "VeinDB migration",
          summary: "Completed VeinDB v0.6.0 Bun FFI binding and verified op 41 lexical search",
        },
        compactionOutput,
      );
      expect(compactionOutput.context.length).toBe(1);
      expect(compactionOutput.context[0]).toContain("op 41 lexical search");
    }

    // 5. Reopen the same project directory and verify persistence + non-colliding IDs.
    {
      using reopened = createVeinMemoryPlugin({ directory: projectDir });
      const afterReopen = reopened.tool.vein_recall.execute({
        query: "op 41 lexical search",
        tag: "compaction",
      });
      expect(afterReopen.memories.length).toBeGreaterThan(0);
      expect(afterReopen.snippets.length).toBeGreaterThan(0);

      const nextSaved = reopened.tool.vein_remember.execute({
        key: "post-reopen",
        body: "Verified persistence across OpenCode restart",
        tag: "ops",
      });
      expect(nextSaved.id).toBeGreaterThan(firstMemId);
    }
  });
});

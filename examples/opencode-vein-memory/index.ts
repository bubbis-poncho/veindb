/**
 * Reference OpenCode plugin: local embedded agent memory backed by @veindb/bun.
 * Combines versioned memory (remember/recall + supersession + contradiction
 * detection) with native BM25 lexical search (op 41: filters + UTF-8 snippets).
 */
import { existsSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { VeinDb, type LexicalHit, type MemoryHit } from "@veindb/bun";

const STREAM_ID = 1;
const MEMORY_ID_BASE = 1_000_000;
const NOTE_ID_BASE = 2_000_000;

export interface PluginContext {
  directory: string;
  dbPath?: string;
  libraryPath?: string;
}

export interface RememberArgs {
  key: string;
  body: string;
  tag?: string;
  source?: string;
  supersedes?: number[];
  longTerm?: boolean;
}

export interface RecallArgs {
  query: string;
  tag?: string;
  limit?: number;
  revision?: number;
}

const LEXICAL_CONFIG = {
  kind: "Note",
  options: {
    fields: [{ name: "key", weight: 2.0 }, { name: "body", weight: 1.0 }],
    analyzer: "Unicode" as const,
    positions: true,
  },
};

function formatContext(memories: MemoryHit[], snippets: LexicalHit[]): string {
  const lines = memories.map((m) => {
    const flag = m.disputed ? " [DISPUTED]" : m.long_term ? " [LONG-TERM]" : "";
    return `- (${m.key}${flag}, src=${m.source}, id=${m.id}): ${m.body}`;
  });
  for (const hit of snippets) {
    if (hit.snippets[0]?.text) lines.push(`- [snippet #${hit.id}]: ${hit.snippets[0].text}`);
  }
  return lines.length > 0 ? `## Recalled Project Memory\n${lines.join("\n")}` : "";
}

export function createVeinMemoryPlugin(ctx: PluginContext) {
  const dbPath = ctx.dbPath ?? join(ctx.directory, ".opencode", "vein-memory");
  mkdirSync(dirname(dbPath), { recursive: true });
  const isNew = !existsSync(dbPath);
  const db = VeinDb.open(dbPath, { create: isNew, libraryPath: ctx.libraryPath });

  let seq = 0;
  if (!isNew) {
    const lastId = db.sql<[number]>("SELECT id FROM Note ORDER BY id DESC LIMIT 1").rows[0]?.[0];
    if (lastId !== undefined) seq = Math.max(0, lastId - NOTE_ID_BASE);
  }
  const nowSec = () => Math.floor(Date.now() / 1000);

  const rememberDecision = (args: RememberArgs) => {
    seq += 1;
    const id = MEMORY_ID_BASE + seq;
    const noteId = NOTE_ID_BASE + seq;
    const revision = db.remember({
      stream: STREAM_ID, id, key: args.key, body: args.body,
      source: args.source ?? "opencode", valid_from: nowSec(),
      supersedes: args.supersedes, long_term: args.longTerm,
    });
    db.batch({
      vertices: [{
        id: noteId, kind: "Note", name: `${args.key}#${seq}`,
        props: { key: args.key, body: args.body, tag: args.tag ?? "decision", memId: id },
      }],
    });
    return { id, noteId, revision };
  };

  const recallContext = (args: RecallArgs) => {
    const limit = args.limit ?? 5;
    const report = db.recall({ stream: STREAM_ID, at: nowSec(), text: args.query, limit, revision: args.revision });
    const snippets = db.lexicalSearch({
      config: LEXICAL_CONFIG,
      query: { text: args.query, limit, snippet_bytes: 120 },
      filters: args.tag ? [{ field: "tag", value: args.tag }] : [],
    });
    return { memories: report.hits, snippets, contextBlock: formatContext(report.hits, snippets) };
  };

  return {
    db,
    tool: {
      vein_remember: { description: "Save a versioned project decision into VeinDB.", execute: rememberDecision },
      vein_recall: { description: "Recall versioned memory + BM25 lexical snippets.", execute: recallContext },
    },
    "experimental.session.compacting": (input: { topic: string; summary?: string }, out: { context: string[] }) => {
      if (input.summary) {
        rememberDecision({ key: `compaction:${input.topic}`, body: input.summary, tag: "compaction", source: "compaction", longTerm: true });
      }
      const { contextBlock } = recallContext({ query: input.topic, limit: 5 });
      if (contextBlock) out.context.push(contextBlock);
    },
    "chat.message": (input: { prompt: string; tag?: string }, out: { system: string[] }) => {
      const { contextBlock } = recallContext({ query: input.prompt, tag: input.tag, limit: 4 });
      if (contextBlock) out.system.push(contextBlock);
    },
    close: () => db.close(),
    [Symbol.dispose]: () => db.close(),
  };
}

export default createVeinMemoryPlugin;

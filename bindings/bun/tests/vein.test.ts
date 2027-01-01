import { afterEach, describe, expect, test } from "bun:test";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import {
  resolveLibraryPath,
  VeinDb,
  VeinError,
  VeinOp,
  VeinStatus,
  VeinStore,
  type VertexInput,
} from "../src/index.ts";

const tempDirs: string[] = [];

function makeStorePath(name = "db"): string {
  const dir = mkdtempSync(join(tmpdir(), "veindb-bun-"));
  tempDirs.push(dir);
  return join(dir, name);
}

afterEach(() => {
  while (tempDirs.length > 0) {
    const dir = tempDirs.pop()!;
    rmSync(dir, { recursive: true, force: true });
  }
});

function noteVertex(
  id: number,
  name: string,
  stamp: number,
  vec: number[],
  author: number,
  body = "blue",
  category = "city",
): VertexInput {
  return {
    id,
    kind: "Note",
    name,
    props: {
      stamp,
      vec,
      author,
      body,
      category,
      valid_from: stamp,
      valid_to: 10,
    },
  };
}

function expectVeinStatus(fn: () => unknown, status: VeinStatus): void {
  try {
    fn();
  } catch (err) {
    expect(err).toBeInstanceOf(VeinError);
    expect((err as VeinError).status).toBe(status);
    return;
  }
  throw new Error(`Expected VeinError with status ${status}`);
}

describe("@veindb/bun ABI v1 & v2 core", () => {
  test("v1 store create, batch, get, query, queryMany", () => {
    const store = new VeinStore(makeStorePath("v1"));
    store.create();
    store.batch({
      vertices: [
        { id: 7, kind: "Item", name: "book", props: { price: 42 } },
        { id: 9, kind: "Item", name: "pen", props: '{"price":12}' },
      ],
    });

    const book = store.get(7);
    expect(book.id).toBe(7);
    expect(book.kind).toBe("Item");
    expect(book.name).toBe("book");
    expect(JSON.parse(book.props)).toEqual({ price: 42 });

    const q = store.query("SELECT name FROM Item WHERE price >= ?", [40]);
    expect(q).toEqual({ columns: ["name"], rows: [["book"]] });

    const many = store.queryMany("SELECT name FROM Item WHERE id = ?", [[7], [9]]);
    expect(many).toEqual([
      { columns: ["name"], rows: [["book"]] },
      { columns: ["name"], rows: [["pen"]] },
    ]);
  });

  test("v2 open, Symbol.dispose, CRUD, transactions, optimistic txns, snapshots & cursors", () => {
    const dbPath = makeStorePath("v2");
    {
      using db = VeinDb.open(dbPath, { create: true, options: { descriptor_budget: 16 } });
      expect(db.isOpen).toBe(true);
      expect(db.storageStats().descriptor_budget).toBe(16);

      db.reserveWrites(65536);

      db.begin();
      db.stage({
        vertices: [
          { id: 1, kind: "User", name: "ada", props: { role: "admin" } },
          { id: 2, kind: "User", name: "grace", props: { role: "eng" } },
          { id: 3, kind: "User", name: "lin", props: { role: "eng" } },
        ],
        edges: [{ src: 1, dst: 2, label: "Mentors", props: { since: 2024 } }],
      });
      // GET reads staged changes before commit.
      expect(db.get(1).name).toBe("ada");
      db.commit();

      // Failed transaction rolls back cleanly.
      expect(() =>
        db.transaction(() => {
          db.stage({ vertices: [{ id: 1, kind: "User", name: "reverted", props: {} }] });
          throw new Error("abort");
        }),
      ).toThrow("abort");
      expect(db.get(1).name).toBe("ada");

      // Snapshot sees committed state even after later writes.
      using snap = db.snapshot();
      db.batch({ vertices: [{ id: 1, kind: "User", name: "ada-v2", props: { role: "lead" } }] });
      expect(snap.sql("SELECT name FROM User WHERE id = ?", [1]).rows).toEqual([["ada"]]);
      expect(db.sql("SELECT name FROM User WHERE id = ?", [1]).rows).toEqual([["ada-v2"]]);

      // Streaming cursor in ascending ID order.
      const streamed = [...db.rows("SELECT id, name FROM User ORDER BY id", [], 2)];
      expect(streamed).toEqual([
        [1, "ada-v2"],
        [2, "grace"],
        [3, "lin"],
      ]);

      // Overlapping optimistic transactions: non-conflicting commits succeed, conflicting commit fails.
      {
        using txA = db.optimistic();
        using txB = db.optimistic();
        expect(txA.get(2).name).toBe("grace");
        txB.stage({ vertices: [{ id: 4, kind: "User", name: "sam", props: {} }] });
        txB.commit();
        expect(txA.get(2).name).toBe("grace");
        txA.commit();
      }
      expect(db.get(4).name).toBe("sam");

      {
        using tx1 = db.optimistic();
        using tx2 = db.optimistic();
        tx1.get(2);
        tx2.stage({ vertices: [{ id: 2, kind: "User", name: "grace-2", props: {} }] });
        tx2.commit();
        tx1.stage({ vertices: [{ id: 2, kind: "User", name: "grace-conflict", props: {} }] });
        expectVeinStatus(() => tx1.commit(), VeinStatus.CONFLICT);
      }

      expect(db.maintain().auto_compact_faults).toBe(0);
    }

    // Reopen persisted store and verify closed handle errors.
    const reopened = VeinDb.open(dbPath);
    expect(reopened.get(4).name).toBe("sam");
    reopened.close();
    expect(reopened.isOpen).toBe(false);
    expectVeinStatus(() => reopened.head(), VeinStatus.INVALID);
  });
});

describe("@veindb/bun lexical search (op 41), vector search (op 40) & hybrid SQL", () => {
  test("VEIN_LEXICAL_SEARCH (op 41): filters, phrases, Unicode UTF-8 snippets, exclude & VEIN_COPY resize", () => {
    using db = VeinDb.open(makeStorePath("lexical"), { create: true });

    const vertices: VertexInput[] = [];
    for (let i = 100; i < 160; i++) {
      vertices.push({
        id: i,
        kind: "Note",
        name: `note-${i}`,
        props: {
          title: i % 2 === 0 ? "Harbor Blue Guide" : "Mountain Trail",
          body: `café blue book edition ${i} with extended description for buffer growth`,
          category: i % 2 === 0 ? "city" : "town",
        },
      });
    }
    db.batch({ vertices });

    const config = {
      kind: "Note",
      options: {
        fields: [
          { name: "title", weight: 2.0 },
          { name: "body", weight: 1.0 },
        ],
        analyzer: "Unicode" as const,
        positions: true,
      },
    };

    // 30 city hits with 128-byte snippets exceed DEFAULT_READ_CAPACITY (4 KiB), exercising VEIN_COPY (op 13).
    const hits = db.lexicalSearch({
      config,
      query: {
        text: "blue book",
        mode: "All",
        phrases: ["blue book"],
        limit: 50,
        snippet_bytes: 128,
      },
      filters: [{ field: "category", value: "city" }],
    });

    expect(hits.length).toBe(30);
    expect(hits.every((h) => h.id % 2 === 0 && h.score > 0)).toBe(true);

    // Verify UTF-8 byte offsets on multibyte "café blue book ...".
    const first = hits[0]!;
    const bodySnippet = first.snippets.find((s) => s.field === "body");
    expect(bodySnippet).toBeDefined();
    const snippetBytes = new TextEncoder().encode(bodySnippet!.text);
    const matchedTokens = bodySnippet!.matches.map((m) =>
      new TextDecoder().decode(snippetBytes.subarray(m.start, m.end)).toLowerCase(),
    );
    expect(matchedTokens).toContain("blue");
    expect(matchedTokens).toContain("book");

    // Exclude & ID restriction.
    expect(
      db.lexicalSearch({
        config,
        query: { text: "blue book", mode: "All", exclude: "café" },
      }),
    ).toEqual([]);
    expect(
      db.lexicalSearch({
        config,
        query: { text: "blue book", ids: [101] },
        filters: [{ field: "category", value: "city" }],
      }),
    ).toEqual([]);

    // Budget enforcement & malformed input error codes.
    expectVeinStatus(
      () => db.lexicalSearch({ config, query: { text: "blue", max_bytes: 1 } }),
      VeinStatus.LIMIT,
    );
    expectVeinStatus(() => db.callRaw(VeinOp.LEXICAL_SEARCH, 0, "{"), VeinStatus.INVALID);
  });

  test("VEIN_VECTOR_SEARCH (op 40) with Packed BoundedExact & appendGroups (op 39)", () => {
    using db = VeinDb.open(makeStorePath("vector"), { create: true });

    const rev = db.appendGroups([
      [noteVertex(1, "", 1, [1, 1], 90)],
      [noteVertex(2, "", 2, [1, 2], 90)],
    ]);
    expect(rev).toBe(3);

    const packedOpts = {
      kind: "Note",
      dimensions: 2,
      vector_field: "vec",
      storage: "Packed" as const,
    };
    const exact = db.vectorSearch({
      options: packedOpts,
      query: { vector: [1, 1], limit: 1 },
      policy: {},
    });
    expect(exact.cached).toBe(false);
    expect(exact.hits[0]?.id).toBe(1);

    const bounded = db.vectorSearch({
      options: packedOpts,
      query: { vector: [1, 1], limit: 1 },
      policy: { mode: "BoundedExact" },
    });
    expect(bounded.cached).toBe(true);
    expect(bounded.hits).toEqual(exact.hits);
    expect(bounded.work.strategy).toBe("BoundedExact");
    expect(bounded.work.source_reads).toBe(1);
    expect(bounded.work.pruned).toBe(1);
  });

  test("CoW branches, Cypher, bitemporal SQL, hybrid search & all 8 live watch modes", () => {
    using db = VeinDb.open(makeStorePath("workflows"), { create: true });
    db.batch({
      vertices: [
        noteVertex(101, "original", 1, [3, 4], 92),
        { id: 90, kind: "Topic", name: "root", props: {} },
        { id: 91, kind: "Author", name: "east", props: {} },
        { id: 92, kind: "Author", name: "west", props: {} },
      ],
      edges: [
        { src: 91, dst: 90, label: "PartOf", props: {} },
        { src: 91, dst: 90, label: "Advisor", props: {} },
      ],
    });

    expect(db.head()).toEqual({ revision: 2, floor: 1 });
    db.nameSnapshot("base");
    db.branch("draft", "base");
    db.editBranch("draft", {
      vertices: [noteVertex(102, "corrected", 2, [1, 0], 92)],
      edges: [{ src: 92, dst: 90, label: "PartOf", props: {} }],
      unlinks: [{ src: 91, dst: 90, label: "PartOf", props: {} }],
    });

    expect(db.diff("draft").batch.vertices[0]?.id).toBe(102);
    expect(db.compare("draft").conflicts).toEqual([]);

    const hybridReq = {
      sql:
        "SELECT d.id, d.name, hybrid_score(d) AS relevance FROM Note d " +
        "JOIN Author a ON d.author = a.id WHERE text_match(d.body, 'blue') " +
        "AND vector_similarity(d.vec, $q) > 0.5 AND graph_distance(a, $root) <= 2 " +
        "ORDER BY relevance DESC LIMIT 5",
      options: { kind: "Note", text_field: "body", vector_field: "vec", dimensions: 2 },
      label: "PartOf",
      text_weight: 0.0,
    };

    // Main has no reachable Author 92 yet; branch "draft" returns 102 then 101.
    expect(db.hybrid({ ...hybridReq, branch: "" }, { q: [1, 0], root: 90 }).rows).toEqual([]);
    const branchHybrid = db.hybrid({ ...hybridReq, branch: "draft" }, { q: [1, 0], root: 90 });
    expect(branchHybrid.rows.map((r) => r.slice(0, 2))).toEqual([
      [102, "corrected"],
      [101, "original"],
    ]);
    expect(db.hybrid({ ...hybridReq, branch: "draft" }, { q: [1, 0], root: 90 }).cached).toBe(true);

    // Unmerged draft is hidden from main lexical search.
    const lexReq = {
      config: { kind: "Note", options: { fields: [{ name: "body" }], positions: true } },
      query: { text: "BLUE", ids: [102], snippet_bytes: 64 },
    };
    expect(db.lexicalSearch(lexReq)).toEqual([]);

    // Open all 8 watch modes before merging the draft.
    using rowsW = db.watch({ mode: "rows", sql: "SELECT name FROM Note WHERE stamp >= ?" }, [2]);
    using rankedW = db.watch({
      mode: "ranked",
      sql: "SELECT name FROM Note ORDER BY stamp DESC LIMIT 1",
    });
    using groupsW = db.watch({
      mode: "groups",
      sql: "SUBSCRIBE SELECT category, SUM(stamp) FROM Note GROUP BY category",
    });
    using joinW = db.watch(
      {
        mode: "join",
        sql:
          "SELECT Author.name, COUNT(*), SUM(Note.stamp) " +
          "FROM Note JOIN Author ON Note.author = Author.id " +
          "WHERE Note.stamp >= ? GROUP BY Author.name",
      },
      [1],
    );
    using countJoinW = db.watch(
      {
        mode: "count_join",
        sql:
          "SELECT COUNT(*) FROM Note JOIN Author ON Note.author = Author.id " +
          "WHERE Note.stamp >= ?",
      },
      [1],
    );
    using trailsW = db.watch(
      {
        mode: "trails",
        sql:
          "MATCH (a:Author)-[:PartOf]->(t:Topic)<-[:Advisor]-(b:Author) " +
          "WHERE a.id = $target AND b.id = 91 RETURN COUNT(*)",
      },
      [92],
    );
    using neighborsW = db.watch({ mode: "neighbors", root: 90, label: "PartOf", incoming: true });
    using vectorsW = db.watch({
      mode: "vectors",
      kind: "Note",
      field: "vec",
      vector: [1, 0],
      limit: 1,
    });

    expect(rowsW.initial).toEqual([]);
    expect(rankedW.initial).toEqual([{ id: 101, row: ["original"] }]);
    expect(joinW.initial).toEqual([{ key: "west", total: { count: 1, sum: 1 } }]);
    expect(countJoinW.initial).toBe(1);
    expect(trailsW.initial).toBe(0);
    expect(neighborsW.initial).toEqual([91]);

    // Merge publishes revision 3.
    expect(db.merge("draft")).toBe(3);

    // Cypher MATCH query sees the newly linked topic.
    const shared = db.cypher(
      "MATCH (a:Author)-[:PartOf]->(t:Topic)<-[:Advisor]-(b:Author) " +
        "WHERE a.id = $target AND b.id = $advisor RETURN t.id AS topic",
      [92, 91],
    );
    expect(shared).toEqual({ columns: ["topic"], rows: [[90]] });

    // Lexical search on main now sees vertex 102.
    expect(db.lexicalSearch(lexReq).map((h) => h.id)).toEqual([102]);

    // Bitemporal SQL & AS_OF.
    expect(db.asOf(101, 2).name).toBe("original");
    const bitemporal = "SELECT id FROM Note ORDER BY id VALID AT ? AS OF REVISION ?";
    expect(db.sql(bitemporal, [2, 2]).rows).toEqual([[101]]);
    expect(db.sql(bitemporal, [2, 3]).rows).toEqual([[101], [102]]);

    // Poll all 8 watches.
    expect(rowsW.poll().delta).toEqual([{ id: 102, before: null, after: ["corrected"] }]);
    const rankedDelta = rankedW.poll(1).delta as Array<{ id: number; new_rank: number | null }>;
    expect(rankedDelta.map((d) => d.id)).toEqual([101, 102]);
    expect(rankedDelta[1]?.new_rank).toBe(0);
    expect(
      (groupsW.poll().delta as Array<{ after: { sum: number; count: number } }>)[0]?.after,
    ).toEqual({ sum: 3, count: 2 });
    expect(joinW.poll(1)).toEqual({
      revision: 3,
      delta: [{ key: "west", before: { count: 1, sum: 1 }, after: { count: 2, sum: 3 } }],
    });
    expect(countJoinW.poll(1)).toEqual({ revision: 3, count: 2 });
    expect(trailsW.poll(1)).toEqual({ revision: 3, count: 1 });
    expect(neighborsW.poll().delta).toEqual({ added: [92], removed: [91] });
    const vecPage = vectorsW.poll();
    expect(vecPage.hits?.[0]?.id).toBe(102);
    expect(vecPage.cosines).toBe(1);

    // Change feed & conflict on competing branch merge.
    expect(db.changes(2, 1)[0]?.batch.vertices[0]?.name).toBe("corrected");
    db.branch("reject", "base");
    db.editBranch("reject", { vertices: [noteVertex(102, "rival", 3, [0, 1], 92)] });
    expectVeinStatus(() => db.merge("reject"), VeinStatus.CONFLICT);
    db.discard("reject");
    db.discard("base");
    db.retainFrom(3);
    expectVeinStatus(() => db.changes(2, 1), VeinStatus.CONFLICT);
  });
});

describe("@veindb/bun agent memory (ops 33–34)", () => {
  test("remember, recall, supersession chains, historical revision & contradiction detection", () => {
    using db = VeinDb.open(makeStorePath("memory"), { create: true });

    const r1 = db.remember({
      stream: 1000,
      id: 1,
      key: "deploy-region",
      body: "Deploy API in us-east-1",
      source: "plan-v1",
      valid_from: 1,
      vector: [1.0, 0.0],
    });
    const r2 = db.remember({
      stream: 1000,
      id: 2,
      key: "deploy-region",
      body: "Deploy API in eu-central-1",
      source: "incident-fix",
      valid_from: 1,
      vector: [0.8, 0.6],
      supersedes: [1],
      long_term: true,
    });

    // Historical recall at r1 still returns original claim.
    const before = db.recall({ stream: 1000, at: 1, text: "Deploy API", revision: r1 });
    expect(before.hits.map((h) => h.id)).toEqual([1]);
    expect(before.hits[0]?.disputed).toBe(false);

    // Current recall at r2 returns superseding claim.
    const after = db.recall({ stream: 1000, at: 1, text: "Deploy API", revision: r2 });
    expect(after.hits.map((h) => h.id)).toEqual([2]);
    expect(after.hits[0]?.source).toBe("incident-fix");
    expect(after.hits[0]?.long_term).toBe(true);

    // Two distinct active claims for the same key mark both as disputed (contradiction detection).
    db.remember({
      stream: 1000,
      id: 3,
      key: "db-engine",
      body: "Use VeinDB embedded",
      source: "agent-a",
      valid_from: 1,
      vector: [0.0, 1.0],
    });
    db.remember({
      stream: 1000,
      id: 4,
      key: "db-engine",
      body: "Use external Postgres",
      source: "agent-b",
      valid_from: 1,
      vector: [0.0, 1.0],
    });

    const conflict = db.recall({ stream: 1000, at: 1, text: "Use" });
    const dbHits = conflict.hits.filter((h) => h.key === "db-engine");
    expect(dbHits.length).toBe(2);
    expect(dbHits.every((h) => h.disputed)).toBe(true);
  });
});

describe("@veindb/bun library resolution & input validation", () => {
  test("resolves explicit path, VEIN_LIB_PATH, and local repo libvein.so; validates u64 & JSON inputs", () => {
    expect(resolveLibraryPath("/custom/libvein.so")).toBe("/custom/libvein.so");

    const savedEnv = process.env.VEIN_LIB_PATH;
    try {
      delete process.env.VEIN_LIB_PATH;
      const autoPath = resolveLibraryPath();
      expect(autoPath.endsWith("libvein.so") || autoPath.endsWith("libvein.dylib")).toBe(true);
    } finally {
      if (savedEnv !== undefined) {
        process.env.VEIN_LIB_PATH = savedEnv;
      }
    }

    using db = VeinDb.open(makeStorePath("validation"), { create: true });
    expect(() => db.get(-1)).toThrow(RangeError);
    expect(() => db.get(1.5)).toThrow(RangeError);
    expect(() => db.get(1n << 64n)).toThrow(RangeError);
    expect(() => db.nameSnapshot("")).toThrow(RangeError);
    expect(() => [...db.rows("SELECT id FROM Note", [], 0)]).toThrow(RangeError);
    expect(() =>
      db.batch({
        vertices: [{ id: 1, kind: "Note", name: "bad", props: { score: Number.NaN } }],
      }),
    ).toThrow(RangeError);

    // BigInt vertex IDs round-trip cleanly.
    db.batch({ vertices: [{ id: 42n, kind: "Note", name: "bigint-ok", props: { ok: true } }] });
    expect(db.get(42n).name).toBe("bigint-ok");
  });
});

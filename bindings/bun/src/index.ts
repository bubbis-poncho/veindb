import {
  callV2,
  checkStatus,
  DEFAULT_READ_CAPACITY,
  encodeJson,
  encodeName,
  encodeUint64Text,
  encodeUtf8,
  loadVeinLibrary,
  readV1Json,
  resolveLibraryPath,
  spanLen,
  spanPtr,
  stringifyJson,
  toUint64,
  type VeinLibrary,
} from "./ffi.ts";
import {
  VeinError,
  VeinOp,
  VeinStatus,
  type BatchInput,
  type BranchCompareResult,
  type BranchDelta,
  type BranchEditOptions,
  type ChangeEvent,
  type DatabaseOptions,
  type EdgeInput,
  type HeadInfo,
  type HybridRequest,
  type HybridResult,
  type LexicalHit,
  type LexicalSearchRequest,
  type MaintainResult,
  type OpenOptions,
  type QueryResult,
  type RecallQuery,
  type RecallReport,
  type RememberInput,
  type StorageStats,
  type Uint64Input,
  type VectorSearchRequest,
  type VectorSearchResult,
  type VertexInput,
  type VertexRecord,
  type WatchPollPage,
  type WatchRequest,
  type WatchSeed,
} from "./types.ts";

export * from "./types.ts";
export { loadVeinLibrary, resolveLibraryPath, type VeinLibrary } from "./ffi.ts";

interface WireVertex {
  id: Uint64Input;
  kind: string;
  name?: string;
  props: string;
}

interface WireEdge {
  src: Uint64Input;
  dst: Uint64Input;
  label: string;
  props: string;
}

interface WireBatch {
  vertices: WireVertex[];
  edges: WireEdge[];
  unlinks: WireEdge[];
}

function normalizeProps(props?: string | Record<string, unknown>): string {
  if (props === undefined) {
    return "{}";
  }
  return typeof props === "string" ? props : stringifyJson(props);
}

function normalizeVertex(v: VertexInput): WireVertex {
  toUint64(v.id);
  const out: WireVertex = {
    id: v.id,
    kind: v.kind,
    props: normalizeProps(v.props),
  };
  if (v.name !== undefined) {
    out.name = v.name;
  }
  return out;
}

function normalizeEdge(e: EdgeInput): WireEdge {
  toUint64(e.src);
  toUint64(e.dst);
  return {
    src: e.src,
    dst: e.dst,
    label: e.label,
    props: normalizeProps(e.props),
  };
}

function normalizeBatch(batch: BatchInput = {}): WireBatch {
  return {
    vertices: (batch.vertices ?? []).map(normalizeVertex),
    edges: (batch.edges ?? []).map(normalizeEdge),
    unlinks: (batch.unlinks ?? []).map(normalizeEdge),
  };
}

/**
 * Stateless ABI v1 store handle plus factory for persistent ABI v2 `VeinDb` sessions.
 */
export class VeinStore {
  readonly path: string;
  private readonly pathBytes: Uint8Array;
  private readonly lib: VeinLibrary;

  constructor(path: string, libraryPath?: string) {
    this.path = path;
    this.pathBytes = encodeUtf8(path);
    this.lib = loadVeinLibrary(libraryPath);
  }

  /** Create a fresh VeinDB store directory (ABI v1). */
  create(): void {
    checkStatus(this.lib.symbols.vein_v1_create(spanPtr(this.pathBytes), spanLen(this.pathBytes)));
  }

  /** Commit one atomic batch via stateless ABI v1. */
  batch(batch: BatchInput): void {
    const payload = encodeJson(normalizeBatch(batch));
    checkStatus(
      this.lib.symbols.vein_v1_batch(
        spanPtr(this.pathBytes),
        spanLen(this.pathBytes),
        spanPtr(payload),
        spanLen(payload),
      ),
    );
  }

  /** Fetch one vertex by unsigned 64-bit ID via ABI v1. */
  get(vertexId: Uint64Input): VertexRecord {
    const id = toUint64(vertexId);
    return readV1Json<VertexRecord>((outPtr, cap) =>
      this.lib.symbols.vein_v1_get(
        spanPtr(this.pathBytes),
        spanLen(this.pathBytes),
        id,
        outPtr,
        cap,
      ),
    );
  }

  /** Run a SQL or Cypher query via ABI v1. */
  query<TRow = unknown[]>(sql: string, args: readonly unknown[] = []): QueryResult<TRow> {
    const sqlBytes = encodeUtf8(sql);
    const argsBytes = encodeJson(args);
    return readV1Json<QueryResult<TRow>>((outPtr, cap) =>
      this.lib.symbols.vein_v1_query(
        spanPtr(this.pathBytes),
        spanLen(this.pathBytes),
        spanPtr(sqlBytes),
        spanLen(sqlBytes),
        spanPtr(argsBytes),
        spanLen(argsBytes),
        outPtr,
        cap,
      ),
    );
  }

  /** Run a prepared single-source SELECT across 1–4,096 argument arrays via ABI v1. */
  queryMany<TRow = unknown[]>(
    sql: string,
    argSets: readonly (readonly unknown[])[],
  ): QueryResult<TRow>[] {
    const sqlBytes = encodeUtf8(sql);
    const argsBytes = encodeJson(argSets);
    const initialCap = Math.max(DEFAULT_READ_CAPACITY, 64 * Math.min(4096, argSets.length));
    return readV1Json<QueryResult<TRow>[]>(
      (outPtr, cap) =>
        this.lib.symbols.vein_v1_query_many(
          spanPtr(this.pathBytes),
          spanLen(this.pathBytes),
          spanPtr(sqlBytes),
          spanLen(sqlBytes),
          spanPtr(argsBytes),
          spanLen(argsBytes),
          outPtr,
          cap,
        ),
      initialCap,
    );
  }

  /** Open a persistent ABI v2 writer session. */
  connect(options?: DatabaseOptions): VeinDb {
    const handle =
      options !== undefined
        ? (() => {
            const optsBytes = encodeJson(options);
            return checkStatus(
              this.lib.symbols.vein_v2_open_with(
                spanPtr(this.pathBytes),
                spanLen(this.pathBytes),
                spanPtr(optsBytes),
                spanLen(optsBytes),
              ),
            );
          })()
        : checkStatus(
            this.lib.symbols.vein_v2_open(spanPtr(this.pathBytes), spanLen(this.pathBytes)),
          );
    return new VeinDb(this.lib, handle);
  }
}

/**
 * Optimistic point-read/write transaction pinned to a `VeinDb` writer session.
 * Uncommitted work rolls back automatically on `Symbol.dispose`.
 */
export class VeinOptimisticTx implements Disposable {
  private readonly owner: VeinDb;
  private token: bigint;

  /** @internal */
  constructor(owner: VeinDb, token: bigint) {
    this.owner = owner;
    this.token = token;
  }

  get isOpen(): boolean {
    return this.token !== 0n && this.owner.isOpen;
  }

  get(vertexId: Uint64Input): VertexRecord {
    const idBytes = encodeUint64Text(vertexId);
    return this.owner.callRaw(VeinOp.TX_GET, this.requireToken(), idBytes) as VertexRecord;
  }

  stage(batch: BatchInput): void {
    const payload = encodeJson(normalizeBatch(batch));
    this.owner.callRaw(VeinOp.TX_STAGE, this.requireToken(), payload);
  }

  commit(): void {
    const tok = this.requireToken();
    try {
      this.owner.callRaw(VeinOp.TX_COMMIT, tok);
      this.token = 0n;
    } catch (err) {
      throw err;
    }
  }

  rollback(): void {
    if (this.token === 0n) {
      return;
    }
    const tok = this.token;
    try {
      if (this.owner.isOpen) {
        this.owner.callRaw(VeinOp.TX_ROLLBACK, tok);
      }
    } finally {
      this.token = 0n;
    }
  }

  [Symbol.dispose](): void {
    if (this.token !== 0n && this.owner.isOpen) {
      try {
        this.rollback();
      } catch {
        this.token = 0n;
      }
    }
  }

  private requireToken(): bigint {
    if (this.token === 0n) {
      throw new VeinError(VeinStatus.INVALID, "optimistic transaction is already finished");
    }
    return this.token;
  }
}

/**
 * Live incremental query watch (`rows`, `ranked`, `groups`, `join`, `count_join`, `trails`, `neighbors`, `vectors`).
 * Releases its native watch slot automatically on `Symbol.dispose`.
 */
export class VeinWatch<TInitial = unknown, TDelta = unknown> implements Disposable {
  private readonly owner: VeinDb;
  private _token: bigint;
  readonly initial: TInitial;
  private _revision: number;

  /** @internal */
  constructor(owner: VeinDb, seed: WatchSeed<TInitial>) {
    this.owner = owner;
    this._token = toUint64(seed.token);
    this.initial = seed.initial;
    this._revision = seed.revision;
  }

  get token(): number {
    return Number(this._token);
  }

  get revision(): number {
    return this._revision;
  }

  get isOpen(): boolean {
    return this._token !== 0n && this.owner.isOpen;
  }

  poll(count: Uint64Input = 64): WatchPollPage<TDelta> {
    const page = this.owner.callRaw(
      VeinOp.POLL,
      this._token,
      encodeUint64Text(count),
    ) as WatchPollPage<TDelta>;
    this._revision = page.revision;
    return page;
  }

  close(): void {
    if (this._token === 0n) {
      return;
    }
    const tok = this._token;
    try {
      if (this.owner.isOpen) {
        this.owner.callRaw(VeinOp.UNWATCH, tok);
      }
    } finally {
      this._token = 0n;
    }
  }

  [Symbol.dispose](): void {
    this.close();
  }
}

/**
 * Persistent ABI v2 session (single writer or detached read-only snapshot).
 * Covers all 41 VeinDB v0.6.0 C ABI operations.
 */
export class VeinDb implements Disposable {
  private readonly lib: VeinLibrary;
  private handle: bigint;
  private cursorGeneration = 0;

  /** @internal */
  constructor(lib: VeinLibrary, handle: bigint) {
    this.lib = lib;
    this.handle = handle;
  }

  /**
   * Open a persistent VeinDB v2 writer session.
   * Set `opts.create = true` to initialize a fresh store directory first.
   */
  static open(path: string, opts?: OpenOptions): VeinDb {
    const store = new VeinStore(path, opts?.libraryPath);
    if (opts?.create) {
      store.create();
    }
    return store.connect(opts?.options);
  }

  /** Create a `VeinStore` handle for stateless ABI v1 operations or deferred connect. */
  static store(path: string, libraryPath?: string): VeinStore {
    return new VeinStore(path, libraryPath);
  }

  get isOpen(): boolean {
    return this.handle !== 0n;
  }

  /** Close the session handle (idempotent). Rolls back any uncommitted staged transaction. */
  close(): void {
    if (this.handle === 0n) {
      return;
    }
    const h = this.handle;
    try {
      callV2(this.lib, h, VeinOp.CLOSE, 0n);
    } finally {
      this.handle = 0n;
    }
  }

  [Symbol.dispose](): void {
    this.close();
  }

  /** Low-level ABI v2 escape hatch (`vein_v2_call` + automatic `VEIN_COPY`). */
  callRaw(
    op: VeinOp | number,
    arg: Uint64Input = 0,
    input?: Uint8Array | string | null,
    args?: Uint8Array | string | null,
  ): unknown {
    const inBytes = typeof input === "string" ? encodeUtf8(input) : input;
    const argBytes = typeof args === "string" ? encodeUtf8(args) : args;
    return callV2(this.lib, this.handle, op, toUint64(arg), inBytes, argBytes);
  }

  // --- Transactions & CRUD ---

  begin(): void {
    this.callRaw(VeinOp.BEGIN);
  }

  stage(batch: BatchInput): void {
    this.callRaw(VeinOp.STAGE, 0, encodeJson(normalizeBatch(batch)));
  }

  commit(): void {
    this.callRaw(VeinOp.COMMIT);
  }

  rollback(): void {
    this.callRaw(VeinOp.ROLLBACK);
  }

  /** Execute `fn` inside `begin()` / `commit()`, rolling back automatically on throw. */
  transaction<T>(fn: (db: this) => T): T {
    this.begin();
    try {
      const result = fn(this);
      this.commit();
      return result;
    } catch (err) {
      try {
        this.rollback();
      } catch {
        // Preserve the original failure from `fn` or `commit`.
      }
      throw err;
    }
  }

  /** Stage and commit one atomic batch on this writer session. */
  batch(batch: BatchInput): void {
    this.transaction(() => {
      this.stage(batch);
    });
  }

  get(vertexId: Uint64Input): VertexRecord {
    return this.callRaw(VeinOp.GET, vertexId) as VertexRecord;
  }

  /** Capture an independent, read-only snapshot handle of committed vertices. */
  snapshot(): VeinDb {
    const snapHandle = this.callRaw(VeinOp.SNAPSHOT) as bigint;
    return new VeinDb(this.lib, snapHandle);
  }

  /** Start an optimistic point-read/write transaction on this shared writer. */
  optimistic(): VeinOptimisticTx {
    const token = this.callRaw(VeinOp.TX_BEGIN) as bigint;
    return new VeinOptimisticTx(this, token);
  }

  /** Reserve `1..8,388,608` WAL bytes on an idle writer before starting transactions. */
  reserveWrites(bytes: Uint64Input): void {
    this.callRaw(VeinOp.RESERVE_WRITES, bytes);
  }

  /** Append 1–1,024 nonempty groups of unnamed vertices to an unindexed store (op 39). */
  appendGroups(groups: readonly (readonly VertexInput[])[]): number {
    const payload = groups.map((group) => group.map(normalizeVertex));
    return this.callRaw(VeinOp.APPEND_GROUPS, 0, encodeJson(payload)) as number;
  }

  // --- SQL, Cypher & Streaming Cursors ---

  query<TRow = unknown[]>(statement: string, args: readonly unknown[] = []): QueryResult<TRow> {
    return this.callRaw(VeinOp.QUERY, 0, statement, encodeJson(args)) as QueryResult<TRow>;
  }

  /** Run a SQL `SELECT` / `EXPLAIN` / bitemporal query (alias for `query`). */
  sql<TRow = unknown[]>(statement: string, args: readonly unknown[] = []): QueryResult<TRow> {
    return this.query<TRow>(statement, args);
  }

  /** Run a Cypher `MATCH ... RETURN ...` query (alias for `query`). */
  cypher<TRow = unknown[]>(statement: string, args: readonly unknown[] = []): QueryResult<TRow> {
    return this.query<TRow>(statement, args);
  }

  /** Stream rows from a single-source SELECT in ascending ID order via cursor ops 10 & 11. */
  *rows<TRow = unknown[]>(
    statement: string,
    args: readonly unknown[] = [],
    pageSize = 256,
  ): Generator<TRow, void, void> {
    if (!Number.isInteger(pageSize) || pageSize < 1 || pageSize > 10_000) {
      throw new RangeError("pageSize must be an integer between 1 and 10000");
    }
    this.callRaw(VeinOp.CURSOR, 0, statement, encodeJson(args));
    const gen = ++this.cursorGeneration;
    while (true) {
      if (this.cursorGeneration !== gen) {
        throw new VeinError(VeinStatus.CONFLICT, "cursor superseded by a newer cursor");
      }
      const page = this.callRaw(VeinOp.NEXT, pageSize) as { rows: TRow[] };
      for (const row of page.rows) {
        yield row;
      }
      if (page.rows.length < pageSize) {
        break;
      }
    }
  }

  // --- Hybrid, Lexical (op 41) & Vector (op 40) Search ---

  /** Execute hybrid SQL combining BM25 text, vector similarity, and graph distance (op 28). */
  hybrid<TRow = unknown[]>(
    request: HybridRequest,
    values: Record<string, unknown>,
  ): HybridResult<TRow> {
    const body = { branch: "", ...request };
    return this.callRaw(
      VeinOp.HYBRID,
      0,
      encodeJson(body),
      encodeJson(values),
    ) as HybridResult<TRow>;
  }

  /** Native BM25 lexical search with phrases, `Equals` filters, and UTF-8 snippet spans (op 41). */
  lexicalSearch(request: LexicalSearchRequest): LexicalHit[] {
    const body = {
      config: request.config,
      query: request.query,
      filters: request.filters ?? [],
    };
    return this.callRaw(VeinOp.LEXICAL_SEARCH, 0, encodeJson(body)) as LexicalHit[];
  }

  /** Exact or packed-bounded vector cosine search (op 40). */
  vectorSearch(request: VectorSearchRequest): VectorSearchResult {
    const body = {
      options: request.options,
      query: request.query,
      policy: request.policy ?? {},
      max_bytes: request.max_bytes ?? 67_108_864,
      max_examined: request.max_examined ?? 1_000_000,
    };
    return this.callRaw(VeinOp.VECTOR_SEARCH, 0, encodeJson(body)) as VectorSearchResult;
  }

  // --- Agent Memory (ops 33–34) ---

  /** Record a versioned, source-attributed agent memory claim (op 33). Returns published revision. */
  remember(memory: RememberInput): number {
    return this.callRaw(VeinOp.REMEMBER, 0, encodeJson(memory)) as number;
  }

  /** Recall active memories with BM25/vector scoring, supersession, and dispute detection (op 34). */
  recall(query: RecallQuery): RecallReport {
    return this.callRaw(VeinOp.RECALL, 0, encodeJson(query)) as RecallReport;
  }

  // --- CoW Branches, Snapshots & History (ops 20–27, 29, 35–36) ---

  head(): HeadInfo {
    return this.callRaw(VeinOp.HEAD) as HeadInfo;
  }

  nameSnapshot(name: string): number {
    return this.callRaw(VeinOp.NAME_SNAPSHOT, 0, encodeName(name)) as number;
  }

  branch(name: string, base: string): number {
    return this.callRaw(VeinOp.BRANCH, 0, encodeName(name), encodeName(base)) as number;
  }

  editBranch(name: string, opts: BranchEditOptions = {}): number {
    const delta = {
      batch: normalizeBatch({
        vertices: opts.vertices,
        edges: opts.edges,
        unlinks: opts.unlinks,
      }),
      deleted: opts.deleted ?? [],
      schema: opts.schema ?? null,
    };
    return this.callRaw(
      VeinOp.EDIT_BRANCH,
      opts.cascade ? 1 : 0,
      encodeName(name),
      encodeJson(delta),
    ) as number;
  }

  diff(name: string): BranchDelta {
    return this.callRaw(VeinOp.DIFF, 0, encodeName(name)) as BranchDelta;
  }

  compare(name: string): BranchCompareResult {
    return this.callRaw(VeinOp.COMPARE, 0, encodeName(name)) as BranchCompareResult;
  }

  merge(name: string): number {
    return this.callRaw(VeinOp.MERGE, 0, encodeName(name)) as number;
  }

  discard(name: string): number {
    return this.callRaw(VeinOp.DISCARD, 0, encodeName(name)) as number;
  }

  changes(after: Uint64Input, count: Uint64Input = 64): ChangeEvent[] {
    return this.callRaw(VeinOp.CHANGES, after, encodeUint64Text(count)) as ChangeEvent[];
  }

  retainFrom(revision: Uint64Input): number {
    return this.callRaw(VeinOp.RETAIN, revision) as number;
  }

  asOf(vertexId: Uint64Input, revision: Uint64Input): VertexRecord {
    return this.callRaw(VeinOp.AS_OF, revision, encodeUint64Text(vertexId)) as VertexRecord;
  }

  // --- Live Reactive Watches (ops 30–32) ---

  /**
   * Open an incremental watch (`rows`, `ranked`, `groups`, `join`, `count_join`, `trails`, `neighbors`, `vectors`).
   * Close the returned `VeinWatch` (or bind with `using`) to release the watch slot.
   */
  watch<TInitial = unknown, TDelta = unknown>(
    request: WatchRequest,
    args: readonly unknown[] = [],
  ): VeinWatch<TInitial, TDelta> {
    const seed = this.callRaw(
      VeinOp.WATCH,
      0,
      encodeJson(request),
      encodeJson(args),
    ) as WatchSeed<TInitial>;
    return new VeinWatch<TInitial, TDelta>(this, seed);
  }

  // --- Storage Stats & Maintenance (ops 37–38) ---

  storageStats(): StorageStats {
    return this.callRaw(VeinOp.STORAGE_STATS) as StorageStats;
  }

  maintain(): MaintainResult {
    return this.callRaw(VeinOp.MAINTAIN) as MaintainResult;
  }
}

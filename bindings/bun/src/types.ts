/**
 * VeinDB C ABI v1/v2 status codes, opcodes, errors, and request/response types.
 * Mirrors `bindings/vein.h` and `bindings/WORKFLOWS.md` for VeinDB v0.6.0.
 */

export enum VeinStatus {
  OK = 1,
  TRAP = 0,
  INVALID = -1,
  EXISTS = -2,
  MISSING_STORE = -3,
  FORMAT = -4,
  NOT_FOUND = -5,
  DUPLICATE = -6,
  MISSING_VERTEX = -7,
  LOCKED = -8,
  CORRUPT = -9,
  COMMIT_UNKNOWN = -10,
  POISONED = -11,
  LIMIT = -12,
  CONFLICT = -13,
  STORAGE = -14,
}

export type VeinStatusName = keyof typeof VeinStatus | "UNKNOWN";

const STATUS_NAMES: Record<number, VeinStatusName> = {
  [VeinStatus.OK]: "OK",
  [VeinStatus.TRAP]: "TRAP",
  [VeinStatus.INVALID]: "INVALID",
  [VeinStatus.EXISTS]: "EXISTS",
  [VeinStatus.MISSING_STORE]: "MISSING_STORE",
  [VeinStatus.FORMAT]: "FORMAT",
  [VeinStatus.NOT_FOUND]: "NOT_FOUND",
  [VeinStatus.DUPLICATE]: "DUPLICATE",
  [VeinStatus.MISSING_VERTEX]: "MISSING_VERTEX",
  [VeinStatus.LOCKED]: "LOCKED",
  [VeinStatus.CORRUPT]: "CORRUPT",
  [VeinStatus.COMMIT_UNKNOWN]: "COMMIT_UNKNOWN",
  [VeinStatus.POISONED]: "POISONED",
  [VeinStatus.LIMIT]: "LIMIT",
  [VeinStatus.CONFLICT]: "CONFLICT",
  [VeinStatus.STORAGE]: "STORAGE",
};

export enum VeinOp {
  CLOSE = 3,
  BEGIN = 4,
  STAGE = 5,
  COMMIT = 6,
  ROLLBACK = 7,
  GET = 8,
  QUERY = 9,
  CURSOR = 10,
  NEXT = 11,
  SNAPSHOT = 12,
  COPY = 13,
  TX_BEGIN = 14,
  TX_GET = 15,
  TX_STAGE = 16,
  TX_COMMIT = 17,
  TX_ROLLBACK = 18,
  RESERVE_WRITES = 19,
  HEAD = 20,
  NAME_SNAPSHOT = 21,
  BRANCH = 22,
  EDIT_BRANCH = 23,
  DIFF = 24,
  COMPARE = 25,
  MERGE = 26,
  DISCARD = 27,
  HYBRID = 28,
  CHANGES = 29,
  WATCH = 30,
  POLL = 31,
  UNWATCH = 32,
  REMEMBER = 33,
  RECALL = 34,
  RETAIN = 35,
  AS_OF = 36,
  STORAGE_STATS = 37,
  MAINTAIN = 38,
  APPEND_GROUPS = 39,
  VECTOR_SEARCH = 40,
  LEXICAL_SEARCH = 41,
}

export class VeinError extends Error {
  readonly status: number;
  readonly code: VeinStatusName;

  constructor(status: number, detail?: string) {
    const code = STATUS_NAMES[status] ?? "UNKNOWN";
    super(detail ? `VeinDB ${code} (${status}): ${detail}` : `VeinDB ${code} (${status})`);
    this.name = "VeinError";
    this.status = status;
    this.code = code;
  }
}

export type Uint64Input = number | bigint;

export interface DatabaseOptions {
  descriptor_budget?: number;
  mapped?: boolean;
  memtable_bytes?: number;
  l0_trigger?: number;
  l1_max_bytes?: number;
  level_ratio?: number;
  target_file_bytes?: number;
  blob_threshold?: number;
  blob_file_max_bytes?: number;
}

export interface OpenOptions {
  /** Create a fresh store directory before opening a v2 writer session. */
  create?: boolean;
  /** Optional explicit path to `libvein.so` / `libvein.dylib`. */
  libraryPath?: string;
  /** Optional VeinDB `DatabaseOptions` passed via `vein_v2_open_with`. */
  options?: DatabaseOptions;
}

export interface VertexInput {
  id: Uint64Input;
  kind: string;
  name?: string;
  /** JSON object string or plain JS object (automatically JSON-encoded). */
  props?: string | Record<string, unknown>;
}

export interface EdgeInput {
  src: Uint64Input;
  dst: Uint64Input;
  label: string;
  /** JSON object string or plain JS object (automatically JSON-encoded). */
  props?: string | Record<string, unknown>;
}

export interface BatchInput {
  vertices?: readonly VertexInput[];
  edges?: readonly EdgeInput[];
  unlinks?: readonly EdgeInput[];
}

export interface VertexRecord {
  id: number;
  kind: string;
  name: string;
  props: string;
}

export interface EdgeRecord {
  src: number;
  dst: number;
  label: string;
  props: string;
}

export interface QueryResult<TRow = unknown[]> {
  columns: string[];
  rows: TRow[];
}

export interface HeadInfo {
  revision: number;
  floor: number;
}

export interface BranchEditOptions {
  vertices?: readonly VertexInput[];
  edges?: readonly EdgeInput[];
  unlinks?: readonly EdgeInput[];
  deleted?: readonly Uint64Input[];
  schema?: unknown | null;
  cascade?: boolean;
}

export interface BranchDelta {
  batch: {
    vertices: VertexRecord[];
    edges: EdgeRecord[];
    unlinks: EdgeRecord[];
  };
  deleted: number[];
  schema: unknown | null;
}

export interface BranchCompareResult {
  named: BranchDelta;
  main: BranchDelta;
  schema_changed: boolean;
  conflicts: unknown[];
}

export interface ChangeEvent {
  revision: number;
  batch: {
    vertices: VertexRecord[];
    edges: EdgeRecord[];
    unlinks: EdgeRecord[];
  };
  deleted?: number[];
  [key: string]: unknown;
}

export interface HybridOptions {
  kind: string;
  text_field: string;
  vector_field: string;
  dimensions: number;
}

export interface HybridRequest {
  sql: string;
  options: HybridOptions;
  label: string;
  branch?: string;
  outgoing?: boolean;
  text_weight?: number;
  max_examined?: number;
  max_bytes?: number;
}

export interface HybridResult<TRow = unknown[]> {
  cached: boolean;
  revision: number;
  candidates: number;
  start: number;
  columns: string[];
  rows: TRow[];
}

export interface LexicalField {
  name: string;
  weight?: number;
}

export interface LexicalIndexOptions {
  fields: readonly LexicalField[];
  analyzer?: "Legacy" | "Unicode";
  positions?: boolean;
  max_docs?: Uint64Input;
  max_bytes?: Uint64Input;
}

export interface LexicalConfig {
  kind: string;
  options: LexicalIndexOptions;
  max_examined?: Uint64Input;
}

export interface LexicalQuery {
  text: string;
  mode?: "Any" | "All";
  phrases?: readonly string[];
  exclude?: string;
  ids?: readonly Uint64Input[];
  limit?: Uint64Input;
  snippet_bytes?: Uint64Input;
  max_postings?: Uint64Input;
  max_candidates?: Uint64Input;
  max_bytes?: Uint64Input;
}

export interface LexicalEqualsFilter {
  field: string;
  value: string;
}

export interface LexicalSearchRequest {
  config: LexicalConfig;
  query: LexicalQuery;
  filters?: readonly LexicalEqualsFilter[];
}

export interface LexicalMatchSpan {
  start: number;
  end: number;
}

export interface LexicalSnippet {
  field: string;
  text: string;
  start: number;
  matches: LexicalMatchSpan[];
}

export interface LexicalHit {
  id: number;
  score: number;
  snippets: LexicalSnippet[];
}

export interface VectorIndexOptions {
  kind: string;
  dimensions: number;
  vector_field: string;
  storage?: "Full" | "Packed";
  [key: string]: unknown;
}

export interface VectorQuery {
  vector: readonly number[];
  limit?: number;
  ef?: number;
  min_cosine?: number;
  ids?: readonly Uint64Input[];
  [key: string]: unknown;
}

export interface VectorPolicy {
  mode?: "Exhaustive" | "BoundedExact" | "Approximate" | string;
  [key: string]: unknown;
}

export interface VectorSearchRequest {
  options: VectorIndexOptions;
  query: VectorQuery;
  policy?: VectorPolicy;
  max_bytes?: Uint64Input;
  max_examined?: Uint64Input;
}

export interface VectorHit {
  id: number;
  cosine?: number;
  score?: number;
  [key: string]: unknown;
}

export interface VectorSearchWork {
  strategy?: string;
  bounded?: number;
  source_reads?: number;
  pruned?: number;
  qualified?: number;
  [key: string]: unknown;
}

export interface VectorSearchResult {
  cached: boolean;
  hits: VectorHit[];
  work: VectorSearchWork;
}

export interface RememberInput {
  stream: Uint64Input;
  id: Uint64Input;
  key: string;
  body: string;
  source: string;
  valid_from: Uint64Input;
  valid_to?: Uint64Input;
  vector?: readonly number[];
  supersedes?: readonly Uint64Input[];
  long_term?: boolean;
  context?: Uint64Input;
}

export interface RecallQuery {
  stream: Uint64Input;
  at: Uint64Input;
  text?: string;
  vector?: readonly number[];
  revision?: Uint64Input;
  context?: Uint64Input;
  text_weight?: number;
  decay?: Uint64Input;
  limit?: number;
  max_examined?: number;
  max_bytes?: number;
}

export interface MemoryHit {
  id: number;
  key: string;
  body: string;
  source: string;
  revision: number;
  valid_from: number;
  valid_to: number;
  long_term: boolean;
  disputed: boolean;
  score: number;
  lexical: number;
  cosine: number;
  [key: string]: unknown;
}

export interface RecallReport {
  revision: number;
  examined: number;
  bytes: number;
  hits: MemoryHit[];
}

export type WatchMode =
  | "rows"
  | "ranked"
  | "groups"
  | "join"
  | "count_join"
  | "trails"
  | "neighbors"
  | "vectors";

export interface WatchBudget {
  max_examined?: number;
  max_buffered_rows?: number;
  max_bytes?: number;
}

export interface SqlWatchRequest extends WatchBudget {
  mode: "rows" | "ranked" | "groups" | "join" | "count_join" | "trails";
  sql: string;
}

export interface NeighborsWatchRequest extends WatchBudget {
  mode: "neighbors";
  root: Uint64Input;
  label: string;
  incoming?: boolean;
}

export interface VectorsWatchRequest extends WatchBudget {
  mode: "vectors";
  kind: string;
  field: string;
  vector: readonly number[];
  ids?: readonly Uint64Input[];
  limit?: number;
  min_cosine?: number;
}

export type WatchRequest = SqlWatchRequest | NeighborsWatchRequest | VectorsWatchRequest;

export interface WatchSeed<TInitial = unknown> {
  token: number;
  revision: number;
  initial: TInitial;
}

export interface WatchPollPage<TDelta = unknown> {
  revision: number;
  delta?: TDelta;
  count?: number;
  hits?: VectorHit[];
  cosines?: number;
}

export interface StorageStats {
  descriptor_budget: number;
  open_descriptors?: number;
  peak_descriptors?: number;
  [key: string]: unknown;
}

export interface MaintainResult {
  auto_compact_faults: number;
  [key: string]: unknown;
}

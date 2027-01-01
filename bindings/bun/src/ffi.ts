import { dlopen, FFIType, ptr, suffix, type Pointer } from "bun:ffi";
import { existsSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { VeinError, VeinOp, VeinStatus, type Uint64Input } from "./types.ts";

export const MAX_OUTPUT_BYTES = 128 * 1024 * 1024;
export const DEFAULT_READ_CAPACITY = 4096;
const MAX_UINT64 = (1n << 64n) - 1n;

const encoder = new TextEncoder();
const decoder = new TextDecoder("utf-8", { fatal: true });

const VEIN_SYMBOLS = {
  vein_v1_version: {
    args: [],
    returns: FFIType.u32,
  },
  vein_v1_create: {
    args: [FFIType.ptr, FFIType.u64],
    returns: FFIType.i64,
  },
  vein_v1_batch: {
    args: [FFIType.ptr, FFIType.u64, FFIType.ptr, FFIType.u64],
    returns: FFIType.i64,
  },
  vein_v1_get: {
    args: [FFIType.ptr, FFIType.u64, FFIType.u64, FFIType.ptr, FFIType.u64],
    returns: FFIType.i64,
  },
  vein_v1_query: {
    args: [
      FFIType.ptr,
      FFIType.u64,
      FFIType.ptr,
      FFIType.u64,
      FFIType.ptr,
      FFIType.u64,
      FFIType.ptr,
      FFIType.u64,
    ],
    returns: FFIType.i64,
  },
  vein_v1_query_many: {
    args: [
      FFIType.ptr,
      FFIType.u64,
      FFIType.ptr,
      FFIType.u64,
      FFIType.ptr,
      FFIType.u64,
      FFIType.ptr,
      FFIType.u64,
    ],
    returns: FFIType.i64,
  },
  vein_v2_open: {
    args: [FFIType.ptr, FFIType.u64],
    returns: FFIType.i64,
  },
  vein_v2_open_with: {
    args: [FFIType.ptr, FFIType.u64, FFIType.ptr, FFIType.u64],
    returns: FFIType.i64,
  },
  vein_v2_call: {
    args: [
      FFIType.u64,
      FFIType.u64,
      FFIType.u64,
      FFIType.ptr,
      FFIType.u64,
      FFIType.ptr,
      FFIType.u64,
      FFIType.ptr,
      FFIType.u64,
    ],
    returns: FFIType.i64,
  },
} as const;

export type VeinLibrary = ReturnType<typeof dlopen<typeof VEIN_SYMBOLS>>;

const libraryCache = new Map<string, VeinLibrary>();

/**
 * Resolve the `libvein` shared library path.
 * Search order:
 * 1. Explicit `libraryPath` argument
 * 2. `VEIN_LIB_PATH` environment variable
 * 3. Package prebuilds (`prebuilds/<platform>-<arch>/libvein.<ext>`, package root)
 * 4. Local repo build (`../../../libvein.<ext>`, `<cwd>/libvein.<ext>`)
 * 5. System linker lookup (`libvein.<ext>`)
 */
export function resolveLibraryPath(libraryPath?: string): string {
  if (libraryPath) {
    return libraryPath;
  }
  const envPath = process.env.VEIN_LIB_PATH;
  if (envPath && envPath.length > 0) {
    return envPath;
  }

  const libName = `libvein.${suffix}`;
  const srcDir = dirname(fileURLToPath(import.meta.url));
  const pkgRoot = resolve(srcDir, "..");
  const repoRoot = resolve(pkgRoot, "..", "..");

  const candidates = [
    resolve(pkgRoot, "prebuilds", `${process.platform}-${process.arch}`, libName),
    resolve(pkgRoot, libName),
    resolve(repoRoot, libName),
    resolve(process.cwd(), libName),
  ];

  for (const candidate of candidates) {
    if (existsSync(candidate)) {
      return candidate;
    }
  }
  return libName;
}

/** Load and verify the VeinDB shared library (cached by resolved path). */
export function loadVeinLibrary(libraryPath?: string): VeinLibrary {
  const target = resolveLibraryPath(libraryPath);
  const cached = libraryCache.get(target);
  if (cached) {
    return cached;
  }

  const lib = dlopen(target, VEIN_SYMBOLS);
  const version = lib.symbols.vein_v1_version();
  if (version !== 1) {
    lib.close();
    throw new VeinError(VeinStatus.FORMAT, `unsupported VeinDB ABI version ${version}`);
  }
  libraryCache.set(target, lib);
  return lib;
}

export function encodeUtf8(value: string): Uint8Array {
  return encoder.encode(value);
}

export function encodeName(value: string): Uint8Array {
  if (typeof value !== "string" || value.length === 0) {
    throw new RangeError("VeinDB reference name must be a nonempty string");
  }
  return encoder.encode(value);
}

export function encodeUint64Text(value: Uint64Input): Uint8Array {
  return encoder.encode(toUint64(value).toString());
}

export function toUint64(value: Uint64Input): bigint {
  if (typeof value === "bigint") {
    if (value < 0n || value > MAX_UINT64) {
      throw new RangeError(`Expected unsigned 64-bit integer, got ${value}`);
    }
    return value;
  }
  if (typeof value === "number" && Number.isInteger(value) && value >= 0 && Number.isSafeInteger(value)) {
    return BigInt(value);
  }
  throw new RangeError(`Expected unsigned 64-bit integer, got ${String(value)}`);
}

const jsonReplacer = (_key: string, value: unknown): unknown => {
  if (typeof value === "number" && !Number.isFinite(value)) {
    throw new RangeError(`VeinDB JSON cannot encode non-finite number: ${value}`);
  }
  if (typeof value === "bigint") {
    return JSON.rawJSON(value.toString());
  }
  return value;
};

export function stringifyJson(value: unknown): string {
  return JSON.stringify(value, jsonReplacer);
}

export function encodeJson(value: unknown): Uint8Array {
  return encoder.encode(stringifyJson(value));
}

export function decodeJson<T>(bytes: Uint8Array): T {
  try {
    return JSON.parse(decoder.decode(bytes)) as T;
  } catch (err) {
    throw new VeinError(
      VeinStatus.CORRUPT,
      err instanceof Error ? err.message : "invalid UTF-8 JSON from VeinDB",
    );
  }
}

export function spanPtr(bytes: Uint8Array | null | undefined): Pointer | null {
  return bytes && bytes.byteLength > 0 ? ptr(bytes) : null;
}

export function spanLen(bytes: Uint8Array | null | undefined): bigint {
  return BigInt(bytes ? bytes.byteLength : 0);
}

export function checkStatus(status: bigint): bigint {
  if (status <= 0n) {
    throw new VeinError(Number(status));
  }
  return status;
}

export function isJsonResultOp(op: number): boolean {
  return (
    op >= VeinOp.HEAD ||
    op === VeinOp.GET ||
    op === VeinOp.QUERY ||
    op === VeinOp.NEXT ||
    op === VeinOp.TX_GET
  );
}

/**
 * Execute a v1 read call with up to 4 capacity-resize attempts (matching `vein.h`).
 */
export function readV1Json<T>(
  invoke: (outPtr: Pointer, capacity: bigint) => bigint,
  initialCapacity = DEFAULT_READ_CAPACITY,
): T {
  let capacity = Math.max(64, initialCapacity);
  for (let attempt = 0; attempt < 4; attempt++) {
    const out = new Uint8Array(capacity);
    const nBig = checkStatus(invoke(ptr(out), BigInt(capacity)));
    if (nBig > BigInt(MAX_OUTPUT_BYTES)) {
      throw new VeinError(VeinStatus.LIMIT, `reply size ${nBig} exceeds 128 MiB limit`);
    }
    const n = Number(nBig);
    if (n <= capacity) {
      return decodeJson<T>(out.subarray(0, n));
    }
    capacity = n;
  }
  throw new VeinError(VeinStatus.CONFLICT, "v1 read exceeded resize attempts");
}

/**
 * Execute a v2 session operation. Automatically performs `VEIN_COPY` (op 13)
 * when a JSON response exceeds the initial output buffer capacity.
 */
export function callV2(
  lib: VeinLibrary,
  handle: bigint,
  op: number,
  arg: bigint,
  input?: Uint8Array | null,
  args?: Uint8Array | null,
  initialCapacity = DEFAULT_READ_CAPACITY,
): unknown {
  if (handle === 0n) {
    throw new VeinError(VeinStatus.INVALID, "session is closed");
  }
  const expectsJson = isJsonResultOp(op);
  const out = expectsJson ? new Uint8Array(initialCapacity) : null;
  const nBig = checkStatus(
    lib.symbols.vein_v2_call(
      handle,
      BigInt(op),
      arg,
      spanPtr(input),
      spanLen(input),
      spanPtr(args),
      spanLen(args),
      spanPtr(out),
      spanLen(out),
    ),
  );

  if (!expectsJson) {
    return nBig;
  }
  if (nBig > BigInt(MAX_OUTPUT_BYTES)) {
    throw new VeinError(VeinStatus.LIMIT, `reply size ${nBig} exceeds 128 MiB limit`);
  }

  const n = Number(nBig);
  if (out && n <= out.byteLength) {
    return decodeJson(out.subarray(0, n));
  }

  const exact = new Uint8Array(n);
  const copied = checkStatus(
    lib.symbols.vein_v2_call(
      handle,
      BigInt(VeinOp.COPY),
      0n,
      null,
      0n,
      null,
      0n,
      ptr(exact),
      BigInt(n),
    ),
  );
  if (copied !== nBig) {
    throw new VeinError(VeinStatus.CONFLICT, `VEIN_COPY size mismatch: ${copied} != ${nBig}`);
  }
  return decodeJson(exact);
}

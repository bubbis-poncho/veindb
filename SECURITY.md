# Security Policy

## Pre-Alpha Trust Boundary

VeinDB is built on pre-alpha [Blood 0.0.27](https://github.com/anomalyco/blood/releases/tag/v0.0.27). New stores use the `vein/4` logical format. The reader rejects `vein/2` and `vein/3` stores because they lack revision-stamped primary records. The underlying `kv` table format changes independently. Preserve older directories and rebuild from source data in a fresh directory.

Please understand the current security boundaries before deploying VeinDB:

- **Trusted local filesystem only:** Each store directory must be exclusively owned by one process on a trusted local filesystem. Do not expose raw database directories over shared network filesystems or untrusted multi-user paths.
- **Integrity vs. authenticity:** VeinDB uses `xxh64` record and archive checksums to detect accidental bit-rot, torn writes, and storage corruption. `xxh64` is **not** a cryptographic MAC and does not protect against adversarial tampering.
- **No encryption at rest yet:** Store files and archives are written in plaintext/compressed binary formats. Use OS-level full-disk or filesystem encryption (LUKS, FileVault, APFS encrypted volumes) when storing sensitive data.
- **Bounded C ABI surface:** `libvein.so` exposes numeric status codes only (no untrusted error strings), enforces explicit payload/op caps, and never exposes raw engine pointers across FFI.
- **Capability sandbox:** The core `vein` Blood package declares `caps: [.Fs]` only—it cannot access the network, spawn subprocesses, or read environment variables.

## Reporting a Vulnerability

If you discover a memory-safety issue (especially in `cabi/session.c` or the C/C++/Python/Go/Rust bindings), a crash/corruption vector on untrusted SQL/Cypher/JSON inputs, or a security bug:

1. **Do not** open a public issue with exploit details before a fix is ready.
2. Report privately via [GitHub Security Advisories](https://github.com/bubbis-poncho/veindb/security/advisories/new) on `bubbis-poncho/veindb`.
3. Include a minimal reproduction (input payload, query, or fault seed) and your Blood toolchain version (`blood --version`).

We aim to acknowledge reports within 72 hours and coordinate a fix before public disclosure.

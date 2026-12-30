# VeinDB — Agent Contributor Guide

VeinDB is an embedded multi-model database written in [Blood](https://github.com/anomalyco/blood) (`0.0.27`). If you are building an application **using** VeinDB, read [skills/veindb/SKILL.md](skills/veindb/SKILL.md) first. If you are modifying VeinDB itself, follow the rules below.

Use the [pinned toolchain](CONTRIBUTING.md#prerequisites) and locked `kv`. Rebuild stores and disk projections from source data in fresh directories. Blood 0.0.25 stores can contain incompatible SST v3 files.

## Workspace Layout

- `graph/` — Core `vein` library package (`caps: [.Fs]`, single locked `kv` dependency).
- `cabi/` — `vein_abi` package compiling to `libvein.so` (`vein_v1_*` + `vein_v2_*` + `cabi/session.c`).
- `bindings/` — C, C++17, Python, Go, and Rust client wrappers and smoke tests.
- `pilot/` — Reference CLI and benchmark runner (`./vein-pilot`).
- `profiles/` — Minimal (`< 2 MiB`), standard (`< 8 MiB`), full (`< 20 MiB`), and 8 single-feature modularity consumers.
- `examples/` — Three standalone Blood apps (`agent-brain`, `web-explorer`, `sbom-radar`) sharing the root workspace (`blood --frozen run <app>.main`).
- `site/` — Zero-build static documentation and landing page.

## Verification Commands

```sh
# Populate locked dependency once
blood pkg fetch

# Focused test loop (fast)
blood --frozen test graph/<module>_tests.blood

# Full core gate: all tests, typecheck, lint, release pilot build, smoke test
scripts/check

# 5-language C ABI gate (C, C++, Python, Go, Rust)
scripts/abi-check

# Size and whole-program DCE gates
scripts/profile-check
scripts/feature-check
scripts/modularity-check

# Run all example tests
blood --frozen test examples/agent-brain/brain_tests.blood examples/web-explorer/explorer_tests.blood examples/sbom-radar/radar_tests.blood
```

## Non-Negotiable Invariants

1. **Embedded & minimal capabilities:** Keep `graph/package.blood` at `caps: [.Fs]` with only the locked `kv` dependency. Never add HTTP servers, networking, or background daemons to `graph/`.
2. **Disposable test directories:** Always use `std.r#test.TempDir` or `mktemp -d`. Never reuse a database directory across tests.
3. **Linear ownership discipline:** `vein.Database`, `vein.Transaction`, and `vein.DiskProjection` are `linear struct`s. Guard error paths with `errdefer ...close_quiet()` and consume handles cleanly on success.
4. **Preserve binary size & modularity:** Optional feature modules must stay unreachable when unused (`scripts/modularity-check` verifies LLVM IR exclusions).
5. **Reproducible measurements:** Record exact toolchain, fixture counts, and hardware conditions before updating any performance numbers in `README.md`, `site/`, or `evidence/`.

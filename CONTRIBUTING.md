# Contributing to VeinDB

Welcome! VeinDB is an experimental embedded multi-model database written in [Blood](https://github.com/anomalyco/blood). Bug reports, benchmarks, example apps, bindings improvements, and core engine PRs are all welcome.

## Prerequisites

- **[Blood `0.0.28`](https://github.com/anomalyco/blood/releases/tag/v0.0.28)** on `PATH`
- **Clang 16+** (for Blood native codegen and C/C++ ABI checks)
- **Python 3**, **Go 1.20+**, and **Rust/Cargo** (only needed if running the full 5-language `scripts/abi-check`)

With Blood's toolchain manager, run `blood toolchain install 0.0.28`. The workspace selects this version automatically. For a manual install, download the matching platform archive and `SHA256SUMS.txt` from the linked release. Verify the archive checksum before extracting it into a fresh directory. Keep the executable, `std-store` and `share` together and add that directory to `PATH`. The [Linux x86-64 CI install](.github/workflows/ci.yml) pins the archive digest.

Run `blood --version` from the repository root and confirm `0.0.28`. Use `blood pkg fetch` to populate the locked dependencies. Rebuild any data from older releases in fresh directories because `kv` now requires SST v4 tables.

## Local Development Loop

```sh
# 1. Populate the locked kv dependency once
blood pkg fetch

# 2. Fast focused tests while editing
blood --frozen test graph/walk_tests.blood

# 3. Full core gate (tests, check, lint, release pilot build, smoke test)
scripts/check

# 4. 5-language C ABI verification (C, C++, Python, Go, Rust)
scripts/abi-check

# 5. Binary size & whole-program dead-code elimination checks
scripts/profile-check
scripts/feature-check
scripts/modularity-check
```

## Engineering Invariants

1. **Keep the core embedded and minimal-capability:** `graph/package.blood` must stay `caps: [.Fs]`. Never add networking, HTTP servers, or process spawning to the core engine.
2. **Preserve linear resource safety:** `Database`, `Transaction`, and `DiskProjection` are `linear struct`s. Error paths must use `errdefer db.close_quiet()`; success paths must consume handles with `close()`.
3. **Preserve modularity & size targets:** Minimal consumer `< 2 MiB`, standard `< 8 MiB`, full `< 20 MiB`. Run `scripts/profile-check` and `scripts/modularity-check` if you add public APIs to `graph/`.
4. **Use disposable directories in tests:** Always use `std.r#test.TempDir` or `mktemp -d`.
5. **Prove fault-tolerance changes deterministically:** Add or extend tests in `graph/failure_*_tests.blood` using `provide { WitnessDisk } { provide { std.sys.SimFs } { ... } }` whenever modifying storage, WAL, or recovery paths.
6. **Honest benchmarks only:** When reporting performance changes, keep baseline numbers and exact measurement conditions (`scripts/v2-trials`).

## Coding Agents

VeinDB ships with both an [AGENTS.md](AGENTS.md) contributor guide and an installable [VeinDB skill](skills/veindb/SKILL.md) so AI coding agents can build apps on VeinDB or contribute cleanly to the engine.

## Licensing

By contributing to VeinDB, you agree that your contributions will be dual-licensed under the [MIT License](LICENSE-MIT) and [Apache License, Version 2.0](LICENSE-APACHE).

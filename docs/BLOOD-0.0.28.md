# VeinDB upgrade to Blood 0.0.28

**The gates below passed locally on 2026-12-30.** Only the toolchain pin and the `kv` lock changed for the upgrade. The same tree also adds [`commit_with`](WRITE-V2.md#deletes-in-a-commit) and [`last_clash`](catalog.md#which-key-was-taken), and the results cover both.

| Input | Revision |
|---|---|
| VeinDB before the upgrade | `befe7c5` |
| [Blood 0.0.28](https://github.com/anomalyco/blood/releases/tag/v0.0.28) and locked `pkg/kv` | `c3b7430d145ebedb7248e0b92a86780d14c8c211` |

## Stores

The compiler upgrade itself needs no rebuild: the lock's content hash for `kv` is the same for 0.0.27 and 0.0.28. The upgrade follows the 0.2.0 release, whose `vein/4` format does. Rebuild `vein/2` and `vein/3` stores in fresh directories from source data.

## Qualification

Linux x86-64, 4 cores, Clang 18.

| Check | Result |
|---|---|
| [Core gate](../evidence/blood-0.0.28/check.log) | 255 tests passed, none skipped or refused, typecheck clean, no lint findings, pilot smoke passed |
| [C ABI](../evidence/blood-0.0.28/abi.log) | C, C++17, Python, Go and Rust passed |
| [Sizes](../evidence/blood-0.0.28/profiles.json) | Minimal 1,645,968 bytes, standard 1,792,080, full 2,212,032. Limits are 2, 8 and 20 MiB |
| [Feature builds](../evidence/blood-0.0.28/features.json) and [LLVM inventory](../evidence/blood-0.0.28/modularity.json) | Passed |
| [Capacity](../evidence/blood-0.0.28/capacity.log) | Passed under the 96 MiB address-space limit. [Descriptor check](../evidence/blood-0.0.28/descriptor.log) passed |
| [Process recovery](../evidence/blood-0.0.28/local.json) | `scripts/v2-trials --proof` passed |
| [Short controls](QUALIFICATION.md) | `scripts/qualify`, `scripts/recovery --smoke` and `scripts/retrieval --smoke` passed. The long runs were not repeated |

[Inputs](../evidence/blood-0.0.28/inputs.sha256) holds the hashes of the tested files. No performance comparison with 0.0.27 was made. The figures in the README are from 0.0.27.

The [scale tools](SCALE.md#compiler-setup) and `scripts/retention` build each historical revision with its own 0.0.27 compiler and lock. Current candidates use 0.0.28. Comparisons include both the compiler and engine changes.

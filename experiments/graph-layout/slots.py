"""Model identifier lookup for VeinDB 3a73bc8. Run python3 -B slots.py > slots.json.

This is an original offline storage and operation-count model, with no timings,
native engine calls, RadixGraph code or third-party packages. Compare with
graph/projection.blood lines 5-21 and 49-63, RadixGraph arXiv:2601.01444v2
section 3, and ForwardStar/RadixGraph 9feba538 src/sort.cpp and src/utils.h.
"""
import json
import platform
import random
from bisect import bisect_left
from statistics import median

N = 65536
SEED = 260101444
DIRECTORY_BITS = (8, 12, 16)


def fixture(name):
    rng = random.Random(SEED)
    values = set()
    while len(values) < N:
        i = len(values)
        if name == "dense":
            key = i
        elif name == "sparse32":
            key = rng.getrandbits(32)
        elif name == "tenant64":
            # 64 consecutive high words, 1,024 random low words per tenant.
            key = ((0xABCDEF00 + (i % 64)) << 32) | rng.getrandbits(32)
        elif name == "separated64":
            # 64 widely separated tenant IDs with random low words.
            key = ((i % 64) << 58) | rng.getrandbits(32)
        else:
            assert name == "sparse64"
            key = rng.getrandbits(64)
        values.add(key)
    ids = sorted(values)
    misses = []
    if ids[-1] - ids[0] + 1 > N:
        while len(misses) < N:
            key = rng.randrange(ids[0], ids[-1]+1)
            if key not in values:
                misses.append(key)
    return ids, misses


def radix(ids, width, max_depth):
    # For a layer consuming bits [i,j), each occupied prefix of length i
    # requires a child array of 2**(j-i) slots. Count actual occupied prefixes
    # on the frozen keys. Optimize over a shared width per level. This gives
    # an optimistic lower bound for full child arrays with this many levels.
    assert ids[-1] < (1 << width)
    occupied = [len({v >> (width-i) for v in ids}) for i in range(width+1)]
    costs = {0: (0, [])}
    choices = []
    for depth in range(1, max_depth+1):
        next_costs = {}
        for j in range(depth, width+1):
            next_costs[j] = min((cost + (occupied[i] << (j-i)), path + [j-i])
                                for i, (cost, path) in costs.items() if i < j)
        choices.append(next_costs[width])
        costs = next_costs
    slots, levels = min(choices)
    pos = 0
    check = 0
    for b in levels:
        check += occupied[pos] * (1 << b)
        pos += b
    assert pos == width and check == slots
    return dict(width=width, max_depth=max_depth, chosen_bits=levels,
                slots=slots, bytes_at_8_per_slot=8*slots,
                bytes_per_id=8*slots/N, relative_to_ids=slots/N)


def stats(v):
    if not v:
        return None
    v.sort()
    return dict(median=median(v), p95=v[(95*len(v)+99)//100-1], max=v[-1],
                mean=round(sum(v)/len(v), 4))


def lookup(ids, misses, bits):
    # An optional dense array of u32 offsets into the existing sorted ID array.
    # A range test before indexing handles absent keys outside [min, max].
    # Remove only the shared high bits so numeric ordering is preserved.
    shift = max(0, (ids[0] ^ ids[-1]).bit_length() - bits)
    mask = (1 << bits) - 1
    offsets = [0] * ((1 << bits)+1)
    for v in ids:
        offsets[((v >> shift) & mask)+1] += 1
    for i in range(1, len(offsets)):
        offsets[i] += offsets[i-1]
    assert offsets[-1] == len(ids)

    def test(keys):
        counts = []
        for v in keys:
            iterations = 0
            if v < N and ids[v] == v:
                result = v
            elif bits and (v < ids[0] or v > ids[-1]):
                result = None
            else:
                index = (v >> shift) & mask
                lo, hi = offsets[index], offsets[index+1]
                while lo < hi:
                    mid = (lo + hi) // 2
                    iterations += 1
                    if ids[mid] < v:
                        lo = mid + 1
                    else:
                        hi = mid
                result = lo if lo < N and ids[lo] == v else None
            pos = bisect_left(ids, v)
            assert result == (pos if pos < N and ids[pos] == v else None)
            counts.append(iterations)
        return stats(counts)

    hits = test(ids)
    absent = test(misses)
    test([0, (1 << 64)-1, ids[0], ids[-1]])
    return dict(bits=bits, extra_bytes=4*len(offsets) if bits else 0,
                max_bucket=max(b-a for a,b in zip(offsets,offsets[1:])),
                hit_bisections=hits, miss_bisections=absent)


def main():
    report = dict(python=platform.python_version(), seed=SEED, n=N, ids_bytes=8*N,
                  csr_offsets_bytes=4*(N+1), notes=[
        "Frozen synthetic IDs only. Logical capacity and bisection loop counts, no elapsed time, memory allocation measurement or throughput.",
        "Prefix DP uses exact data, not the paper's expected occupancy. The external key width is 32 or 64. Full 64-bit support here is hypothetical. The inspected C++ library uses uint32_t.",
        "The first depth cap per dataset uses ceil(log2(width)) as in the constructor. The 12-layer cap is a sensitivity control.",
        "Pointer cost is incremental over VeinDB's existing reverse ID array. Excludes tree headers, locks, allocator, scratch, CSR edge data and construction. No path compression or per-node fanout adaptation.",
        "Bits 0 is VeinDB's existing lookup including the dense fast path. Other widths add a directory above the same bisection. Counts exclude shifts, guards, directory loads, equality tests and all build costs.",
        "Each stored ID is queried once. Misses are seeded absent keys sampled uniformly inside the occupied range, with replacement. Dense has no in-range misses.",
        "Every probe including 0 and u64.MAX is checked against bisect_left. Runtime claims would require a native side-by-side trial on actual query distributions."
    ], data={})
    for name in ("dense", "sparse32", "tenant64", "separated64", "sparse64"):
        ids, misses = fixture(name)
        width = 32 if name in ("dense", "sparse32") else 64
        report["data"][name] = dict(min=ids[0], max=ids[-1], absent_queries=len(misses),
            radix=[radix(ids, width, depth) for depth in ((width-1).bit_length(), 12)],
            directory=[lookup(ids, misses, bits) for bits in (0, *DIRECTORY_BITS)])
    print(json.dumps(report,indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Ablate extra indexes and defer creation of C probe sets until first access."""
import collections
import itertools
import json
import statistics
import time
import witnesses as w

PLANS = w.PLANS[:6] + ["two", "three"]


def run(left, right, plan, stats=None):
    if plan == "two":
        drivers = (0, 1)
    elif plan == "three":
        drivers = (0, 1, 2)
    else:
        order = tuple(map(int, plan))
        drivers = order[:1]
    postings = [collections.defaultdict(list) for _ in w.ARMS]
    for c, row in enumerate(right):
        for i in drivers:
            for v in row[i]:
                postings[i][v].append(c)
    cache = [[None] * len(right) for _ in w.ARMS]
    out = []
    for a, row in enumerate(left):
        if len(drivers) > 1:
            best = float("inf")
            for i in drivers:
                score = 0
                for v in row[i]:
                    score += len(postings[i].get(v, ()))
                    if score >= best:
                        break
                if score < best:
                    best, driver = score, i
                    if not score:
                        break
            order = ((0, 1, 2), (1, 0, 2), (2, 0, 1))[driver]
        i, j, k = order
        candidates = set()
        for v in row[i]:
            candidates.update(postings[i].get(v, ()))
        for c in sorted(candidates):
            s = cache[j][c]
            if s is None:
                cache[j][c] = s = frozenset(right[c][j])
            if s.isdisjoint(row[j]):
                continue
            t = cache[k][c]
            if t is None:
                cache[k][c] = t = frozenset(right[c][k])
            if not t.isdisjoint(row[k]):
                out.append((a, c))
    if stats is not None:
        stats["reverse_entries"] = sum(len(v) for table in postings for v in table.values())
        stats["probe_entries"] = sum(len(v) for arm in cache for v in arm if v is not None)
    return out


def bench(name, left, right):
    expected = w.oracle(left, right)
    counters = {p: {} for p in PLANS}
    ns = {p: [] for p in PLANS}
    for p in PLANS:
        assert run(left, right, p, counters[p]) == expected, (name, p)
    for r in range(2 * len(PLANS)):
        pos = r % len(PLANS)
        for p in PLANS[pos:] + PLANS[:pos]:
            start = time.perf_counter_ns()
            result = run(left, right, p)
            ns[p].append(time.perf_counter_ns() - start)
            assert result == expected, (name, p)
            del result
    return dict(name=name, outputs=len(expected), input_sha256=w.fingerprint([left, right]),
                output_sha256=w.fingerprint(expected), counters=counters, raw_ns=ns,
                median_us={p: round(statistics.median(v) / 1000, 1) for p, v in ns.items()})


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    print(json.dumps(dict(rev=w.REV, rounds=2 * len(PLANS),
                          results=[bench(*args) for args in itertools.chain(w.history(), w.synthetic())]),
                     indent=2))

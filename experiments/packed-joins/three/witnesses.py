#!/usr/bin/env python3
"""A lab comparison for a six-edge set query. Run from a full VeinDB checkout."""
import collections
import hashlib
import itertools
import json
import pathlib
import platform
import random
import re
import sqlite3
import statistics
import subprocess
import time

REV = "c10cf22053584157fc57a2fe686d6b544c385743"
ARMS = range(3)
PLANS = ["".join(map(str, p)) for p in itertools.permutations(ARMS)] + [
    "global", "global_cut", "short", "local", "capped", "mask"]
ROUNDS = len(PLANS)


def git(*args):
    return subprocess.check_output(["git", *args])


def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj, separators=(",", ":")).encode()).hexdigest()


def history():
    commits = collections.defaultdict(list)
    for line in git("log", "--no-merges", "--no-renames", "--topo-order",
                    "--format=format:@%H", "--name-only", REV, "--", "*.blood").decode().splitlines():
        if line.startswith("@"):
            commit = line[1:]
        elif line:
            commits[line].append(commit)
    files = sorted(p for p in git("ls-tree", "-r", "--name-only", REV).decode().splitlines()
                   if p.endswith(".blood"))
    texts = subprocess.check_output(
        ["git", "cat-file", "--batch"],
        input="".join(REV + ":" + path + "\n" for path in files).encode())
    start = 0
    words = {}
    for path in files:
        head_end = texts.index(b"\n", start)
        length = int(texts[start:head_end].split()[-1])
        end = head_end + 1 + length
        words[path] = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]{5,}\b", texts[head_end + 1:end].decode()))
        start = end + 1
    assert start == len(texts)
    # Retain shared identifier-like tokens. Unique words cannot witness a pair.
    freq = collections.Counter(word for row in words.values() for word in row)
    for mode in ["directory", "stem_word"]:
        left, right = [], []
        for path in files:
            p = pathlib.PurePosixPath(path)
            attrs = [str(p.parent)] if mode == "directory" else p.stem.removesuffix("_tests").split("_")
            row = (tuple(sorted(commits[path])), tuple(sorted(set(attrs))),
                   tuple(sorted(w for w in words[path] if freq[w] >= 2)))
            (right if path.endswith("_tests.blood") else left).append(row)
        yield mode, left, right


def synthetic():
    # Different hot keys across rows frustrate any single driving arm.
    n = 384
    right = [((i, n), (i, n), (i, n)) for i in range(n)]
    left = [tuple((i,) if k == i % 3 else (n,) for k in ARMS) for i in range(n)]
    yield "rotating_hub", left, right
    yield "uniform", [((i,), (i,), (i,)) for i in range(n)], right
    yield "empty", [((i,), (i,), ()) for i in range(n)], right
    # Correlation trap. First arm has fewer expansions, second has fewer distinct C.
    n = 128
    left = [((0,), tuple(range(24)), (0,)) for _ in range(n)]
    right = [((0,), tuple(range(24)) if i < 8 else (), (0,)) for i in range(n)]
    yield "duplicate_trap", left, right
    yield "all_pairs", [((0,), (0,), (0,))] * n, [((0,), (0,), (0,))] * n
    sparse = [((i,), (i,), (i,)) for i in range(4096)]
    yield "sparse", sparse, sparse


def oracle(left, right):
    with sqlite3.connect(":memory:") as db:
        for side, rows in zip(("s", "t"), (left, right)):
            db.execute(f"CREATE TABLE {side} (arm INTEGER, id INTEGER, val, PRIMARY KEY (arm,val,id)) WITHOUT ROWID")
            db.executemany(f"INSERT INTO {side} VALUES (?,?,?)",
                           ((i, a, v) for a, row in enumerate(rows) for i in ARMS for v in row[i]))
        sql = " INTERSECT ".join(
            f"SELECT s.id,t.id FROM s JOIN t ON s.val=t.val WHERE s.arm={i} AND t.arm={i}" for i in ARMS)
        return db.execute(sql + " ORDER BY 1,2").fetchall()


def execute(left, right, plan, stats=None):
    if plan == "mask":
        masks = [{} for _ in ARMS]
        for c, row in enumerate(right):
            bit = 1 << c
            for i, postings in enumerate(masks):
                for v in row[i]:
                    postings[v] = postings.get(v, 0) | bit
        if stats is not None:
            stats["dense_right_bytes"] = sum(map(len, masks)) * ((len(right) + 63) // 64) * 8
        out = []
        for a, row in enumerate(left):
            hits = (1 << len(right)) - 1
            for i in sorted(ARMS, key=lambda i: len(row[i])):
                union = 0
                postings = masks[i]
                for v in row[i]:
                    union |= postings.get(v, 0)
                hits &= union
                if not hits:
                    break
            while hits:
                bit = hits & -hits
                out.append((a, bit.bit_length() - 1))
                hits ^= bit
        return out

    if stats is not None:
        stats.update(drives=[0] * 3, score_reads=0, expansions=0, tested=0, peak_candidates=0)
    inv = [collections.defaultdict(list) for _ in ARMS]
    csets = []
    if plan[0].isdigit():
        # Give each static plan only the reverse index and two probe sets it needs.
        order = tuple(map(int, plan))
        driver = order[0]
        for c, row in enumerate(right):
            csets.append(tuple(frozenset(vs) if i != driver else None for i, vs in enumerate(row)))
            for v in row[driver]:
                inv[driver][v].append(c)
    else:
        for c, row in enumerate(right):
            csets.append(tuple(frozenset(vs) for vs in row))
            for i, values in enumerate(row):
                for v in values:
                    inv[i][v].append(c)
    if plan == "global":
        scores = [sum(len(inv[i].get(v, ())) for row in left for v in row[i]) for i in ARMS]
        order = sorted(ARMS, key=scores.__getitem__)
        if stats is not None:
            stats["score_reads"] = sum(len(vs) for row in left for vs in row)
    elif plan == "global_cut":
        order = sorted(ARMS, key=lambda i: sum(len(row[i]) for row in left))
        best = float("inf")
        for i in order:
            score = 0
            for row in left:
                for v in row[i]:
                    score += len(inv[i].get(v, ()))
                    if stats is not None:
                        stats["score_reads"] += 1
                    if score >= best:
                        break
                if score >= best:
                    break
            if score < best:
                best, driver = score, i
                if not score:
                    break
        order.remove(driver)
        order.insert(0, driver)
    out = []
    for a, row in enumerate(left):
        if plan == "short":
            order = sorted(ARMS, key=lambda i: len(row[i]))
        elif plan == "local":
            scores = [sum(len(inv[i].get(v, ())) for v in row[i]) for i in ARMS]
            order = sorted(ARMS, key=scores.__getitem__)
            if stats is not None:
                stats["score_reads"] += sum(map(len, row))
        elif plan == "capped":
            order = sorted(ARMS, key=lambda i: len(row[i]))
            best = float("inf")
            for i in order:
                score = 0
                for v in row[i]:
                    score += len(inv[i].get(v, ()))
                    if stats is not None:
                        stats["score_reads"] += 1
                    if score >= best:
                        break
                if score < best:
                    best, driver = score, i
                    if not score:
                        break
            order.remove(driver)
            order.insert(0, driver)
        i, j, k = order
        candidates = set()
        for v in row[i]:
            matches = inv[i].get(v, ())
            candidates.update(matches)
            if stats is not None:
                stats["expansions"] += len(matches)
        if stats is not None:
            stats["drives"][i] += 1
            stats["tested"] += len(candidates)
            stats["peak_candidates"] = max(stats["peak_candidates"], len(candidates))
        for c in sorted(candidates):
            if not csets[c][j].isdisjoint(row[j]) and not csets[c][k].isdisjoint(row[k]):
                out.append((a, c))
    return out


def verify():
    rng = random.Random(261234)
    for case in range(192):
        if case < 64:
            a = tuple((0,) if (case >> i) & 1 else () for i in ARMS)
            c = tuple((0,) if (case >> (i+3)) & 1 else () for i in ARMS)
            left, right = [a], [c]
        else:
            def rows():
                return [tuple(tuple(i for i in range(7) if rng.random() < 0.3)
                              for _ in ARMS) for _ in range(rng.randrange(9))]
            left, right = rows(), rows()
        expected = oracle(left, right)
        for plan in PLANS:
            assert execute(left, right, plan) == expected, (plan, case)
    return 192


def bench(name, left, right):
    expected = oracle(left, right)
    counters = {p: {} for p in PLANS}
    ns = {p: [] for p in PLANS}
    for p in PLANS:
        assert execute(left, right, p, counters[p]) == expected, (name, p)
    assert counters["global_cut"]["expansions"] == counters["global"]["expansions"]
    assert counters["capped"]["expansions"] == counters["local"]["expansions"]
    assert counters["local"]["expansions"] <= counters["global"]["expansions"]
    for r in range(ROUNDS):
        for p in PLANS[r:] + PLANS[:r]:
            start = time.perf_counter_ns()
            result = execute(left, right, p)
            ns[p].append(time.perf_counter_ns() - start)
            assert result == expected, (name, p)
            del result
    return dict(name=name, left=len(left), right=len(right), edges=[
                [sum(len(row[i]) for row in rows) for i in ARMS] for rows in (left, right)],
                outputs=len(expected), input_sha256=fingerprint([left, right]),
                output_sha256=fingerprint(expected), counters=counters, raw_ns=ns,
                median_us={p: round(statistics.median(v) / 1000, 1) for p, v in ns.items()})


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    print(json.dumps(dict(rev=REV, python=platform.python_version(), machine=platform.machine(),
                          sqlite=sqlite3.sqlite_version, checks=verify(), rounds=ROUNDS,
                          results=[bench(*args) for args in itertools.chain(history(), synthetic())]),
                     indent=2))

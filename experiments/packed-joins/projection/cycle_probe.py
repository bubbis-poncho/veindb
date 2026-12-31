#!/usr/bin/env python3
"""Exact pair workload probe. Run python3 -B cycle_probe.py [VeinDB checkout]."""
import json
import random
import sqlite3
import sys
from collections import defaultdict
from contextlib import closing
from itertools import product
from pathlib import Path, PurePosixPath


def oracle(edges):
    with closing(sqlite3.connect(":memory:")) as db:
        for i, t in enumerate("rstu"):
            db.execute(f"CREATE TABLE {t}(x,y,PRIMARY KEY(x,y))")
            db.executemany(f"INSERT INTO {t} VALUES(?,?)", [(x,y) for k,x,y in edges if k == i])
        return db.execute("""SELECT DISTINCT r.x,s.x FROM r JOIN s ON r.y=s.y
            JOIN t ON s.x=t.x JOIN u ON u.x=r.x AND u.y=t.y ORDER BY r.x,s.x""").fetchall()


def classes(edges, roles, compress):
    rows = defaultdict(lambda: [[], []])
    for role, src, dst in sorted(edges):
        if role in roles:
            rows[src][roles.index(role)].append(dst)
    groups = defaultdict(list)
    for src, (bs, ds) in rows.items():
        # Require exact equality of both ordered adjacencies, even after a hash match.
        groups[tuple(bs), tuple(ds), None if compress else src].append(src)
    return groups


def execute(edges, truth, compress):
    roots = classes(edges, (0, 3), compress)
    targets = classes(edges, (1, 2), compress)
    def validate(pairs):
        # Precompute sorted matching C IDs once per A class, then replay by
        # individual A ID. Concatenating classes would violate pair order.
        children = defaultdict(list)
        for a,c in pairs:
            children[a].extend(targets[c])
        for row in children.values():
            row.sort()
        ordered = sorted((x,a) for a in children for x in roots[a])
        actual = ((x,y) for x,a in ordered for y in children[a])
        for expected in truth:
            assert next(actual,None) == expected
        assert next(actual,None) is None
        return len(pairs), sum(map(len,children.values())), len(ordered)
    rev = [defaultdict(list), defaultdict(list)]
    for c in targets:
        for side in range(2):
            for m in c[side]:
                rev[side][m].append(c)
    weights = [[sum(len(rev[i].get(m, ())) for m in a[i]) for i in range(2)] for a in roots]
    closing = [{m: sum(len(c[1-i]) for c in cs) for m,cs in rev[i].items()} for i in range(2)]
    def bound(a,i):
        # Each candidate costs 1. Its probe costs at most the shorter closing list.
        total = 0
        for m in a[i]:
            fanout = len(rev[i].get(m, ()))
            total += fanout + min(fanout*len(a[1-i]), closing[i].get(m,0))
        return total
    bounds = [[bound(a,i) for i in range(2)] for a in roots]
    def probe(scores, forced=None, switch=False):
        candidates = lookups = peak = 0
        pairs = set()
        for a,(b,d) in zip(roots,scores):
            i = int(d < b) if forced is None else forced
            seen = {}
            for m in a[i]:
                for c in rev[i].get(m, ()):
                    candidates += 1
                    seen[c] = None
            peak = max(peak,len(seen))
            used = 0
            scan = False
            for c in seen:
                xs, ys = a[1-i], c[1-i]
                if len(xs)>len(ys):
                    xs,ys = ys,xs
                for m in xs:
                    if switch and used == max(b,d):
                        scan = True
                        break
                    lookups += 1
                    used += 1
                    if m in ys:
                        pairs.add((a,c))
                        break
                if scan:
                    break
            if scan:
                # The initial candidate set is complete. Streaming the other side closes
                # all remaining pairs. Dedup accepted hits, including earlier successes.
                for m in a[1-i]:
                    for c in rev[1-i].get(m, ()):
                        candidates += 1
                        lookups += 1
                        if c in seen:
                            pairs.add((a,c))
        return [candidates, lookups, *validate(pairs), peak]
    def bags(role):
        g = defaultdict(list)
        for x in role:
            for k in product(x[0],x[1]):
                g[k].append(x)
        return g
    left, right = bags(roots), bags(targets)
    build = sum(len(x[0])*len(x[1]) for x in [*roots,*targets])
    pairs = [p for k in left.keys() & right.keys() for p in product(left[k],right[k])]
    g = [build+len(pairs), min(len(left),len(right)), *validate(set(pairs)), None]
    b,d,local = probe(weights,0),probe(weights,1),probe(weights)
    switched = probe(weights, switch=True)
    assert sum(switched[:2]) <= 4 * min(sum(b[:2]),sum(d[:2]))
    weighted = probe(bounds)
    cap = sum(min(w) for w in bounds)
    assert weighted[0] + weighted[1] <= cap
    for i,plan in enumerate((b,d)):
        assert sum(plan[:2]) <= sum(w[i] for w in bounds)
    assert local[0] == sum(min(w) for w in weights) <= min(b[0], d[0])
    auto = min([(b[0],0,"B"),(d[0],1,"D"),(build,2,"G")])[2]
    return dict(shape=[len(roots),len(targets)], auto=auto, B=b, D=d, G=g, local=local,
                weighted=weighted, cap=cap, switched=switched,
                source_reads=sum(len(a[0])+len(a[1]) for a in roots),
                target_reads=sum(len(c[0])+len(c[1]) for c in targets))


def wave20(repo):
    data = json.loads((repo/"scripts/instance-history.json").read_text())
    for key,mode in product(("holdout","recent"), ("directory","word","basename")):
        commits = data[key]
        files = sorted({p for paths in commits for p in paths})
        def attr(p):
            path = PurePosixPath(p)
            base = path.stem.removesuffix("_tests")
            return {"directory":{str(path.parent)}, "word":set(base.split("_")), "basename":{base}}[mode]
        traits = sorted(set.union(*(attr(p) for p in files)))
        edges = [(int(p.endswith("_tests.blood")),files.index(p),len(files)+b)
                 for b,paths in enumerate(commits) for p in paths]
        edges += [(2 if p.endswith("_tests.blood") else 3,i,len(files)+len(commits)+traits.index(d))
                  for i,p in enumerate(files) for d in attr(p)]
        yield "cycle_"+key+"_"+mode, edges
    for case in ("skew","miss"):
        edges = [(k,i+32*k,j) for i in range(32) for j in (64,65) for k in (0,1)]
        edges += [(3-k,i+32*k,66+i%5+5*k*(case=="miss")) for k in (0,1) for i in range(32)]
        yield "cycle_"+case, edges


def controls():
    e = []
    for i in range(72):
        for k in (0,1):
            # Two communities. Commit overlap dominates one and attribute overlap the other.
            e.extend((k,i,b) for b in range(8))
            e.extend((3-k,100+i,d) for d in range(8))
            e.extend([(3-k,i,100+i),(k,100+i,100+i)])
    yield "mixed", e
    e = []
    for i in range(64):
        for k in (0,1):
            e.extend([(k,i,i%2),(k,i,10+i+100*k),(3-k,i,(i+k)%2)])
    yield "disjoint_groups", e
    # Fewer B candidates, yet every closure on D requires checking all 32 values.
    e = [(0,0,1)] + [(3,0,d) for d in range(32)]
    for i in range(16):
        e.append((1,i,1))
        e.extend((2,i,100+i*32+d) for d in range(32))
    e.extend((i,16+j,j if i==2 else 2+j) for i in (1,2) for j in range(17))
    yield "closure_miss", e
    # The upper bound can miss early closure. B succeeds on the first shared D.
    e = [(0,0,1)] + [(3,0,d) for d in range(32)]
    for i in range(16):
        e.extend([(1,i,1),(2,i,0)])
        e.extend((2,i,100+i*32+d) for d in range(31))
    e.extend((i,16+j,j%31+1 if i==2 else 2+j) for i in (1,2) for j in range(200))
    yield "early_closure", e
    yield "equal_degrees", [(0,0,0),(0,1,0),(1,0,0),(2,0,1),(3,0,0),(3,1,1)]
    yield "same_relation", [(k,x,y) for k in range(4) for x,y in [(0,0),(1,1),(1,0)]]
    yield "interleaved", [(k,x,0) for k in (0,1) for x in range(7)] + [
        (k,x,x%2) for k in (2,3) for x in range(7)]
    yield "empty", []


def check(edges):
    truth = oracle(edges)
    return dict(inputs=len(edges),rows=len(truth),plain=execute(edges,truth,False),
                folded=execute(edges,truth,True))


def main():
    if len(sys.argv)>1:
        repo = Path(sys.argv[1])
        receipts = [json.loads(l) for l in (repo/"evidence/wave-18-20/paired.jsonl").read_text().splitlines()]
        for case, edges in wave20(repo):
            result = check(edges)
            prev = [r for r in receipts if r.get("case")==case]
            assert len(prev)==3
            p = result["plain"]
            for trial in prev:
                for r in trial["rows"]:
                    if r["slot"] in (0,3,4,5):
                        mode = {3:"G",4:"B",5:"D"}[r["plan"]]
                        if r["slot"]==0:
                            assert p["auto"]==mode
                        assert [r["inputs"],r["rows"]] == [len(edges),result["rows"]]
                        assert p[mode][:2]==[r["candidates"],r["probes"]]
            print(json.dumps(dict(case=case,**result)))
    for case, edges in controls():
        print(json.dumps(dict(case=case, **check(edges))))
    rng = random.Random(24001)
    for _ in range(500):
        p = rng.random()
        check([t for t in product(range(4),range(5),range(5)) if rng.random()<p])
    print(json.dumps(dict(random_cases=500, seed=24001, sqlite=sqlite3.sqlite_version)))


if __name__=="__main__":
    main()

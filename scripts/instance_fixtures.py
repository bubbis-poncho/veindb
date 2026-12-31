"""Portable inputs for the paired native runner. Only regeneration needs Git history."""
from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import struct
import sys

LAB = Path("experiments/instance-sensitive")
sys.path.insert(0, str(LAB.resolve()))
import cycle

BASE = cycle.REV
FROZEN = Path("scripts/instance-history.json")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def regenerate():
    packed = {}
    for case, rev in (("history", "3a73bc8edd08f0c5936cd62888ca8c1f5eaf6e9a"), ("holdout", BASE)):
        cycle.REV = rev
        packed[case] = [sorted(paths) for _, paths in sorted(cycle.history().items())]
        if case == "holdout":
            packed["recent"] = [sorted(paths) for paths in list(cycle.history().values())[:24]]
    return packed


def word_file(root, case, values):
    if root is not None:
        (root/(case+".bin")).write_bytes(struct.pack(f">{len(values)}Q", *values))


def trail_input(root, case, data):
    if case == "kv":
        kv = json.loads(Path("scripts/instance-kv.json").read_text())
        n, files, pairs, edges = kv["vertices"], len(kv["files"]), kv["pairs"], kv["edges"]
    else:
        changes = data[case]
        names = sorted(set.union(*map(set, changes)))
        files = len(names)
        n = len(changes)+files
        edges = [(names.index(name), files+i) for i, paths in enumerate(changes) for name in paths]
        if case == "history":
            original = json.loads((LAB/"bridge.json").read_text())["preselected"]
            pairs = [[q["a"], q["b"]] for q in original]+[[69, 144], [144, 69]]
        else:
            with (LAB/"holdout.jsonl").open() as f:
                original = json.loads(next(f))["cases"]
            pairs = [[q["a"], q["b"]] for q in original]
    links = defaultdict(set)
    for x, y in edges:
        links[x].add(y)
    queries = []
    for i, (a, b) in enumerate(pairs):
        if case == "history":
            queries.append([a, b, len(links[a] & links[b]), 2])
        rows = sum(len(links[x] & links[b] - {l}) for l in links[a]
                   for x in range(files) if x not in (a, b) and l in links[x])
        if case != "kv" and i < len(original):
            require(rows == original[i]["legal" if case == "history" else "rows"], "historical trails")
        queries.append([a, b, rows, 4])
    values = [n, files, len(edges)]+[v for e in edges for v in e]+[v for q in queries for v in q]
    word_file(root, case, values)
    return dict(vertices=n, edges=len(edges), queries=queries)


def oracle(edges):
    with closing(sqlite3.connect(":memory:")) as db:
        for i, name in enumerate("rstu"):
            db.execute(f"CREATE TABLE {name}(src,dst, PRIMARY KEY(src,dst))")
            db.executemany(f"INSERT INTO {name} VALUES (?,?)", [(x,y) for t,x,y in edges if t == i])
        db.execute("""CREATE VIEW paths AS SELECT r.src a, r.dst b, s.src c, t.dst d
                      FROM r JOIN s ON r.dst=s.dst JOIN t ON s.src=t.src
                      JOIN u ON u.src=r.src AND t.dst=u.dst""")
        pairs = db.execute("SELECT DISTINCT a,c FROM paths ORDER BY a,c").fetchall()
        witnesses = db.execute("SELECT COUNT(*) FROM paths").fetchone()[0]
        diagonal = db.execute("SELECT COUNT(*) FROM (SELECT DISTINCT b,d FROM paths)").fetchone()[0]
        return pairs, witnesses, diagonal


def cycles(data):
    for window, mode, count, diagonal, witnesses, checksum in json.loads((LAB/"sqlite.json").read_text()):
        key = "holdout" if window == "all" else "recent"
        commits = data[key]
        files = sorted(set.union(*map(set, commits)))
        traits = sorted(set.union(*(cycle.attribute(p, mode) for p in files)))
        def test(p):
            return p.endswith("_tests.blood")

        edges = [(int(test(p)), files.index(p), len(files)+b)
                 for b, paths in enumerate(commits) for p in paths]
        edges += [(2 if test(p) else 3, i, len(files)+len(commits)+traits.index(d))
                  for i,p in enumerate(files) for d in sorted(cycle.attribute(p,mode))]
        pairs, w, bd = oracle(edges)
        digest = cycle.digest([(files[a], files[c]) for a,c in pairs])
        require((len(pairs), w, bd, digest) == (count, witnesses, diagonal, checksum), mode)
        yield "cycle_"+key+"_"+mode, len(files)+len(commits)+len(traits), edges, pairs, w
    for case in ("skew", "miss"):
        edges = []
        for i in range(32):
            # Two shared B hubs and five possible D attributes. Disjoint D on misses.
            for j in (64, 65):
                edges.extend([(0,i,j), (1,32+i,j)])
            edges.extend([(3,i,66+i%5), (2,32+i,66+i%5+(5 if case=="miss" else 0))])
        pairs, w, _ = oracle(edges)
        yield "cycle_"+case, 76, edges, pairs, w


def fixtures(root=None, rep=0):
    data = json.loads(FROZEN.read_text())
    plan = {key: trail_input(root,key,data) for key in ("history","holdout","kv")}
    for case,n,edges,rows,w in cycles(data):
        values = [n,len(edges)]+[v for e in edges for v in e]+[rep]+[v for row in rows for v in row]
        word_file(root,case,values)
        plan[case] = dict(vertices=n, edges=len(edges), rows=len(rows), witnesses=w, sha=cycle.digest(rows))
    return plan


if __name__ == "__main__":
    print(json.dumps(regenerate(),separators=(",",":")))

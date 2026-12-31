"""Small independent, exhaustive history and reactive query models."""

import json
import sys
import tempfile
from collections import defaultdict
from contextlib import ExitStack
from math import hypot, isclose
from pathlib import Path
from random import Random

from vein import Error, Store


def history(library):
    seed = 7919
    rng = Random(seed)

    def note(i, s):
        return dict(
            id=i,
            kind="Note",
            name="",
            props=json.dumps(
                dict(stamp=s, pad="X" * (1500 if (s + i) % 17 == 0 else 0))
            ),
        )

    def check(db, i, r):
        try:
            actual = db.as_of(i, r)
        except Error as e:
            if e.status != -5:
                raise
            actual = None
        assert actual == states[r].get(i), (i, r, actual, states[r].get(i))

    states = {1: {}}
    n = 0
    with tempfile.TemporaryDirectory() as work:
        store = Store(library, Path(work) / "mixed")
        store.create()
        top = 0
        for epoch in range(10):
            with store.connect(
                options=dict(
                    descriptor_budget=16,
                    mapped=bool(epoch % 2),
                    memtable_bytes=32768,
                    l0_trigger=4,
                    blob_threshold=1024,
                )
            ) as db:
                groups = [[note(top + i, epoch)] for i in range(5)]
                top += 5
                rev = db.append_groups(groups)
                for (v,) in groups:
                    next_state = states[len(states)].copy()
                    next_state[v["id"]] = v
                    states[len(states) + 1] = next_state
                assert rev == len(states)
                for step in range(15):
                    recent = states[len(states)].copy()
                    if step % 5 == 1 and recent:
                        i = rng.choice(sorted(recent))
                        db.name_snapshot("snap")
                        db.branch("d", "snap")
                        db.edit_branch("d", deleted=[i])
                        db.merge("d")
                        db.discard("snap")
                        del recent[i]
                    else:
                        rows = [
                            note(i, len(states) + 1)
                            for i in rng.sample(range(top), min(top, 3))
                        ]
                        db.begin()
                        db.stage(vertices=rows)
                        db.commit()
                        recent.update({v["id"]: v for v in rows})
                    states[len(states) + 1] = recent
                floor = max(1, len(states) - 39)
                if epoch:
                    db.retain_from(floor)
                assert db.head() == dict(floor=floor, revision=len(states))
                stats = db.maintain()
                assert (
                    stats["peak_descriptors"] <= 16
                    and not stats["budget_exhaustions"]
                    and not stats["auto_compact_faults"]
                )
                for r in range(floor, len(states) + 1):
                    for i in range(top):
                        check(db, i, r)
                        n += 1

        with store.connect() as db:
            for i in range(top):
                check(db, i, len(states))
        print("ok seed", seed, "historical and current comparisons", n + top)


def watches(library):
    rng = Random(7919)
    join_rng = Random(7927)
    with tempfile.TemporaryDirectory() as work, ExitStack() as stack:
        store = Store(library, Path(work) / "db")
        store.create()
        db = stack.enter_context(store.connect())
        db.begin()
        db.stage(vertices=[dict(id=100, kind="Root")])
        db.commit()

        def start(mode, **opts):
            return stack.enter_context(db.watch(mode, **opts))

        w = start("ranked", sql="SELECT name FROM Note ORDER BY stamp DESC LIMIT 5")
        r = start("rows", sql="SELECT name,stamp FROM Note WHERE stamp >= 30")
        g = start(
            "groups",
            sql="SUBSCRIBE SELECT category, SUM(stamp) FROM Note GROUP BY category",
        )
        j = start(
            "join",
            sql="SELECT Author.team, COUNT(*), SUM(Note.amount) "
            "FROM Note JOIN Author ON Note.author = Author.id "
            "WHERE Note.stamp >= ? AND Author.enabled = ? GROUP BY Author.team",
            args=[30, True],
        )
        assert j.initial == []
        n = start("neighbors", root=100, label="Tag")
        v = start("vectors", kind="Note", field="vec", limit=5, vector=[1, 0])
        records = {}
        edges = set()
        ranked = {}
        visible = {}
        groups = {}
        authors = {}
        notes = {}
        joined = {}
        links = set()
        commits = 0
        for step in range(120):
            count = 1 + step % 4
            for _ in range(count):
                i = rng.randrange(1, 51)
                stamp = rng.randrange(100)
                vec = rng.randrange(-50, 50), rng.randrange(1, 51)
                category = chr(65 + i % 6)
                name = f"key {i} version {commits}"
                row = dict(stamp=stamp, category=category, vec=vec)
                records[i] = name, stamp, category, vec
                # Edit both sides atomically. References can be missing or
                # unmatched, and several authors can belong to the same team.
                parent = join_rng.randrange(200, 206)
                authors[parent] = dict(
                    team=join_rng.choice(["east", "west", 'Å "team"']),
                    enabled=join_rng.randrange(4) != 0,
                )
                row["author"] = join_rng.choice([None, 200, 201, 202, 203, 204, 205, 206])
                row["amount"] = join_rng.choice([None, -3, 0, 4])
                notes[i] = row
                e = dict(src=100, dst=i, label="Tag")
                before = i in edges
                if before:
                    edges.remove(i)
                else:
                    edges.add(i)
                db.begin()
                db.stage(
                    vertices=[
                        dict(id=i, kind="Note", name=name, props=json.dumps(row)),
                        dict(id=parent, kind="Author", props=json.dumps(authors[parent])),
                    ],
                    edges=[] if before else [e],
                    unlinks=[e] if before else [],
                )
                db.commit()
                commits += 1
            for d in w.poll(count)["delta"]:
                if d["after"] is None:
                    del ranked[d["id"]]
                else:
                    ranked[d["id"]] = (d["new_rank"], d["after"][0])
            order = sorted(records, key=lambda i: (-records[i][1], i))[:5]
            assert ranked == {i: (j, records[i][0]) for j, i in enumerate(order)}, step
            for d in r.poll(count)["delta"]:
                if d["after"] is None:
                    del visible[d["id"]]
                else:
                    visible[d["id"]] = d["after"]
            assert visible == {
                i: [name, t] for i, (name, t, _, _) in records.items() if t >= 30
            }
            for d in g.poll(count)["delta"]:
                if d["after"] is None:
                    del groups[d["key"]]
                else:
                    groups[d["key"]] = d["after"]
            totals = defaultdict(lambda: {"sum": 0, "count": 0})
            for _, t, c, _ in records.values():
                totals[c]["sum"] += t
                totals[c]["count"] += 1
            assert groups == totals
            buckets = defaultdict(list)
            for note in notes.values():
                author = authors.get(note["author"])
                if author and author["enabled"] and note["stamp"] >= 30:
                    buckets[author["team"]].append(note["amount"])
            fresh = {}
            for team, amounts in buckets.items():
                values = [v for v in amounts if v is not None]
                fresh[team] = dict(count=len(amounts), sum=sum(values) if values else None)
            assert j.poll(count)["delta"] == [
                dict(key=key, before=joined.get(key), after=fresh.get(key))
                for key in sorted(joined.keys() | fresh.keys())
                if joined.get(key) != fresh.get(key)
            ], step
            joined = fresh
            delta = n.poll(count)["delta"]
            links.update(delta["added"])
            links.difference_update(delta["removed"])
            assert links == edges
            expected = {i: x / hypot(x, y) for i, (_, _, _, (x, y)) in records.items()}
            hits = v.poll(count)["hits"]
            assert [x["id"] for x in hits] == sorted(
                records, key=lambda i: (-expected[i], i)
            )[:5]
            for x in hits:
                assert isclose(x["score"], expected[x["id"]], abs_tol=1e-10)
            assert (
                w.revision
                == r.revision
                == g.revision
                == j.revision
                == n.revision
                == v.revision
                == db.head()["revision"]
            )
        print(
            f"{commits} commits in 120 pages matched 6 independent Python models, seeds=7919,7927"
        )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("model tests require enabled assertions")
    history(sys.argv[1])
    watches(sys.argv[1])

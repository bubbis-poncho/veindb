"""Cross-language contract plus Python lifecycle, error and isolation checks."""
from contextlib import contextmanager, ExitStack
from pathlib import Path
import json
import math
import sys
import tempfile

from vein import Error, Store
from workflow_fixtures import fixtures as f, queries, vertex


@contextmanager
def status(expected):
    try:
        yield
    except Error as exc:
        assert exc.status == expected, exc
    else:
        raise AssertionError(f"expected VeinDB status {expected}")


def propose(db):
    db.branch("draft", "base")
    db.edit_branch("draft", **f["edit"]["batch"])
    assert db.diff("draft")["batch"]["vertices"][0]["id"] == 102
    assert db.compare("draft")["conflicts"] == []


def search(db, **settings):
    return db.hybrid(values=f["values"], **{**f["hybrid"], **settings})


def check_order(rows):
    assert [row[:2] for row in rows] == [[102, "corrected"], [101, "original"]]
    for row, expected in zip(rows, (1.0, 0.8)):
        assert len(row) == 3 and math.isclose(row[2], expected, rel_tol=0, abs_tol=1e-9)


def constrained_poll(db):
    with db.watch("rows", sql="SELECT name FROM Note WHERE stamp >= 1", max_buffered_rows=1) as watch:
        assert watch.initial == [] and watch.revision == 1
        db.begin()
        db.stage(vertices=f["seed"]["vertices"][:1] + f["edit"]["batch"]["vertices"])
        db.commit()
        with status(-12):
            watch.poll(1)
        assert watch.revision == 1
        db.begin()
        db.stage(vertices=[vertex(101, "outside", 0, [3, 4], 92)])
        db.commit()
        page = watch.poll(2)
        assert page["revision"] == watch.revision == 3
        assert page["delta"] == [{"id": 102, "before": None, "after": ["corrected"]}]
        assert watch.poll(1)["delta"] == []


def join_api(store):
    def parent(key):
        return dict(id=7, kind="Parent", props=json.dumps({"bucket": key}))

    def child(amount):
        return dict(id=8, kind="Child", props=json.dumps({"parent": 7, "amount": amount}))

    sql = ("SELECT Parent.bucket, COUNT(*), SUM(Child.amount) "
           "FROM Child JOIN Parent ON Child.parent = Parent.id GROUP BY Parent.bucket")
    count_sql = sql.replace(", SUM(Child.amount)", "")
    store.create()
    large = 2**64 - 1
    store.batch(vertices=[parent(large), child(None)])
    with store.connect() as db:
        for invalid in ("SELECT name FROM Parent", sql + " LIMIT 1",
                        sql.replace("Parent.id", "Parent.bucket")):
            with status(-1):
                db.watch("join", sql=invalid)
        with status(-1):
            db.watch(**f["join"])  # Unbound WHERE argument
        with status(-12):
            db.watch("join", sql=sql, max_bytes=1)
        with db.snapshot() as snap, status(-13):
            snap.watch("join", sql=sql)
        with db.watch("join", sql=sql, max_examined=2) as joined:
            empty_sum = {"count": 1, "sum": None}
            assert joined.initial == [{"key": large, "total": empty_sum}]
            db.begin()
            db.stage(vertices=[parent(-1), child(-8)])
            with status(-13):
                joined.poll(1)
            db.commit()
            db.begin()
            db.stage(vertices=[child(0)])
            db.commit()
            # Two revisions exceed the work budget. Retry the same cursor.
            with status(-12):
                joined.poll(2)
            assert joined.revision == 2
            negative = {"count": 1, "sum": -8}
            page = joined.poll(1)
            assert page["revision"] == 3
            assert page["delta"] == [
                {"key": -1, "before": None, "after": negative},
                {"key": large, "before": empty_sum, "after": None},
            ]
            assert joined.poll(1) == {"revision": 4, "delta": [
                {"key": -1, "before": negative, "after": {"count": 1, "sum": 0}},
            ]}
            with db.watch("join", sql=count_sql) as counts:
                assert counts.initial == [{"key": -1, "total": empty_sum}]
                db.begin()
                db.stage(vertices=[parent(None)])
                db.commit()
                page = counts.poll(1)
                assert {"key": None, "before": None, "after": empty_sum} in page["delta"]
            db.retain_from(5)
            with status(-13):
                joined.poll(1)
            assert joined.revision == 4
        with db.watch("join", sql=sql) as fresh:
            assert fresh.initial == [{"key": None, "total": {"count": 1, "sum": 0}}]
            assert fresh.poll(1) == {"revision": 5, "delta": []}


def lexical_api(store):
    store.create()
    store.batch(**f["seed"])
    with store.connect() as db:
        with db.snapshot() as snapshot, status(-13):
            snapshot.lexical_search(**f["lexical"])
        with db.optimistic(), status(-13):
            db.lexical_search(**f["lexical"])
        db.begin()
        with status(-13):
            db.lexical_search(**f["lexical"])
        db.rollback()
        for bad in (b"{", b"\xff", b"{}"):
            with status(-1):
                db._call(41, data=bad)
        with status(-12):
            db._call(41, data=b" " * (1048576 + 1))
        config = f["lexical"]["config"]
        for key in ("limit", "snippet_bytes", "max_candidates", "max_postings", "max_bytes"):
            with status(-12):
                db.lexical_search(config=config, query={"text": "blue", key: 2**64 - 1})
        for limit in (-1, 2**64):
            with status(-1):
                db.lexical_search(config=config, query=dict(text="blue", limit=limit))
        with status(-12):
            db.lexical_search(config=dict(config, max_examined=2**64 - 1), query=dict(text="blue"))
        for key in ("max_docs", "max_bytes"):
            options = {**config["options"], key: 2**64 - 1}
            with status(-12):
                db.lexical_search(config=dict(config, options=options), query=dict(text="blue"))
        assert db.lexical_search(**f["lexical"]) == []
        db.begin()
        rows = [dict(id=i, kind="Note", props=json.dumps(dict(
            body="café blue book", category="city" if i % 2 == 0 else "town"))) for i in range(102, 122)]
        db.stage(vertices=rows)
        db.commit()
        hits = db.lexical_search(**f["lexical"])
        assert [h["id"] for h in hits] == [102] and hits[0]["score"] > 0
        # The complete JSON is larger than the initial Python buffer.
        query = dict(text="blue book", mode="All", phrases=["blue book"], snippet_bytes=64, limit=20)
        settings = dict(config=config, query=query, filters=[dict(field="category", value="city")])
        hits = db.lexical_search(**settings)
        assert [h["id"] for h in hits] == list(range(102, 122, 2))
        for hit in hits:
            snippet, = hit["snippets"]
            assert snippet["field"] == "body"
            excerpt = snippet["text"].encode()
            original = "café blue book".encode()
            assert original[snippet["start"]:][:len(excerpt)] == excerpt
            assert b"blue" in [excerpt[m["start"]:m["end"]] for m in snippet["matches"]]
        assert db.lexical_search(**dict(settings, query=dict(query, ids=[103]))) == []
        assert db.lexical_search(**dict(settings, query=dict(query, exclude="café"))) == []
        with status(-12):
            db.lexical_search(**f["limited_text"])
        assert db.lexical_search(**settings) == hits
        # Replace a matching body, then advance retention past the cached revision.
        db.begin()
        db.stage(vertices=[dict(id=102, kind="Note", props='{"body":"red book","category":"city"}')])
        db.commit()
        db.retain_from(db.head()["revision"])
        assert db.lexical_search(**f["lexical"]) == []
        assert [h["id"] for h in db.lexical_search(**settings)] == list(range(104, 122, 2))
    with store.connect() as db:
        with status(-12):
            db.lexical_search(config=dict(config, max_examined=1), query=dict(text="blue"))
        assert db.lexical_search(**f["lexical"]) == []
        assert [h["id"] for h in db.lexical_search(config=config, query=dict(text="red"))] == [102]


def exercise(store, other):
    store.create()
    store.batch(**f["seed"])
    other.create()
    with store.connect() as db:
        assert db.head() == {"revision": 2, "floor": 1}
        db.name_snapshot("base")
        propose(db)
        with status(-12):
            search(db, branch="", max_bytes=1)
        assert search(db, branch="")["rows"] == []
        assert search(db, branch="")["cached"]
        check_order(search(db)["rows"])
        assert search(db)["cached"]
        with status(-1):
            db.hybrid(values={**f["values"], "bogus": 1}, **f["hybrid"])
        check_order(db.hybrid(values={**f["values"], "threshold": 0}, **{
            **f["hybrid"], "sql": f["hybrid"]["sql"].replace("0.5", "$threshold")
        })["rows"])
        with status(-12):
            search(db, max_examined=1)
        db.edit_branch("draft", deleted=[101, 102])
        cleared = search(db)
        assert not cleared["cached"] and cleared["rows"] == []
        db.discard("draft")
        assert db.head()["revision"] == 2
        propose(db)
    with store.connect() as db, ExitStack() as stack:
        weighted = search(db, text_weight=0.5)
        score = weighted["rows"][0][2]
        assert 0.5 < score < 1 and weighted["revision"] == 2
        report = search(db, sql="EXPLAIN ANALYZE " + f["hybrid"]["sql"])
        assert dict(zip(report["columns"], report["rows"][0]))["returned"] == 2
        ranked = stack.enter_context(db.watch(**f["ranked"]))
        assert ranked.initial == [{"id": 101, "row": ["original"]}]
        with other.connect() as foreign, foreign.watch(**f["ranked"]):
            with status(-1):
                foreign._call(31, ranked.token, b"1")
            constrained_poll(foreign)
        with db.snapshot() as snap, status(-13):
            snap.head()
        with db.optimistic(), status(-13):
            db.merge("draft")
        db.begin()
        with status(-13):
            db.merge("draft")
        db.rollback()
        with status(-12):
            db.watch(**f["small_watch"])
        with status(-12):
            db.watch(**f["small_join"], args=[1])
        counts = stack.enter_context(db.watch(**f["count_join"], args=[1]))
        trails = stack.enter_context(db.watch(**f["trails"], args=[92]))
        assert counts.initial == 1 and trails.initial == 0
        with status(-1):
            db.watch(**f["trails"])
        joined = stack.enter_context(db.watch(**f["join"], args=[1]))
        assert joined.initial == [{"key": "west", "total": {"count": 1, "sum": 1}}]
        vectors = stack.enter_context(db.watch("vectors", kind="Note", field="vec",
                                               vector=[1, 0], limit=1))
        rows = stack.enter_context(db.watch("rows", sql="SELECT name FROM Note WHERE stamp >= ?", args=[2]))
        graph = stack.enter_context(db.watch("neighbors", root=90, label="PartOf", incoming=True))
        groups = stack.enter_context(db.watch("groups", sql="SUBSCRIBE SELECT category, SUM(stamp) "
                                              "FROM Note GROUP BY category"))
        assert rows.initial == [] and graph.initial == [91]
        assert groups.initial[0]["total"]["sum"] == 1
        assert vectors.initial[0]["id"] == 101
        assert db.lexical_search(**f["lexical"]) == []
        assert db.query(queries["shared"], [92, 91]) == {"columns": ["topic"], "rows": []}
        previous = db.query(queries["grouped"], [1])
        assert previous == {"columns": ["category", "n"], "rows": [["city", 1]]}
        assert db.merge("draft") == 3
        assert db.query(queries["shared"], [92, 91]) == f["shared_rows"]
        assert db.query(queries["grouped"], [1]) == f["grouped_rows"]
        assert db.query(queries["grouped"] + " AS OF REVISION ?", [1, 2]) == previous
        for watch, name in [(counts, "count_page"), (trails, "trail_page")]:
            assert watch.poll(1) == f[name]
            assert watch.poll(1) == f[name]
        assert db.query(f["trails"]["sql"], [92])["rows"] == [[1]]
        assert joined.poll(1) == f["join_page"]
        assert joined.poll(1) == {"revision": 3, "delta": []}
        assert [h["id"] for h in db.lexical_search(**f["lexical"])] == [102]
        assert math.isclose(search(db, branch="", text_weight=0.5)["rows"][0][2], score)
        assert db.as_of(101, 2)["name"] == "original"
        temporal = "SELECT id FROM Note ORDER BY id VALID AT ? AS OF REVISION ?"
        assert db.query(temporal, [2, 2])["rows"] == [[101]]
        assert db.query(temporal, [2, 3])["rows"] == [[101], [102]]
        assert db.query(temporal, [10, 3])["rows"] == []
        with status(-1):
            ranked.poll(0)
        assert ranked.revision == 2
        delta = ranked.poll(1)["delta"]
        assert [d["id"] for d in delta] == [101, 102]
        assert delta[1]["new_rank"] == 0 and delta[0]["new_rank"] is None
        assert rows.poll()["delta"] == [{"id": 102, "before": None, "after": ["corrected"]}]
        assert graph.poll()["delta"] == {"added": [92], "removed": [91]}
        assert groups.poll()["delta"][0]["after"] == {"sum": 3, "count": 2}
        vector_page = vectors.poll()
        assert vector_page["hits"][0]["id"] == 102 and vector_page["cosines"] == 1
        assert ranked.poll()["delta"] == []
        ranked.close()
        with status(-1):
            ranked.poll()
        assert db.remember(**f["memory"]) == 4
        assert db.recall(**f["recall"])["hits"][0]["source"] == "atlas"
        assert vectors.poll()["cosines"] == 0
        with status(-12):
            db.watch("groups", sql="SUBSCRIBE SELECT category, SUM(stamp) FROM Note GROUP BY category",
                     max_buffered_rows=1)
        assert db.changes(2, 1)[0]["batch"]["vertices"][0]["name"] == "corrected"
        old = rows.token
    with store.connect() as db:
        with status(-1):
            db._call(31, old, b"1")
        assert [event["revision"] for event in db.changes(3)] == [4]
        assert db.changes(2, 1)[0]["batch"]["vertices"][0]["name"] == "corrected"
        db.branch("reject", "base")
        db.edit_branch("reject", **f["reject"]["batch"])
        with status(-13):
            db.merge("reject")
        assert db.diff("reject")["batch"]["vertices"][0]["name"] == "rival"
        db.discard("reject")
        db.discard("base")
        db.retain_from(3)
        with status(-13):
            db.changes(2, 1)
        assert db.changes(3, 1)[0]["revision"] == 4
        with db.watch(**f["ranked"]) as fresh:
            assert fresh.revision == 4 and fresh.initial[0]["id"] == 102
        with status(-12):
            db.vector_search(**f["limited"])
        cold = db.vector_search(**f["vector"])
        assert not cold["cached"] and cold["hits"][0]["id"] == 101
        assert db.vector_search(**f["vector"])["cached"]
        assert db.append_groups(f["groups"]) == 6
        changed = db.vector_search(**f["vector"])
        assert not changed["cached"] and changed["hits"][0]["id"] == 2001
        assert db.maintain()["auto_compact_faults"] == 0
        db.name_snapshot("base")
        db.branch("reject", "base")
        db.edit_branch("reject", vertices=[vertex(101, "draft", 3, [0, 1], 91)])
        db.begin()
        db.stage(vertices=[vertex(101, "main", 5, [1, 0], 91)])
        db.commit()
        assert db.compare("reject")["conflicts"]
        with status(-13):
            db.merge("reject")
        assert db.diff("reject")["batch"]["vertices"][0]["name"] == "draft"
        assert db.get(101)["name"] == "main"
        db.discard("reject")
        db.discard("base")
        db.retain_from(7)
        with status(-13):
            db.changes(3)
        with db.watch(**f["ranked"]) as fresh:
            assert fresh.revision == 7 and fresh.initial[0]["id"] == 101
        watches = [db.watch(**f["ranked"]) for _ in range(64)]
        with status(-12):
            db.watch(**f["ranked"])
        for w in watches:
            w.close()
    with status(-1):
        db.head()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        bulk = Store(sys.argv[1], Path(work) / "bulk")
        bulk.create()
        with bulk.connect(options={"descriptor_budget": 12}) as db:
            rows = [vertex(i, "", i, [1, i], 90) for i in (1, 2)]
            assert db.append_groups([[v] for v in rows]) == 3
            assert db.maintain()["auto_compact_faults"] == 0
            assert db.storage_stats()["descriptor_budget"] == 12
            args = dict(options=dict(kind="Note", dimensions=2, vector_field="vec"),
                        query=dict(vector=[1, 1], limit=1), policy={})
            packed = dict(args, options=dict(args["options"], storage="Packed"))
            exact = db.vector_search(**packed)
            bounded = db.vector_search(**dict(packed, policy={"mode": "BoundedExact"}))
            assert bounded["cached"] and bounded["hits"] == exact["hits"]
            counters = bounded["work"]
            assert (counters["strategy"], counters["bounded"], counters["source_reads"],
                    counters["pruned"], counters["qualified"]) == ("BoundedExact", 2, 1, 1, 2)
            with status(-12):
                db.vector_search(**args, max_examined=1)
            assert db.vector_search(**args, max_examined=2)["hits"][0]["id"] == 1
            assert db.vector_search(**args, max_examined=1)["cached"]
            db.begin()
            db.stage(vertices=[vertex(2, "", 3, [1, 1], 90)])
            db.commit()
            # A fresh scan needs two examinations. Only one record changed.
            changed = db.vector_search(**args, max_examined=1)
            assert not changed["cached"] and changed["hits"][0]["id"] == 1
            db.begin()
            db.stage(vertices=[vertex(1, "", 4, [0, 1], 90), vertex(2, "", 4, [1, 1], 90)])
            db.commit()
            with status(-12):
                db.vector_search(**args, max_examined=1)
            assert db.vector_search(**args, max_examined=2)["hits"][0]["id"] == 2
            db.begin()
            db.stage(vertices=[vertex(1, "", 5, [1, 1], 90)])
            db.commit()
            db.retain_from(db.head()["revision"])
            with status(-12):
                db.vector_search(**args, max_examined=1)
            assert db.vector_search(**args, max_examined=2)["hits"][0]["id"] == 1
        join_api(Store(sys.argv[1], Path(work) / "join"))
        lexical_api(Store(sys.argv[1], Path(work) / "lexical"))
        exercise(Store(sys.argv[1], Path(work) / "notes"), Store(sys.argv[1], Path(work) / "other"))
    print("Lexical, vector and branch search, conflict, retention, memory and eight live modes passed")

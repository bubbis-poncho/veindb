import json
import sys
import vein

db = vein.Store(*sys.argv[1:])
db.create()
name = "O'Brien ☃" * 100
props = json.dumps({"price": -7, "active": True})
db.batch(vertices=[dict(id=2**64 - 1, kind="Item", name=name, props=props)])
assert db.get(2**64 - 1)["name"] == name
assert db.query("SELECT id,name,price,active,missing FROM Item WHERE name = ?", [name]) == {
    "columns": ["id", "name", "price", "active", "missing"],
    "rows": [[2**64 - 1, name, -7, True, None]],
}
try:
    db.get(0)
except vein.Error as exc:
    assert exc.status == -5
else:
    raise AssertionError("missing vertex was returned")
stmt = "SELECT price FROM Item WHERE id=?"
answers = db.query_many(stmt, [[2**64 - 1], [0]] * 32)
assert [x["rows"] for x in answers] == [[[-7]], []] * 32
for bad in ([], [[0], []], [[0], 1], [[0]] * 4097):
    try:
        db.query_many(stmt, bad)
    except vein.Error as exc:
        assert exc.status == (-12 if len(bad) == 4097 else -1)
    else:
        raise AssertionError("invalid bulk read accepted")
print("Python ABI v1 checks passed")

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier


def fails(status, fn):
    try:
        fn()
    except vein.Error as exc:
        assert exc.status == status, exc.status
        return
    raise AssertionError(f"expected {status}")


def item(i, value):
    return dict(id=i, kind="Item", name=value, props="{}")


with db.connect() as owner:
    owner.begin()
    owner.stage(vertices=[item(1, "earlier")] * 32768)
    owner.stage(vertices=[item(1, "first")] * 32768)
    fails(-12, lambda: owner.stage(vertices=[item(1, "excess")]))
    assert owner.get(1)["name"] == "first"
    owner.rollback()
    owner.begin()
    owner.stage(vertices=[item(1, "first")])
    fails(-1, lambda: owner.stage(vertices=[item(2, "second"), item(3, "bad") | {"kind": ""}]))
    fails(-5, lambda: owner.get(2))
    with owner.snapshot() as prior:
        fails(-5, lambda: prior.get(1))
        fails(-13, prior.begin)
    owner.rollback()
    fails(-5, lambda: owner.get(1))
    owner.begin()
    owner.stage(vertices=[item(1, "first"), item(2, "second")])
    owner.commit()
    sql = "select id,name from Item order by id"
    assert list(owner.rows(sql, page_size=1)) == [[1, "first"], [2, "second"], [2**64 - 1, name]]
    pending = owner.rows(sql, page_size=1)
    assert next(pending) == [1, "first"]
    gate = Barrier(3, timeout=15)

    def read(reader):
        with reader:
            for _ in range(10):
                gate.wait()
                assert reader.get(1)["name"] == "first"
                assert reader.query(sql)["rows"][0] == [1, "first"]

    held = owner.snapshot()
    with ThreadPoolExecutor(max_workers=2) as pool:
        running = [pool.submit(read, owner.snapshot()) for _ in range(2)]
        for i in range(10):
            gate.wait()
            owner.begin()
            owner.stage(vertices=[item(1, str(i))])
            owner.commit()
        for f in running:
            f.result()
    fails(-13, lambda: next(pending))
    owner.begin()
    owner.stage(vertices=[item(1, "discard")])
with held:
    assert held.get(1)["name"] == "first"
fails(-1, lambda: held.get(1))
assert db.get(1)["name"] == "9"
print("Python ABI v2 transactions, cursor replay and concurrent snapshots passed")

# Separate optimistic transactions overlap even though publication uses a
# single writer. A lock spanning the transaction would deadlock at the barrier.
with db.connect() as owner:
    fails(-1, lambda: owner.reserve_writes(0))
    fails(-1, lambda: owner.reserve_writes(8388609))
    owner.begin()
    fails(-13, lambda: owner.reserve_writes(4096))
    owner.rollback()
    with owner.optimistic():
        fails(-13, lambda: owner.reserve_writes(4096))
    with owner.snapshot() as prior:
        fails(-13, lambda: prior.reserve_writes(4096))
    owner.reserve_writes(65536)
    fails(-2, lambda: owner.reserve_writes(4096))
    gate = Barrier(4, timeout=15)

    def disjoint(i):
        with owner.optimistic() as tx:
            fails(-5, lambda: tx.get(i))
            tx.stage(vertices=[item(i, f"p{i}")])
            gate.wait()
            assert tx.get(i)["name"] == f"p{i}"
            tx.commit()
            fails(-13, tx.commit)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(disjoint, range(10, 14)))
    assert [owner.get(i)["name"] for i in range(10, 14)] == [f"p{i}" for i in range(10, 14)]

    # Both transactions depend on both rows. A write-only check would permit
    # write skew. Repeatable reads survive even after the first commit.
    gate = Barrier(2, timeout=15)

    def race(i):
        with owner.optimistic() as tx:
            assert tx.get(21-i)["name"] == f"p{21-i}"
            tx.stage(vertices=[item(i, f"winner{i}")])
            gate.wait()
            try:
                tx.commit()
            except vein.Error as exc:
                assert exc.status == -13
                assert tx.get(21-i)["name"] == f"p{21-i}"
                return False
            return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        won = list(pool.map(race, [10, 11]))
    assert sum(won) == 1
    with owner.optimistic() as tx:
        assert tx.get(2**64 - 1)["name"] == name  # oversized COPY
        fails(-13, owner.begin)
        tx.stage(vertices=[item(13, "aborted")])
    assert owner.get(13)["name"] == "p13"
    owner.begin()
    fails(-13, owner.optimistic)
    owner.rollback()
    leftover = owner.optimistic()
    leftover.stage(vertices=[item(14, "aborted on close")])

fails(-1, leftover.commit)
fails(-5, lambda: db.get(14))
for i, winner in enumerate(won, start=10):
    assert db.get(i)["name"] == (f"winner{i}" if winner else f"p{i}")
print("Optimistic transactions passed four disjoint threaded commits, one write-skew conflict and close rollback")

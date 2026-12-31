"""Preview a knowledge-base correction using the installed veindb wheel."""
import json
from pathlib import Path
import tempfile

import veindb


def note(owner, location, embedding):
    data = dict(body=f"Workshop in {location}", owner=owner, vector=embedding)
    return dict(id=1, kind="Note", name=location, props=json.dumps(data))


def member(person):
    return dict(src=person, dst=10, label="MemberOf", props="{}")


def preview(db, branch=""):
    result = db.hybrid(
        "SELECT n.id, n.name, p.name, hybrid_score(n) AS relevance FROM Note n "
        "JOIN Person p ON n.owner = p.id WHERE text_match(n.body, 'workshop') "
        "AND vector_similarity(n.vector, $embedding) > 0.5 "
        "AND graph_distance(p, $team) <= 1 ORDER BY relevance DESC LIMIT 5",
        values=dict(embedding=[1, 0], team=10), branch=branch, label="MemberOf",
        options=dict(kind="Note", text_field="body", vector_field="vector", dimensions=2),
    )
    return result["rows"]


def main():
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "knowledge"
        with veindb.open(path, create=True) as db:
            db.begin()
            db.stage(vertices=[
                dict(id=10, kind="Team", name="Events", props="{}"),
                dict(id=11, kind="Person", name="Lin", props="{}"),
                dict(id=12, kind="Person", name="Sam", props="{}"),
                note(11, "Oslo", [0, 1]),
            ], edges=[member(11)])
            db.commit()
            db.name_snapshot("before")
            db.branch("proposal", "before")
            db.edit_branch("proposal", vertices=[note(12, "Berlin", [1, 0])],
                           edges=[member(12)], unlinks=[member(11)])
            assert preview(db) == []
            result = preview(db, "proposal")
            assert result[0][:3] == [1, "Berlin", "Sam"]
            print("Preview", result)
            print("Proposed edits", db.diff("proposal")["batch"])

        with veindb.open(path) as db:
            assert preview(db, "proposal") == result
            config = dict(kind="Note", options=dict(fields=[dict(name="body")]))
            assert db.lexical_search(config=config, query=dict(text="Berlin")) == []
            with db.watch("rows", sql="SELECT name FROM Note") as watch:
                if db.compare("proposal")["conflicts"]:
                    db.discard("proposal")
                    raise RuntimeError("another edit conflicted with the proposal")
                db.merge("proposal")
                page = watch.poll()
                assert page["delta"] == [{"id": 1, "before": ["Oslo"], "after": ["Berlin"]}]
                print("Published", page)
            assert preview(db) == result
            hit, = db.lexical_search(config=config, query=dict(text="Berlin"))
            assert hit["id"] == 1
            assert db.lexical_search(config=config, query=dict(text="Oslo")) == []
            assert db.as_of(1, 2)["name"] == "Oslo"


if __name__ == "__main__":
    main()

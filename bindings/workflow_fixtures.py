"""One set of application inputs for all five clients."""
import json
from pathlib import Path
import sys


def vertex(identifier, name, stamp, vec, author):
    props = dict(stamp=stamp, vec=vec, author=author, body="blue", category="city", valid_from=stamp, valid_to=10)
    return dict(id=identifier, name=name, kind="Note", props=json.dumps(props))


def link(identifier):
    return dict(src=identifier, dst=90, label="PartOf", props="{}")


fixtures = {
    # Author 92 becomes reachable only in the proposal. The existing note
    # has the smaller ID but ranks second with cosine 3/5 and score 0.8.
    "seed": dict(vertices=[vertex(101, "original", 1, [3, 4], 92),
                           dict(id=90, name="root", kind="Topic", props="{}"),
                           dict(id=91, name="east", kind="Author", props="{}"),
                           dict(id=92, name="west", kind="Author", props="{}")],
                 edges=[link(91)], unlinks=[]),
    "edit": dict(batch=dict(vertices=[vertex(102, "corrected", 2, [1, 0], 92)],
                            edges=[link(92)], unlinks=[link(91)]),
                 deleted=[], schema=None),
    "hybrid": dict(sql="SELECT d.id, d.name, hybrid_score(d) AS relevance FROM Note d "
                       "JOIN Author a ON d.author = a.id WHERE text_match(d.body, 'blue') "
                       "AND vector_similarity(d.vec, $q) > 0.5 AND graph_distance(a, $root) <= 2 "
                       "ORDER BY relevance DESC LIMIT 5",
                   options=dict(kind="Note", text_field="body", vector_field="vec", dimensions=2),
                   label="PartOf", branch="draft", text_weight=0.0),
    "values": dict(q=[1, 0], root=90),
    "ranked": dict(mode="ranked", sql="SELECT name FROM Note ORDER BY stamp DESC LIMIT 1"),
    "memory": dict(stream=1000, id=1001, key="capital", body="Paris", source="atlas", valid_from=1),
    "recall": dict(stream=1000, at=1, text="Paris"),
}

if __name__ == "__main__":
    directory = Path(sys.argv[1])
    directory.mkdir()
    for name, obj in fixtures.items():
        (directory / (name + ".json")).write_text(json.dumps(obj, separators=(",", ":")))

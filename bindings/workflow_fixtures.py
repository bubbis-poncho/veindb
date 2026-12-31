"""One set of application inputs for all five clients."""
import json
from pathlib import Path
import sys


def vertex(identifier, name, stamp, vec, author):
    props = dict(stamp=stamp, vec=vec, author=author, body="blue", category="city", valid_from=stamp, valid_to=10)
    return dict(id=identifier, name=name, kind="Note", props=json.dumps(props))


def link(identifier):
    return dict(src=identifier, dst=90, label="PartOf", props="{}")


queries = {
    "shared": ("MATCH (a:Author)-[:PartOf]->(t:Topic)<-[:Advisor]-(b:Author) "
               "WHERE a.id = $target AND b.id = $advisor RETURN t.id AS topic"),
    "grouped": ("SELECT Note.category AS category, COUNT(*) AS n FROM Note JOIN Author "
                "ON Note.author = Author.id WHERE Note.stamp >= ? "
                "GROUP BY Note.category ORDER BY n DESC LIMIT 1"),
}

fixtures = {
    "shared_rows": dict(columns=["topic"], rows=[[90]]),
    "grouped_rows": dict(columns=["category", "n"], rows=[["city", 2]]),
    # Author 92 becomes reachable only in the proposal. The existing note
    # has the smaller ID but ranks second with cosine 3/5 and score 0.8.
    "seed": dict(vertices=[vertex(101, "original", 1, [3, 4], 92),
                           dict(id=90, name="root", kind="Topic", props="{}"),
                           dict(id=91, name="east", kind="Author", props="{}"),
                           dict(id=92, name="west", kind="Author", props="{}")],
                 edges=[link(91), dict(link(91), label="Advisor")], unlinks=[]),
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
    # Bind [1] when opening the watch. The two notes share Author 92.
    "join": dict(mode="join", sql="SELECT Author.name, COUNT(*), SUM(Note.stamp) "
                 "FROM Note JOIN Author ON Note.author = Author.id "
                 "WHERE Note.stamp >= ? GROUP BY Author.name"),
    "count_join": dict(mode="count_join", sql="SELECT COUNT(*) FROM Note JOIN Author "
                       "ON Note.author = Author.id WHERE Note.stamp >= ?"),
    "trails": dict(mode="trails", sql="MATCH (a:Author)-[:PartOf]->(t:Topic)<-[:Advisor]-(b:Author) "
                   "WHERE a.id = $target AND b.id = 91 RETURN COUNT(*)"),
    "count_page": dict(revision=3, count=2),
    "trail_page": dict(revision=3, count=1),
    "join_page": dict(delta=[dict(key="west", before=dict(count=1, sum=1),
                                  after=dict(count=2, sum=3))], revision=3),
    "reject": dict(batch=dict(vertices=[vertex(102, "rival", 3, [0, 1], 92)], edges=[], unlinks=[]),
                   deleted=[], schema=None),
    "groups": [[vertex(2001, "", 3, [0, 1], 92)], [vertex(2002, "", 4, [1, 1], 92)]],
    # The draft creates 102. Main must stay empty for this ID until merge.
    "lexical": dict(config=dict(kind="Note", options=dict(fields=[dict(name="body")], positions=True)),
                    query=dict(text="BLUE", ids=[102], snippet_bytes=64)),
    "vector": dict(options=dict(kind="Note", dimensions=2, vector_field="vec"),
                   query=dict(vector=[0, 1], limit=1), policy={}),
    "memory": dict(stream=1000, id=1001, key="capital", body="Paris", source="atlas", valid_from=1),
    "recall": dict(stream=1000, at=1, text="Paris"),
}

fixtures["small_watch"] = dict(fixtures["ranked"], max_bytes=1)
fixtures["small_join"] = dict(fixtures["join"], max_buffered_rows=1)
fixtures["limited_text"] = dict(fixtures["lexical"], query=dict(text="blue", max_bytes=1))
fixtures["limited"] = dict(fixtures["vector"], max_bytes=1)

if __name__ == "__main__":
    directory = Path(sys.argv[1])
    directory.mkdir()
    for name, sql in queries.items():
        (directory / (name + ".sql")).write_text(sql)
    for name, obj in fixtures.items():
        (directory / (name + ".json")).write_text(json.dumps(obj, separators=(",", ":")))

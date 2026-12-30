"""Run with Python after installing the veindb wheel."""
from pathlib import Path
import tempfile

import veindb


def main():
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "notes"
        with veindb.open(path, create=True) as db:
            prior = db.remember(stream=100, id=1, key="location", body="Meet in Oslo",
                                source="invitation", valid_from=1)
            db.remember(stream=100, id=2, key="location", body="Meet in Berlin",
                        source="correction", valid_from=1, supersedes=[1])
        with veindb.open(path) as db:
            old = db.recall(stream=100, text="meet", at=1, revision=prior)
            new = db.recall(stream=100, text="meet", at=1)
            assert [hit["id"] for hit in old["hits"]] == [1]
            assert [hit["id"] for hit in new["hits"]] == [2]
            for report in (old, new):
                hit = report["hits"][0]
                print(f'{hit["revision"]}  {hit["body"]}  ({hit["source"]})')


if __name__ == "__main__":
    main()

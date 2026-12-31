"""Regenerate the archived holdout from the public-domain OurAirports dump.

    python3 -B scripts/join_holdout.py DIRECTORY > scripts/join-airports.json
    https://github.com/davidmegginson/ourairports-data/tree/13cebaa9724c14e46885eaf6892fc8e81e8fde2d

The three features are exact runway end designators, communication channel
numbers, and surface strings. This is a data matching fixture only.
"""
from collections import defaultdict
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys

FILES = {
    "runways.csv": "5d057ba2b99206a03af2d070672dfeb53b3d710fae427b142fe3c4b973231815",
    "airport-frequencies.csv": "bb6811ab887f3ff5b1e3b9754ab4270a816280b00552d2ca3d5e8ffbd115d311",
}


def regenerate(root):
    def records(name):
        p = root / name
        if hashlib.sha256(p.read_bytes()).hexdigest() != FILES[name]:
            raise ValueError(f"{name} has changed")
        with p.open(encoding="utf-8-sig", newline="") as src:
            yield from csv.DictReader(src)

    attrs = defaultdict(lambda: [set(), set(), set()])
    for row in records("runways.csv"):
        if row["closed"] != "0":
            continue
        data = attrs[row["airport_ref"]]
        for col in ("le_ident", "he_ident", "surface"):
            value = row[col].strip().upper()
            if value:
                data[2 if col == "surface" else 0].add(value)
    for row in records("airport-frequencies.csv"):
        if row["frequency_mhz"]:
            value = str(Decimal(row["frequency_mhz"]).normalize())
            attrs[row["airport_ref"]][1].add(value)
    # Choose the cohort without looking at any pair matches or executor scores.
    keys = sorted((k for k, data in attrs.items() if all(data)),
                  key=lambda k: hashlib.sha256(k.encode()).digest())[:1536]
    result = [[] for _ in keys]
    for i in range(3):
        values = sorted({v for k in keys for v in attrs[k][i]})
        codes = {val: j for j, val in enumerate(values)}
        for j,k in enumerate(keys):
            result[j].append(sorted(codes[v] for v in attrs[k][i]))
    return result


def six_cases():
    data = json.loads(Path(__file__).with_name("join-airports.json").read_text())
    rows = [tuple(tuple(arm) for arm in row) for row in data]
    if len(rows) != 1536 or not all(len(row) == 3 and all(
            xs and list(xs) == sorted(set(xs)) for xs in row) for row in rows):
        raise ValueError("invalid airport input")
    yield "airports", rows[::2], rows[1::2]


def four_cases():
    for name,l,r in six_cases():
        for suffix, arms in [("channels",(0,1)), ("surfaces",(0,2))]:
            tags = {}
            n = len(l) + len(r)
            edges = []
            for side,rows in enumerate([l,r]):
                for i,row in enumerate(rows):
                    for tag,arm in zip([(0,3),(1,2)][side],arms):
                        for v in row[arm]:
                            mid = tags.setdefault((arm,v), n+len(tags))
                            edges.append((tag,i+side*len(l),mid))
            yield name+"_"+suffix,n+len(tags),edges


if __name__ == "__main__":
    print(json.dumps(regenerate(Path(sys.argv[1])),separators=(",",":")))

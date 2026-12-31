"""Generate three set queries from public Blood code. Run from VeinDB root."""
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile

REV = "c10cf22053584157fc57a2fe686d6b544c385743"
KV_SHA256 = "e388971b1f4777dc2621838d6d3ae92ca1eb188c942fc60d027d43d05ee62d1f"
GRAPH_SHA256 = "53c26bb938ab8e9e6bf63ea2fcc1928e28c41d072694e54668d98562e42a66b1"


def kv_case():
    # scripts/instance-kv samples up to 48 shared identifier-like words per
    # file in Blood's pkg/kv. Only IDs are retained in the committed input.
    raw = Path("scripts/instance-kv.json").read_bytes()
    if sha256(raw).hexdigest() != KV_SHA256:
        raise ValueError("unexpected kv incidence data")
    data = json.loads(raw)
    edges = []
    for f, word in data["edges"]:
        # Ordered token pairs co-occurring in both a non-test and a test file.
        # Both endpoints use the same vocabulary. Include diagonal pairs.
        roles = (2, 3) if data["files"][f].endswith("_tests.blood") else (0, 1)
        edges.extend((role, word, f) for role in roles)
    return "kv_couse", data["vertices"], sorted(edges)


def graph_sources():
    # Prefer the pinned local tree. Otherwise read the frozen git snapshot.
    files = {f.name: f.read_bytes() for f in sorted(Path("graph").glob("*.blood"))}
    def digest():
        return sha256(b"".join(k.encode()+b"\0"+files[k]+b"\0" for k in sorted(files))).hexdigest()
    if digest() != GRAPH_SHA256:
        archive = subprocess.check_output(["git", "archive", REV, "graph"])
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            files = {Path(f.name).name: tar.extractfile(f).read()
                     for f in tar if f.isfile() and re.fullmatch(r"graph/[^/]+\.blood", f.name)}
        if digest() != GRAPH_SHA256:
            raise ValueError("unexpected VeinDB graph sources")
    return files


def cases():
    yield kv_case()
    files = graph_sources()
    # Lexical co-occurrence only. We do not resolve declarations or receivers.
    tokens = {}
    for f, raw in files.items():
        text = re.sub(r'r#".*?"#|"(?:[^"\\]|\\.)*"|//[^\n]*', " ", raw.decode("utf-8"), flags=re.S)
        tokens[f] = (set(re.findall(r"\.([a-z][A-Za-z0-9_]{2,})\s*\(", text)),
                     set(re.findall(r"\b[A-Z][A-Za-z0-9_]{2,}\b", text)))
    # Only tokens occurring in both file classes can witness a match.
    active = {}
    for k in (0, 1):
        prod = set.union(*(ts[k] for f, ts in tokens.items() if not f.endswith("_tests.blood")))
        test = set.union(*(ts[k] for f, ts in tokens.items() if f.endswith("_tests.blood")))
        for t in sorted(prod & test):
            active[k, t] = len(files) + len(active)
    edges = []
    for i, f in enumerate(sorted(files)):
        roles = (1, 2) if f.endswith("_tests.blood") else (0, 3)
        for k, role in enumerate(roles):
            edges.extend((role, i, active[k, t]) for t in tokens[f][k] if (k, t) in active)
    n = len(files) + len(active)
    # Which non-test/test file pairs mention both a common dotted call
    # and a common capitalized token?
    yield "vein_files", n, sorted(edges)
    # Which dotted calls co-occur with which capitalized tokens in both
    # classes of file? These are the same witnesses on the other diagonal.
    yield "vein_tokens", n, sorted(((0, 3, 2, 1)[r], y, x) for r, x, y in edges)

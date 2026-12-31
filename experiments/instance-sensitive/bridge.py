#!/usr/bin/env python3
"""Four-step co-change fixture. Run from a full VeinDB checkout at c50be2e.

    python3 -B /path/to/bridge.py > /tmp/bridge-replay.json
    cmp /path/to/bridge.json /tmp/bridge-replay.json

The program reads Git and the archived graph-layout header. It never writes
to a database. All costs are logical operations on a bipartite test graph.
Python 3.11+ with only the standard library. Run without -O.
"""

from __future__ import annotations

import hashlib
import itertools
import json
from collections import defaultdict, namedtuple
from pathlib import Path
from statistics import median
import subprocess as sp
import sys

REV = "3a73bc8edd08f0c5936cd62888ca8c1f5eaf6e9a"
ENGINE = "c50be2e9d8ecb71fecfc33c7586ec17d780cb465"
HEADER = Path("experiments/graph-layout/history.jsonl")
QUERY = ("MATCH (a:Project)-[:Uses]->(l:Tech)<-[:Uses]-(x:Project)"
         "-[:Uses]->(r:Tech)<-[:Uses]-(b:Project) "
         "WHERE a.id=$a AND b.id=$b RETURN x.id")


def graph():
    log = sp.check_output(["git", "log", "--no-renames", "--no-merges",
                           "--name-only", "--format=format:@%H", REV, "--", "*.blood"],
                          text=True)
    by_commit = {}
    for line in log.splitlines():
        if line.startswith("@"):
            commit = line[1:]
            by_commit[commit] = set()
        elif line:
            by_commit[commit].add(line)
    files = sorted(set.union(*by_commit.values()))
    commits = sorted(by_commit)
    edges = [sorted(len(files)+j for j, c in enumerate(commits) if f in by_commit[c])
             for f in files]
    with HEADER.open() as fd:
        meta = json.loads(fd.readline())
    assert (len(files), len(commits), sum(map(len, edges))) == (262, 97, 601)
    assert (meta["files"], meta["commits"], meta["links"]) == (262, 97, 601)
    sample = []
    for q in meta["chosen"]:
        a, b = q["u"], q["v"]
        assert (files[a], files[b]) == (q["a"], q["b"])
        assert len(set(edges[a]) & set(edges[b])) == q["shared"]
        sample.append((a, b))
    assert len(sample) == len(set(sample)) == 24
    return files, edges, sample, hashlib.sha256(log.encode()).hexdigest()


def reverse_index(edges):
    reverse = defaultdict(list)
    for f, row in enumerate(edges):
        for c in row:
            reverse[c].append(f)
    return reverse


def oracle(edges, reverse, a):
    """Expand directed keys in the same order as root-first one-hop MATCH.

    Edges are represented by (file, commit) since every label is Uses.
    Keep the identities of all three intermediate vertices to check row order.
    Count adjacency key visits even on rejected extensions. The last projected
    endpoint predicate is evaluated only after scanning its adjacency.
    """
    scans = [0]*4
    rows = defaultdict(list)
    for l in edges[a]:
        scans[0] += 1
        e1 = (a, l)
        for x in reverse[l]:
            scans[1] += 1
            e2 = (x, l)
            if e2 == e1:
                continue
            for r in edges[x]:
                scans[2] += 1
                e3 = (x, r)
                if e3 in (e1, e2):
                    continue
                for b in reverse[r]:
                    scans[3] += 1
                    if (b, r) not in (e1, e2, e3):
                        rows[b].append((l, x, r))
    return scans, rows


def arm(edges, reverse, a):
    """Two-hop incidence relation from one endpoint, grouped by bridge."""
    grouped = defaultdict(list)
    ordered = []
    for c in edges[a]:
        for x in reverse[c]:
            if x != a:
                grouped[x].append(c)
                ordered.append((c, x))
    return dict(grouped), ordered


def checked_count(left, right):
    """Intersect the bridge keys, then subtract same-commit witnesses."""
    naive = blocked = comparisons = common = productive = 0
    if len(left) > len(right):
        left, right = right, left
    for x, u in left.items():
        v = right.get(x)
        if v is None:
            continue
        common += 1
        i = j = same = 0
        while i < len(u) and j < len(v):
            comparisons += 1
            p, q = u[i], v[j]
            i += int(p <= q)
            j += int(q <= p)
            same += int(p == q)
        naive += len(u)*len(v)
        blocked += same
        productive += int(len(u)*len(v) > same)
    return naive, blocked, comparisons, common, productive


def ordered_rows(ordered, right):
    # Emit one row per valid trail. Returning just x would conceal ordering bugs.
    return [(l, x, r) for l, x in ordered for r in right.get(x, ()) if l != r]


def semijoin_rows(edges, commits, ordered, b, first_cost):
    # Preload the final endpoint row, then keep ordinary left-to-right order.
    # No precomputed degrees. Skip x=b, which could only reuse the last edge.
    work = first_cost+len(commits[b])
    out = []
    for l, x in ordered:
        if x == b:
            continue
        work += len(edges[x])
        for r in edges[x]:
            if r != l and r in commits[b]:
                out.append((l, x, r))
    return work, out


def one_sided(edges, commits, b, groups, first_cost, expected):
    """Alternative after choosing a's arm. Preload C[b] for membership.

    Probe costs assume an optimistic index with known lengths and count
    one key probe as one operation. 'scan' charges no random point probes.
    """
    size = len(edges[b])
    fixed = first_cost + size
    scan = probes = scanned = count = 0
    for x, u in groups.items():
        if x == b:
            continue
        n = len(edges[x])
        scan += n
        if n <= size:
            scanned += n
            row, lookup = edges[x], commits[b]
        else:
            probes += size
            row, lookup = edges[b], commits[x]
        for c in row:
            if c in lookup:
                count += len(u)-int(c in u)
    assert count == expected
    return fixed+scan, fixed+scanned, probes


Row = namedtuple("Row", """
    a b dfs1 dfs2 dfs3 dfs4 dfs reverse_dfs left_keys right_keys two_keys
    left_entries right_entries left_groups right_groups grouped_bytes
    map_lookups common_groups productive_groups same_commit_comparisons
    naive same_commit legal semijoin scan_left scan_right
    adaptive_scan adaptive_probes adaptive_total adaptive_two_arms
    best_scan best_one_sided
""")


def model(edges, sample, keep):
    reverse = reverse_index(edges)
    commits = list(map(set, edges))
    arms = [arm(edges, reverse, a) for a in range(len(edges))]
    costs = [len(edges[a])+sum(len(reverse[l]) for l in edges[a]) for a in range(len(edges))]
    dfs = []
    rows = []
    for a, (left, ordered) in enumerate(arms):
        work, truth = oracle(edges, reverse, a)
        dfs.append(sum(work))
        assert sum(work[:2]) == costs[a]
        for b, (right, right_ordered) in enumerate(arms):
            naive, blocked, comparisons, common, productive = checked_count(left, right)
            exact = naive-blocked
            assert ordered_rows(ordered, right) == truth[b]
            assert exact == len(truth[b])
            lk, rk = costs[a], costs[b]
            semi, out = semijoin_rows(edges, commits, ordered, b, lk)
            assert out == truth[b]
            lscan, ls, lp = one_sided(edges, commits, b, left, lk, exact)
            rscan, rs, rp = one_sided(edges, commits, a, right, rk, exact)
            if not keep:
                continue
            # If CSR row lengths are known, expand the cheaper arm first.
            # Use that arm to decide between scanning the other arm and
            # checking bridges individually. Reverse direction is count-only.
            selected_scan, selected_probe = (ls, lp) if lk <= rk else (rs, rp)
            both = lk+rk <= selected_scan+selected_probe
            if both:
                selected_scan, selected_probe = lk+rk, 0
            payload = 8*(len(ordered)+len(right_ordered)) + 24*(len(left)+len(right))
            rows.append(Row(a, b, *work, sum(work), 0, lk, rk, lk+rk,
                            len(ordered), len(right_ordered), len(left), len(right), payload,
                            min(len(left), len(right)), common, productive, comparisons,
                            naive, blocked, exact, semi, lscan, rscan, selected_scan, selected_probe,
                            selected_scan+selected_probe, int(both), min(lscan, rscan),
                            min(ls+lp, rs+rp)))
    if not keep:
        return
    indexed = {(r.a, r.b): r._replace(reverse_dfs=dfs[r.b]) for r in rows}
    assert all(r.legal == indexed[r.b, r.a].legal for r in rows)
    return {"preselected": [indexed[pair] for pair in sample],
            "ascending": [r for (a, b), r in indexed.items() if a < b],
            "descending": [r for (a, b), r in indexed.items() if a > b],
            "equal": [r for (a, b), r in indexed.items() if a == b]}


def summarize(rows):
    wins = [r for r in rows if r.two_keys < r.dfs]
    ties = [r for r in rows if r.two_keys == r.dfs]
    losses = [r for r in rows if r.two_keys > r.dfs]
    def compact(data):
        return [[r.a, r.b, r.dfs, r.two_keys] for r in data]
    def rate(control):
        return {"two_lower": sum(r.two_keys < control(r) for r in rows),
                "equal": sum(r.two_keys == control(r) for r in rows),
                "two_higher": sum(r.two_keys > control(r) for r in rows)}
    return dict(
        queries=len(rows),
        totals={k: sum(getattr(r, k) for r in rows) for k in Row._fields[2:]},
        maximum={k: max(getattr(r, k) for r in rows)
                 for k in ("dfs", "two_keys", "map_lookups", "same_commit_comparisons",
                           "legal", "grouped_bytes", "left_entries", "right_entries")},
        median_dfs_over_two_keys=round(median(r.dfs/r.two_keys for r in rows), 6),
        maximum_two_keys_over_dfs=round(max(r.two_keys/r.dfs for r in rows), 6),
        two_lower_than_dfs=len(wins), ties_with_dfs=compact(ties), two_higher_than_dfs=compact(losses),
        naive_product_wrong=sum(r.same_commit > 0 for r in rows),
        only_one_row_per_productive_bridge_wrong=sum(r.productive_groups != r.legal for r in rows),
        empty=sum(r.legal == 0 for r in rows),
        vs_final_semijoin=rate(lambda r: r.semijoin),
        median_semijoin_over_two_keys=round(median(r.semijoin/r.two_keys for r in rows), 6),
        vs_either_dfs=rate(lambda r: min(r.dfs, r.reverse_dfs)),
        vs_best_one_sided_scan=rate(lambda r: r.best_scan),
        vs_best_one_sided_with_points=rate(lambda r: r.best_one_sided),
        vs_adaptive_with_known_degrees=rate(lambda r: r.adaptive_total),
        adaptive_higher_than_dfs=sum(r.adaptive_total > r.dfs for r in rows),
        two_plus_group_and_intersection_checks_higher_than_dfs=sum(
            r.two_keys+r.map_lookups+r.same_commit_comparisons > r.dfs for r in rows),
    )


def main():
    if not __debug__:
        sys.exit("Run without -O to keep the independent checks enabled")
    files, edges, sample, log_digest = graph()
    for mask in range(512):
        fixture = [[3+c for c in range(3) if mask & (1 << (3*a+c))] for a in range(3)]
        model(fixture, (), False)
    groups = model(edges, sample, True)
    data = dict(
        query=QUERY, reference=ENGINE, history_revision=REV, history_log_sha256=log_digest,
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        source="experiments/graph-layout/history.py, graph/pattern.blood lines 226–329 and 355–387",
        replay="Run python3 -B /path/to/bridge.py from a full VeinDB checkout. Compare stdout to bridge.json.",
        graph=dict(files=len(files), commits=97, edges=601),
        scope=[
            "Logical key counts on the file-to-commit Uses graph. No Blood or disk timings.",
            "One query per ordered endpoint pair. The preselected 24 come from the earlier fixture and overlap ascending.",
            "All 68,644 ordered pairs, including equal endpoints, and 4,608 tiny cases (512 graphs, 9 pairs each) passed exact count and (l,x,r) order checks.",
            "Each endpoint is a file. A bridge x is a different file from both endpoints. Only one label and one directed edge per file and commit pair are admitted.",
            "No generalization is implied for other orientations, repeated labels on arbitrary graphs, properties, malformed stores, cancellation, limits, or revision watches.",
            "Small roots, empty neighborhoods, LIMIT and expensive opposing fanout can favor DFS. No early stop or root lookup is modeled.",
        ],
        counters=[
            "dfs1 through dfs4 count scanned adjacency keys for each step, including rejected edge reuse. dfs is their sum, with b checked at the last step.",
            "two_keys counts two independent two-hop expansions even for equal endpoints. Repeated queries do not share expansions in the cost model.",
            "For bridge x, L and R are commit lists shared with a and b. naive sums |L||R|. same_commit sums |L intersection R|. legal is their difference.",
            "Counting also incurs one group lookup per key in the smaller bridge map and same_commit_comparisons pairs of commit IDs compared by two sorted cursors.",
            "Map construction, vertex hydration, seeks, allocation, output work and storage are separate. A real plan must charge those resources. The extra proxy adds lookup and comparison counts to the two-arm figure only.",
            "For row replay the loops check every left entry and every naive witness combination to produce legal rows. The model stores right groups and a left sequence in root order.",
            "grouped_bytes models a count-only layout with 8 bytes per commit entry plus 24 per group (bridge, offset, length). This excludes scratch, indexing, the order-preserving sequence and results. It is not peak RSS.",
            "semijoin counts preloading the opposite endpoint commit list and stopping DFS after the third step. It rejects x=b before expanding x, preserves row order and scans repeated x prefixes anew. It needs no precomputed degrees.",
            "scan_left/right count one full two-hop arm, the opposite endpoint commit list, and one scan of each distinct candidate bridge's commits excluding the other endpoint.",
            "best_scan and best_one_sided select the better orientation with hindsight. best_one_sided also permits probing bridge membership against the opposite endpoint's commits whenever that list is shorter.",
            "adaptive_total uses existing forward and reverse degrees to choose the cheaper full arm, then compares the remaining arm against scanning or probing each candidate bridge. adaptive_two_arms counts decisions to expand both.",
            "Under this optimistic count model one random point costs one sequential key. Direction changes suit scalar counts only. No degree acquisition, projection build or update is charged. Metadata must match the query's revision.",
            "A one-sided count can compute |R| and |L intersection R| while scanning each selected bridge x. With probes, test each opposite endpoint commit against x. Arithmetic needs checked wide products in production.",
        ],
        exceptions_format="[a,b,dfs,two_keys]. All DFS losses and ties are listed by direction. File IDs index the files list from zero.",
        preselected=[r._asdict() for r in groups["preselected"]],
        summaries={k:summarize(v) for k,v in groups.items()},
        files=files,
    )
    print(json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True))


if __name__ == "__main__":
    main()

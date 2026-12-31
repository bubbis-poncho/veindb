#!/usr/bin/env python3
"""A set-valued projected four-cycle inspired by Q3 in arXiv:2612.09217v2 §1.2.

Run from a VeinDB checkout with full history. Python 3.10+, no dependencies.
An implementation and a test must co-change and share a path attribute.
These simple physical alternatives do not implement Tornado or its theorem.
"""
from collections import defaultdict
from hashlib import sha256
from pathlib import PurePosixPath
import json
import subprocess as sp

REV = "c50be2e9d8ecb71fecfc33c7586ec17d780cb465"


def digest(rows):
    return sha256(json.dumps(sorted(rows), separators=(",", ":")).encode()).hexdigest()


def history():
    raw = sp.check_output(["git", "log", "--no-merges", "--no-renames", "--topo-order",
                           "--format=format:@%H", "--name-only", REV, "--", "*.blood"], text=True)
    by_commit = {}
    for line in raw.splitlines():
        if line.startswith("@"):
            commit = line[1:]
            by_commit[commit] = set()
        elif line:
            by_commit[commit].add(line)
    return by_commit


def invert(groups):
    rev = defaultdict(set)
    for k, members in groups.items():
        for x in members:
            rev[x].add(k)
    return rev


def attribute(path, mode):
    p = PurePosixPath(path)
    name = p.stem.removesuffix("_tests")
    if mode == "directory":
        return {str(p.parent)}
    if mode == "basename":
        return {name}
    if mode == "word":
        return set(name.split("_"))
    raise ValueError(mode)


def evaluate(paths, mode, window):
    # R(a,b) non-test path a changed in b. S(b,c) test path c changed in b.
    # T(c,d) test c has attribute d. U(d,a) non-test a has attribute d.
    ac = {p: bs for p, bs in paths.items() if not p.endswith("_tests.blood")}
    cc = {p: bs for p, bs in paths.items() if p.endswith("_tests.blood")}
    ad = {p: attribute(p, mode) for p in ac}
    cd = {p: attribute(p, mode) for p in cc}
    ba, bc, da, dc = map(invert, [ac, cc, ad, cd])
    # Three routing scores from input degrees only. Count the two-hop
    # candidates produced before deduplication, probes or group expansion.
    scores = {
        "commit_first_probe_attribute": sum(len(xs)*len(bc.get(b, ())) for b, xs in ba.items()),
        "attribute_first_probe_commit": sum(len(xs)*len(dc.get(d, ())) for d, xs in da.items()),
        "group_bd": sum(len(ac[a])*len(ad[a]) for a in ac) + sum(len(cc[c])*len(cd[c]) for c in cc),
    }
    chosen = min(scores, key=scores.get)
    # Independent reference, direct expansion of R,S,T with final U membership.
    out, opposite, witnesses = set(), set(), 0
    walks = checks = 0
    for a, commits in ac.items():
        for b in commits:
            for c in bc.get(b, ()):
                walks += 1
                for d in cd[c]:
                    checks += 1
                    if d in ad[a]:
                        out.add((a, c))
                        opposite.add((b, d))
                        witnesses += 1

    def project(left, right):
        pairs = set()
        attempts = 0
        for middle, xs in left.items():
            for y in right.get(middle, ()):
                attempts += len(xs)
                pairs.update((x, y) for x in xs)
        return pairs, attempts

    # Project each half to the output diagonal, then intersect distinct pairs.
    p, e = project(ba, bc)
    q, f = project(da, dc)
    assert p & q == out

    # Build labeled bags on the other diagonal. Keep each side's witnesses
    # until matched, then expand the common groups and deduplicate the output.
    def bags(commits, attrs):
        bags = defaultdict(set)
        for file in commits:
            for b in commits[file]:
                for d in attrs[file]:
                    bags[b, d].add(file)
        return bags

    u, v = bags(ac, ad), bags(cc, cd)
    shared = u.keys() & v.keys()
    assert shared == opposite
    answer = {(a, c) for bd in shared for a in u[bd] for c in v[bd]}
    assert answer == out and sum(len(u[k])*len(v[k]) for k in shared) == witnesses
    labels = sum(map(len, u.values())) + sum(map(len, v.values()))

    def probe(candidates, left, right):
        # A concrete deterministic early exit, probing in lexical order.
        found, examined = set(), 0
        for a, c in candidates:
            xs, ys = left[a], right[c]
            if len(xs) > len(ys):
                xs, ys = ys, xs
            for x in sorted(xs):
                examined += 1
                if x in ys:
                    found.add((a, c))
                    break
        assert found == out
        return examined

    work = {
        "expand_abc_then_close": walks + checks,
        "project_ac_both": e + f + min(len(p), len(q)),
        "group_bd": labels + min(len(u), len(v)) + witnesses,
        "commit_first_probe_attribute": e + probe(p, ad, cd),
        "attribute_first_probe_commit": f + probe(q, ac, cc),
    }
    assert [walks, f, labels] == list(scores.values()) and e == walks
    return dict(window=window, attribute=mode, degree_scores=scores, chosen=chosen,
                sizes=dict(zip(["R", "S", "T", "U"],
                               [sum(map(len, arm.values())) for arm in [ac, cc, cd, ad]])),
                candidates=dict(ac_commit=len(p), ac_attribute=len(q),
                                bd_non_test=len(u), bd_test=len(v), bd_labels=labels),
                distinct_ac=len(out), distinct_bd=len(opposite), witnesses=witnesses,
                output_sha256=digest(out), candidate_events=work,
                least_events=[k for k in work if work[k] == min(work.values())],
                examples=sorted(out)[:3])


def main():
    commits = history()
    paths = invert(commits)
    edges = [(c, p) for c in commits for p in commits[c]]
    assert len(commits) == 121 and len(paths) == 281 and len(edges) == 649, "check full repository history"
    baseline = dict(revision=REV, commits=len(commits), files=len(paths), links=len(edges),
                    input_sha256=digest(edges))
    result = []
    for window, by_commit in [("all", commits), ("first_24_in_topological_log", dict(list(commits.items())[:24]))]:
        for mode in ["directory", "word", "basename"]:
            result.append(evaluate(invert(by_commit), mode, window))
    # All overlapping prefixes are diagnostics, not independent samples.
    diagnostics = []
    for mode in ["directory", "word", "basename"]:
        losses, total, best_total = [], 0, 0
        prefix = {}
        for b in commits:
            prefix[b] = commits[b]
            t = evaluate(invert(prefix), mode, len(prefix))
            actual = t["candidate_events"][t["chosen"]]
            best = min(t["candidate_events"].values())
            total += actual
            best_total += best
            if actual > best:
                losses.append(dict(prefix=len(prefix), chosen=t["chosen"], events=actual,
                                   lower_event_plans=t["least_events"], best_events=best))
        diagnostics.append(dict(attribute=mode, overlapping_prefixes=len(commits),
                                chosen_events=total, fewest_events=best_total,
                                suboptimal_choices=len(losses), losses=losses))
    print(json.dumps(dict(baseline=baseline,
                          routing="Choose the lowest number of two-hop input expansions, breaking ties in score order. No joined outputs inform the decision. Diagnostics cover every nonempty prefix of the same topologically ordered commit log and are in-sample.",
                          prefix_diagnostics=diagnostics,
                          counting="Candidate events sum generated two-hop records, closure or intersection probes and any group Cartesian emissions. Common input indexing, sorting, hash construction, duplicate removal and result copies are outside the proxy. No elapsed time or RSS is measured.",
                          cases=result), indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Independent arithmetic study for VeinDB c7d6010. Python 3.11+, standard library.

Inputs are numbers *after* finite binary64 decoding. Model the engine's
scale-first normalization, left-to-right rounded accumulation, clamping,
threshold, then ID tie order. Independently compare exact mathematical
cosines by signed squared ratio. This does not execute VeinDB.
"""
from fractions import Fraction
from itertools import permutations, product
import json
import math
import random
import struct
import sys


def exact_vector(xs):
    # The binary64 denominators are powers of two. Multiplying one whole
    # vector by its positive common denominator leaves all cosines unchanged.
    ratios = [float(x).as_integer_ratio() for x in xs]
    den = max(b for _, b in ratios)
    return [a * (den // b) for a, b in ratios]


def exact_key(q, x):
    # f(t) = t |t| is strictly increasing on [-1,1]. Preserve the sign.
    a, b = map(exact_vector, (q, x))
    dot = sum(v*w for v,w in zip(a,b,strict=True))
    return Fraction(dot*abs(dot), sum(v*v for v in a)*sum(w*w for w in b))


def normalize(xs):
    if not all(math.isfinite(x) for x in xs):
        raise ValueError("nonfinite")
    scale = max(map(abs,xs))
    if not scale:
        raise ValueError("zero vector")
    components = [float(x)/scale for x in xs]
    squares = 0.0
    # Deliberately avoid sum() for floating point. Newer Python versions
    # compensate rounded sums, unlike graph/search_vectors.blood:45–63.
    for x in components:
        squares += x*x
    norm = math.sqrt(squares)
    return [x/norm for x in components]


def rounded(q, x):
    total = 0.0
    for v,w in zip(normalize(q),normalize(x),strict=True):
        total += v*w
    return min(1.0, max(-1.0, total))


def ranking(scores, minimum, strict, k):
    qualified = [i for i,v in enumerate(scores,1)
                 if v > minimum or (not strict and v == minimum)]
    qualified.sort(key=lambda i: (-scores[i-1], i))
    return dict(qualified=len(qualified), top=qualified[:k])


def query(q, rows, minimum=-1.0, strict=False, k=1):
    scores = [rounded(q,x) for x in rows]
    exact = [exact_key(q,x) for x in rows]
    cutoff = Fraction(float(minimum))
    return dict(query=q, id_1_then_2=rows, min_cosine=minimum,
                strict=strict, limit=k, binary64_scores=scores,
                binary64=ranking(scores,minimum,strict,k),
                exact=ranking(exact,cutoff*abs(cutoff),strict,k))


def is_f32(v):
    try:
        return struct.unpack('f',struct.pack('f',v))[0] == v
    except OverflowError:
        return False


def explicit():
    a = 1 << 27
    cases = {
        "false_tie": ([1,0], [[a,1],[a,0]]),
        "false_threshold": ([1,0], [[a,1],[a,0]],1.0),
        "self_under_one": ([1,1], [[1,1],[1,-1]],1.0),
        "true_tie_split": ([1,1,1], [[3,1,1],[1,1,3]]),
        "strict_reversal": ([1,1,1,0], [[a,a,3*a,1],[3*a,a,a,0]]),
        "negative": ([1,0], [[-a,0],[-a,1]],-1.0,True),
        "cancellation": ([1,1,1], [[2**56,1,-2**56],[1,0,-1]],0.0,True),
        "large_finite": ([1e300,1e300], [[1e300,1e300],[-1e300,-1e300]]),
        "underflow": ([0,1], [[1e300,1e-300],[1e300,-1e-300]],0.0,True),
    }
    result = {}
    for name,args in cases.items():
        r = query(*args)
        r['all_coordinates_fit_f32'] = all(is_f32(v) for xs in (args[0],*args[1]) for v in xs)
        result[name] = r
    return result


def corpus():
    # Deliberately constructed exact ties, then independent ordinary controls.
    # This is a stress count, not a population error rate.
    q = [1,1,1]
    total = distinct = splits = wrong = 0
    for x in product(range(1,10), repeat=3):
        y = x[::-1]
        if x == y:
            continue
        total += 1
        assert exact_key(q,x) == exact_key(q,y)
        f, g = rounded(q,x), rounded(q,y)
        splits += f != g
        wrong += f < g
    rng = random.Random(20261231)
    n = 64
    for _ in range(n):
        def vector():
            return [rng.randrange(-65536,65536) for _ in range(32)]
        r = query(vector(), [vector() for _ in range(48)], minimum=0.0, strict=True, k=8)
        distinct += r["binary64"] != r["exact"]
    return dict(permutation_pairs=total, separated_mathematical_ties=splits,
                changed_top_1=wrong, ordinary_random_queries=n,
                ordinary_random_rows_each=48, ordinary_random_dimensions=32,
                ordinary_random_top_8_or_qualification_disagreements=distinct)


def limits():
    # This describes a hypothetical new dual-code screen, not an existing kernel.
    d = 65536
    return dict(dimensions=d, signed_127_dot=d*127*127,
                unsigned_query_by_signed_candidate_127=d*255*127,
                unsigned_query_by_signed_candidate_128=d*255*128,
                both_codes_offset=d*255*255, i32_max=2**31-1,
                largest_safe_dimension_for_both_offset_i32=(2**31-1)//(255*255),
                naive_squares_overflow=not math.isfinite(1e300*1e300),
                scaled_finite=math.isfinite(rounded([1e300,1e300],[1e300,1e300])))


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    assert sys.float_info.mant_dig == 53 and sys.float_info.rounds == 1
    examples = explicit()
    for name in ('false_tie','true_tie_split','strict_reversal'):
        r = examples[name]
        assert r['binary64']['top'] != r['exact']['top'] and r['all_coordinates_fit_f32']
    for name in ('false_threshold','self_under_one','negative','cancellation','underflow'):
        r = examples[name]
        assert r['binary64']['qualified'] != r['exact']['qualified']
    assert examples['large_finite']['binary64'] == examples['large_finite']['exact']
    story = corpus()
    print(json.dumps(dict(engine_model='c7d6010073e4307986e300bbff0bd5964b039714',
                           examples=examples, diagnostic_counts=story, limits=limits()),
                     indent=2, allow_nan=False))


if __name__ == '__main__':
    main()

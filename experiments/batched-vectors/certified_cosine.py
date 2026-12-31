#!/usr/bin/env python3
"""Slow reference candidate for a separate, optional mathematical-cosine contract.

This is a numerical feasibility study. It makes no native timing claim. It uses
outward rounding at every operation on finite decoded numbers. Exact refinement
uses the original inputs, never the rounded normalized vectors. The returned
values are IDs and a qualification count, not correctly rounded cosine scores.
Run alongside cosine_oracle.py with Python 3.11+ and assertions enabled.
"""
from fractions import Fraction
from itertools import product
from math import inf, isfinite, nextafter
import json
import random

import cosine_oracle as independent


def outward(x, toward):
    if not isfinite(x):
        raise OverflowError
    v = nextafter(x, toward)
    if not isfinite(v):
        raise OverflowError
    return v


def dot_bounds(a, b):
    lo = hi = 0.0
    for v,w in zip(a,b,strict=True):
        p = v*w
        lo = outward(lo + outward(p,-inf),-inf)
        hi = outward(hi + outward(p, inf), inf)
    return lo,hi


def signed_square(x):
    return outward(x*abs(x),-inf),outward(x*abs(x),inf)


def interval(q, x):
    # Evaluate s|s|, where s is the true cosine. Assume IEEE binary64
    # round-to-nearest and gradual underflow. Weak intervals force fallback.
    try:
        al,ah = dot_bounds(q,q)
        bl,bh = dot_bounds(x,x)
        if al<=0 or bl<=0:
            return -1.0,1.0
        low = outward(al*bl,-inf)
        high = outward(ah*bh,inf)
        if low<=0:
            return -1.0,1.0
        dl,dh = dot_bounds(q,x)
        left,right = signed_square(dl)[0],signed_square(dh)[1]
        l = outward(left/(high if left>=0 else low),-inf)
        h = outward(right/(low if right>=0 else high),inf)
        return max(l,-1.0),min(h,1.0)
    except OverflowError:
        return -1.0,1.0


def refine(q, x):
    # Independent reference, rational arithmetic on every original coordinate.
    a,b = [list(map(Fraction,v)) for v in (q,x)]
    dot = sum(v*w for v,w in zip(a,b,strict=True))
    return dot*abs(dot)/(sum(v*v for v in a)*sum(w*w for w in b))


def ordinary(v):
    assert v and all(map(isfinite,v)) and any(v)
    return list(map(float,v))


def certify(q, rows, minimum=-1., strict=False, k=1):
    """One-pass sorted top-k. At most k retained states and one incoming row."""
    q = ordinary(q)
    threshold = Fraction(float(minimum))
    tlo,thi = signed_square(float(minimum))
    threshold *= abs(threshold)
    top = []
    qualified = fallbacks = 0

    class Entry:
        def __init__(self,i,x):
            self.id = i
            self.x = ordinary(x)
            self.lo,self.hi = interval(q,self.x)
            self.key = None

        def exact(self):
            nonlocal fallbacks
            if self.key is None:
                self.key = refine(q,self.x)
                fallbacks += 1
            return self.key

        def passes(self):
            if self.lo > thi:
                return True
            if self.hi < tlo:
                return False
            v = self.exact()
            return v > threshold or (not strict and v == threshold)

        def ahead_of(self,other):
            if self.lo > other.hi:
                return True
            if self.hi < other.lo:
                return False
            return (self.exact(),-self.id) > (other.exact(),-other.id)

    # Traverse in descending ID order so a tie must replace an incumbent.
    for i in range(len(rows),0,-1):
        new = Entry(i,rows[i-1])
        if not new.passes():
            continue
        qualified += 1
        if len(top)==k and not new.ahead_of(top[-1]):
            continue
        if len(top)==k:
            top.pop()
        j = len(top)
        while j and new.ahead_of(top[j-1]):
            j -= 1
        top.insert(j,new)
    return dict(qualified=qualified, top=[r.id for r in top]),fallbacks


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    report = {}

    def check(category,q,rows,minimum=-1.,strict=False,k=1):
        result,count = certify(q,rows,minimum,strict,k)
        full = independent.query(q,rows,minimum,strict,k)
        assert result==full['exact']
        for row in rows:
            lo,hi = interval(list(map(float,q)),list(map(float,row)))
            assert lo <= independent.exact_key(q,row) <= hi
        a = report.setdefault(category,dict(queries=0,rows=0,exact_refinements=0,reference_misses=0))
        a['queries'] += 1
        a['rows'] += len(rows)
        a['exact_refinements'] += count

    for r in independent.explicit().values():
        check('examples',r['query'],r['id_1_then_2'],r['min_cosine'],r['strict'],r['limit'])
    for x in product(range(1,10),repeat=3):
        if x!=x[::-1]:
            check('permutation_ties',[1,1,1],[x,x[::-1]])
    rng = random.Random(20261231)
    for _ in range(64):
        def vector():
            return [rng.randrange(-65536,65536) for _ in range(32)]
        check('ordinary',vector(),[vector() for _ in range(48)],0.,True,8)
    for shift in (-1074,-1022,-500,-120,0,120,500,1023):
        v = 2.0**shift
        for threshold,strict in product([-1.,-.5,0.,.5,1.],[False,True]):
            check('power_extremes',[v,-v],[[v,-v],[-v,v],[v,v],[v,0],[-v,0]],threshold,strict,3)
    check('dense_ties',[1,1],[[1,1]]*1024,-1.,False,5)
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()

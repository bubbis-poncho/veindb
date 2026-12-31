"""Client end-to-end, stable head, single writer. Times include Python and decoded results."""
from probe import library,store,v,query,key
import json,time,statistics

def compare(lib,n,distinct):
    with store(lib,[v(i+1,'A' if i<n else 'B',k=i%distinct) for i in range(2*n)]) as db:
        def direct():
            return db.query('SELECT COUNT(*) AS n FROM A JOIN B ON A.k=B.k')['rows'][0][0]
        def grouped(side):
            return {key(k):total for k,total in db.query(f'SELECT k, COUNT(*) AS n FROM {side} GROUP BY k')['rows'] if k is not None}
        def reduced():
            left=grouped('A')
            right=grouped('B')
            return sum(n*right.get(x,0) for x,n in left.items())
        assert n%distinct==0
        expected=n*n//distinct
        compatible=expected<=10000
        assert reduced()==expected
        if compatible: assert direct()==expected
        measurements=[]
        for i in range(21):
            order=[direct,reduced] if compatible else [reduced]
            if i%2: order.reverse()
            times={}
            for fn in order:
                start=time.perf_counter_ns()
                value=fn()
                times[fn.__name__]=(time.perf_counter_ns()-start)/1000
                assert value==expected
            measurements.append(times)
        medians={k:statistics.median(m[k] for m in measurements) for k in measurements[0]}
        ratio=statistics.median(m['direct']/m['reduced'] for m in measurements) if compatible else None
        print(json.dumps(dict(rows_per_side=n,keys=distinct,count=expected,median_us=medians,paired_ratio=ratio,samples_us=measurements)))
with library() as lib:
    for dim in ((100,1),(100,10),(100,100),(1000,100),(1000,1000),(1000,1),(10000,1)): compare(lib,*dim)

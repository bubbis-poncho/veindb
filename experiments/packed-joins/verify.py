"""Compare deterministic contents, allowing timing and environment changes."""
from pathlib import Path
import json,sys
here=Path(__file__).resolve().parent
work=Path(sys.argv[1])
if not __debug__: raise RuntimeError("Enable assertions")
def rows(p):
    data=[json.loads(line) for line in p.read_text().splitlines()]
    data[-1].pop('sqlite')
    return data
assert rows(here/'projection/results.jsonl')==rows(work/'counts.jsonl')
def clean(path):
    data=json.loads(path.read_text())
    for k in ('python','machine','sqlite'):
        data.pop(k,None)
    for record in data['results']:
        for k in ('raw_ns','median_us'):
            record.pop(k,None)
    return data
for f in ("final.json","minimal.json"):
    assert clean(here/'three'/f)==clean(work/f),f

if (here/"six/observations.jsonl").is_file():
    sys.path.insert(0,str(here/"six"))
    from run import fixtures,graph,w
    from collections import Counter
    data={}
    for name,l,r in fixtures():
        truth=w.oracle(l,r)
        assert w.execute(l,r,"mask")==truth
        inp=w.fingerprint([l,r])
        out=w.fingerprint(truth)
        n,e=graph(l,r)
        # Repeating the first predicate is idempotent under set semantics.
        prev=w.oracle([(x,y,x) for x,y,z in l],[(x,y,x) for x,y,z in r])
        assert set(truth).issubset(prev)
        data[name]=dict(name=name,n=n,edges=len(e),answers=len(truth),first_two=len(prev),input_sha=inp,output_sha=out)
    for file in ("six/observations.jsonl","six/first/observations.jsonl"):
        with (here/file).open() as f:
            assert json.loads(next(f))["sha"]==w.REV
            seen=Counter()
            for line in f:
                rec=json.loads(line)
                assert len(rec.pop('times'))==272
                assert rec.pop('rep')==seen[rec['name']]
                seen[rec['name']]+=1
                assert rec==data[rec['name']]
        if file=="six/observations.jsonl":
            assert seen==Counter({n:3 for n in data})

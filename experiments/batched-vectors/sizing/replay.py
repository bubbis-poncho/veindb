"""Audit captured native timings, control invariants, and companion simulations."""
import json, sys, math, collections, hashlib, subprocess
from pathlib import Path
from statistics import median
sys.dont_write_bytecode=True
from study import inputs, CASES, MODES, HERE, REV
if not __debug__: raise RuntimeError("Enable assertions")
def rows(path):
    return [json.loads(l) for l in path.read_text().splitlines()]
def compare(script,ref):
    assert subprocess.check_output([sys.executable,"-B",HERE.parent/script])==(HERE.parent/ref).read_bytes(),script
compare("cosine_oracle.py","cosine_oracle.json")
compare("certified_cosine.py","certified_cosine.json")
compare("summary.py","summary.jsonl")
width=rows(HERE.parent/"width.jsonl")
assert len(width)==61 and width[0]["revision"]==REV
for kind in ("slots","bytes"):
    for n in (1,2,4,8,16):
        batch=[r for r in width[1:] if r['control']==kind and r['width']==n]
        assert len(batch)==6 and all(0<=r['peak_rows']<=r['capacity'] for r in batch)
        vals=[sum(r['lookups'] for r in batch if r['shape'] not in ('identical','code'))]
        vals.extend(next(r["lookups"] for r in batch if r["shape"]==s) for s in ("code","identical"))
        print("model",kind,n,*vals)
native=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"native.jsonl"
h,*raw=rows(native)
assert h["source"]==inputs() and h['engine']==REV and h["modes"]==list(MODES)
assert h["compiler"].startswith("blood 0.0.28 ") and all(len(h[f])==64 for f in ("binary","lock","tfidf"))
assert len(raw)==2*len(CASES)
schedule=[(rep,s,b) for rep in range(2) for s,b in (CASES if rep==0 else CASES[::-1])]
timings=collections.defaultdict(list)
records={}
for (rep,shape,width),rr in zip(schedule,raw,strict=True):
    r=rr["rows"]
    assert rr["rep"]==rep and [x["mode"] for x in r]==list(range(len(MODES)))
    for i,x in enumerate(r):
        assert x["shape"]==shape and x["width"]==width
        assert x["n"]==(2 if shape in ("false_tie","true_tie","reversal") else 1023 if shape=="code" else 256 if shape=="identical" else 4096)
        assert len(x["ns"])==12 and all(type(t) is int and t>0 for t in x["ns"])
        assert len(x["qualified"])==width and all(type(t) is int and 0<=t<=x["n"] for t in x["qualified"])
        assert len(x["first_ids"])==len(x["first_scores"]) and all(math.isfinite(t) for t in x["first_scores"])
        assert 0<=x["reads"]<=x["scored"]<=x["n"]*width
        assert x["peak"]<=(2047+width if i==11 else 515 if i==10 else 511+width)
        for f in ("first_ids","first_scores","qualified"):
            assert x[f]==r[0][f]
        key=shape,width,i
        timings[key].extend(x['ns'])
        if key in records:
            for field in ("reads","scored","peak","pending","first_ids","first_scores","qualified","packed_bytes","flat_bytes"):
                assert x[field]==records[key][field],(key,field)
        else:records[key]=x
    assert r[0]["reads"]==r[1]["reads"]==r[2]["scored"]
    assert r[2]["reads"]<=r[0]["reads"] and r[3]["reads"]<=r[3]["scored"]<=r[3]["pending"]
    assert r[5]["scored"]==r[5]["reads"] and r[4]["reads"]==0
    assert r[6]["reads"]<=r[6]["scored"]<=r[6]["pending"]
    assert r[7]["reads"]==r[7]["scored"]<=r[7]["pending"]
    for f in ("reads","scored","peak","pending"):
        assert r[8][f]==r[6][f]
    assert r[9]["reads"]==0 and r[9]["scored"]==r[4]["scored"]
    for i in (10,11):
        assert r[i]["reads"]<=r[i]["scored"]<=r[i]["pending"]
    if shape=="identical":
        assert r[0]["reads"]==width*256 and r[2]["reads"]==r[3]["reads"]==256
        assert r[10]["reads"]==width//4*256 and r[11]["reads"]==256
    if shape=="filtered":assert r[0]["qualified"]==[512]*width
print("shape width | batch medians us",*MODES,"| record gets | best_scalar/four best_scalar/split4 best_scalar/larger four/split4 four/larger")
for s,b in CASES:
    ns=[median(timings[s,b,i]) for i in range(len(MODES))]
    gets=[records[s,b,i]["reads"] for i in range(len(MODES))]
    ratios=[min(ns[5],ns[7])/ns[i] for i in (8,10,11)]+[ns[8]/ns[10],ns[8]/ns[11]]
    print(s,b,"|",*(round(t/1000,2) for t in ns),"|",*gets,"|",*(round(v,3) for v in ratios))
    if records[s,b,0]["n"]==2:
        print("  ordered",records[s,b,0]["first_ids"],records[s,b,0]["first_scores"],"qualified",records[s,b,0]["qualified"])
print("Verified",len(raw),"processes,",sum(b for s,b in CASES)*2,"queries before rotation")

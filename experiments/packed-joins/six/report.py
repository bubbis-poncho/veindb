from collections import Counter,defaultdict
import json,statistics as st,sys
if not __debug__: raise RuntimeError("Enable assertions")
keys="F012 F120 F201 F021 F102 F210 Auto01 Auto12 Auto20 Pack01 Pack12 Pack20 Fuse012 Fuse120 Fuse201 Short".split()
rows=defaultdict(list)
meta={}
with open(sys.argv[1]) as f:
    env=json.loads(next(f))
    for line in f:
        rec=json.loads(line)
        name=rec.pop('name')
        rep=rec.pop('rep')
        measures=rec.pop('times')
        assert meta.setdefault(name,rec)==rec
        assert [(i,j) for i,j,ns in measures]==[(i,((16-k//2 if k%2==0 else (k+1)//2)+i+rep*5)%16) for i in range(17) for k in range(16)]
        prev=Counter((a[1],b[1]) for a,b in zip(measures,measures[1:]) if a[0]==b[0] and a[0])
        assert prev==Counter((a,b) for a in range(16) for b in range(16) if a!=b)
        assert rep==len(rows[name])
        rows[name].append({(t,i):ns for t,i,ns in measures if t})
assert len(rows)==10
print('case,edges,first_two,answers,'+','.join(keys))
for name,reps in rows.items():
    assert len(reps)==3
    r=meta[name]
    print(name,r['edges'],r['first_two'],r['answers'],*(round(st.median(x[t,i] for x in reps for t in range(1,17))/1000,1) for i in range(16)),sep=',')

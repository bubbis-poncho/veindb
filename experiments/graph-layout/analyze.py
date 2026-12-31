"""Offline check and summary of raw observations. Run python3 -B analyze.py [receipt]."""
from statistics import median as med
from math import ceil
import json, sys
from run import CASES, FILES, HERE, REV, sha, Path

def check(ok, label):
    if not ok:
        raise ValueError(label)

def mid(rows,key):
    return med(med(row[key]) for row in rows)

def ratios(rows, numerator, denominator):
    def total(r,keys,i):
        return sum(r[k][i] for k in keys.split('+'))
    return [med(total(r,numerator,i)/total(r,denominator,i) for i in range(len(r[numerator.split('+')[0]]))) for r in rows]

def observations(rows, keys, n):
    check(len(rows)==3 and sorted(r["rep"] for r in rows)==[0,1,2],"incomplete")
    for r in rows:
        for key in keys:
            check(len(r[key])==n and all(type(x) is int and x>0 for x in r[key]),key)
    return {k:mid(rows,k) for k in keys}

def hub_oracle(n):
    base=set(range(1,n+1))
    row=set(base)
    deg,patch=[],[]
    for r in range(24):
        i=r%8
        target=n//2+1+(i//2)%max(1,n//2) if i%2==0 else n+1+i//2
        if (r<8 and i%2==0) or (r>=16 and i%2):
            row.discard(target)
        elif r<8 or r>=16:
            row.add(target)
        else:
            row.add(1)
        deg.append(len(row))
        patch.append(len(row^base))
    return deg,patch

def summary(path):
    header,*data=map(json.loads,path.read_text().splitlines())
    check(header["rev"]==REV and header["sources"]=={k:sha(HERE/k) for k in FILES},'source')
    check(header["compiler"].startswith("blood 0.0.28 ") and header["lock"]=="d88b66e0a3d8c5b753be21192e97ecc930679bfd867c5ef15dfaf3976fcd34af",'build')
    check(len(data)==len(CASES)*3 and len(set((x["case"],x["rep"]) for x in data))==len(data),"schedule")
    out={}
    for name in CASES:
        rows=[r for r in data if r['case']==name]
        r=rows[0]
        if name.startswith('hub') or name=='sparse':
            keys="refresh delta direct_short direct_full now_short now_full new_short new_full stamped_short stamped_full".split()
            a=observations(rows, keys, 24)
            degree={'hub3':3,'hub32':32,'hub1024':1024}.get(name,100000)
            oracle=hub_oracle(degree)
            for x in rows:
                check(x['degree']==degree and x['sparse']==(name=='sparse') and (x["matches"],x["edits"])==oracle,name)
                check(x['first_fits']==(degree<65536) and x['cost'][-1]==0,name)
            a.update(first_cost=r["cost"][0],fits=r["first_fits"],max_edits=max(r["edits"]),build=med(x["build_ns"] for x in rows))
            for col in ["short","full"]:
                for k,compute in [("refresh","now_"),("delta","new_"),("delta","stamped_")]:
                    a[k+"+"+compute+col]=med(med(u+v for u,v in zip(x[k],x[compute+col])) for x in rows)
                a[col+"_ratio"]=ratios(rows,"refresh+now_"+col,"delta+stamped_"+col)
                a[col+"_direct_ratio"]=ratios(rows,"direct_"+col,"delta+stamped_"+col)
        elif name in ['spaced','tenant','dense']:
            a=observations(rows,['current','directory'],10)
            check(all(x["csr_bytes"]==786436 and x["directory_bytes"]==(0 if name=='dense' else 16388) for x in rows),name)
            a["ratio"]=ratios(rows,'current','directory')
        else:
            a=observations(rows,"scalar listing prefix points projected adaptive".split(),18)
            expect={'same':0,'imports':1}.get(name,15)
            deg={'wide':(32,32832),'reverse':(32832,32),'same':(32,32),'imports':(3,3),'both':(160,192)}.get(name,(32,64))
            for x in rows:
                check(x["count"]==expect and deg==(x["a_degree"],x["b_degree"]),name)
                check((x["default_fits"],x["watch_fits"])==(r["default_fits"],r["watch_fits"]),name)
            for k in ('count','scalar_work','listing_work','default_fits','watch_fits','csr_bytes'):
                a[k]=r[k]
            a['build']=med(x['build_ns'] for x in rows)
            a['degrees']=deg
            a['vs_scalar']=ratios(rows,'scalar','adaptive')
            a['vs_list']=ratios(rows,'listing','adaptive')
            a['best_direct']=min(a[k] for k in ['adaptive','points','prefix','listing','scalar'])
            if a['best_direct']>a['projected']:
                a['projected_crossover']=ceil(a['build']/(a['best_direct']-a['projected']))
        out[name]=a
    return out

if __name__=="__main__":
    print(json.dumps(summary(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'native.jsonl'),indent=2))

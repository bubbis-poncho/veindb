"""Summarize raw nanoseconds. Run from a full checkout at the pinned revision."""
from pathlib import Path
import sys,json,statistics,collections
from statistics import median
import study

folder=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent
def check(ok,label):
    if not ok: raise ValueError(label)
def samples(name):
    with (folder/name).open() as f:
        header=json.loads(next(f))
        check(header["engine"]==study.REV and header["lock"]==study.sha(Path("package.lock")), "engine")
        check(header["compiler"].startswith("blood 0.0.28 "), "compiler")
        rows=[json.loads(line) for line in f]
    return header,rows
def series(rs,keys,n):
    check(len(rs)==3 and {r["rep"] for r in rs}=={0,1,2},"replicates")
    result={}
    for k in keys:
        check(all(len(r[k])==n and all(type(x)==int and x>0 for x in r[k]) for r in rs),k)
        result[k]=median(x for r in rs for x in r[k])/1000
    return result
def by_pair(results,keys):
    obj={"pairs":len(results),"median_us":{k:median(r[k] for r in results) for k in keys}}
    for k in keys[1:]:
        ratios=[r['dfs']/r[k] for r in results]
        obj[k+"_vs_dfs"]=dict(speedup=median(ratios),wins=sum(x>1 for x in ratios),min_speedup=min(ratios))
    if len(keys)>2:
        for x,y in [('joint','semi'),('joint','probes'),('filtered','joint'),('filtered','semi')]:
            if x not in keys: continue
            ratios=[r[y]/r[x] for r in results]
            obj[x+"_vs_"+y]=dict(speedup=median(ratios),wins=sum(v>1 for v in ratios),min_speedup=min(ratios))
        obj["fastest"]=dict(collections.Counter(min(keys,key=lambda k:r[k]) for r in results))
    return obj

h,raw=samples("native.jsonl")
check(collections.Counter((r["case"],r["rep"]) for r in raw)=={(k,i):(52 if k=="history" else 1) for i in range(3) for k in study.CASES},"schedule")
result={}
for key,count in dict(g_real=6935,g_unique=2048,g_light=4096,g_skew=67328,g_repeat=65536,g_null=55296,g_empty=0,g_hot=100000000).items():
    rows=[r for r in raw if r["case"]==key]
    check(all(r['matched']==count and r["baseline_fits"]==(key!='g_hot') for r in rows),key)
    t=series(rows,['frequency']+(['ordinary'] if key!='g_hot' else []),8)
    result[key]=dict(median_us=t,matched=count,groups=rows[0]['groups'],speedup=t['ordinary']/t['frequency'] if key!='g_hot' else None)
for key in study.CASES[:8]:
    rows=[r for r in raw if r["case"]==key]
    check(all(r['rows']=={'same':0,'imports':1}.get(key,15) for r in rows),key)
    t=series(rows,['dfs','joint'],6)
    result[key]=dict(median_us=t,speedup=t['dfs']/t['joint'],examined=[rows[0]['dfs_work'],rows[0]['joint_work']])
sel=json.loads((folder/"bridge.json").read_text())["preselected"]
hist=study.make_source()[1]
check(hist["generated_source"]==h["workload"],"history fixture")
for hops,keys in [(2,['dfs','joint']),(4,['dfs','joint','probes','semi'])]:
    res=[]
    for i in range(26):
        rows=[r for r in raw if r['case']=='history' and r['i']==2*i+hops//2-1]
        if i<24:
            q=sel[i]
            n=q['legal'] if hops==4 else hist['chosen'][i]['shared']
            check(all((r['a'],r['b'],r['rows'],r['hops'])==(q['a'],q['b'],n,hops) for r in rows),"model vs native")
        t=series(rows,keys,6 if hops==2 else 4)
        res.append(dict(a=rows[0]['a'],b=rows[0]['b'],**t))
    result['history'+str(hops)]=dict(by_pair(res[:24],keys),diagnostics=res[24:])
if (folder/"holdout.jsonl").exists():
    header,raw=samples("holdout.jsonl")
    check(len(raw)==201 and len(header['cases'])==67,'schedule')
    res=[]
    keys=['dfs','joint','probes','semi','filtered']
    for i,q in enumerate(header['cases']):
        rows=[r for r in raw if r['i']==i]
        check(all((r['a'],r['b'],r['rows'])==(q['a'],q['b'],q['rows']) for r in rows),"holdout")
        t=series(rows,keys,5)
        res.append(dict(i=i,left=q['left'],rows=q['rows'],**t))
    info=by_pair(res[:64],keys)
    info['diagnostics']=res[64:]
    info['subset']={}
    for category,keep in [('empty',lambda r:r['rows']==0),('nonempty',lambda r:r['rows']>0),('all',lambda r:True)]:
        subset=[r for r in res[:64] if keep(r)]
        info['subset'][category]=dict(pairs=len(subset),trails=sum(r['rows'] for r in subset),
            speedup_vs_dfs=median(r['dfs']/r['filtered'] for r in subset),
            wins_by_more_than_5_percent=sum(r['filtered']<0.95*r['dfs'] for r in subset),
            vs_best_fixed_per_query=median(min(r['joint'],r['probes'],r['semi'])/r['filtered'] for r in subset))
    info['losses_vs_dfs']=[r for r in res[:64] if r['filtered']>r['dfs']]
    info['modes']=dict(collections.Counter('empty' if r['left']==0 else 'probe' if r['left']<=8 else 'scan' for r in res[:64]))
    result['holdout']=info
print(json.dumps(result,indent=2,sort_keys=True))

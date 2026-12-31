"""Validate and summarize raw native transactions. Run with assertions enabled."""
from collections import Counter, defaultdict
from pathlib import Path
import gzip, json, statistics, sys
if not __debug__: raise RuntimeError("Enable assertions")
modes="Auto Expand Intersect Group ProbeB ProbeD RowB RowD Local Thin Words Touched Adaptive Staged".split()
def summarize(path):
    groups=defaultdict(list)
    inputs={}
    with (gzip.open(path,"rt") if str(path).endswith(".gz") else open(path)) as f:
        env=json.loads(next(f))
        for line in f:
            rec=json.loads(line)
            name=rec.pop('case')
            rep=rec.pop('rep')
            measures=rec.pop('measurements')
            assert inputs.setdefault(name,rec)==rec
            assert [(j['turn'],j['slot']) for j in measures]==[(i,((14-k//2 if k%2==0 else (k+1)//2)+i+rep*5)%14) for i in range(15) for k in range(14)]
            prev=Counter((a["slot"],b["slot"]) for a,b in zip(measures,measures[1:]) if a["turn"]==b["turn"] and a["turn"])
            assert prev==Counter((a,b) for a in range(14) for b in range(14) if a!=b)
            assert all(j['inputs']==rec['edges'] and j['rows']==rec['answers'] and j['build_ns']<=j['ns'] for j in measures)
            assert all(j['plan']==j['slot'] for j in measures if 1<=j['slot']<=5)
            assert all(j['plan'] in (3,4,5) for j in measures if j['slot']==0)
            assert rep==len(groups[name])
            groups[name].append({(j['turn'],j['slot']):j for j in measures if j['turn']})
    assert len(inputs)==40
    assert inputs["vein_tokens"]["witnesses"]==inputs["vein_files"]["witnesses"]
    print("case,edges,witnesses,pairs,mode,median_us,build_us,peak_bytes,inputs_bytes,work,candidates,probes,paired_auto_ratio,paired_wins,ratio_rep0,ratio_rep1,ratio_rep2")
    for name,reps in groups.items():
        assert len(reps)==3
        meta=inputs[name]
        for i,mode in enumerate(modes):
            rows=[r[t,i] for r in reps for t in range(1,15)]
            assert len({tuple((k,v) for k,v in j.items() if k not in ('ns','build_ns','turn')) for j in rows})==1
            by_rep=[[r[t,0]['ns']/r[t,i]['ns'] for t in range(1,15)] for r in reps]
            ratios=sum(by_rep,[])
            row=rows[0]
            print(name,meta['edges'],meta['witnesses'],meta['answers'],mode,
                  *(round(statistics.median(j[k] for j in rows)/1000,3) for k in ("ns","build_ns")),
                  *(row[k] for k in ("peak","input_bytes","examined","candidates","probes")),
                  round(statistics.median(ratios),3),sum(x>1 for x in ratios),
                  *(round(statistics.median(r),3) for r in by_rep),sep=',')
if __name__=="__main__":summarize(Path(sys.argv[1]))

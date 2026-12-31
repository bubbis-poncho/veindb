"""Run after replay.py. Per-round timing ratios and within-process sensitivity."""
from pathlib import Path
from statistics import median
import json,sys
if not __debug__: raise RuntimeError("Enable assertions")
receipt=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name("native.jsonl")
hdr,*measurements=[json.loads(line) for line in receipt.read_text().splitlines()]
assert hdr['modes']==['current','row','shared','delayed','flat','scalar_delay','compact','scalar_compact','four','flat_four']
runs={}
for p in measurements:
    r=p["rows"]
    assert len(r)==10 and all(len(x['ns'])==10 for x in r)
    if r[0]["n"]==2:continue
    key=(r[0]['shape'],r[0]['width'])
    assert len(runs.setdefault(key,[]))==p['rep']
    runs[key].append(r)
print("""# Within-round comparisons

Each entry gives the median of 20 elapsed time ratios for the same query group within the same process and rotation. Brackets give the two individual process medians, in order. Above one favors the candidate. A four-way loop uses scalar code for any remainder, including the entire group when B < 4. These are warm samples on a shared machine.

The stronger packed scalar control is the faster by pooled median of modes 5 and 7 per case. The four-way packed and compact paths share the same decisions on these inputs. The last column compares both four-way implementations. Above one in the last column favors packed.

| Shape | B | Current packed / four-way packed | Better scalar packed / four-way packed | Compact / four-way packed | Current flat / four-way flat | Four-way flat / four-way packed |
|---|---:|---:|---:|---:|---:|---:|""")
for (shape,b),rr in runs.items():
    assert len(rr)==2
    best=min((5,7),key=lambda i:median(t for r in rr for t in r[i]['ns']))
    cells=[]
    for a,c in [(0,8),(best,8),(6,8),(4,9),(9,8)]:
        vals=[[s/t for s,t in zip(r[a]['ns'],r[c]['ns'],strict=True)] for r in rr]
        cells.append(f"{median(vals[0]+vals[1]):.2f}× [{median(vals[0]):.2f}, {median(vals[1]):.2f}]")
    print('|',shape,'|',b,'|',' | '.join(cells),'|')

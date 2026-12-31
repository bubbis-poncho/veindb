"""Recompute the aggregate table for the repository history sample."""
from analyze import observations
from run import Path,REV,HERE,sys,json
from statistics import median

def analyze(path):
    head,*rows=map(json.loads,path.read_text().splitlines())
    if head['rev']!=REV or len(rows)!=72 or len(head['chosen'])!=24:
        raise ValueError("input")
    results=[]
    for i,query in enumerate(head["chosen"]):
        group=[r for r in rows if r["i"]==i]
        if any(r["count"]!=query['shared'] or r['scalar_work']!=head['files']+head['commits']+head['links'] for r in group):
            raise ValueError("disagreement")
        values=observations(group,"scalar listing prefix points projected adaptive".split(),18)
        values.update(build=median(r['build_ns'] for r in group))
        results.append(values)
    summary={k:median(r[k] for r in results) for k in results[0]}
    for candidate in ('points','adaptive','projected'):
        ratios=[min(r['scalar'],r['listing'])/r[candidate] for r in results]
        summary[candidate+'_vs_existing']={'min':min(ratios),'median':median(ratios),'max':max(ratios)}
    summary['best_existing_vs_adaptive']=median(min(r["scalar"],r["listing"])/r['adaptive'] for r in results)
    summary['adaptive_wins_vs_existing']=sum(r["adaptive"]<min(r["scalar"],r["listing"]) for r in results)
    summary['wins_by_unprojected_method']={k:sum(r[k]==min(r[f] for f in ['listing','scalar','prefix','points','adaptive']) for r in results) for k in ['listing','scalar','prefix','points','adaptive']}
    return dict(summary=summary,per_pair=results)
if __name__=="__main__":
    print(json.dumps(analyze(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'history.jsonl'),indent=2))

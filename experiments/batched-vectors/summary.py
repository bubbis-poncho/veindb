"""Summarize companion records. Counts across shapes never share rows."""
from pathlib import Path
import json
root=Path(__file__).parent
def read(name): return [json.loads(line) for line in (root/(name+'.jsonl')).read_text().splitlines()]
a,b=read('batch_overlap'),read('deferred')
assert a[0]['revision']==b[0]['revision']
assert len(a)==len(b)==49
for cohort,shapes in [('varying',{'uniform','near','skew','overlap'}),('identical',{'identical'}),('code',{'code'})]:
    for mode in ('mixed','full','same-filter','disjoint-filter','zero-cut','k100','repeat','boundary-inclusive','boundary-strict'):
        base=[r for r in a if r.get('shape') in shapes and r.get('mode')==mode]
        dyn=[r for r in b if r.get('shape') in shapes and r.get('mode')==mode]
        report=dict(cohort=cohort,mode=mode)
        if base:
            def totals(x): return [sum(col) for col in zip(*x)]
            report.update(queries=base[0]['queries'],batch=base[0]['batch'],
                          packed_scores=sum(r['packed_scores'] for r in base),
                          shared_code_rows=totals(r['shared_code_rows'] for r in base),
                          fetches={k:totals(r['fetches'][k] for r in base) for k in base[0]['fetches']})
        if dyn:
            if base:
                assert sum(r['scalar_reads'] for r in dyn)==report['fetches']['0'][0]
                assert sum(r['row_major'] for r in dyn)==report['fetches']['0'][-1]
            report.update(scalar_reads=sum(r['scalar_reads'] for r in dyn),row_major=sum(r['row_major'] for r in dyn),
                          capacity=[p['capacity'] for p in dyn[0]['plans']],
                          payload_bound=[p['payload_bound'] for p in dyn[0]['plans']],
                          pooled={k:[sum(p[k] for p in col) for col in zip(*(r['plans'] for r in dyn))] for k in ('lookups','exact_scores','rechecks','flushes','compactions')})
        print(json.dumps(report,separators=(',',':')))

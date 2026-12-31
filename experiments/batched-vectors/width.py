"""Hold total per-job scratch or slot count constant across mixed query batches."""
from deferred import *
if __name__=='__main__':
    if not __debug__: raise RuntimeError("Enable assertion checks")
    emit(revision=REV,python=sys.version.split()[0],d=D,seed=SEED)
    for name in ('uniform','near','skew','overlap','identical','code'):
        if name=='code':
            X,Q,queries=code_workload()
        elif name=='identical':
            X=[synth(0,name)]*4096; Q=[synth(0,name)]*16
        else:
            X=[synth(i,name) for i in range(4096)]
            Q=[synth(4096+i,name) for i in range(16)]
        scored=projections(X,Q)
        mixed=[r if j%2==0 else r[::8] for j,r in enumerate(scored)]
        for width in (1,2,4,8,16):
            for policy,capacity in [('slots',256),('bytes',(39552-8*width*5)//(24+8*width))]:
                stats=[process(mixed[i:i+width],len(X),5,-1.,False,capacity) for i in range(0,len(mixed),width)]
                emit(shape=name,width=width,control=policy,capacity=capacity,payload_bound=stats[0]['payload_bound'],
                     peak_rows=max(s['peak_rows'] for s in stats),
                     **{key:sum(s[key] for s in stats) for key in ('lookups','exact_scores','rechecks','flushes','compactions','qualified')})
        del X,Q,scored,mixed

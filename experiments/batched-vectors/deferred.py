"""One-pass logical candidate simulation. See batch_overlap.py for score oracle and pinned inputs.
From VeinDB checkout, run python3 -B path/to/deferred.py > deferred.jsonl
The harness precomputes all score triples only to test many schedules. The scheduling
routine reads one row's bounds at a time and uses exact scores only during verification.
"""
from batch_overlap import *
def process(queries,n,k,cut,strict,capacity):
    B=len(queries)
    ok=(lambda x:x>cut) if strict else (lambda x:x>=cut)
    eligible=[{i for i,*_ in q} for q in queries]
    exact=[{i:v for i,v,_,_ in q} for q in queries]
    intervals=[{i:(lo,hi) for i,_,lo,hi in q} for q in queries]
    ordered=sorted(set.union(*eligible))
    cert=[[] for _ in queries]
    hits=[[] for _ in queries]
    qualified=[0]*B
    buffer=[]; fetched=0; verify=0; compactions=0; high=0; flushes=0; rechecks=0
    def allowed(j,hi,amb):
        if amb: return True
        return (len(cert[j])<k or hi>=cert[j][0]) and (len(hits[j])<k or hi>=hits[j][0][0])
    def compact():
        nonlocal compactions,buffer,rechecks
        compactions+=1
        rechecks+=sum(len(raw) for _,raw in buffer)
        keep_rows=[]
        for i,raw in buffer:
            row=[entry for entry in raw if allowed(*entry)]
            if row: keep_rows.append((i,row))
        # A native scratch arena can compact in-place, retaining source order.
        buffer=keep_rows
    def flush():
        nonlocal fetched,verify,flushes,rechecks
        if not buffer: return
        flushes+=1
        for i,values in buffer:
            need=False
            for j,hi,amb in values:
                rechecks+=1
                if not allowed(j,hi,amb): continue
                need=True
                v=exact[j][i]  # read/decode once per slot, score each survivor
                verify+=1
                if ok(v):
                    if amb: qualified[j]+=1
                    keep(hits[j],(v,-i),k)
            if need: fetched+=1
        buffer.clear()
    for i in ordered:
        if len(buffer)>=capacity:
            compact()
            # Avoid rescanning a nearly full list after every new arrival.
            if len(buffer)>capacity*3//4: flush()
        row=[]
        for j in range(B):
            if i not in eligible[j]: continue
            lo,hi=intervals[j][i]
            if not ok(hi): continue
            amb=not ok(lo)
            if not amb:
                qualified[j]+=1
                keep(cert[j],lo,k)
            if allowed(j,hi,amb): row.append((j,hi,amb))
        if row: buffer.append((i,row))
        high=max(high,len(buffer))
    flush()
    for j in range(B):
        expected=[(v,-i) for i,v in exact[j].items() if ok(v)]
        assert qualified[j]==len(expected)
        assert sorted(hits[j],reverse=True)==heapq.nlargest(k,expected)
    assert high<=capacity and fetched<=len(ordered) and fetched<=verify
    return dict(capacity=capacity,peak_rows=high,lookups=fetched,exact_scores=verify,flushes=flushes,compactions=compactions,rechecks=rechecks,
                payload_bound=8*B*k+capacity*(24+8*B),qualified=sum(qualified))
def trial(shape,scored):
    n=len(scored[0])
    full=scored[::2]
    mixed=[r if j%2==0 else r[::8] for j,r in enumerate(scored)]
    for name,batch,k,cut,strict in [
        ("mixed",mixed,5,-1.,False),("full",full,5,-1.,False),
        ("same-filter",[r[::8] for r in scored[1::2]],5,-1.,False),
        ("disjoint-filter",[r[j::8] for j,r in enumerate(scored[1::2])],5,-1.,False),
        ("zero-cut",full,5,0.,True),("k100",full,100,-1.,False),
        ("boundary-inclusive",full,5,full[2][13][1],False),
        ("boundary-strict",full,5,full[2][13][1],True)]:
        scalar=[simulate(q,k,cut,strict,0)[0] for q in batch]
        row_major=len(set.union(*scalar))
        plans=[process(batch,n,k,cut,strict,c) for c in (16,64,128,256)]
        emit(shape=shape,n=n,mode=name,queries=len(batch),k=k,minimum=cut,strict=strict,scalar_reads=sum(map(len,scalar)),row_major=row_major,plans=plans)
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
        trial(name,projections(X,Q))
        del X,Q

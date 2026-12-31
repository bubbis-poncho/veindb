"""Model logical candidate visits and full-record fetches, never elapsed time or DRAM.
Usage: from VeinDB checkout, python3 -B path/to/batch_overlap.py > output.jsonl
Python 3.11+, standard library. Read-only. Inputs via git show at pinned revision.
"""
import json, sys, re, math, heapq, subprocess, hashlib
from collections import Counter
from pathlib import Path
REV='c7d6010073e4307986e300bbff0bd5964b039714'
D, SEED, K = 384, 400009, 5
G=D*D/17592186044416.
def git(*args):
    return subprocess.check_output(['git',*args],text=True)
def source(path):
    return git('show',REV+':'+path)
def emit(**row):
    print(json.dumps(row,separators=(',',':'),allow_nan=False),flush=True)
def dot(a,b):
    v=0.
    for x,y in zip(a,b):
        v+=x*y
    return v
def unit(vec):
    s=max(map(abs,vec))
    a=[x/s for x in vec]
    n=math.sqrt(dot(a,a))
    return [x/n for x in a]
def synth(i,shape):
    # scripts/exact-fixture.blood:177 and pilot/quality.blood:5.
    if shape=='identical': i=0
    topics=32 if shape=='skew' and i%5!=0 else 512
    topic=i*7919%topics
    a,b,x=topic+1+SEED,(topic+1)%topics+1+SEED,i+1+SEED
    v=[]
    for _ in range(D):
        x,a,b=x*48271%2147483647,a*16807%2147483647,b*16807%2147483647
        z=x%127-63
        if shape!='uniform':
            z+=(128 if shape=='near' else 2)*(a%127-63)
            if shape=='overlap': z+=b%127-63
        v.append(z)
    return unit(v)
def code_workload(raw=False):
    # A real source-text retrieval proxy. Deliberately no embeddings claim.
    files=git('ls-tree','-r','--name-only',REV,'--','graph','pilot').splitlines()
    fn,tests=[],[]
    for name in sorted(p for p in files if p.endswith('.blood')):
        text=source(name)
        for frag in re.split(r'(?m)(?=^(?:(?:pub|priv) fn |test "))',text):
            if not frag.startswith(('pub fn ','priv fn ','test "')): continue
            terms=re.findall(r'[a-zA-Z][a-zA-Z_0-9]+',re.sub(r'//.*','',frag).lower())
            if len(terms)<12: continue
            if frag.startswith('test "'): tests.append((name+':'+frag.splitlines()[0], Counter(terms)))
            elif not name.endswith('_tests.blood'): fn.append(Counter(terms))
    df=Counter()
    for c in fn: df.update(c.keys())
    vocab=sorted(df,key=lambda w:(-df[w],w))[:D]
    idf=[math.log((1+len(fn))/(1+df[w]))+1 for w in vocab]
    def vectorize(c):
        vec=[(1+math.log(c[w]))*v if c[w] else 0 for w,v in zip(vocab,idf)]
        return vec if raw else unit(vec)
    pick=sorted(tests,key=lambda p: hashlib.sha256(p[0].encode()).digest())[:16]
    return [vectorize(c) for c in fn],[vectorize(c) for _,c in pick],[k for k,_ in pick]
def pack(x):
    peak=max(map(abs,x))
    code=[math.copysign(math.floor(abs(v/peak*127)+0.5),v) for v in x]
    gain=1/math.sqrt(dot(code,code))
    p=[v*gain for v in code]
    e=[a-b for a,b in zip(x,p)]
    return p,math.sqrt(dot(e,e)+G)+G
def clamp(x): return min(1.,max(-1.,x))
def projections(X,Q):
    # Scalar storage-order loop matching graph/search_vectors and search_bounds.
    qn=[math.sqrt(dot(q,q)+G)+G for q in Q]
    rows=[[] for q in Q]
    for i,x in enumerate(X):
        p,r=pack(x)
        for q,j in zip(Q,range(len(Q))):
            v=clamp(dot(x,q))
            center=clamp(dot(p,q))
            radius=r*qn[j]+4*G
            lo,hi=max(-1.,center-radius),min(1.,center+radius)
            assert lo<=v<=hi
            rows[j].append((i,v,lo,hi))
    return rows
def keep(h,z,k):
    if len(h)<k: heapq.heappush(h,z)
    elif z>h[0]: heapq.heapreplace(h,z)
def simulate(rows,k,cut,strict,tile):
    ok=(lambda x:x>cut) if strict else (lambda x:x>=cut)
    eligible=[(score,-i) for i,score,lo,hi in rows if ok(score)]
    oracle=heapq.nlargest(k,eligible)
    hits=[]; cert=[]; ids=set(); qualified=0
    # Tile zero is the shipped live-kth scan. Other tiles count eligible rows.
    # No disk reads for seeding. Each certified row is processed exactly once.
    width=tile or len(rows) or 1
    for start in range(0,len(rows),width):
        part=rows[start:start+width]
        if tile:
            for i,v,lo,hi in part:
                if ok(lo): keep(cert,lo,k)
        for i,v,lo,hi in part:
            if not ok(hi): continue
            if ok(lo) and ((len(cert)==k and hi<cert[0]) or (len(hits)==k and hi<hits[0][0])):
                qualified+=1
                continue
            ids.add(i)
            if ok(v):
                qualified+=1
                keep(hits,(v,-i),k)
    assert sorted(hits,reverse=True)==oracle
    assert qualified==len(eligible)
    return ids,qualified
def union_cost(sets,width):
    return sum(len(set().union(*sets[b:b+width])) for b in range(0,len(sets),width))
def block_test(group,block):
    # Failure control. Screening all rows against a stale kth and committing
    # all survivors without a recheck. Here only the no-threshold case k=5.
    ids=set(); hits=[]
    for start in range(0,len(group),block):
        part=group[start:start+block]
        frozen=hits[0][0] if len(hits)==K else -2.
        for i,v,lo,hi in part:
            if hi>=frozen:
                ids.add(i)
                keep(hits,(v,-i),K)
    assert sorted(hits, reverse=True)==heapq.nlargest(K,((v,-i) for i,v,_,_ in group))
    return ids
def run(shape,scored,receipt):
    n=len(scored[0])
    def slim(rows,p=0): return [r for r in rows if r[0]%8==p]
    full=scored[::2]; filtered=[slim(r) for r in scored[1::2]]
    disjoint=[slim(r,j) for j,r in enumerate(scored[1::2])]
    mixed=[r for pair in zip(full,filtered) for r in pair]
    if shape in receipt:
        reads=[len(simulate(r,K,-1.,False,0)[0]) for r in mixed]
        assert reads==receipt[shape],(shape,reads,receipt[shape])
        emit(shape=shape,n=n,mode="historical",confirmed=reads)
    for name,group,cut,k,strict in [
        ("full",full,-1.,K,False),("same-filter",filtered,-1.,K,False),
        ("disjoint-filter",disjoint,-1.,K,False),("mixed",mixed,-1.,K,False),
        ("zero-cut",full,0.,K,True),("k100",full,-1.,100,False),
        ("repeat",full[:1]*8,-1.,K,False)]:
        candidates=[{i for i,*_ in r} for r in group]
        widths=[b for b in (1,2,4,8,16) if b<=len(group)]
        def profile(sets): return [union_cost(sets,b) for b in widths]
        series={}
        for tile in [0,16,64,256,n]:
            sets=[simulate(r,k,cut,strict,tile)[0] for r in group]
            series[str(tile) if tile!=n else 'global']=profile(sets)
        if cut==-1 and k==K:
            series["stale256"]=profile([block_test(r,256) for r in group])
        distinct=profile(candidates)
        emit(shape=shape,n=n,mode=name,k=k,minimum=cut,strict=strict,queries=len(group),
             batch=widths,packed_scores=sum(map(len,candidates)),shared_code_rows=distinct,
             fetches=series)
if __name__=='__main__':
    if not __debug__: raise RuntimeError("Enable assertion checks")
    p='evidence/wave-12-14/paired.jsonl'
    raw=source(p)
    header,*refs=[json.loads(line) for line in raw.splitlines()]
    receipt={r['case']:r['reads'] for r in refs if r.get('reads')}
    emit(revision=REV,python=sys.version.split()[0],dimensions=D,seed=SEED,k=K,
         receipt=p,receipt_rev=header['rev'],sha256=hashlib.sha256(raw.encode()).hexdigest())
    for name in ('uniform','near','skew','overlap','identical','code'):
        if name=='code':
            X,Q,queries=code_workload()
            emit(shape=name,code_queries=queries)
        elif name=='identical':
            X=[synth(0,name)]*4096; Q=[synth(0,name)]*16
        else:
            X=[synth(i,name) for i in range(4096)]
            Q=[synth(4096+i,name) for i in range(16)]
        run(name,projections(X,Q),receipt)
        del X,Q

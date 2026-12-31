"""Model logical fetches, no database, no claim of a floating-point certificate."""
from math import sqrt, floor, copysign, sumprod
from statistics import mean
import heapq, json
N,D,K,Q=4096,384,5,16
def unit(vec):
    scale=max(map(abs,vec))
    out=[v/scale for v in vec]
    acc=0.
    for z in out: acc+=z*z
    norm=sqrt(acc)
    return [v/norm for v in out]
def vector(i,shape,seed):
    if shape=='identical': i=0
    topics=32 if shape=='skew' and i%5!=0 else 512
    topic=i*7919%topics
    a,b,x=topic+1+seed,(topic+1)%topics+1+seed,i+1+seed
    vs=[]
    for _ in range(D):
        x,a,b=x*48271%2147483647,a*16807%2147483647,b*16807%2147483647
        z=x%127-63
        if shape!='uniform':
            z+=(128 if shape=='near' else 2)*(a%127-63)
            if shape=='overlap': z+=b%127-63
        vs.append(z)
    return unit(vs)
def pack(x):
    peak=max(map(abs,x))
    levels=[copysign(floor(abs(z/peak*127)+0.5),z) for z in x]
    gain=1/sqrt(sumprod(levels,levels))
    stored=[z*gain for z in levels]
    r=sqrt(sum((a-b)**2 for a,b in zip(x,stored)))
    return x,stored,r
def clamp(x): return min(1.,max(-1.,x))
def run(shape,seed):
    data=[pack(vector(i,shape,seed)) for i in range(N)]
    reads=[]
    for idx in range(N,N+Q):
        q=vector(idx,shape,seed)
        nq=sqrt(sumprod(q,q))
        heap=[]
        fetched=0
        for i,(x,packed,r) in enumerate(data):
            bound=clamp(sumprod(q,packed)+r*nq+1e-10)
            if len(heap)==K and bound<heap[0][0]: continue
            fetched+=1
            item=(clamp(sumprod(q,x)),-i)
            if len(heap)<K: heapq.heappush(heap,item)
            else: heapq.heappushpop(heap,item)
        oracle=heapq.nlargest(K,((clamp(sumprod(q,x)),-i) for i,(x,_,_) in enumerate(data)))
        assert sorted(heap,reverse=True)==oracle
        if shape=='identical': assert fetched==N
        reads.append(fetched)
    print(json.dumps(dict(seed=seed,shape=shape,n=N,dimensions=D,k=K,queries=Q,mean_modeled_fetches=mean(reads),modeled_fetches=reads)),flush=True)
for seed in (200003,400009):
    for shape in ('uniform','near','skew','overlap','identical'): run(shape,seed)

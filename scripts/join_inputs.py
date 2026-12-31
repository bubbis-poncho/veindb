"""Portable packed join qualification. Reproduce the research corpus and add external data."""
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys
import join_holdout

LAB = Path("experiments/packed-joins")
sys.path.insert(0,str((LAB/"native").resolve()))
import run as research
from instance_fixtures import oracle


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pack(values):
    return struct.pack(f">{len(values)}Q",*values)


def additional():
    yield from join_holdout.four_cases()
    for n in (511,512,513):
        yield "boundary_"+str(n),2*n,[(k,i,n+i) for i in range(n) for k in range(4)]
    # Same degrees and answers, with 256 targets clustered or one per word.
    n=16384
    for stride in (1,64):
        e=[(k,i,n+i) for i in range(n) for k in (1,2)]
        e.extend((k,j*stride,2*n) for k in (1,2) for j in range(256))
        for a in range(512):
            # Two populations. The opposite posting contains one target.
            singleton=n+a%256*stride
            broad=2*n
            if (a*73)%13 < 5:
                singleton,broad=broad,singleton
            e.extend([(0,a,singleton),(3,a,broad)])
        yield "clustered" if stride==1 else "fragmented",2*n+1,e


def datasets():
    require(sha(Path("scripts/join-airports.json").read_bytes()) ==
            "392e8c1290aef27059f83d4cb78b701478d3ca26fcace3dc1a334b1202874bdc","airport digest")
    with gzip.open(LAB/"native/observations.jsonl.gz","rt") as src:
        next(src)
        frozen={r["case"]:(r["input_sha"],r["ordered_sha"],r["witnesses"]) for r in map(json.loads,src)}
    require(len(frozen)==40,"frozen study")
    for record in research.fixtures():
        name,n,e,rows,w=record
        yield encode(name,n,e,rows,w,frozen.pop(name))
    require(not frozen,"missing frozen cases")
    for name,n,e in additional():
        rows,w,_=oracle(e)
        yield encode(name,n,e,rows,w)


def encode(name,n,e,rows,w,frozen=None):
    require(len(set(e))==len(e) and all(0<=x<n and 0<=y<n and 0<=t<4 for t,x,y in e),name)
    prefix=pack([n,len(e)]+[v for edge in e for v in edge])
    answers=pack([v for row in rows for v in row])
    if frozen:
        require((sha(prefix),sha(answers),w)==frozen,(name,"research drift"))
    rel=[defaultdict(set) for _ in range(4)]
    rev=[defaultdict(set) for _ in range(4)]
    for tag,a,b in e:
        rel[tag][a].add(b)
        rev[tag][b].add(a)
    # Independent set evaluation, including cardinality and order.
    ranks={c:i for i,c in enumerate(sorted(rel[1]))}
    actual=[]
    words=0
    roots=sorted(rel[0])
    for a in roots:
        ls=set().union(*(rev[1].get(b,()) for b in rel[0][a]))
        rs=set().union(*(rev[2].get(d,()) for d in rel[3].get(a,())))
        hits=ls&rs
        words+=len({ranks[c]//64 for c in hits})
        actual.extend((a,c) for c in sorted(hits))
    require(rows==actual,(name,"literal/SQLite mismatch"))
    raw=sum(16+8*len(xs) for t in (0,3) for xs in rel[t].values())
    postings=[{ranks[c]//64 for c in cs if c in ranks} for t in (1,2) for cs in rev[t].values()]
    occ=sum(map(len,postings))
    def histogram(index):
        return sorted([degree,count] for degree,count in Counter(map(len,index.values())).items())
    stats=dict(vertices=n,edges=len(e),rows=len(rows),witnesses=w,roots=len(roots),ranked_c=len(ranks),
               source_bytes=raw,rank_bytes=24*len(ranks),posting_bytes=16*(occ+sum(map(bool,postings))),
               posting_words=occ,output_words=words,result_bytes=24*words,
               empty_rows=len(roots)-len({a for a,c in actual}),
               degrees=[[histogram(x),histogram(y)] for x,y in zip(rel,rev)],
               input_sha=sha(prefix),ordered_sha=sha(answers))
    return name,stats,prefix,answers


if __name__=="__main__":
    for key,m,_,_ in datasets():
        print(key,m["edges"],m["rows"],m["output_words"])

def ledger(m,edges):
    """Independent charge model. Sort comparison counts come from the runtime."""
    roots=[defaultdict(set) for _ in range(4)]
    for t,x,y in edges:
        roots[t][x].add(y)
    rank={c:i//64 for i,c in enumerate(sorted(roots[1]))}
    width=(len(rank)+63)//64
    columns=[defaultdict(set),defaultdict(set)]
    for i,cols in enumerate(columns):
        for c,values in roots[i+1].items():
            if c in rank:
                for v in values:
                    cols[v].add(rank[c])
    totals={}
    for slot in range(6,13):
        sparse=width>8 if slot==6 else slot>=9
        r=dict.fromkeys(('starts_b','starts_d','lists_read','score_reads','binary_probes','candidates','probes'),0)
        r.update({k:m[k] for k in ('empty_rows','ranked_c','rank_bytes','source_bytes','posting_words',
                                    'posting_bytes','result_bytes','output_words')})
        r['scratch_bytes']=8*m['roots']+(24 if sparse else 16)*width
        r['input_bytes']=r['rank_bytes']+r['source_bytes']+r['posting_bytes']
        r['peak_bytes']=r['input_bytes']+r['scratch_bytes']+r['result_bytes']
        slots=0
        for a,b in roots[0].items():
            if a not in roots[3]:
                continue
            p=[[cols.get(v,()) for v in sorted(values)]
               for values,cols in zip((b,roots[3][a]),columns)]
            flip=int(slot in (8,10))
            if slot>=11:
                left=sum(map(len,p[0]))
                r['score_reads']+=len(p[0])
                if not left:
                    continue
                right=0
                for xs in p[1]:
                    right+=len(xs)
                    r['score_reads']+=1
                    if right>=left:
                        break
                if not right:
                    continue
                flip=int(right<left)
            r['starts_d' if flip else 'starts_b']+=1
            r['lists_read']+=len(p[flip])
            r['candidates']+=sum(map(len,p[flip]))
            touched=len(set().union(*p[flip]))
            slots+=touched if sparse else width
            if sparse and not touched:
                continue
            for ys in p[1-flip]:
                r['lists_read']+=1
                if slot==12 and 8*touched<=len(ys):
                    r['probes']+=touched
                    r['binary_probes']+=touched
                else:
                    r['probes']+=len(ys)
        r['words_read']=r['candidates']+r['probes']
        r['before_sort']=m['edges']+2*m['roots']+width+slots+r['output_words']+r['score_reads']+r['lists_read']+r['words_read']
        totals[slot]=r
    return totals

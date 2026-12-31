"""Cross-check packed-plan structure and timing inputs against a Python set model."""
import collections, gzip, json, statistics, struct, sys
from pathlib import Path
from run import fixtures, digest
def audit():
    obs=Path(sys.argv[1])
    with gzip.open(obs,"rt") as fd:
        next(fd)
        data = collections.defaultdict(list)
        for line in fd:
            r=json.loads(line)
            data[r["case"]].append(r)
    print("case,ranked_C,blocks_C,rows_A,adaptive_D_starts,adaptive_B_starts,adaptive_empty,adaptive_binary_probes,output_words,distinct_pairs,words_peak,adaptive_peak")
    cases=set()
    for name,n,edges,truth,w in fixtures():
        cases.add(name)
        def pack(seq): return struct.pack(f">{len(seq)}Q",*seq)
        inp=digest(pack([n,len(edges)]+[v for e in edges for v in e]))
        out=digest(pack([v for p in truth for v in p]))
        assert len(data[name])==3
        assert all((m['input_sha'],m['ordered_sha'],m['witnesses'])==(inp,out,w) for m in data[name])
        peers=[collections.defaultdict(set) for _ in range(4)]
        for t,x,y in edges:
            peers[t][x].add(y)
        rank={v:i for i,v in enumerate(sorted(peers[1]))}
        chunks=(len(rank)+63)//64
        rev=[collections.defaultdict(set) for _ in range(2)]
        for i in range(2):
            for c,xs in peers[i+1].items():
                if c in rank:
                    for x in xs: rev[i][x].add(c)
        bsets=[{x:set(rank[c]//64 for c in cs) for x,cs in col.items()} for col in rev]
        ins=24*len(rank)+sum(16+8*len(xs) for k in (0,3) for xs in peers[k].values())
        ins+=sum(16+16*len(ws) for col in bsets for ws in col.values())
        dfirst=bfirst=empty=binary=blocks=bf=df=sf=ac=ap=0
        actual=[]
        for a,b in sorted(peers[0].items()):
            d=peers[3].get(a,set())
            if not d: continue
            opts=[(b,0),(d,1)]
            unions=[set().union(*(rev[i].get(x,set()) for x in xs)) for xs,i in opts]
            answers=unions[0]&unions[1]
            blocks+=len(set(rank[c]//64 for c in answers))
            actual.extend((a,c) for c in sorted(answers))
            postings=[[bsets[i].get(x,set()) for x in xs] for xs,i in opts]
            left,right=map(lambda p:sum(map(len,p)),postings)
            bf+=left
            df+=right
            if left: sf+=right
            if chunks<=8: continue
            if not left or not right:
                empty+=1
                continue
            flip=int(right<left)
            dfirst+=flip
            bfirst+=1-flip
            ac+=min(left,right)
            touched=len(set.union(*postings[flip]))
            for ws in postings[1-flip]:
                if 8*touched<=len(ws):
                    ap+=touched
                    binary+=touched
                else: ap+=len(ws)
        assert truth==actual
        peaks=[]
        for slot in (10,11,12,13):
            sparse=slot==11 or (slot==12 and chunks>8)
            peak=ins+8*len(peers[0])+chunks*(24 if sparse else 16)+(16*len(truth) if slot==13 else 24*blocks)
            peaks.append(peak)
            c,p=(ac,ap) if slot==12 and chunks>8 else (bf,sf if slot==11 else df)
            for rec in data[name]:
                for j in rec['measurements']:
                    if j['slot']==slot:
                        assert (j['candidates'],j['probes'],j['peak'],j['input_bytes'])==(c,p,peak,ins),(name,slot,j,c,p,peak,ins)
        print(name,len(rank),chunks,len(peers[0]),dfirst,bfirst,empty,binary,blocks,len(truth),peaks[0],peaks[2],sep=',')
    assert set(data)==cases and len(cases)==40
if __name__=="__main__": audit()

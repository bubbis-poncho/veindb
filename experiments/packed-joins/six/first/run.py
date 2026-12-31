"""Run at the pinned full VeinDB checkout with the second archive's bench."""
import struct, collections, json, sqlite3, sys, hashlib, subprocess as sp, tempfile, platform
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"three"))
import witnesses as w
if not __debug__: raise RuntimeError("Enable assertions")

def fixtures():
    for name,l,r in w.history():
        yield name,l,r
        freq=collections.Counter(t for row in l+r for t in row[2])
        def rare(xs):
            return [(a,b,tuple(t for t in c if freq[t]<=8)) for a,b,c in xs]
        yield name+"_rare",rare(l),rare(r)
    yield from w.synthetic()

def graph(left,right):
    keys={}
    edges=[]
    n=len(left)+len(right)
    for side,rows in enumerate([left,right]):
        for i,row in enumerate(rows):
            for j,vals in enumerate(row):
                for val in vals:
                    x=keys.setdefault((j,val),n+len(keys))
                    edges.append((2*j+side,i+side*len(left),x))
    assert len(edges)==len(set(edges))
    return n+len(keys),edges

def main():
    exe=Path(sys.argv[1]).resolve()
    assert w.git('rev-parse','HEAD').decode().strip()==w.REV
    base={m['name']:m for m in json.loads((Path(__file__).resolve().parents[1]/'three/final.json').read_text())['results']}
    print(json.dumps(dict(sha=w.REV,binary=hashlib.sha256(exe.read_bytes()).hexdigest(),
                          sqlite=sqlite3.sqlite_version,os=platform.platform(),blood=sp.check_output(['blood','--version'],text=True).strip())),flush=True)
    data=[]
    for name,l,r in fixtures():
        truth=w.oracle(l,r)
        assert w.execute(l,r,"mask")==truth
        inp=w.fingerprint([l,r])
        out=w.fingerprint(truth)
        if name in base: assert (inp,out)==(base[name]["input_sha256"],base[name]["output_sha256"])
        prev=w.oracle([(x,y,(0,)) for x,y,z in l],[(x,y,(0,)) for x,y,z in r])
        assert set(truth).issubset(prev)
        n,e=graph(l,r)
        meta=dict(name=name,n=n,edges=len(e),answers=len(truth),first_two=len(prev),input_sha=inp,output_sha=out)
        data.append((meta,[n,len(e)]+[v for edge in e for v in edge],[v for a,c in truth for v in [a,len(l)+c]]))
    for rep in range(3):
        for m,start,finish in (data if rep%2==0 else data[::-1]):
            with tempfile.TemporaryDirectory() as d:
                vals=start+[rep*5]+finish
                (Path(d)/'case.bin').write_bytes(struct.pack(f'>{len(vals)}Q',*vals))
                raw=sp.check_output([exe,'lab','store'],text=True,cwd=d)
            measurements=[list(map(int,l.split())) for l in raw.splitlines()]
            assert len(measurements)==272
            print(json.dumps(dict(**m,rep=rep,times=measurements),separators=(',',':')),flush=True)
if __name__=="__main__": main()

"""Run from the unmodified VeinDB checkout with a disposable release binary."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib, json, os, platform, random, sqlite3, struct, subprocess as sp, sys
from code_cases import REV, cases
here=Path(__file__).resolve().parent
sys.path[:0]=[str(Path("scripts").resolve()),str(here.parent/"projection")]
import instance_fixtures as f
from cycle_probe import controls
from collections import Counter
if not __debug__: raise RuntimeError("Enable assertions")
def digest(b):
    return hashlib.sha256(b).hexdigest()

def extra():
    yield from cases()
    for name,e in controls():
        yield name,1+max((max(x,y) for _,x,y in e),default=0),e
    # Sparse unique degrees exercise empty-word scans. Reversed C ranks
    # across groups, a last partial word, and C values found on only one arm.
    for n in (257,4097,16385):
        yield "single_"+str(n),2*n,[(k,i,n+i) for i in range(n) for k in range(4)]
    n=256
    yield "all",n+2,[(k,i,n+k//2) for i in range(n) for k in range(4)]
    n=384
    yield "opposite",2*n,[(k,i,n+((i+k)%2 if k>=2 else i%2)) for i in range(n) for k in range(4)]
    # An expensive first B union with no matching D, and vice versa.
    n=384
    for flip in range(2):
        yield "hub_"+str(flip),2*n+2,[(3-k if flip else k,i,n if k<2 else n+i+1) for k in range(4) for i in range(n)]
    # One qualifying rank per 64, one costly side and 512 queries. All C
    # ranks survive. A second family reverses the sparsity by source.
    n=8192
    for layout in ("broad_b","broad_d","alternating"):
        e=[(k,i,n+i) for i in range(n) for k in (1,2)]
        e += [(k,i,2*n) for i in range(0,n,64) for k in (1,2)]
        for a in range(512):
            b=layout=="broad_b" or (layout=="alternating" and a%2==0)
            i=(a*64+a//128)%n
            e.extend([(0,a,2*n if b else n+i),(3,a,n+i if b else 2*n)])
        yield layout,2*n+1,e
    r=random.Random(2417)
    for i,n in enumerate([1,2,63,64,65,127,128,129,513]):
        yield "random_"+str(n),2*n,sorted({(k,x,n+r.randrange(n)) for x in range(n) for k in range(4)
                   for _ in range(r.randrange(1,7) if k==1 else r.randrange(7))})

def fixtures():
    yield from f.cycles(json.loads(f.FROZEN.read_text()))
    for name,n,e in extra():
        rows,w,_=f.oracle(e)
        yield name,n,e,rows,w

def main():
    exe=Path(sys.argv[1]).resolve()
    assert sp.check_output(['git','rev-parse','HEAD'],text=True).strip()==REV
    print(json.dumps(dict(sha=REV, exe=digest(exe.read_bytes()),blood=sp.check_output(["blood","--version"],text=True).strip(),
           lock=digest(Path("package.lock").read_bytes()),cpu=next(s.split(':')[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines() if s.startswith('model name')),
           logical=os.cpu_count(),os=platform.platform(),python=platform.python_version(),sqlite=sqlite3.sqlite_version)),flush=True)
    data=list(fixtures())
    assert len(set(m[0] for m in data))==len(data)
    for rep in range(int(sys.argv[2]) if len(sys.argv)>2 else 2):
        for name,n,e,pairs,w in (data if rep%2==0 else data[::-1]):
            assert len(e)==len(set(e)) and all(0<=k<4 and 0<=x<n and 0<=y<n for k,x,y in e)
            ordered=sorted(set(pairs))
            assert pairs==ordered
            values=[n,len(e)]+[v for edge in e for v in edge]+[rep*5]+[v for p in pairs for v in p]
            buf=struct.pack(f">{len(values)}Q",*values)
            with TemporaryDirectory() as d:
                (Path(d)/'case.bin').write_bytes(buf)
                raw=sp.check_output([exe,'lab','store'],text=True,cwd=d)
            measurements=[json.loads(l) for l in raw.splitlines()]
            assert Counter((j['turn'],j['slot']) for j in measurements)==Counter((k,i) for i in range(14) for k in range(15)),name
            for j in measurements:
                assert j['rows']==len(pairs) and j['inputs']==len(e) and j['build_ns']<=j['ns'],(name,j)
            for i in range(14):
                assert len({tuple((k,v) for k,v in j.items() if k not in ('ns','build_ns','turn')) for j in measurements if j['slot']==i})==1,(name,i)
            print(json.dumps(dict(case=name,rep=rep,n=n,edges=len(e),answers=len(pairs),witnesses=w,
                  input_sha=digest(buf[:16+24*len(e)]),ordered_sha=digest(buf[24+24*len(e):]),measurements=measurements),
                  separators=(',',':')),flush=True)
if __name__=="__main__": main()

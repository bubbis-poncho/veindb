"""Run at the VeinDB checkout root. The study never writes to the checkout."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib, json, os, platform, shutil, struct, subprocess as sp, sys, tempfile
sys.dont_write_bytecode=True
from batch_overlap import code_workload, REV
HERE=Path(__file__).resolve().parent
CASES=[("false_tie",4),("true_tie",4),("reversal",4),
       ("uniform",1),("uniform",8),("uniform",32),("near",8),("overlap",8),
       ("skew",8),("filtered",8),("threshold",8),("wide_k",8),("identical",16),
       ("code",1),("code",3),("code",4),("code",7),("code",8),("code",16)]
MODES=("current","row","shared","delayed","flat","scalar_delay","compact","scalar_compact","four","flat_four")
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def inputs():
    return {f:sha(HERE/f) for f in ("batch.blood","driver.blood","study.py","batch_overlap.py")}
def generate(root):
    x,q,_=code_workload(raw=True)
    assert (len(x),len(q))==(1023,16)
    with (root/"code.bin").open("wb") as f:
        for v in x+q:f.write(struct.pack(">384d",*v))
def archive(root):
    with tempfile.TemporaryFile() as f:
        sp.run(["git","archive",REV],stdout=f,check=True)
        f.seek(0)
        sp.run(["tar","-xf","-"],stdin=f,cwd=root,check=True)
    shutil.copyfile(HERE/"batch.blood",root/"graph/lab_batch.blood")
    shutil.copyfile(HERE/"driver.blood",root/"pilot/main.blood")
    for args in (["check"],["lint"],["build","pilot.main","--release","-o","./batch-probe"]):
        status=sp.call(["blood","--frozen",*args],cwd=root)
        if status:raise SystemExit(status)
def cli(*args):
    return sp.check_output(args,text=True).strip()
def measure(root,output,compiler):
    assert (root/"pilot/main.blood").read_bytes()==(HERE/"driver.blood").read_bytes()
    assert (root/"graph/lab_batch.blood").read_bytes()==(HERE/"batch.blood").read_bytes()
    binary=root/"batch-probe"
    cpu=next(l.split(":",1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name"))
    with output.open("x") as f:
        def save(row):
            print(json.dumps(row,separators=(",",":"),allow_nan=False),file=f,flush=True)
        save(dict(engine=REV,binary=sha(binary),source=inputs(),tfidf=sha(root/"code.bin"),
                  compiler=compiler,lock=sha(root/"package.lock"),cpu=cpu,platform=platform.platform(),
                  visible=len(os.sched_getaffinity(0)),time=datetime.now(timezone.utc).isoformat(),
                  modes=MODES,load=os.getloadavg()))
        for rep in range(2):
            for shape,width in (CASES if rep==0 else CASES[::-1]):
                print(rep,shape,width,flush=True)
                with tempfile.TemporaryDirectory() as work:
                    lines=sp.check_output([binary,shape,str(width),Path(work)/"store"],cwd=root,text=True)
                results=list(map(json.loads,lines.splitlines()))
                assert len(results)==len(MODES)
                save(dict(rep=rep,rows=results))
if __name__=="__main__":
    if not __debug__:raise RuntimeError("Enable assertions")
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)
        archive(root)
        generate(root)
        measure(root,Path(sys.argv[1]),cli("blood","--version"))

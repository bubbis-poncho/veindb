"""Run from the root of a repository containing VeinDB revision REV. Python 3.11+ on Linux."""
from pathlib import Path
import hashlib, json, os, platform, shutil, subprocess as sp, sys, tempfile, time
from datetime import datetime, timezone

HERE=Path(__file__).resolve().parent
REV="3a73bc8edd08f0c5936cd62888ca8c1f5eaf6e9a"
FILES={"lab.blood":"pilot/lab.blood","main.blood":"pilot/main.blood","probe.blood":"graph/lab.blood"}
CASES="small medium large fan wide reverse both same imports hub3 hub32 hub1024 hub100k sparse dense spaced tenant".split()
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def compile_lab(root):
    with tempfile.TemporaryFile() as f:
        sp.run(["git","archive",REV],stdout=f,check=True)
        f.seek(0)
        sp.run(["tar","-xf","-"],stdin=f,cwd=root,check=True)
    for name,dest in FILES.items():
        shutil.copyfile(HERE/name,root/dest)
    for args in [["pkg","fetch"],["--frozen","check"],["--frozen","lint"],
                 ["--frozen","build","pilot.main","--release","-o","./lab"]]:
        sp.run(["blood",*args],cwd=root,check=True)

def collect(root, dest):
    if any(sha(HERE/k)!=sha(root/v) for k,v in FILES.items()):raise ValueError("archive overlay mismatch")
    tool=sp.check_output(["blood","--version"],text=True).strip()
    if not tool.startswith("blood 0.0.28 "):raise ValueError(tool)
    if sha(root/"package.lock")!="d88b66e0a3d8c5b753be21192e97ecc930679bfd867c5ef15dfaf3976fcd34af":raise ValueError("lock")
    cpu=next(x.split(":",1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines() if x.startswith("model name"))
    with dest.open("x") as f:
        def save(**fields):
            print(json.dumps(fields),file=f,flush=True)
        save(rev=REV,compiler=tool,start=datetime.now(timezone.utc).isoformat(),cpu=cpu,platform=platform.platform(),
             cpus=len(os.sched_getaffinity(0)),binary=sha(root/"lab"),lock=sha(root/"package.lock"),
             sources={name:sha(HERE/name) for name in FILES})
        for rep in range(3):
            order=CASES if rep==0 else CASES[::-1] if rep==1 else CASES[8:]+CASES[:8]
            for case in order:
                start=time.monotonic()
                with tempfile.TemporaryDirectory() as work:
                    result=json.loads(sp.check_output([root/"lab","graph-probe",case,Path(work)/"source"],text=True))
                save(case=case,rep=rep,load=os.getloadavg(),**result)
                print(rep,case,round(time.monotonic()-start,2),flush=True)

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        compile_lab(root)
        collect(root,Path(sys.argv[1] if len(sys.argv)>1 else "repeat.jsonl"))

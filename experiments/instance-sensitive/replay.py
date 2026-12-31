"""Reproduce the non-timing evidence. Run at c50be2e from a full checkout."""
import sys, tempfile, subprocess as sp, json, shutil
from pathlib import Path
import study,holdout

here=Path(__file__).resolve().parent
def verify(a,b,what):
    if a!=b: raise ValueError(what)
    print("verified",what,flush=True)
if not __debug__: raise RuntimeError("Run with Python assertions enabled")
verify(sp.check_output(["git","rev-parse","HEAD"],text=True).strip(),study.REV,"revision")
for name,output in [("cycle","cycle"),("verify_cycle","sqlite"),("bridge","bridge"),("summarize","summary")]:
    actual=sp.check_output([sys.executable,"-B",here/(name+".py")])
    verify(json.loads(actual),json.loads((here/(output+".json")).read_bytes()),output)
with tempfile.TemporaryDirectory() as work:
    root=Path(work)
    shutil.copyfile(here/"sql_model.py",root/"sql_model.py")
    sp.run([sys.executable,"-B",root/"sql_model.py"],check=True)
    for name in ("real.blood","sql_model.json"):
        verify(study.sha(here/name),study.sha(root/name),name)
for label in ("native","holdout"):
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)
        with (here/(label+".jsonl")).open() as f:
            h=json.loads(next(f))
        if label=="native":
            data=study.compile_study(root)
            verify(h["workload"],data["generated_source"],"history")
            sources={p.name:study.sha(p) for p in (root/(s+".blood") for s in list(study.FILES.values())+["pilot/lab_cochange"])}
        else:
            verify(holdout.config(root),h["cases"],"holdout inputs and counts")
            sources={name:study.sha(root/name) for name in h["source"]}
        verify(sources,h["source"],label+" generated code")
        verify(study.sha(root/"package.lock"),h["lock"],label+" package lock")

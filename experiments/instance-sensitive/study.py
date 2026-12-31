"""Run from a full checkout with the pinned Blood compiler and fetched locked kv."""
from pathlib import Path
import datetime, hashlib, json, os, platform, shutil, subprocess as sp, sys, tempfile
ROOT=Path.cwd()
HERE=Path(__file__).resolve().parent
REV="c50be2e9d8ecb71fecfc33c7586ec17d780cb465"
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/"experiments/graph-layout"))
from history import make_source
CASES="small both same imports large wide reverse fan history g_real g_unique g_light g_skew g_repeat g_null g_empty g_hot".split()
FILES={"cases":"pilot/main","group":"graph/relational_exec","rows":"graph/lab_rows","sql_case":"pilot/lab_sql","real":"pilot/lab_real"}
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def compile_study(tmp):
    if sp.check_output(["git","rev-parse","HEAD"],text=True).strip()!=REV:
        raise ValueError(f"Use a checkout at {REV}")
    with tempfile.TemporaryFile() as f:
        sp.run(["git","archive",REV],stdout=f,check=True)
        f.seek(0)
        sp.run(["tar","-xf","-"],stdin=f,cwd=tmp,check=True)
    for name,dest in FILES.items():
        if name=="cases":
            target=tmp/"pilot/main.blood"
            target.write_text(target.read_text().replace('let args = std.os.args()', 'let args = std.os.args()\n        if args.len() == 3 && args[0] == "instance-lab" { lab_main(args[1],args[2])?; return }')+
                              "\n"+(HERE/"cases.blood").read_text().split("\n",1)[1])
        elif name=="group":
            with (tmp/(dest+".blood")).open("a") as f:
                f.write("\n"+(HERE/"group.blood").read_text().split("\n",1)[1])
        else: shutil.copyfile(HERE/(name+".blood"),tmp/(dest+".blood"))
    src,header=make_source()
    src=src.replace('fails { vein.Error','fails { Failure, vein.Error')
    src=src[:src.index('        let t = vein.lab_pairs')]+'''        for four in [false,true] {
            let t = row_trial(mut db,q[0],q[1],q[2],four,false)?
            std.sys.Stdio.write_out("${std.json.encode(t)}\\n")?
        }
    }
}
'''
    src=src.replace("    for q in queries {","    queries.push([69,144,0])\n    queries.push([144,69,0])\n    for q in queries {")
    (tmp/"pilot/lab_cochange.blood").write_text(src)
    return header

def call(tmp,*args):
    status=sp.call(["blood","--frozen",*args],cwd=tmp)
    if status: raise SystemExit(status)

def launch(tmp,output,header):
    exe=tmp/"experiment"
    cpu=next(l.split(":",1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name"))
    with output.open("x") as f:
        def save(data):
            print(json.dumps(data,separators=(",",":")),file=f,flush=True)
        save(dict(engine=REV,binary=sha(exe),source={p.name:sha(p) for p in (tmp/(s+".blood") for s in list(FILES.values())+["pilot/lab_cochange"])},
                  host=platform.platform(),cpu=cpu,cpus=len(os.sched_getaffinity(0)),time=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  compiler=sp.check_output(["blood","--version"],text=True).strip(),lock=sha(tmp/"package.lock"),workload=header["generated_source"]))
        for rep in range(3):
            for case in (CASES if rep%2==0 else CASES[::-1]):
                print("trial",rep,case,flush=True)
                with tempfile.TemporaryDirectory() as work:
                    lines=sp.check_output([exe,"instance-lab",case,Path(work)/"store"],text=True,cwd=tmp).splitlines()
                if len(lines)!=(52 if case=="history" else 1): raise ValueError(("cardinality",case))
                for i,line in enumerate(lines):
                    save(dict(rep=rep,case=case,i=i,**json.loads(line)))

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="veindb-instance-") as work:
        tmp=Path(work)
        h=compile_study(tmp)
        call(tmp,"build","pilot.main","--release","-o","./experiment")
        call(tmp,"check")
        call(tmp,"lint")
        launch(tmp,Path(sys.argv[1]),h)

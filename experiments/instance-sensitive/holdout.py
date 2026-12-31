"""Extra queries from current history and diagnostic counterexamples. Run beside study.py."""
from study import *
import history, itertools, ast
def config(root):
    history.REV=REV
    head=compile_study(root)
    assert (head["files"],head["commits"],head["links"])==(281,121,649)
    path=root/"pilot/lab_cochange.blood"
    src=path.read_text()
    def vector(name):
        return ast.literal_eval(src.split(f"let {name}: Vec<u64> = ")[1].splitlines()[0])
    pairs=list(zip(vector("sources"),vector("targets")))
    files=sorted({l for l in sp.check_output(["git","log","--no-renames","--no-merges","--name-only","--format=format:@%H",REV,"--","*.blood"],text=True).splitlines() if l and not l.startswith("@")})
    assert len(files)==281
    # Rank by the ordered names only. Exclude all of the first study's named pairs.
    initial=json.loads((ROOT/"experiments/graph-layout/history.jsonl").open().readline())
    old={frozenset((q["a"],q["b"])) for q in initial['chosen']}
    old.add(frozenset(("graph/failure_multilevel_tests.blood","graph/search.blood")))
    def order(q):
        return hashlib.sha256((files[q[0]]+"\0"+files[q[1]]).encode()).digest()
    chosen=sorted((q for q in itertools.permutations(range(281),2) if frozenset((files[q[0]],files[q[1]])) not in old),key=order)[:64]
    a,b=map(files.index,["graph/failure_multilevel_tests.blood","graph/search.blood"])
    chosen.extend([(a,b),(b,a),(b,b)])
    visits=[{r for x,r in pairs if x==v} for v in range(281)]
    info=[]
    for a,b in chosen:
        left=set()
        exact=[]
        for l in sorted(visits[a]):
            for x in range(281):
                if x in (a,b) or l not in visits[x]: continue
                left.add(x)
                for r in sorted(visits[x]&visits[b]-{l}):
                    exact.append(x)
        info.append(dict(a=a,b=b,left=len(left),rows=len(exact),path=[files[a],files[b]]))
    mid=src.index("    let queries:")
    src=src[:mid]+f"    let queries: Vec<Vec<u64>> = {[[a,b,0] for a,b in chosen]}\n"+src[src.index('    for q in queries'):]
    path.write_text(src.replace('for four in [false,true]','for four in [true]'))
    # The array and adjacency guards still exceed this fixed fixture's maxima.
    path=root/"graph/lab_rows.blood"
    path.write_text(path.read_text().replace('> 601','> 649').replace('359 vertices','402 vertices'))
    shutil.copyfile(HERE/"adaptive.blood",root/"graph/lab_filtered.blood")
    path=root/"pilot/main.blood"
    src=path.read_text().replace('    semi_work: u64 = 0,','    semi_work: u64 = 0,\n    filtered: Vec<u64> = [],\n    filtered_work: u64 = 0,')
    src=src.replace('if four { 4 } else { 2 }\n    let rounds','if four { 5 } else { 2 }\n    let rounds')
    src=src.replace('if four { 4 } else { 6 }','if four { 5 } else { 6 }')
    src=src.replace('else if four { db.lab_bridge','else if strategy == 4 { db.lab_filtered(stmt,a,b,wide)? }\n                else if four { db.lab_bridge')
    src=src.replace('else { t.semi.push','else if strategy == 4 { t.filtered.push(elapsed); t.filtered_work = answer.stats.examined }\n            else { t.semi.push')
    path.write_text(src.replace('db.lab_bridge(stmt,a,b,1,normal)','db.lab_filtered(stmt,a,b,normal)'))
    return info
if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="veindb-holdout-") as work:
        tmp=Path(work)
        info=config(tmp)
        call(tmp,"build","pilot.main","--release","-o","./experiment")
        call(tmp,"check")
        call(tmp,"lint")
        exe=tmp/"experiment"
        cpu=next(l.split(":",1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name"))
        with Path(sys.argv[1]).open("x") as f:
            def save(o): print(json.dumps(o,separators=(",",":")),file=f,flush=True)
            save(dict(engine=REV,binary=sha(exe),source={p:sha(tmp/p) for p in ["graph/lab_filtered.blood","graph/lab_rows.blood","pilot/lab_cochange.blood","pilot/main.blood"]},
                      cases=info,cpu=cpu,cpus=len(os.sched_getaffinity(0)),time=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      compiler=sp.check_output(["blood","--version"],text=True).strip(),lock=sha(tmp/"package.lock")))
            for rep in range(3):
                with tempfile.TemporaryDirectory() as work:
                    lines=sp.check_output([exe,"instance-lab","history",Path(work)/"store"],text=True,cwd=tmp).splitlines()
                assert len(lines)==len(info)==67
                for i,line in enumerate(lines):
                    o=json.loads(line)
                    assert all(o[k]==info[i][k] for k in ("a","b","rows"))
                    save(dict(rep=rep,i=i,**o))
                print("trial",rep,"matched",len(lines),flush=True)

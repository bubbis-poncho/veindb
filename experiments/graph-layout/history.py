"""Generate and run a real file-cochange fixture from the pinned public VeinDB checkout."""
from run import HERE,REV,FILES,Path,sp,tempfile,hashlib,sha,compile_lab
import datetime,itertools,json,sys,os,statistics

def make_source():
    text=sp.check_output(["git","log","--no-renames","--no-merges","--name-only","--format=format:@%H",REV,"--","*.blood"],text=True)
    by_commit={}
    for line in text.splitlines():
        if line.startswith("@"):
            commit=line[1:]
            by_commit[commit]=set()
        elif line:
            by_commit[commit].add(line)
    files=sorted(set.union(*by_commit.values()))
    commits=sorted(by_commit)
    neigh=[{len(files)+i for i,c in enumerate(commits) if f in by_commit[c]} for f in files]
    # Stratify sparse and frequently touched pairs separately, by actual overlap.
    pairs=list(itertools.combinations(range(len(files)),2))
    def cost(p):
        a,b=p
        return len(neigh[a])+len(neigh[b]),a,b
    chosen=[]
    strata=[]
    for group in range(3):
        part=sorted((p for p in pairs if min(2,len(neigh[p[0]]&neigh[p[1]]))==group),key=cost)
        strata.append(len(part))
        for i in range(8):
            a,b=part[(len(part)-1)*i//7]
            chosen.append(dict(a=files[a],b=files[b],u=a,v=b,shared=len(neigh[a]&neigh[b])))
    sources=[i for i,row in enumerate(neigh) for j in sorted(row)]
    targets=[j for row in neigh for j in sorted(row)]
    data=dict(files=len(files),commits=len(commits),links=len(sources),pairs=len(pairs),zero_one_multiple=strata,chosen=chosen)
    source="""namespace pilot

priv fn cochanges(mut db: vein.Database) needs { std.sys.Fs, std.sys.Stdio }
    fails { vein.Error, kv.Error, std.sys.IoError } {
    let b = vein.Batch {}
    for i in 0..%d {
        b.vertices.push(vein.Vertex { id: i, kind: if i < %d { "Project" } else { "Tech" } })
    }
    let sources: Vec<u64> = %s
    let targets: Vec<u64> = %s
    for i in 0..sources.len() {
        b.edges.push(vein.Edge { src: sources[i], label: "Uses", dst: targets[i] })
    }
    db.commit(b)?
    db.flush()?
    let queries: Vec<Vec<u64>> = %s
    for q in queries {
        let t = vein.lab_pairs(mut db,false,q[0],q[1],q[2])?
        std.sys.Stdio.write_out("${std.json.encode(t)}\\n")?
    }
}
"""%(len(files)+len(commits),len(files),sources,targets,[[q["u"],q["v"],q["shared"]] for q in chosen])
    data["generated_source"]=hashlib.sha256(source.encode()).hexdigest()
    return source,data

def execute(root,dest):
    source,header=make_source()
    (root/"pilot/lab_history.blood").write_text(source)
    overlay=(HERE/"lab.blood").read_text().replace('if mode == "hub3" ||','if mode == "history" {\n            cochanges(mut db)?\n        } else if mode == "hub3" ||')
    (root/"pilot/lab.blood").write_text(overlay)
    for args in [["--frozen","check"],["--frozen","lint"],["--frozen","build","pilot.main","--release","-o","./history"]]:
        sp.run(["blood",*args],cwd=root,check=True)
    header.update(rev=REV,compiler=sp.check_output(["blood","--version"],text=True).strip(),
                  time=datetime.datetime.now(datetime.timezone.utc).isoformat(),binary=sha(root/"history"),
                  sources={f:sha(root/f) for f in FILES.values()})
    with dest.open("x") as f:
        print(json.dumps(header),file=f)
        for rep in range(3):
            with tempfile.TemporaryDirectory() as work:
                rows=sp.check_output([root/"history","graph-probe","history",Path(work)/"store"],text=True).splitlines()
            if len(rows)!=len(header["chosen"]):raise ValueError("incomplete")
            for i,line in enumerate(rows):
                r=json.loads(line)
                if r['count']!=header['chosen'][i]['shared']:raise ValueError("wrong count")
                print(json.dumps(dict(rep=rep,i=i,**r)),file=f)

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        compile_lab(root)
        execute(root,Path(sys.argv[1] if len(sys.argv)>1 else "repeat-history.jsonl"))

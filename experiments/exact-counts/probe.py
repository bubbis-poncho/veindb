"""Run from the root of VeinDB at 6889aa7. No installs, persistent DB or build."""
import contextlib, collections, hashlib, json, os, platform, random, statistics, sys
import tarfile, tempfile, time, zipfile
from pathlib import Path
from bindings.vein import Store,Error

dist = Path(os.environ.get("VEIN_DIST", "dist"))
archive="veindb-0.5.0-linux-x86_64"
wheel="veindb-0.5.0-py3-none-linux_x86_64.whl"
def digest(data):
    return hashlib.sha256(data).hexdigest()

@contextlib.contextmanager
def library():
    assert digest((dist/(archive+'.tar.gz')).read_bytes())=='42b9d49da39ae4cd631dd92444c6c9399b453b227f55f9a34d5682b85afc1538'
    assert digest((dist/wheel).read_bytes())=='288f2306493cd952c92e8ac5b56f0cd3d65a7c592d603080ca23e2f81799adf1'
    with tarfile.open(dist/(archive+'.tar.gz')) as tf, zipfile.ZipFile(dist/wheel) as z:
        def read(name):
            return tf.extractfile(archive+'/'+name).read()
        lib=read('libvein.so')
        assert lib==z.read('veindb/libvein.so')
        assert z.read('veindb/vein.py')==Path('bindings/vein.py').read_bytes()
        rev=read('REVISION').decode().strip()
        assert rev=='6889aa7ab23d192cece822a75bf6a47de1c05fcf'
        print(json.dumps(dict(revision=rev,toolchain=read('TOOLCHAIN').decode().strip(),library_sha256=digest(lib),
            kernel=platform.release(),python=platform.python_version(),cpu=next(line.split(':')[-1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines() if 'model name' in line),load=os.getloadavg())))
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'libvein.so'
        path.write_bytes(lib)
        yield path

@contextlib.contextmanager
def store(lib,vertices=(),edges=()):
    with tempfile.TemporaryDirectory() as tmp:
        s=Store(lib,Path(tmp)/'store')
        s.create()
        if vertices or edges: s.batch(vertices=vertices,edges=edges)
        with s.connect() as db:
            yield db

def v(i,kind,**props):
    return dict(id=i,kind=kind,name=f'v{i}',props=json.dumps(props))
def query(db,sql):
    try: return db.query(sql)['rows']
    except Error as e:
        if e.status != -12: raise
        return 'TooLarge'
def key(x): return type(x).__name__,x
def sql_test(lib,label,a,b,verbose=True):
    freq=lambda xs:collections.Counter(key(x) for x in xs if x is not None)
    af,bf=freq(a),freq(b)
    expected=sum(n*bf[x] for x,n in af.items())
    with store(lib,[v(i+1,'A' if i<len(a) else 'B',k=x) for i,x in enumerate(a+b)]) as db:
        def standard():
            rows=query(db,'SELECT COUNT(*) AS c FROM A JOIN B ON A.k = B.k')
            return rows if rows=='TooLarge' else rows[0][0]
        def grouped(side):
            return {key(x):n for x,n in query(db,f'SELECT k, COUNT(*) AS c FROM {side} GROUP BY k') if x is not None}
        def reduced():
            left,right=grouped('A'),grouped('B')
            return sum(n*right.get(x,0) for x,n in left.items())
        actual,compressed=standard(),reduced()
        assert actual==('TooLarge' if expected>10000 else expected),(label,actual,expected)
        assert compressed==expected,(label,compressed,expected)
        if verbose: print(json.dumps(dict(test='count',shape=label,a=len(a),b=len(b),sql=actual,grouped_then_python=compressed,distinct_non_null=[len(af),len(bf)])))

def graph_test(lib,n,two=False,filtered=False):
    orgs=[n+1,n+2] if two else [n+1]
    vertices=[v(i,'Person',age=i%5) for i in range(1,n+1)]+[v(o,'Org') for o in orgs]
    edges=[dict(src=i,dst=o,label='Works',props='{}') for o in orgs for i in range(1,n+1) if o==n+1 or i%2==0]
    with store(lib,vertices,edges) as db:
        left="a.age >= 2"
        right="b.age <= 3"
        rows=query(db,'MATCH (a:Person)-[:Works]->(o:Org)<-[:Works]-(b:Person)'+(' WHERE '+left+' AND '+right if filtered else '')+' RETURN a.id, o.id, b.id')
        def arm(x,cond):
            es=query(db,f'MATCH ({x}:Person)-[:Works]->(o:Org)'+(' WHERE '+cond if filtered else '')+f' RETURN o.id, {x}.id')
            result=collections.defaultdict(set)
            for o,i in es: result[o].add(i)
            return result
        A=arm('a',left)
        B=arm('b',right) if filtered else A
        value=sum(len(A[o])*len(B[o])-len(A[o]&B[o]) for o in orgs)
        expected=0
        for o in orgs:
            ids=[e['src'] for e in edges if e['dst']==o]
            expected+=sum(i!=j and (not filtered or (i%5>=2 and j%5<=3)) for i in ids for j in ids)
        assert value==expected
        full=len(rows) if isinstance(rows,list) else rows
        assert full==('TooLarge' if expected>10000 else expected),(n,expected,full)
        print(json.dumps(dict(test='graph',people=n,orgs=len(orgs),filtered=filtered,edges=len(edges),full_rows=full,arm_counts_python=value)))
if __name__=='__main__':
    with library() as lib:
        for i in (100,101,1000,10000): sql_test(lib,'single key',[1]*i,[1]*i)
        sql_test(lib,'unique',list(range(1000)),list(range(1000)))
        sql_test(lib,'no matches',[None,True,1],[None,'1',False])
        sql_test(lib,'mixed',[None,True,1,1,'1',-1,False],[None,'1',False,1,1,1,0])
        rng=random.Random(137)
        for i in range(40):
            vals=[None,True,False,'0','1',0,1,-1,2,11]
            sql_test(lib,i,rng.choices(vals,k=rng.randrange(1,90)),rng.choices(vals,k=rng.randrange(1,90)),False)
        print(json.dumps(dict(test='randomized count',passed=40)))
        for args in [(1,),(10,True,True),(80,True),(100,),(101,),(1000,)]:
            graph_test(lib,*args)

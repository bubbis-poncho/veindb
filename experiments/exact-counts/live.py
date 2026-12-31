"""Client experiment with aligned watchers. A failed poll aborts the experiment."""
from probe import library,store,v,query,key
from collections import Counter
import json, random

def init(watch):
    return Counter(key(e['row'][0]) for e in watch.initial if e['row'][0] is not None)

def changes(page):
    delta=Counter()
    for change in page['delta']:
        for field,sign in [('before',-1),('after',1)]:
            row=change[field]
            if row and row[0] is not None: delta[key(row[0])]+=sign
    return delta

def check(db,rev,count):
    suffix=f' AS OF REVISION {rev}'
    def groups(side):
        return {key(k):n for k,n in db.query(f'SELECT k, COUNT(*) AS n FROM {side} GROUP BY k'+suffix)['rows'] if k is not None}
    a,b=groups('A'),groups('B')
    assert count==sum(n*b.get(k,0) for k,n in a.items())
    if count<=10000:
        assert count==db.query('SELECT COUNT(*) AS n FROM A JOIN B ON A.k=B.k'+suffix)['rows'][0][0]

def trial(lib,n):
    sql='SELECT k FROM '
    ids=[(i+1,kind) for i,kind in enumerate(['A']*n+['B']*n)]
    rnd=random.Random(137)
    with store(lib,[v(i,kind,k='hot') for i,kind in ids]) as db,db.watch('rows',sql=sql+'A') as a,db.watch('rows',sql=sql+'B') as b:
        assert a.revision==b.revision
        left,right=init(a),init(b)
        count=sum(left[x]*right[x] for x in left)
        assert count==n*n
        check(db,a.revision,count)
        first=None
        cross=0
        pages=0
        for p in range(25):
            for t in range(1+p%3):
                vs=[v(1,'A',k='new'),v(n+1,'B',k='new')] if p==0 else [
                    v(i,kind,k=rnd.choice([None,1,True,'1',False,'new','hot',-1]))
                    for i,kind in rnd.sample(ids,10)]
                db.begin()
                db.stage(vertices=vs)
                db.commit()
            pa,pb=a.poll(1+p%3),b.poll(1+p%3)
            assert pa['revision']==pb['revision']
            da,dbb=changes(pa),changes(pb)
            touched=da.keys()|dbb.keys()
            cross+=int(any(da[x]*dbb[x]!=0 for x in touched))
            for x in touched:
                count-=left[x]*right[x]
                left[x]+=da[x]
                right[x]+=dbb[x]
                assert min(left[x],right[x])>=0
                count+=left[x]*right[x]
            if p==0:
                first=count
                assert first==(n-1)**2+1
            check(db,pa['revision'],count)
            pages+=1
        print(json.dumps(dict(test='live',rows_per_side=n,start=n*n,first_both_sides_move=first,last=count,verified_pages=pages,pages_overlapping_changes=cross)))
with library() as lib:
    trial(lib,50)
    trial(lib,1000)

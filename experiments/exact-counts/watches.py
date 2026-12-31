"""Small paired test of two polling orders on the same pages and frozen head."""
import contextlib, json, statistics, time
from probe import library,store,v
def one(lib,order,readers,batch,commits,page):
    with store(lib) as db, contextlib.ExitStack() as stack:
        sql="SUBSCRIBE SELECT sku, SUM(price) FROM Product WHERE price >= ? GROUP BY sku"
        watches=[stack.enter_context(db.watch('groups',sql=sql,args=[i])) for i in range(readers)]
        base=watches[0].revision
        assert all(w.revision==base for w in watches)
        for t in range(commits):
            if t%16==15:
                vs=[v(i+1,'Product',sku='a',price=i+t//16) for i in range(64)]
            else:
                vs=[v(1000+t*batch+i,'Document') for i in range(batch)]
            db.begin()
            db.stage(vertices=vs)
            db.commit()
        assert commits%page==0
        pages=commits//page
        plan=[(r,p) for r in range(readers) for p in range(pages)]
        if order=='page': plan.sort(key=lambda t:t[1])
        output=[[] for _ in watches]
        start=time.perf_counter_ns()
        for r,p in plan: output[r].append(watches[r].poll(page))
        ns=time.perf_counter_ns()-start
        for r,seq in enumerate(output):
            old=None
            for i,res in enumerate(seq,1):
                assert res['revision']==base+i*page
                rnd=i*page//16-1
                prices=[n+rnd for n in range(64) if n+rnd>=r]
                new=dict(count=len(prices),sum=sum(prices))
                assert res['delta']==[dict(key='a',before=old,after=new)], res
                old=new
        return ns/1e6,output

with library() as lib:
    for readers,batch,commits,page in [(32,128,64,16),(32,128,256,16),(32,128,256,64),(32,128,256,128),(8,128,256,16)]:
        results=[]
        for i in range(5):
            pair={}
            ref=None
            for order in (['reader','page'] if i%2==0 else ['page','reader']):
                pair[order],out=one(lib,order,readers,batch,commits,page)
                if ref is not None: assert ref==out
                ref=out
            results.append(pair)
        print(json.dumps(dict(readers=readers,document_batch=batch,commits=commits,page=page,pairs_ms=results,
            median_reader_ms=statistics.median(p['reader'] for p in results), median_page_ms=statistics.median(p['page'] for p in results),
            median_ratio=statistics.median(p['reader']/p['page'] for p in results))),flush=True)

"""One fixed hub, fixed Person endpoints, Works label only. No property filters."""
import json, random
from probe import library,store,v,query

def run(lib,n):
    hub=n+1
    def edge(i): return dict(src=i,dst=hub,label='Works',props='{}')
    initial=[v(i,'Person') for i in range(1,n+1)]+[v(hub,'Org')]
    links=set(range(1,n+1))
    with store(lib,initial,[edge(i) for i in links]) as db,db.watch('neighbors',root=hub,label='Works',incoming=True) as w:
        assert set(w.initial)==links
        degree=len(w.initial)
        count=degree*(degree-1)
        rnd=random.Random(137)
        for page in range(18):
            commits=1+page%3
            for _ in range(commits):
                changed=set(rnd.sample(range(1,n+1),7))
                db.begin()
                db.stage(edges=[edge(i) for i in changed-links],unlinks=[edge(i) for i in changed&links])
                db.commit()
                links^=changed
            delta=w.poll(commits)['delta']
            old=degree
            degree+=len(delta['added'])-len(delta['removed'])
            count+=degree*(degree-1)-old*(old-1)
            assert degree==len(links)
            assert count==sum(i!=j for i in links for j in links)
            if n<=100:
                rows=query(db,'MATCH (a:Person)-[:Works]->(o:Org)<-[:Works]-(b:Person) RETURN a.id, b.id')
                assert len(rows)==count
                assert {(i,j) for i,j in rows}=={(i,j) for i in links for j in links if i!=j}
        print(json.dumps(dict(test='live graph',initial_degree=n,start=n*(n-1),final_degree=degree,last=count,verified_pages=page+1)))
with library() as lib:
    run(lib,80)
    run(lib,1000)

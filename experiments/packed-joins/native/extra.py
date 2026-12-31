"""Two additional projections based on lexical overlap in the pinned VeinDB engine."""
from code_cases import graph_sources
import re
def holdouts():
    files=graph_sources()
    terms=[]
    for f,raw in sorted(files.items()):
        text = re.sub(r'r#".*?"#|"(?:[^"\\]|\\.)*"|//[^\n]*', " ", raw.decode("utf-8"), flags=re.S)
        terms.append((f.endswith('_tests.blood'),
                      set(re.findall(r"\b[A-Z][A-Za-z0-9_]{3,}\b",text)),
                      set(re.findall(r"\b[a-z][A-Za-z0-9_]{4,}\b",text))))
    ids={}
    for k in (1,2):
        both=set.intersection(*(set.union(*(ts[k] for ts in terms if ts[0]==test)) for test in (False,True)))
        for t in sorted(both): ids[k,t]=len(terms)+len(ids)
    edges=[]
    for i,ts in enumerate(terms):
        for k,r in enumerate((3,2) if ts[0] else (0,1),start=1):
            edges.extend((r,ids[k,t],i) for t in ts[k] if (k,t) in ids)
    yield "names_lower",len(terms)+len(ids),sorted(edges)
    yield "names_upper",len(terms)+len(ids),sorted(((1,0,3,2)[r],x,y) for r,x,y in edges)

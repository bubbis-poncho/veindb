"""Finite Python model. Enumerate small graph states, then change roles/links.
This is a design check and deliberately independent of the Blood executable.
An endpoint-bound filter means the endpoint is intrinsically allowed and present.
A role bit selects eligible hubs. Edges have no properties.
"""
import json
from itertools import product, permutations

ids = (0,1,2)

def view(edges, eligible, a, b, d1, d2, l2):
    # Independent reference, traversing each ordered pair of distinct stored edges.
    total = 0
    for (s,l,t),(u,m,v) in permutations(edges,2):
        if l != "x" or m != l2:
            continue
        left,h = (s,t) if d1 else (t,s)
        h2,right = (u,v) if d2 else (v,u)
        total += left == a and right == b and h == h2 and h in eligible
    return total

def verify():
    events = worlds = cascades = reused = simultaneous = 0
    # The second endpoint is either the first or the second ID.
    for b,d1,d2,l2 in product((0,1),(False,True),(False,True),("x","y")):
        a=0
        # The two keys that can contribute at each hub.
        pair=[((a,'x',h) if d1 else (h,'x',a),
               (h,l2,b) if d2 else (b,l2,h)) for h in ids]
        keys=sorted(set(e for arms in pair for e in arms))
        for bits in range(1<<len(keys)):
            base={e for i,e in enumerate(keys) if bits>>i&1}
            for mask in range(8):
                allowed={h for h in ids if mask>>h&1}
                def value(h,edges,roles):
                    x,y=pair[h]
                    return int(x!=y and x in edges and y in edges and h in roles)
                before=[value(h,base,allowed) for h in ids]
                old=sum(before)
                if old!=view(base,allowed,a,b,d1,d2,l2):raise ValueError("initial")
                worlds+=1
                def test(final,roles,changed,role_changes,deletes):
                    nonlocal events
                    # Re-evaluate only hubs reachable from changed keys and invalidations.
                    # final and roles represent the delivered revision, never the head of a newer one.
                    affected=set(role_changes)|set(deletes)
                    if a in deletes or b in deletes: affected.update(ids)
                    for h,(x,y) in enumerate(pair):
                        if x in changed or y in changed: affected.add(h)
                    advanced=old+sum(value(h,final,roles)-before[h] for h in affected)
                    if advanced!=view(final,roles,a,b,d1,d2,l2):
                        raise ValueError((base,allowed,a,b,d1,d2,l2,final,roles))
                    events+=1
                for e in keys:
                    test(base^{e},allowed,{e},set(),set())
                for h in ids:
                    test(base,allowed^{h},set(),{h},set())
                    # Cascade omits the incident unlinks. ID reuse restores no edges.
                    gone={e for e in base if h not in (e[0],e[2])}
                    test(gone,allowed-{h},set(),set(),{h})
                    cascades+=1
                    test(gone,allowed,set(),set(),{h})
                    reused+=1
                    arms=set(pair[h])
                    test(gone|arms,allowed,arms,set(),{h})
                    test(base^arms,allowed,arms,set(),set())
                    test(base^arms,allowed^{h},arms,{h},set())
                    simultaneous+=2
    return dict(worlds=worlds,transitions=events,cascades=cascades,recreate_without_links=reused,
                simultaneous=simultaneous,failures=0)
if __name__=="__main__":
    print(json.dumps(verify(),indent=2))

"""Exterior and connectivity checks. All synthetic lengths are drawing units."""
from rooms import infer
from math import isclose

def edge(i,p,q,k='wall'):
    return dict(kind=k,id=i,start=p,end=q,thickness=10,decision="pending",handles=[i])

shell=[edge("a",(5,0),(195,0)),edge("b",(200,5),(200,95)),
       edge("c",(195,100),(5,100)),edge("d",(0,95),(0,5))]
divider=[edge("f",(100,5),(100,30)),edge("door",(100,30),(100,70),"door"),
         edge("g",(100,70),(100,95))]
def plan(items,labels=()):
    r=dict(id="p",kind="plan",elements=items,labels=labels)
    infer(r)
    assert r["room_state"]=="ready"
    return r

rectangle=plan(shell)["envelope"]
assert isclose(rectangle["area"],210*110) and isclose(rectangle["perimeter"],640)
r=plan(shell+divider)
g=r["room_graph"]
assert len(g["nodes"])==2 and len(g["edges"])==1
assert {g["edges"][0][key] for key in ("source","target")}=={n["id"] for n in g["nodes"]}
assert len(r["envelope"]["components"])==1
assert not plan(shell+[edge("mid",(100,5),(100,95))])["room_graph"]["edges"]
assert not plan(shell+[divider[0],dict(divider[1],kind="window"),divider[2]])["room_graph"]["edges"]
patio=plan(shell+divider,[dict(text="PATIO",point=[160,50],handle="patio")])
assert sum(n["role"]=="outdoor" for n in patio["room_graph"]["nodes"])==1
assert patio["envelope"]["area"]<r["envelope"]["area"]*.6
rejected=next(e for e in r["elements"] if e["kind"]=="room")
rejected["decision"]="rejected"
infer(r)
assert not r["room_graph"]["edges"] and r["room_graph"]["unresolved_doors"]==["door"]
divider[1]["decision"]="rejected"
infer(r)
assert len(r["room_graph"]["nodes"])==1 and not r["room_graph"]["edges"]
door=plan(shell[1:]+[edge("a1",(5,0),(60,0)),edge("exit",(60,0),(140,0),"door"),edge("a2",(140,0),(195,0))])
assert len(door["room_graph"]["terminals"])==1
assert door["room_graph"]["edges"][0]["kind"]=="open_side"
assert plan(shell[:-1])["envelope"]["state"]=="insufficient"
other=[dict(e,id="2"+e["id"],start=(e["start"][0]+400,e["start"][1]),end=(e["end"][0]+400,e["end"][1])) for e in shell]
assert len(plan(shell+other)["envelope"]["components"])==2
print("Separated plans, patio, door sides, windows, rejected rooms and open contours passed")

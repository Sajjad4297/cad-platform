"""Closed-space geometry and rollback-only export checks."""
from rooms import infer
from math import isclose, dist
from contextlib import nullcontext
from uuid import uuid4
from psycopg.types.json import Jsonb
import regions
from jobs import connect

def edge(i,a,b,kind="wall"):
    return dict(id=i,kind=kind,handles=[i],start=a,end=b,span=dist(a,b),thickness=10,decision="pending")

base=[edge("a",(5,0),(195,0)),edge("b",(200,5),(200,95)),
      edge("c",(195,100),(5,100)),edge("d",(0,95),(0,5))]
region=dict(id="plan",kind="plan",elements=base,review=dict(kind="plan",include=True,
            metres_per_unit=.01,level="L",repeats=1),handles=[])
def run(edges):
    region["elements"]=edges
    infer(region)
    assert region["room_state"]=="ready"
    return [e for e in region["elements"] if e["kind"]=="room"]

region["labels"]=[dict(text="Kitchen",point=[100,50],handle="t1")]
room,=run(base)
assert isclose(room["area"],190*90) and isclose(room["perimeter"],560)
assert room.get("label")=="Kitchen" and "text_label" in room["evidence"]
region["labels"]=[]
assert base[0]["connected_ids"]==["b","d"]
assert not run(base[:-1])
split=base+[edge("e",(100,5),(100,95))]
assert len(run(split))==2
gap=base[1:]+[edge("f",(5,0),(60,0)),edge("g",(140,0),(195,0))]
assert not run(gap)
assert any(m["kind"]=="gap" and isclose(m["span"],80) for m in region["missing_boundaries"])
# Hairline collinear drafting gap seals cleanly.
hairline=base[1:]+[edge("f",(5,0),(100,0)),edge("g",(100.2,0),(195,0))]
assert len(run(hairline))==1
# 45-degree chamfered corner joins accurately via trigonometric miter reach.
chamfer=[edge("c1",(5,0),(170,0)),edge("c2",(180,5),(195,20)),
         edge("c3",(200,30),(200,95)),edge("c4",(195,100),(5,100)),edge("c5",(0,95),(0,5))]
assert len(run(chamfer))==1
assert len(run(gap+[edge("w",(60,0),(140,0),"window")]))==1
room,=run(gap+[edge("h",(60,0),(140,0),"door")])
assert "h" in room["boundary_ids"]
room["decision"]="accepted"
infer(region)
assert region["elements"][-1]["decision"]=="accepted"
with connect() as db, db.transaction(force_rollback=True):
    key=uuid4().hex
    db.execute("""INSERT INTO pipeline.jobs(id,filename,format,target,state,bytes)
        VALUES(%s,'rooms.dxf','dxf','parser','complete',1)""",(key,))
    db.execute("INSERT INTO pipeline.recognition(job_id,report) VALUES (%s,%s)",
               (key,Jsonb(dict(regions=[region]))))
    regions.connect=lambda:nullcontext(db)
    obj,=regions.recognition(key,"elements")[1]["views"][0]["elements"]
    assert isclose(obj["area_m2"],1.71) and isclose(obj["perimeter_m"],5.6)
    assert not obj["boundary_review_complete"]
    for revision,decision in enumerate(["rejected","pending"]):
        code,data=regions.recognition(key,"recognition",dict(id="plan",element_id="h",revision=revision,decision=decision))
        assert code==200
        rooms=[o for o in data["regions"][0]["elements"] if o["kind"]=="room"]
        assert len(rooms)==revision and all(o["decision"]=="pending" for o in rooms)
    # Reject door 'h', then close the resulting gap with a virtual boundary to re-enclose the room.
    code,data=regions.recognition(key,"recognition",dict(id="plan",element_id="h",revision=2,decision="rejected"))
    assert code==200 and data["regions"][0]["missing_boundaries"]
    code,data=regions.recognition(key,"recognition",dict(id="plan",close_gap=0,revision=3))
    assert code==200
    assert any(o["kind"]=="wall" and o.get("virtual") for o in data["regions"][0]["elements"])
    assert any(o["kind"]=="room" for o in data["regions"][0]["elements"])
print("Interior dimensions, open boundaries, T junctions, openings, text labels, virtual closure, review invalidation and scaled export passed")

# Graph exports require the door and both connected spaces to be reviewed.
with connect() as db, db.transaction(force_rollback=True):
    key=uuid4().hex
    regions.connect=lambda:nullcontext(db)
    db.execute("""INSERT INTO pipeline.jobs(id,filename,format,target,state,bytes)
        VALUES(%s,'topology.dxf','dxf','parser','complete',1)""",(key,))
    rooms=run(base+[edge("left",(100,5),(100,30)), edge("door",(100,30),(100,70),"door"), edge("right",(100,70),(100,95))])
    for obj in region["elements"]:
        obj["decision"]="accepted"
    db.execute("INSERT INTO pipeline.recognition(job_id,report) VALUES (%s,%s)",
               (key,Jsonb(dict(regions=[region],engine_version=3))))
    def export_view():
        return regions.recognition(key,"elements")[1]["views"][0]
    view=export_view()
    assert len(view["room_graph"]["edges"])==1 and isclose(view["envelope"]["area_m2"],2.31)
    status,data=regions.recognition(key,"recognition",dict(id="plan",element_id=rooms[0]["id"],revision=0,decision="rejected"))
    assert status==200 and not data["regions"][0]["room_graph"]["edges"]
    assert not export_view()["room_graph"]["edges"]
print("Calibrated exterior export and adjacency invalidation passed")

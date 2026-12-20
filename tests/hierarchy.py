"""Independent suites sharing one stair and checks for ambiguous access."""
from copy import deepcopy
from shapely import box
from hierarchy import build_hierarchy


def plan(pid, offset):
    elements, types, edges = [], {}, []
    def entity(key,kind,**attrs):
        elements.append(dict(id=pid+key,kind=kind,decision="pending",**attrs))
    def door(key,a,b):
        entity(key,"door")
        edges.append(dict(kind="between_rooms",source=pid+a,target=pid+b,door_id=pid+key))
    entity("st","stair")
    entity("core","room")
    types[pid+"core"]=dict(use="stairs",stair_ids=[pid+"st"])
    for side,x in [("a",offset),("b",offset+20)]:
        for i,use in enumerate(["living","bedroom","bathroom","unknown"]):
            key=side+str(i)
            poly=box(x+3*i,0,x+3*i+3,4)
            entity(key,"room",rings=[list(poly.exterior.coords)])
            types[pid+key]=dict(use=use,status="suggested")
            door("d"+key,"core" if i==0 else side+"0",key)
    return dict(id=pid,kind="plan",room_types=types,room_graph=dict(edges=edges),elements=elements,
                scale_estimate=dict(metres_per_unit=1),review=dict(include=True,repeats=4))


a,b = plan("f",0),plan("g",100)
reg = dict(source="f",target="g",translation=[100,0],
           pairs=[dict(source="f"+str(i),target="g"+str(i),kind="column") for i in range(3)])
report=dict(regions=[a,b],floor_matches=[reg])
def run():
    build_hierarchy(report)
    return report["hierarchy"]
h=run()
assert h==run() and h["apartment_candidates"]==4 and len(h["layout_matches"])==2
assert all(m["overlap"]==1 for m in h["layout_matches"])
f=h["floors"][0]
assert f["common_room_ids"]==["fcore"] and f["repeats"]==4
assert all(len(u["room_ids"])==4 and u["estimated_area_m2"]==48 for u in f["apartments"])
assert len({i for u in f["apartments"] for i in u["room_ids"]})==8
# A different door connection breaks the layout match even at identical coordinates.
b["room_graph"]["edges"][3]["source"]="ga1"
assert len(run()["layout_matches"])==1
b["scale_estimate"]["metres_per_unit"]=.1
assert not run()["layout_matches"]
b["review"]["include"]=False
assert run()["apartment_candidates"]==2
original=deepcopy(a)
a["room_graph"]["edges"].append(dict(source="fa3",target="fb3",kind="between_rooms",door_id="cross"))
a["elements"].append(dict(kind="door",id="cross"))
assert run()["apartment_candidates"]==0
a=report["regions"][0]=original
a["room_graph"]["edges"].append(dict(source="fa0",target="unknown",kind="open_side",door_id="outside"))
a["elements"].append(dict(kind="door",id="outside"))
assert run()["apartment_candidates"]==1
a["room_types"]["fb2"]["use"]="unknown"
assert run()["apartment_candidates"]==0
a["room_types"]["fb2"]["use"]="bathroom"
next(o for o in a["elements"] if o["id"]=="fdb0")["decision"]="rejected"
assert run()["apartment_candidates"]==0
print("Apartment separation, common access, ambiguity, review exclusion, layout checks and repeat handling passed")

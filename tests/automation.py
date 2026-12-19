from automation import automate, estimate, collect_dimensions
from copy import deepcopy

def geometry(f):
    return [dict(kind="door", span=.8/f) for _ in range(2)] + [
        dict(kind="wall", thickness=.15/f) for _ in range(3)]

for f in (.01, .001, 1, .0254, .3048):
    assert estimate({}, geometry(f), None)["metres_per_unit"] == f
assert estimate({}, geometry(.01), .001)["header_conflict"]
assert estimate({}, [], .001)["metres_per_unit"] is None
assert estimate(dict(review=dict(metres_per_unit=1)), geometry(.01), .001)["method"] == "review"
p = dict(elements=geometry(.01), bounds=[0,0,300,300])
items = [dict(type="POINT",location=v) for v in [[1,1],[81,1],[81,2]]]
items.append(dict(type="TEXT",text="80 mm",insert=[41,2]))
cad = dict(blocks={"*D1":dict(entities=items)})
collect_dimensions(cad, dict(regions=[p]))
assert estimate(p, p["elements"], .01)["method"] == "conflict"
items[-1]["insert"] = [500,500]
collect_dimensions(cad, dict(regions=[p]))
assert not p["dimension_evidence"]

def plan(key, status="insufficient"):
    return dict(id=key, kind="plan", review=dict(include=True,metres_per_unit=.01),
        room_graph=dict(edges=[]), elements=[dict(id=key+"d",kind="door",span=80),
        dict(id=key,kind="room",rings=[[[0,0],[250,0],[250,300],[0,300]]],boundary_ids=[key+"d"])],
        room_types={key:dict(status=status,use="living" if status=="suggested" else "unknown")})

def alignment(a,b):
    return dict(source=a,target=b,translation=[0,0],pairs=[
        dict(source=a+str(i),target=b+str(i)) for i in range(3)])

a,b,c = plan("a","suggested"),plan("b"),plan("c")
report = dict(regions=[a,b,c],floor_matches=[alignment("a","b"),alignment("b","c")])
automate(report)
assert b["room_types"]["b"]["use"] == "living"
assert c["room_types"]["c"]["use"] == "unknown"
before=deepcopy(report)
automate(report)
assert report == before
c["room_types"]["c"].update(use="bedroom", status="suggested")
automate(report)
assert b["room_types"]["b"]["context"]["method"]=="disagreement"
c["review"]["include"]=False
a["elements"][0]["decision"]="rejected"
automate(report)
assert b["room_types"]["b"]["status"]=="insufficient"
print("Scale, annotation bounds, contradictions, review priority, floor inference and invalidation passed")

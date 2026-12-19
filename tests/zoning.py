from copy import deepcopy
from shapely import box, Polygon, Point, union_all
from zoning import route, zone_plan


def obj(key, kind, poly=None, **attrs):
    o = dict(id=key, kind=kind, decision="pending", **attrs)
    if poly is not None:
        o["rings"] = [list(r.coords) for r in [poly.exterior,*poly.interiors]]
    return o


def fixture(key, typ, x, y):
    return obj(key,"symbol",box(x,y,x+.6,y+.6),room_id="room",symbol_type=typ)


def run(objects):
    plan = dict(elements=[obj("room","room",box(0,0,9,7)), *objects],
                scale_estimate=dict(metres_per_unit=1))
    zone_plan(plan)
    return [z["use"] for z in plan["functional_zones"]]


table = fixture("table","dining_table",3,3)
chairs = [fixture(str(i),"dining_chair",x,y) for i,(x,y) in enumerate([(2,3),(4,3),(3,4)])]
assert run([table,*chairs])==["dining"]
assert not run([table,*chairs[:2]])
assert not run([fixture("c","coffee_table",3,3),*chairs])
stove = fixture("stove","stove",1,1)
sink = fixture("sink","sink",2,1)
assert run([stove,sink])==["kitchen"]
assert not run([stove,fixture("sink","sink",6,6)])
sink["decision"]="rejected"
assert not run([stove,sink])
hole = box(4,1,5,6)
poly = box(0,0,9,7).difference(hole)
path = route(poly,Point(0,3),Point(9,3))
assert path.length > 9 and poly.covers(path)
seat = fixture("chair","armchair",3,3)
room = obj("room","room",poly)
door = obj("in","door")
plan = dict(scale_estimate=dict(metres_per_unit=1),room_types={"s":{"use":"stairs"}},
    elements=[room,door,obj("out","door"),obj("s","room"),obj("b","room"),seat,
              fixture("sofa","sofa",1,3),fixture("ct","coffee_table",2,3)],
    room_graph=dict(edges=[dict(source="s",target="room",kind="between_rooms",point=[0,3],door_id="in"),
                           dict(source="room",target="b",kind="between_rooms",point=[9,3],door_id="out")]))
zone_plan(plan)
before = deepcopy(plan)
zone_plan(plan)
assert plan==before
assert {z["use"] for z in plan["functional_zones"]}=={"seating","entrance","circulation"}
areas = [Polygon(z["rings"][0],z["rings"][1:]) for z in plan["functional_zones"]]
assert all(poly.covers(a) and a.is_valid for a in areas)
assert abs(sum(a.area for a in areas)-union_all(areas).area)<1e-8
seat["decision"]="rejected"
door["decision"]="rejected"
zone_plan(plan)
assert plan["functional_zones"]==[]
plan.pop("scale_estimate")
zone_plan(plan)
assert "functional_zones" not in plan
print("Functional zones, negative controls, obstacle routing, containment, overlap and invalidation passed")

"""Run inside the API container with Python on stdin."""
from takeoff import measure, measure_elements, price

wall = dict(type="LWPOLYLINE", layer="Walls", handle="1", elevation=0, closed=True,
            vertices=[[0,0,0],[5000,0,0],[5000,4000,0],[0,4000,0]])
door = dict(type="INSERT", layer="DOR", handle="2", name="D70")
cad = dict(units={"code":4}, entities=[wall, door, dict(door, handle="3")])
sources = measure(cad)
rows = {m["id"]: m for m in sources["measurements"]}
assert rows["count:D70"]["handles"] == ["2","3"]
assert rows["area:Walls"]["quantity"] == 20
assert rows["length:Walls"]["quantity"] == 18
assert len(measure(dict(cad, units={"code":0}))["measurements"]) == 1
floor = dict(source="area:Walls",name="floor",quantity="20",unit="m2",rate=125000)
labor = dict(name="labor",quantity="1",unit="lump",rate=None)
bill = price(sources,[floor,labor])
assert bill["priced_subtotal"] == 2500000 and bill["selected_total"] is None
assert price(sources,[floor,dict(labor,rate=200000)])["selected_total"] == 2700000
assert price(sources,[dict(floor,quantity="19.5")])["items"][0]["basis"] == "adjusted"
assert price(sources,[])["selected_total"] is None
# Verified-element takeoff: net wall lengths, openings, room area/perimeter, repeats, excluding virtual boundaries.
rep = dict(regions=[dict(id="r1", review=dict(include=True, metres_per_unit=0.01, repeats=3, level="تیپ"),
    elements=[
        dict(kind="wall", span=500, thickness=20, decision="accepted", handles=["w1"]),
        dict(kind="wall", span=200, thickness=20, decision="accepted", virtual=True, handles=[]),
        dict(kind="door", span=90, thickness=10, decision="accepted", handles=["d1"]),
        dict(kind="room", area=120000, perimeter=1400, label="خواب", decision="accepted", handles=["r1"]),
    ])])
vrows = {m["candidate"]: m for m in measure_elements(rep)}
assert vrows["wall"]["quantity"] == 15.0 and vrows["door"]["quantity"] == 3
assert vrows["room_area"]["quantity"] == 36.0 and vrows["room_perimeter"]["quantity"] == 42.0
print("Quantity, verified-element takeoff and cost checks passed")

from takeoff import measure_elements
elements=[dict(kind=k,decision="accepted",thickness=10,span=100) for k in ("wall","column","shaft","stair")]
rows=measure_elements(dict(regions=[dict(id="v",review=dict(include=True,metres_per_unit=.01,repeats=3),elements=elements)]))
assert [(r["candidate"],r["quantity"]) for r in rows]==[("wall",3),("column",3)]

from math import isclose
from copy import deepcopy
from elements import make, detect
from structure import normalize, circulation
from rooms import infer
from upgrade import transfer

def wall(h,a,b,t=10):
    return make("wall",[h],a,b,t,["parallel_overlap"],id=h)

runs=[wall("a",(0,0),(100,100)),wall("b",(150,150),(40,40)),
      wall("c",(60,60),(80,80)),wall("d",(151,151),(180,180)),
      wall("e",(0,0),(100,100),20)]
merged=normalize(deepcopy(runs))
assert len(merged)==3 and isclose(merged[0]["span"],150*2**.5)
assert merged[0]["handles"]==["a","b","c"]
runs[0]["decision"]="accepted"
assert transfer(runs,merged)==["a"] and merged[0]["decision"]=="pending"
assert not transfer(runs,deepcopy(runs))

bank=[((30*i,0),(30*i,100),str(i),"2") for i in range(5)]
assert not circulation(bank,[],[])
assert not circulation(bank[:4],[],[])
core=dict(type="LWPOLYLINE",closed=True,handle="core",vertices=[[10,120,0],[110,120,0],[110,220,0],[10,220,0]])
hosts=[wall("j",(0,105),(120,105)),wall("k",(0,235),(120,235))]
assert not circulation(bank,[core],hosts[:1])
shaft,stairs=circulation(bank,[core],hosts)
assert shaft["kind"]=="shaft" and stairs["kind"]=="stair" and stairs["flight_count"]==1
shaft["id"]="shaft"
stairs["id"]="stairs"
region=dict(id="p",kind="plan",elements=hosts+[shaft,stairs])
infer(region)
before=len(region["missing_boundaries"])
alerts=len(shaft["boundary_alerts"])
assert alerts>0 and not any(e["kind"]=="room" for e in region["elements"])
shaft["decision"]="rejected"
infer(region)
assert len(region["missing_boundaries"])==before+alerts
col=wall("x",(0,0),(10,0))
col.update(decision="accepted",evidence=["structural_column"])
new=dict(col,kind="column",decision="pending")
assert transfer([col],[new])==[] and new["decision"]=="accepted"
print("Overlap, disjoint runs, structural classification, shaft rejection and review migration passed")

from upgrade import rebuild, VERSION
cad=dict(units={"code":4},blocks={},entities=[
    dict(type="TEXT",text="GROUND FLOOR PLAN",insert=[0,0,0],height=10,handle="t"),
    *[dict(type="LINE",start=[0,y,0],end=[100,y,0],layer="Walls",handle=str(y)) for y in (50,60)]])
report=rebuild(cad)
region=report["regions"][0]
region["review"]=dict(kind="plan",include=True,metres_per_unit=.01)
region["elements"][0]["decision"]="accepted"
region["elements"].append(dict(wall("V",(0,55),(0,80)),virtual=True,decision="accepted"))
report.pop("engine_version")
updated=rebuild(cad,report)
assert updated["engine_version"]==VERSION and "engine_version" not in report
assert updated["regions"][0]["review"]==region["review"]
assert [o["decision"] for o in updated["regions"][0]["elements"]]==["accepted","accepted"]
assert rebuild(cad,updated)==updated
print("Version upgrade, approval, manual boundaries, scale and idempotence passed")

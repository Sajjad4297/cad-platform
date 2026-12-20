from copy import deepcopy
from storeys import collect_storeys, level, reconstruct
from knowledge import build_graph

assert level(" +۴۴۰ ")==4.4 and level("%%P0.00")==0 and level("-1200 mm")==-1.2
assert level("6TH.FLOOR") is None and level("+10%") is None
entities, regions, floors = [], [], []
def view(key,kind,labels,role=None):
    rows=[]
    for i,value in enumerate(labels):
        row=dict(handle=key+str(i),insert=[0,100*i])
        if kind=="section":
            row.update(type="INSERT",attributes=[dict(text=value)])
        else:
            row.update(type="TEXT",text=value)
        rows.append(row)
    entities.extend(rows)
    region=dict(id=key,kind=kind,level=role,handles=[e["handle"] for e in rows],elements=[])
    regions.append(region)
    if kind=="plan":
        region["elements"]=[dict(id=key+"r",kind="room")]
        floors.append(dict(plan_id=key,repeats=None,apartments=[],common_room_ids=[],unassigned_room_ids=[]))
    return region

view("g","plan",["±0.00"],"ground")
view("t","plan",["+۳۰۰","+600","+600"],"typical")
view("r","roof",["+900"])
view("s","section",["±0.00","+300","+600","+900"])
view("detail","section",["6TH.FLOOR"])
report=dict(regions=regions,hierarchy=dict(floors=floors))
collect_storeys(dict(entities=entities),report)
def run(r):
    reconstruct(r)
    return r["reconstruction"]
result=run(report)
assert result["counts"]=={"g":1,"t":2} and result["totals"]["spaces"]==3
assert result==run(report)
graph=build_graph("building",1,report)
assert graph["counts"]["nodes"]["storey"]==3
for key in ("s","t","r"):
    copy=deepcopy(report)
    del copy["storey_sources"][key]
    assert run(copy)["totals"] is None
copy=deepcopy(report)
copy["storey_sources"]["s"]["marks"][1]["metres"]=3.1
assert run(copy)["status"]=="conflict"
copy=deepcopy(report)
copy["regions"].append(dict(id="second",kind="plan",level="typical"))
copy["hierarchy"]["floors"].append(dict(floors[1],plan_id="second"))
assert run(copy)["totals"] is None
copy=deepcopy(report)
copy["regions"][3]["review"]=dict(kind="detail")
assert run(copy)["totals"] is None
copy=deepcopy(report)
copy["hierarchy"]["floors"][1]["repeats"]=3
assert run(copy)["totals"]["storeys"]==4 and "review_overrides_count" in run(copy)["warnings"]
assert run(copy)["instances"][-1]["plan_level_m"] is None
print("Storey reconstruction, aliases, drawing conflicts, missing evidence and review overrides passed")

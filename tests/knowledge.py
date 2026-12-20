"""Regression checks for the graph projection and review boundary."""
from knowledge import build_graph
from copy import deepcopy

def node(key,kind,**attrs):
    return dict(id=key,kind=kind,decision="accepted",**attrs)

plan=dict(id="a",kind="plan",review=dict(kind="plan",include=True,metres_per_unit=.01,repeats=4),
    elements=[node("c","column"),node("wc","room",area=5000,boundary_ids=["d"]),
              node("living","room"),node("s","symbol",room_id="wc",symbol_type="basin"),node("d","door")],
    room_types={"living":dict(use="living",status="suggested")},
    room_graph=dict(edges=[dict(source="wc",target="living",door_id="d",kind="between_rooms")]))
second=dict(id="b",kind="plan",elements=[node("col","column")])
report=dict(regions=[plan,second],floor_matches=[dict(translation=[100,0],
    pairs=[dict(kind="column",source="c",target="col")])])
before=deepcopy(report)
g=build_graph("job",2,report)
assert before==report and g["revision"]==2
assert g["queries"]==dict(living_room_doors={"living":["d"]},plumbing_rooms={"wc":["s"]},columns_across_all_plans=[["c","col"]])
assert next(x for x in g["nodes"] if x["id"]=="wc")["area_m2"]==.5
assert len(g["nodes"])==9
for n in plan["elements"]:
    if n["id"] in ("d","s","c"):
        n["decision"]="rejected"
g=build_graph("job",3,report)
assert not any(g["queries"].values()) and g["excluded_rejected"]==3
ids={n["id"] for n in g["nodes"]}
assert all({e["source"],e["target"]}<=ids for e in g["edges"])
assert not any(e["relation"]=="door_connection" for e in g["edges"])
second["review"]=dict(kind="section")
assert build_graph("job",4,report)["counts"]["nodes"]["plan"]==1
print("Graph queries, immutable projection, review exclusion, scale and endpoint integrity passed")
preview=dict(plan,review=None,scale_estimate=dict(metres_per_unit=.01,method="geometry"))
g=build_graph("job",5,dict(regions=[preview]))
wc=next(n for n in g["nodes"] if n["id"]=="wc")
assert wc["estimated_area_m2"]==.5 and "area_m2" not in wc
zone=dict(id="z",room_id="wc",use="entrance",source_ids=["c"],estimated_area_m2=1)
preview["functional_zones"]=[zone]
assert "functional_zone" not in build_graph("job",6,dict(regions=[preview]))["counts"]["nodes"]
preview["elements"]=preview["elements"]+[node("entry","door")]
zone["source_ids"]=["entry"]
g=build_graph("job",7,dict(regions=[preview]))
assert g["counts"]["nodes"]["functional_zone"]==1
assert g["counts"]["edges"]["has_zone"]==g["counts"]["edges"]["supported_by"]==1
unit = dict(id="unit", room_ids=["living"], entry_door_id="entry", common_room_id="wc")
floor = dict(plan_id="a", apartments=[unit], unassigned_room_ids=[], common_room_ids=["wc"])
snapshot=dict(regions=[preview],hierarchy=dict(floors=[floor]))
g=build_graph("job",8,snapshot)
assert g["counts"]["nodes"]["apartment_candidate"]==1
assert next(n for n in g["nodes"] if n["id"]=="living")["apartment_id"]=="unit"
assert next(n for n in g["nodes"] if n["id"]=="wc")["access_role"]=="common_candidate"
preview["elements"][-1]["decision"]="rejected"
assert "apartment_candidate" not in build_graph("job",9,snapshot)["counts"]["nodes"]

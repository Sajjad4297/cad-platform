from vertical import frame, infer_vertical

outline = dict(type="LWPOLYLINE", vertices=[[0,0],[0,160],[-180,160],[-180,0]])
trim = dict(type="LWPOLYLINE", vertices=[[0,160],[-180,160],[-180,180],[0,180]])
block = dict(entities=[outline,trim])
assert frame(block,dict(xscale=-1)) == (180,160,None)
assert frame(block,dict(rotation=90)) is None

def section(key, depth):
    lines,marks,frames = [],[],[]
    for j in range(4):
        y = j*300
        marks.append(dict(handle=str(j),y=y))
        lines.extend([[0,400,y,"top"],[0,400,y-depth,"underside"]])
        if j < 3:
            frames.append(["window","W180",key+str(j),0,y+90,180,160,None])
    return dict(lines=lines+[[0,400,980,"cap"]],marks=marks,frames=frames)

sources=dict(a=section("a",30),b=section("b",30),east=dict(frames=[
    ["window","W180","w"+str(j),40,j*300,180,160,None] for j in range(3)]))
regions=[dict(id="ground",scale_estimate=dict(metres_per_unit=.01)),dict(id="east",kind="elevation")]
def run():
    result=dict(status="inferred",instances=[dict(plan_id="ground")],
                evidence=[dict(kind="section",region_id=k,handles=list("0123"),
                               rises=[3,3,3],step=300) for k in "ab"])
    infer_vertical(dict(storey_sources=sources,regions=regions,reconstruction=result))
    return result.get("vertical",{})
v=run()
assert v["slab_m"]==.3 and v["parapet_m"]==.8
assert v["profiles"][0]["sill_m"]==.9 and v["facades"]==["east"]
sources["b"]=section("b",25)
assert "slab_m" not in run()
regions[1]["review"]=dict(include=False)
assert not run()["profiles"]
regions[1].pop("review")
sources["east"]["frames"].pop()
assert not run()["profiles"]
regions[0]["scale_estimate"]=None
assert not run()

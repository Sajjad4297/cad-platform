from building import match_floors, align, open_spaces
from shapely import box, LineString
from copy import deepcopy

def plan(name,dx,points):
    return dict(id=name,level=name,room_state="ready",elements=[
        dict(id=name+str(i),kind="column",decision="pending",thickness=10,span=10,
             bounds=[dx+x-5,y-5,dx+x+5,y+5]) for i,(x,y) in enumerate(points)])

points=[(0,0),(100,0),(10,200),(210,250)]
a,b=plan("A",0,points),plan("B",500,points)
report=dict(regions=[a,b])
match_floors(report)
link,=report["floor_matches"]
assert link["translation"]==[500,0] and len(link["pairs"])==4
b["elements"][0]["decision"]="rejected"
match_floors(report)
assert len(report["floor_matches"][0]["pairs"])==3
b["elements"][1]["decision"]="rejected"
match_floors(report)
assert not report["floor_matches"]
assert not align(a,plan("C",50,points[:2]))
collinear=[(0,0),(10,0),(20,0)]
assert not align(plan("A",0,collinear),plan("B",500,collinear))
b=plan("B",500,points)
a["review"]=dict(metres_per_unit=.01)
b["review"]=dict(metres_per_unit=.1)
report["regions"]=[a,b]
match_floors(report)
assert not report["floor_matches"]

# U-shaped enclosure connected to the outside by an opening.
frame=box(-50,-50,250,350)
walls=box(-10,-10,210,310).difference(box(0,0,200,300)).difference(box(50,-20,150,5))
outside=frame.difference(walls)
items=[dict(kind="wall",thickness=10)]
data=dict(lines=[["threshold",[50,0],[150,0]],["axis",[100,0],[100,220]]],
          notes=[dict(handle="s",text="Slope 10%",point=[120,100])],cars=[])
r=dict(id="view",site_evidence=data,missing_boundaries=[dict(kind="gap",span=100,start=[50,0],end=[150,0])])
z,=open_spaces(r,items,outside,1e-5)
assert z["ramp"]["axis_handle"]=="axis" and z["kind"]=="open_space"
data["notes"]=[]
assert "ramp" not in open_spaces(r,items,outside,1e-5)[0]
data["lines"].pop(0)
assert not open_spaces(r,items,outside,1e-5)
print("Column registration, review exclusion, scale mismatch, threshold and slope checks passed")

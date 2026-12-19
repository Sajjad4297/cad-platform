"""Exploded geometry without block names, template keys or layer hints."""
from math import pi
from shapely import box
from symbols import points
from furnishings import detect_furnishings, curve

def frame(x,y,w,h):
    return dict(type="LWPOLYLINE",closed=True,vertices=[[x,y],[x+w,y],[x+w,y+h],[x,y+h]])

def circle(x,y,r):
    return dict(type="CIRCLE",center=[x,y],radius=r)

def detect(rows,seats=(),scale=.01):
    return [kind for kind, group, reason in detect_furnishings(rows,scale,seats,points)]

stove=[frame(0,0,60,60)]+[circle(x,y,7) for x in (14,46) for y in (14,46)]
assert detect(stove)==["stove"]
assert not detect(stove[:-1])
assert not detect(stove,scale=.001)
assert not detect(stove[:1]+[circle(x,30,6) for x in (8,22,36,51)])
cabinets=[frame(61,0,60,60),frame(122,0,60,60)]
assert detect(stove+cabinets)==["stove","cabinet_run"]
assert not detect(cabinets)
sink=[frame(0,0,100,60),frame(5,5,40,50),frame(55,5,40,50),circle(25,30,3),circle(75,30,3)]
assert detect(sink)==["sink"] and not detect(sink[:-1])
oval=dict(type="ELLIPSE",center=[30,25],major_axis=[24,0],ratio=.7)
basin=[frame(0,0,60,50),oval,circle(30,25,2)]
assert detect(basin)==["basin"] and not detect(basin[:-1])
quarter=curve(dict(oval,end_param=pi/2,extrusion=[0,0,-1]),points)
assert abs(quarter[-1][1]-8.2)<1e-6 and quarter[0]!=quarter[-1]
bed=[frame(0,0,200,160),frame(5,10,40,60),frame(5,90,40,60)]
assert detect(bed)==["bed"] and not detect(bed[:-1])
table=[frame(0,0,100,60)]
chairs=[box(-145,0,-70,70),box(175,0,245,70)]
assert detect(table,chairs)==["coffee_table"]
assert not detect(table,chairs[:1]) and not detect(table,[chairs[0],box(-140,75,-70,145)])
assert detect([frame(-65,0,35,35)],chairs)==["side_table"]
assert not detect([frame(-65,0,35,35)])
seat=[dict(type="ARC",center=[x,y],radius=5,start_angle=a,end_angle=a+90)
      for x,y,a in [(5,5,180),(65,5,270),(65,65,0),(5,65,90)]]
for a,b in [((5,0),(65,0)),((70,5),(70,65)),((65,70),(5,70)),((0,65),(0,5))]:
    seat.append(dict(type="LINE",start=a,end=b))
for x in (10,60):
    for y in (10,60):
        seat.extend([dict(type="LINE",start=[x-5,y],end=[x+5,y]),
                     dict(type="LINE",start=[x,y+5],end=[x,y-5])])
assert detect(seat)==["armchair"] and not detect(seat[:-2])
print("Exploded seating, tables, kitchen, cabinets, bed, basin, arcs and negative controls passed")

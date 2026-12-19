"""Synthetic CAD geometry with explicit expected objects, independent of uploaded files."""
from math import isclose, dist
from elements import detect

def line(h,a,b,layer="0"):
    return dict(type="LINE",handle=h,layer=layer,start=[*a,0],end=[*b,0])

def jamb(x):
    return dict(type="LWPOLYLINE",closed=True,vertices=[[x,0,0],[x+5,0,0],[x+5,10,0],[x,10,0]])

def insert(h,name="arbitrary"):
    return dict(type="INSERT",handle=h,layer="0",name=name,insert=[100,300,0],rotation=90,xscale=-1,yscale=1)

arc=dict(type="ARC",center=[5,10,0],radius=80,start_angle=0,end_angle=90)
block=dict(base_point=[0,5,0],entities=[jamb(0),jamb(85),arc,line("leaf",(5,10),(5,90))])

def run(items,kind="plan",definition=block):
    cad=dict(entities=items,blocks={"arbitrary":definition,"D90":dict(block,entities=[arc])})
    region=dict(id="a",kind=kind,handles=[e["handle"] for e in items])
    detect(cad,[region])
    return region.get("elements",[])

door,=run([insert("A")])
assert door["kind"]=="door" and door["span"]==90 and door["thickness"]==10
assert dist(door["start"],[100,300])<1e-7 and dist(door["end"],[100,210])<1e-7
assert not run([insert("B","D90")])
assert not run([insert("A")],"elevation")
assert not run([insert("A")],"furniture")
assert not run([insert("A")],definition=dict(block,entities=block["entities"][:-1]))
assert not run([dict(insert("A"),xscale=2)])
assert not run([dict(insert("A"),row_count=4)])
walls=[line(f"{x}/{y}",(x,y),(x+100,y),"Walls") for x in [0,200] for y in [0,20]]
rails=[line(str(y),(100,y),(200,y),"frame") for y in [0,10,20]]
found=run(walls+rails)
assert sorted(o["kind"] for o in found)==["wall","wall","window"]
window=next(o for o in found if o["kind"]=="window")
assert len(window["adjacent_runs"])==2 and window["span"]==100
assert not run(rails)
assert not any(o["kind"]=="window" for o in run(walls[:2]+rails))
assert len(run(walls+[dict(walls[0],handle="dup")]))==2
stairs,=run([line(str(i),(0,i*20),(150,i*20),"stair") for i in range(8)])
assert stairs["kind"]=="stair" and stairs["tread_lines"]==8
assert not run([line("a",(0,0),(200,0),"DIM"),line("b",(0,10),(200,10),"DIM")])
diagonal,=run([line("x",(0,0),(100,100),"Walls"),line("y",(10,-10),(110,90),"Walls")])
assert isclose(diagonal["span"],100*2**.5) and isclose(diagonal["thickness"],10*2**.5)
# Mitered 3-rail window between a perpendicular wall and a 45-degree wall, with unrounded endpoints.
miter_walls=[line("v1",(0,-50),(0,50),"Walls"),line("v2",(-10,-50),(-10,50),"Walls"),
             line("d1",(200,0),(250,50),"Walls"),line("d2",(210,-10),(260,40),"Walls")]
miter_rails=[line("r1",(0,5),(205,5),"frame"),line("r2",(0,0),(200,0),"frame"),line("r3",(0,-5),(195,-5),"frame")]
miter_found=run(miter_walls+miter_rails)
miter_win=next(o for o in miter_found if o["kind"]=="window")
assert isclose(miter_win["span"],200) and len(miter_win["adjacent_runs"])==2
# Short anchored wall pier (<2*thickness) between two windows vs isolated short square.
pier_items=[line("w1a",(0,0),(100,0),"Walls"),line("w1b",(0,20),(100,20),"Walls"),
            line("p1",(200,0),(221,0),"Walls"),line("p2",(200,20),(221,20),"Walls"),
            line("w2a",(321,0),(421,0),"Walls"),line("w2b",(321,20),(421,20),"Walls"),
            line("wa1",(100,0),(200,0),"frame"),line("wa2",(100,10),(200,10),"frame"),line("wa3",(100,20),(200,20),"frame"),
            line("wb1",(221,0),(321,0),"frame"),line("wb2",(221,10),(321,10),"frame"),line("wb3",(221,20),(321,20),"frame"),
            line("iso1",(500,500),(520,500),"Walls"),line("iso2",(500,520),(520,520),"Walls")]
pier_found=run(pier_items)
assert sum(o["kind"]=="window" for o in pier_found)==2
assert sum(o["kind"]=="wall" for o in pier_found)==3
# Continuous-face collinear wall stitching across a small notch, but not across an opening.
stitch_items=[line("out",(0,0),(300,0),"Walls"),line("in1",(0,20),(140,20),"Walls"),line("in2",(155,20),(300,20),"Walls")]
stitched,=run(stitch_items)
assert stitched["kind"]=="wall" and isclose(stitched["span"],300) and "continuous_face_bridge" in stitched["evidence"]
# Nested block expansion: unit block containing walls and a nested door block, rotated 90 degrees.
unit_block=dict(base_point=[0,0,0],entities=[
    line("uw1",(0,0),(200,0),"0"),line("uw2",(0,10),(200,10),"0"),
    dict(type="INSERT",handle="ud",layer="0",name="arbitrary",insert=[200,5,0],rotation=0,xscale=1,yscale=1),
])
nested_cad=dict(
    entities=[dict(type="INSERT",handle="u1",layer="Walls",name="unit",insert=[500,500,0],rotation=90,xscale=1,yscale=1)],
    blocks={"arbitrary":block,"unit":unit_block},
)
nested_reg=dict(id="n",kind="plan",handles=["u1"])
detect(nested_cad,[nested_reg])
assert sorted(o["kind"] for o in nested_reg["elements"])==["door","wall"]
# Structural column block anchored to a wall is retained; floating unanchored column is rejected.
col_block=dict(base_point=[0,0,0],entities=[
    dict(type="LWPOLYLINE",closed=True,layer="0",vertices=[[-10,-10,0],[10,-10,0],[10,10,0],[-10,10,0]])
])
col_cad=dict(
    entities=[line("cw1",(0,0),(100,0),"Walls"),line("cw2",(0,20),(100,20),"Walls"),
              dict(type="INSERT",handle="c_ok",layer="2",name="col",insert=[110,10,0],rotation=0,xscale=1,yscale=1),
              dict(type="INSERT",handle="c_far",layer="2",name="col",insert=[500,500,0],rotation=0,xscale=1,yscale=1)],
    blocks={"col":col_block},
)
col_reg=dict(id="c",kind="plan",handles=["cw1","cw2","c_ok","c_far"])
detect(col_cad,[col_reg])
assert sum("structural_column" in o["evidence"] for o in col_reg["elements"])==1
# Cross-layer wall: anchored cross-layer wall is kept; floating title underline is rejected.
xlay_items=[insert("xd"),
            line("xw1",(100,300),(300,300),"2"),line("xw2",(100,310),(300,310),"0"),
            line("ut1",(0,-200),(700,-200),"2"),line("ut2",(0,-190),(700,-190),"0")]
xlay_found=run(xlay_items)
assert sum("cross_layer_pair" in o["evidence"] for o in xlay_found)==1
# Concentric arc curved wall discretizes into wall chords.
arc_wall=[dict(type="ARC",handle="a1",layer="Walls",center=[0,0,0],radius=100,start_angle=0,end_angle=90),
          dict(type="ARC",handle="a2",layer="Walls",center=[0,0,0],radius=120,start_angle=0,end_angle=90)]
arc_found=run(arc_wall)
assert len(arc_found)>=4 and all("concentric_arcs" in o["evidence"] for o in arc_found)
# Loose model-space swing door between two walls.
loose_items=[line("lw1",(0,0),(100,0),"Walls"),line("lw2",(0,10),(100,10),"Walls"),
             line("lw3",(180,0),(280,0),"Walls"),line("lw4",(180,10),(280,10),"Walls"),
             dict(type="ARC",handle="la",layer="0",center=[100,5,0],radius=80,start_angle=0,end_angle=90),
             line("ll",(100,5),(100,85),"0")]
loose_found=run(loose_items)
assert any(o["kind"]=="door" and "loose_swing_arc" in o["evidence"] for o in loose_found)
# 4-rail double-glazed window & explicit window-layer 2-rail window.
quad_rails=[line("q1",(100,0),(200,0),"frame"),line("q2",(100,7),(200,7),"frame"),
            line("q3",(100,13),(200,13),"frame"),line("q4",(100,20),(200,20),"frame")]
assert any(o["kind"]=="window" and "four_rails" in o["evidence"] for o in run(walls+quad_rails))
two_rails=[line("t1",(100,0),(200,0),"WINDOW"),line("t2",(100,20),(200,20),"WINDOW")]
assert any(o["kind"]=="window" and "two_rails" in o["evidence"] for o in run(walls+two_rails))
print("Door, mirror, rotation, negative controls, diagonal wall, mitered/4-rail/2-rail window, pier, stitching, nested block, column, cross-layer, curved wall, loose door and duplicate checks passed")

from fingerprints import fingerprint, enrich
key = fingerprint(block)
assert key and fingerprint(dict(entities=list(reversed(block["entities"])))) == key
# Reflect across y=x, double scale and translate.
def transform(p):
    return [2*p[1]+3, 2*p[0]-8, 0]
copy = [dict(j,vertices=list(map(transform,j["vertices"]))) for j in block["entities"][:2]]
copy.extend([dict(arc,center=transform(arc["center"]),radius=160),
             line("other",(183,2),(23,2))])
assert fingerprint(dict(entities=copy)) == key
assert fingerprint(dict(entities=copy+[dict(type="INSERT")])) is None
assert fingerprint(dict(entities=copy[:2]+[dict(copy[2],start_angle=90,end_angle=0),copy[3]])) != key
door["decision"]="accepted"
enrich({"blocks":{"arbitrary":block}},[{"elements":[door]}])
assert door["decision"]=="accepted" and door["fingerprint"]==key
print("Door shape invariance, unsupported geometry, arc sweep and review retention passed")

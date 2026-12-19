from symbols import fingerprint, align_furniture, recognize_symbols
from room_types import classify_rooms
from copy import deepcopy

paths=[[(0,0),(1,1)],[(0,0),(1,2)]]
assert fingerprint(paths)==fingerprint([[(4,6),(2,2)],[(4,4),(2,2)]])
assert fingerprint(paths)!=fingerprint(paths[:1])
def anchor(i,x,y):
    return dict(kind="door",id=str(i),handles=[str(i)],start=[x,y],end=[x+80,y],decision="pending",thickness=10)
a=[anchor(i,x,y) for i,(x,y) in enumerate(((0,0),(0,100),(140,250)))]
b=dict(id="b",handles=[],elements=[anchor(i,x+500,y) for i,(x,y) in enumerate(((0,0),(0,100),(140,250)))])
assert align_furniture(a,[b],[],{})[2]==500
assert not align_furniture(a,[b,deepcopy(b)],[],{})
assert not align_furniture(a[:2],[b],[],{})
def line(p,q):
    return dict(type="LINE",start=p,end=q)
block=dict(base_point=[0,0,0],entities=[line([0,0],[10,0]),line([10,0],[10,20]),line([10,20],[0,0])])
insert=dict(handle="t",type="INSERT",name="Bed2",insert=[50,50,0],xscale=-1,rotation=90)
room=dict(id="room",kind="room",decision="pending",rings=[[(0,0),(100,0),(100,100),(0,100),(0,0)]])
r=dict(id="plan",kind="plan",handles=["t"],elements=[room])
recognize_symbols(dict(entities=[insert],blocks={"Bed2":block}),[r])
bed=r["elements"][1]
assert bed["symbol_type"]=="bed" and tuple(map(round,bed["bounds"]))==(30,40,50,50)
def use():
    classify_rooms(r)
    return r["room_types"]["room"]["use"]
assert use()=="bedroom" and bed["room_id"]=="room"
bed["decision"]="rejected"
assert use()=="unknown" and "room_id" not in bed
bed["decision"]="pending"
r["labels"]=[dict(text="آشپزخانه",point=[10,10],handle="h")]
assert use()=="unknown" and r["room_types"]["room"]["status"]=="conflict"
bed["rings"]=[[(80,0),(110,0),(110,20),(80,20),(80,0)]]
assert use()=="kitchen" and "room_id" not in bed
r["labels"]=[]
bed["rings"]=[[(10,10),(20,10),(20,20),(10,20),(10,10)]]
for symbol,expected in (("toilet","toilet"),("shower","bathroom"),("bathtub","bathroom"),("stove","kitchen"),("basin","unknown"),("sofa","unknown")):
    bed["symbol_type"]=symbol
    assert use()==expected
r["elements"].append(dict(bed,id="chair",symbol_type="armchair"))
assert use()=="living"
room["decision"]="rejected"
classify_rooms(r)
assert not r["room_types"] and "room_id" not in bed
print("Templates, competing alignments, transformed blocks, rejection, room overlap and semantic conflicts passed")

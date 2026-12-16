from regions import review
from takeoff import measure
r=dict(references=[dict(id="A:0",length=2000)])
body=dict(kind="plan",level="Ground",repeats=2,reference="A:0",metres=20)
review(r,body,.001)
assert r["review"]["differs_from_header"]
cad=dict(units={"code":4},entities=[dict(type="LINE",start=[0,0,0],end=[2000,0,0],handle="A",layer="X")])
assert measure(cad,r["review"]["metres_per_unit"])["measurements"][0]["quantity"]==20
for field,value in [("metres",0),("level",""),("reference","missing"),("repeats",-2)]:
    try:
        review(r,{**body,field:value},.001)
    except ValueError:
        continue
    raise AssertionError(field)
review(r,{"kind":"section"},.001)
assert not r["review"]["include"]
review(r,{"clear":True},.001)
assert r["review"] is None
print("Scale override, validation and exclusion checks passed")

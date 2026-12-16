from recognize import analyze, classify

assert classify("پلان طبقه اول")==("plan","طبقه اول")
assert classify("پلان مبلمان")==("furniture",None)
assert classify("GROUND FRAMING PLAN")==("structure",None)
assert classify("SECTION A-A")==("section",None)
assert classify("TYPICAL FLOOR PLAN")==("plan","typical")
def title(name, x, y, handle):
    return dict(type="TEXT",text=name,insert=[x,y,0],height=10,handle=handle)
cad=dict(units={"code":4},entities=[
    title("GROUND FLOOR PLAN",0,0,"A"),title("FURNITURE PLAN",430,0,"B"),
    title("SCALE 1:100",50,-10,"C"),
    dict(type="INSERT",name="D70",insert=[80,150,0],handle="D"),
    dict(type="INSERT",name="D70",insert=[480,150,0],handle="E"),
    dict(type="LINE",start=[30,20,0],end=[30,200,0],handle="F")])
report=analyze(cad)
a,b=report["regions"]
assert a["blocks"]==b["blocks"]=={"D70":1}
assert not set(a["handles"]).intersection(b["handles"])
assert a["plot_scale"]=="1:100" and report["declared_metres_per_unit"]==.001
assert a["references"][0]["length"]==180 and a["review"] is None
cad["entities"]=cad["entities"][3:]
assert analyze(cad)["regions"][0]["kind"]=="unknown"
print("Title, separation, reference length and unknown-view checks passed")

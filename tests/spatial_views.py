from facade_match import register, rows_for, balcony, collect_projection

pairs = [(10-x,x,("p",str(x),10-x)) for x in (1,3,6)]
assert register(pairs)==(-1,10)
assert not register(pairs[:2])
assert not register(pairs+[(10+x,x,("p",str(x),10+x)) for x in (1,3,6)])
blocks={"W1":dict(entities=[dict(vertices=[[-180,0],[0,160]])])}
src=collect_projection([dict(type="INSERT",name="W1",insert=[10,j*300],handle=str(j),xscale=-1)
                        for j in range(3)],blocks,"elevation")
profiles={"W1":dict(width_m=1.8)}
rows=rows_for(src,profiles,.01,[300],3)
assert rows[0][1][0][2]==100
assert not rows_for(src,profiles,.01,[300],4)
src["panels"]=[[0,380,-90,-10,"guard"],[0,380,-90,180,"frame"]]
src["projected"].append(["WD1","door",200,380,-90])
plan=dict(elements=[dict(id="bay",kind="window",start=[0,100],end=[350,100])])
lines=[[0,380,0,"front"]]
assert balcony(src,plan,lines,rows[0],.01)["depth_m"]==1
assert balcony(src,plan,[],rows[0],.01) is None
assert balcony(src,plan,lines*2,rows[0],.01) is None
plan["elements"][0]["decision"]="rejected"
assert balcony(src,plan,lines,rows[0],.01) is None

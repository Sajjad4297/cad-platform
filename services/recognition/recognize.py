"""Title-led partitioning. Coordinates stay in native DXF model space."""
from collections import Counter
from math import dist
import re
from statistics import median

SCALE = {1:.0254, 2:.3048, 3:1609.344, 4:.001, 5:.01, 6:1, 7:1000,
         10:.9144, 13:1e-6, 14:.1, 21:1200/3937}
RULES = [
    ("structure", r"FRAMING|FOUNDATION|STRUCTURAL|فونداسیون|تیرریزی|سازه"),
    ("furniture", r"FURNIT\w*|مبلمان|چیدمان"),
    ("site", r"SITE\s*PLAN|سایت پلان|جانمایی"),
    ("roof", r"ROOF\s*PLAN|پلان بام"),
    ("detail", r"\bDETAILS?\b|جزئیات|دیتیل"),
    ("section", r"\bSECTION\b|مقطع|برش"),
    ("elevation", r"\bELEVATION\b|^نما"),
    ("plan", r"\bPLAN\b|پلان"),
]
LEVELS = [("basement","BASEMENT|زیرزمین"), ("ground","GROUND|همکف"),
          ("typical","TYPICAL|تیپ"), ("roof","ROOF|بام")]


def classify(text):
    text = " ".join(text.upper().replace("ي","ی").replace("ك","ک").replace("\u200c"," ").split())
    if len(text)>100:
        return None
    for kind, pattern in RULES:
        if re.search(pattern,text):
            level = None
            if kind in ("plan","roof"):
                level = next((v for v,p in LEVELS if re.search(p,text)),None)
                if not level:
                    match = re.search(r"(\d+(?:ST|ND|RD|TH)?|FIRST|SECOND|THIRD)\s*FLOOR|طبقه\s+\S+",text)
                    level = match[0] if match else None
            return kind,level


def points(e):
    if e["type"]=="LINE":
        return [e["start"][:2],e["end"][:2]]
    if "vertices" in e:
        return [p[:2] for p in e["vertices"]]
    for key in ("insert","center","location"):
        if key in e:
            return [e[key][:2]]
    return []


def partition(titles, extent):
    if not titles:
        return [dict(id="r1",title="",kind="unknown",level=None,bounds=extent,
                     title_handle=None,plot_scale=None)]
    rows=[]
    for t in sorted(titles,key=lambda a:a["y"]):
        if not rows or t["y"]-rows[-1][0]["y"] > 3*max(t["h"],rows[-1][0]["h"]):
            rows.append([])
        rows[-1].append(t)
    out=[]
    for row in rows:
        row.sort(key=lambda a:a["x"])
        for i,t in enumerate(row):
            x,y,h=t["x"],t["y"],t["h"]
            gaps=[abs(other["x"]-x) for other in row if other!=t and abs(other["x"]-x)>h]
            width=min(gaps,default=42*h)
            width=min(width,70*h)
            left=max(x-width*.58,(row[i-1]["x"]+x)/2 if i else -float("inf"))
            right=min(x+width*.58,(row[i+1]["x"]+x)/2 if i+1<len(row) else float("inf"))
            bottom=y-2*h
            above=[a["y"]-2*a["h"] for a in titles if left<a["x"]<right and a["y"]>y+3*h]
            top=min(y+max(2*width,30*h),min(above,default=float("inf")))
            if len(titles)==1:
                bounds=extent
            else:
                bounds=[left,bottom,right,top]
            out.append(dict(id="r"+str(len(out)+1),title=t["title"],kind=t["kind"],
                level=t["level"],bounds=bounds,title_handle=t["handle"],plot_scale=t["scale"]))
    return out


def room_label(text):
    clean = " ".join(text.strip().split())
    if not 2 <= len(clean) <= 40:
        return None
    if re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?(?:\s*[%°'\"]+)?", clean):
        return None
    if re.search(r"^(?:SCALE|SC\.|مقیاس|SLOPE|[SL]\s*=)|(?:FLOOR\s*PLAN|پلان\s*طبقه)", clean, re.I):
        return None
    if not re.search(r"[A-Za-z\u0600-\u06FF]{2}", clean):
        return None
    return clean


def analyze(cad):
    titles, scales, shapes = [], [], []
    lowx=lowy=float("inf")
    highx=highy=-float("inf")
    for e in cad["entities"]:
        pts=points(e)
        if not pts:
            continue
        xs,ys=zip(*pts)
        bounds=(min(xs),min(ys),max(xs),max(ys))
        lowx,lowy=min(lowx,bounds[0]),min(lowy,bounds[1])
        highx,highy=max(highx,bounds[2]),max(highy,bounds[3])
        shapes.append((e,bounds,pts))
        if e["type"] not in ("TEXT","MTEXT"):
            continue
        text=e["text"].strip()
        x,y=pts[0]
        h=max(abs(e.get("height") or e.get("char_height") or 1),1e-8)
        scale=re.search(r"(?:SCALE|SC\.|مقیاس)\s*:?\s*1\s*[:/]\s*(\d+)",text,re.I)
        if scale:
            scales.append((x,y,scale[1]))
        match=classify(text)
        if match:
            titles.append(dict(x=x+min(len(text),30)*h*.29,y=y,h=h,handle=e["handle"],
                               title=text,kind=match[0],level=match[1]))
    for t in titles[:250]:
        nearest=min(scales,key=lambda s:dist(s[:2],(t["x"],t["y"])),default=None)
        t["scale"]="1:"+nearest[2] if nearest and dist(nearest[:2],(t["x"],t["y"]))<13*t["h"] else None
    extent=[lowx,lowy,highx,highy] if shapes else [0,0,0,0]
    regions=partition(titles[:250],extent)
    for region in regions:
        x,y,r,t=region["bounds"]
        members=[]
        blocks=Counter()
        refs=[]
        labels=[]
        for e,(a,b,c,d),pts in shapes:
            if a<x or b<y or c>r or d>t:
                continue
            members.append(e["handle"])
            if e["type"]=="INSERT":
                blocks[e["name"]]+=1
            if e["type"] in ("TEXT","MTEXT") and e["handle"]!=region.get("title_handle"):
                lbl=room_label(e.get("text",""))
                if lbl:
                    labels.append(dict(text=lbl,point=list(pts[0]),handle=e["handle"]))
            if e["type"] in ("LINE","LWPOLYLINE","POLYLINE") and e.get("extrusion",[0,0,1])==[0,0,1]:
                if e.get("vertices") and any(p[-1] for p in e["vertices"]):
                    continue
                for j,(p,q) in enumerate(zip(pts,pts[1:])):
                    length=dist(p,q)
                    if length>0:
                        refs.append(dict(id=f'{e["handle"]}:{j}',start=p,end=q,length=length))
        refs.sort(key=lambda a:-a["length"])
        region.update(handles=members,blocks=dict(blocks),references=refs[:12],labels=labels,review=None)
    regions.sort(key=lambda r:r["kind"]!="plan")
    return dict(schema="recognition.v1",state="ready",drawing_units=cad["units"],
                declared_metres_per_unit=SCALE.get(cad["units"]["code"]),
                method="title_rows" if titles else "unclassified_extent",
                truncated=len(titles)>250,regions=regions)

"""Match plan symbols using block geometry and grouped drafting primitives."""
from automation import estimate
from furnishings import curve, detect_furnishings
from shapely import Polygon
from collections import defaultdict
from hashlib import sha256
from math import radians,dist
from cmath import rect
from statistics import median
import re
from shapely import LineString, MultiPoint, STRtree
from elements import doorway,door


def points(e):
    kind=e["type"]
    if kind=="LINE":
        return [e["start"][:2],e["end"][:2]]
    if kind=="LWPOLYLINE":
        pts=[v[:2] for v in e["vertices"]]
        return pts+pts[:int(e.get("closed",False))]
    if kind in ("CIRCLE","ARC","ELLIPSE"):
        center=complex(*e["center"][:2])
        u=complex(*e["major_axis"][:2]) if kind=="ELLIPSE" else e["radius"]
        start=radians(e.get("start_angle",0))
        span=radians((e.get("end_angle",360)-e.get("start_angle",0))%360 or 360)
        out=[]
        for j in range(25):
            v=rect(1,start+j*span/24)
            p=center+u*complex(v.real,v.imag*e.get("ratio",1))
            out.append([p.real,p.imag])
        return out
    return []


def group_paths(items,t):
    # Group nearby drafting marks only on the same layer.
    layers=defaultdict(list)
    for e in items:
        if e["type"] not in ("LINE","ARC","CIRCLE","ELLIPSE","LWPOLYLINE"):
            continue
        pts=points(e)
        if len(pts)<2:
            continue
        line=LineString(pts)
        if line.length<50*t:
            layers[e.get("layer","0")].append((e,line))
    for rows in layers.values():
        if len(rows)>4000 or sum(e["type"]=="ARC" for e,_ in rows)<2:
            continue
        tree=STRtree([line for _,line in rows])
        seen=set()
        for i in range(len(rows)):
            if i in seen:
                continue
            stack=[i]
            seen.add(i)
            group=[]
            while stack:
                k=stack.pop()
                group.append(rows[k][0])
                for j in tree.query(rows[k][1],predicate="dwithin",distance=t*.82):
                    if j not in seen:
                        seen.add(j)
                        stack.append(int(j))
            if 10<=len(group)<=250:
                yield group


def fingerprint(paths):
    # Relative coordinates and sorted strokes are invariant to translation,
    # uniform scaling, drawing order and line direction.
    pts=[p for path in paths for p in path]
    if not pts:
        return
    xs,ys=zip(*pts)
    x,y=min(xs),min(ys)
    unit=max(max(xs)-x,max(ys)-y)
    if not unit:
        return
    strokes=[]
    for path in paths:
        if path:
            seq=tuple((round((a-x)/unit*1000),round((b-y)/unit*1000)) for a,b in path)
            strokes.append(min(seq,seq[::-1]))
    return sha256(repr(sorted(strokes)).encode()).hexdigest()[:24]

# Normalized stroke templates inspected on the furnished view. No drawing
# handles, absolute positions or numeric block names are used for matching.
TEMPLATES = {
    "0ab5fef99a76a112f923336b":"bed",
    "c45fd624bd77aab8aee6ecda":"toilet",
    "e61c34fece8bc5c5c0861e7f":"basin",
    "f723718997214079e3e09bdc":"armchair",
    "7ae559128e78aa5b7947e859":"shower",
    "450b053bdd4ca241095bf712":"sofa",
    "3f22154bf52ed0b73ab99721":"sofa",
    "a9d994f6267af5d4df3956c5":"toilet",
    "8597f58b716fd69f209859b2":"sofa",
    "4487bd9453cbe4408b0f1c67":"armchair",
}
NAMES = {
    "dining_table": "dining[-_ ]?table|میز ناهارخوری", "dining_chair": "dining[-_ ]?chair|صندلی ناهارخوری",
    "bed":"bed|تخت", "toilet":"wc|toilet|توالت", "basin":"basin|washbasin|روشویی",
    "sink":"kitchen sink|sink|سینک", "stove":"stove|cooktop|اجاق",
    "shower":"shower|دوش","bathtub":"bathtub|وان","sofa":"sofa|couch|مبل",
    "armchair":"armchair","fridge":"fridge|refrigerator|یخچال",
}


def segments(items,shift=0j):
    return {tuple(sorted((round(e[k][0]+shift.real,3),round(e[k][1]+shift.imag,3))
                         for k in ("start","end"))) for e in items if e["type"]=="LINE"}


def align_furniture(anchors,plans,items,entities):
    """Prefer exact door constellations, abstain on competing alignments."""
    if not 3<=len(anchors)<=200:
        return
    tol=median(e["thickness"] for e in anchors)*.2
    if tol<=0:
        return
    candidates=[]
    for plan in plans:
        offsets=defaultdict(list)
        for a in anchors:
            for b in plan["elements"]:
                if b["kind"]!="door" or b["decision"]=="rejected":
                    continue
                p,q=sorted([a["start"],a["end"]])
                x,y=sorted([b["start"],b["end"]])
                d=complex(*x)-complex(*p)
                if abs(complex(*q)+d-complex(*y))<=tol:
                    offsets[round(d.real/tol),round(d.imag/tol)].append((a,b,d))
        for pairs in offsets.values():
            n=len(pairs)
            if n<max(3,.8*len(anchors)) or any(len({p[j]["handles"][0] for p in pairs})!=n for j in (0,1)):
                continue
            shift=sum(p[2] for p in pairs)/n
            if max(abs(p[2]-shift) for p in pairs)>tol:
                continue
            target_lines=segments(entities[h] for h in plan["handles"] if h in entities)
            common=len(target_lines & segments(items,shift))
            if len(target_lines)>=10 and common<len(target_lines)*.6:
                continue
            candidates.append((n,plan,shift,[p[1]["id"] for p in pairs],common,len(target_lines)))
    candidates.sort(key=lambda row:(-row[0],-row[4]))
    if candidates and (len(candidates)==1 or candidates[0][0]>candidates[1][0] or candidates[0][4]>=candidates[1][4]+5):
        return candidates[0]


def symbol(kind,paths,source,handles,evidence):
    hull=MultiPoint([p for path in paths for p in path]).minimum_rotated_rectangle
    if hull.geom_type!="Polygon" or hull.area<=1e-9:
        return
    a,b,c,d,_=hull.exterior.coords
    if dist(a,b)<dist(b,c):
        a,b,c,d=b,c,d,a
    def mid(p,q):
        return [(x+y)/2 for x,y in zip(p,q)]
    return dict(kind="symbol",symbol_type=kind,source_region=source,handles=sorted(handles),
        rings=[list(hull.exterior.coords)],paths=paths,bounds=hull.bounds,
        start=mid(a,d),end=mid(b,c),span=dist(a,b),thickness=dist(b,c),
        decision="pending",evidence=[evidence])


def recognize_symbols(cad,regions):
    entities={e["handle"]:e for e in cad["entities"]}
    blocks={name.casefold():b for name,b in cad["blocks"].items()}
    plans=[r for r in regions if (r.get("review") or {}).get("kind",r["kind"])=="plan" and r.get("elements")]
    cache={}
    for r in regions:
        r.pop("furniture_alignment",None)
        if r not in plans and (r.get("review") or {}).get("kind",r["kind"])!="furniture":
            continue
        items=[entities[h] for h in r["handles"] if h in entities]
        target,shift=r,0j
        if r not in plans:
            anchors=[]
            for e in items:
                if e["type"]=="INSERT" and (b:=blocks.get(e["name"].casefold())):
                    obj=door(e,b,doorway(b))
                    if obj:
                        anchors.append(obj)
            fit=align_furniture(anchors,plans,items,entities)
            if not fit:
                continue
            count,target,shift,ids,common,total=fit
            r["furniture_alignment"]=dict(target=target["id"],doors=count,door_ids=ids,
                                          translation=[shift.real,shift.imag],matched_lines=common,plan_lines=total)
        def add(kind,paths,handles,method):
            obj=symbol(kind,paths,r["id"],handles,method)
            if not obj:
                return
            for other in target["elements"]:
                if other.get("symbol_type")==kind and dist(other["start"],obj["start"])<obj["span"]*.05:
                    return
            if target is not r:
                obj["evidence"].append("aligned_drawing")
            obj["id"]=target["id"]+"-S"+str(sum(o["kind"]=="symbol" for o in target["elements"])+1)
            target["elements"].append(obj)
        for e in items:
            if e["type"]!="INSERT" or e.get("row_count",1)!=1 or e.get("column_count",1)!=1:
                continue
            name=e["name"].casefold()
            block=blocks.get(name)
            if not block or len(block["entities"])>500 or e.get("extrusion",[0,0,1])!=[0,0,1]:
                continue
            if name not in cache:
                paths=[ps for sub in block["entities"] if len(ps:=points(sub))>1]
                kind=TEMPLATES.get(fingerprint(paths))
                method="stroke_template"
                if not kind and len(paths)>=3:
                    method="symbol_name"
                    kind=next((k for k,pat in NAMES.items() if re.fullmatch(
                        r"(?:a[-_ ])?(?:"+pat+r")(?:[-_ ]?\d+)?",name)),None)
                cache[name]=kind,paths,method
            kind,paths,method=cache[name]
            if not kind:
                continue
            base=complex(*block["base_point"][:2])
            pos=complex(*e["insert"][:2])+shift
            u=rect(1,radians(e.get("rotation",0)))
            def world(p):
                z=complex(*p)-base
                q=pos+u*complex(z.real*e.get("xscale",1),z.imag*e.get("yscale",1))
                return [q.real,q.imag]
            add(kind,[[world(p) for p in path] for path in paths],[e["handle"]],method)
        sizes=[e["thickness"] for e in target["elements"] if e["kind"]=="door"]
        if sizes:
            for group in group_paths(items,median(sizes)):
                paths=[points(e) for e in group]
                kind=TEMPLATES.get(fingerprint(paths))
                if kind:
                    add(kind,[[[x+shift.real,y+shift.imag] for x,y in path] for path in paths],
                        [e["handle"] for e in group],"group_template")
        scale = estimate(target, target["elements"], None)["metres_per_unit"]
        if not scale:
            continue
        used = {h for o in target["elements"] if o["kind"] == "symbol" for h in o["handles"]}
        def local_seat(o):
            return Polygon([(x-shift.real, y-shift.imag) for x,y in o["rings"][0]])
        seats = [local_seat(o) for o in target["elements"] if o.get("symbol_type") in ("sofa","armchair")]
        remaining = [e for e in items if e["handle"] not in used]
        for kind, group, reason in detect_furnishings(remaining, scale, seats, points):
            handles = [e["handle"] for e in group]
            if used.intersection(handles):
                continue
            paths = [[[x+shift.real, y+shift.imag] for x,y in curve(e, points)] for e in group]
            before = len(target["elements"])
            add(kind, paths, handles, reason)
            if len(target["elements"]) > before:
                used.update(handles)
                if kind in ("sofa","armchair"):
                    seats.append(local_seat(target["elements"][-1]))

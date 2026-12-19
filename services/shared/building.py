"""Derived plan evidence. Never modify physical wall or room geometry."""
from collections import Counter
from itertools import combinations
from math import dist
from statistics import median
import re
from shapely import LineString, Point, Polygon, STRtree, get_parts, union_all
from shapely.affinity import translate


def open_spaces(region,items,outside,grid):
    data=region.get("site_evidence")
    if not data or outside.is_empty or not items:
        return []
    t=median(e["thickness"] for e in items)
    lines=[(h,LineString([a,b])) for h,a,b in data["lines"] if dist(a,b)>2*t]
    if not lines:
        return []
    tree=STRtree([l for _,l in lines])
    zones=[]
    obstructions=union_all([Polygon(ring) for e in region.get("elements",[])
        if e["kind"] in ("shaft","stair") and e["decision"]!="rejected" for ring in e["rings"]])
    for gap in region["missing_boundaries"]:
        if gap["kind"]!="gap" or gap["span"]<4*t:
            continue
        bridge=LineString([gap["start"],gap["end"]])
        # Require a drawn threshold spanning both jambs. Only cut a copy of
        # the outside free space. Keep the opening in the physical model.
        threshold=next(((h,line) for i in sorted(tree.query(bridge,predicate="dwithin",distance=t))
                        for h,line in [lines[i]] if line.hausdorff_distance(bridge)<=t),None)
        if not threshold:
            continue
        handle,line=threshold
        cut=line.buffer(t*.06,cap_style="square")
        for patch in get_parts(outside.difference(cut)):
            if (patch.geom_type!="Polygon" or patch.area<gap["span"]**2*.5 or
                patch.intersects(outside.envelope.boundary) or patch.distance(cut)>grid*2):
                continue
            free=patch.difference(obstructions)
            if free.geom_type!="Polygon" or free.is_empty:
                continue
            patch=free
            polygon=polygon_rings(patch)
            zone=dict(id=region["id"]+"-open-"+handle,kind="open_space",rings=polygon,
                      area=patch.area,threshold=list(line.coords),threshold_handle=handle,
                      door_ids=[],cars=[],notes=[])
            for e in items:
                if e["kind"]=="door" and patch.distance(LineString([e["start"],e["end"]]))<=e["thickness"]*.55:
                    zone["door_ids"].append(e["id"])
            zone["door_ids"]=[i for i in zone["door_ids"] if any(edge["door_id"]==i
                and edge["kind"]=="open_side" for edge in region["room_graph"]["edges"])]
            zone["cars"]=[car for car in data["cars"] if patch.covers(Polygon(car["ring"]).centroid)]
            zone["notes"]=[n for n in data["notes"] if patch.contains(Point(n["point"]))]
            if zone["cars"] or any(re.search("parking|پارکینگ",n["text"],re.I) for n in zone["notes"]):
                zone["kind"]="parking_candidate"
            ramp=ramp_candidate(line,patch,zone["notes"],lines,t)
            if ramp:
                zone["ramp"]=ramp
            zones.append(zone)
    return zones


def polygon_rings(p):
    return [list(r.coords) for r in [p.exterior,*p.interiors]]


def ramp_candidate(line,patch,notes,lines,t):
    note=next((n for n in notes if re.search("slope|ramp|شیب|رمپ",n["text"],re.I)),None)
    if not note:
        return
    width=line.length
    start=line.interpolate(.5,normalized=True)
    # An axis from the middle of the opening, perpendicular to the threshold,
    # corroborated by a slope/ramp annotation inside its projected strip.
    for h,axis in lines:
        if axis.length<width or min(start.distance(Point(p)) for p in axis.coords)>t:
            continue
        a,b=sorted(axis.coords,key=lambda p:Point(p).distance(start))
        x,y=line.coords
        if abs(((b[0]-a[0])*(y[0]-x[0])+(b[1]-a[1])*(y[1]-x[1]))/(axis.length*width))>.05:
            continue
        strip=axis.buffer(width/2,cap_style="flat")
        p=Point(note["point"])
        if not strip.contains(p):
            continue
        for part in get_parts(strip.intersection(patch)):
            if part.contains(p) and part.area>width*axis.length*.65:
                return dict(axis_handle=h,axis=[a,b],note=note,rings=polygon_rings(part),area=part.area)


def center(obj):
    x,y,r,t=obj["bounds"]
    return complex((x+r)/2,(y+t)/2)


def active(r,kind):
    return [e for e in r["elements"] if e["kind"]==kind and e["decision"]!="rejected"]


def align(left,right):
    a,b=active(left,"column"),active(right,"column")
    if min(len(a),len(b))<3 or len(a)*len(b)>40000:
        return
    tol=median(e["thickness"] for e in a+b)*.15
    votes=Counter()
    candidates=[]
    for x in a:
        for y in b:
            if max(abs(x[k]-y[k]) for k in ("thickness","span"))>tol:
                continue
            d=center(y)-center(x)
            key=round(d.real/tol),round(d.imag/tol)
            votes[key]+=1
            candidates.append((x,y,key,d))
    peaks=votes.most_common(2)
    if not peaks or peaks[0][1]<max(3,min(len(a),len(b))*.6) or (len(peaks)>1 and peaks[0][1]==peaks[1][1]):
        return
    winners=[(x,y,d) for x,y,k,d in candidates if k==peaks[0][0]]
    if any(len({row[i]["id"] for row in winners})!=len(winners) for i in (0,1)):
        return
    origin=center(winners[0][0])
    offsets=[center(x)-origin for x,_,_ in winners]
    if max(abs((p*q.conjugate()).imag) for p,q in combinations(offsets,2))<tol**2:
        return
    shift=sum(d for _,_,d in winners)/len(winners)
    if max(abs(d-shift) for _,_,d in winners)>tol:
        return
    pairs=[dict(kind="column",source=x["id"],target=y["id"],offset_error=abs(d-shift)) for x,y,d in winners]
    for kind in ("shaft","stair"):
        matches=[]
        for x in active(left,kind):
            geom=translate(union_all([Polygon(r) for r in x["rings"]]),shift.real,shift.imag)
            for y in active(right,kind):
                other=union_all([Polygon(r) for r in y["rings"]])
                overlap=geom.intersection(other).area/min(geom.area,other.area)
                if overlap>=.7 and (kind=="stair" or abs(center(x)+shift-center(y))<=tol):
                    matches.append(dict(kind=kind,source=x["id"],target=y["id"],overlap=overlap))
        counts=Counter(m[k] for m in matches for k in ("source","target"))
        pairs.extend(m for m in matches if counts[m["source"]]==counts[m["target"]]==1)
    return dict(source=left["id"],target=right["id"],translation=[shift.real,shift.imag],pairs=pairs)


def match_floors(report):
    plans=[r for r in report["regions"] if r.get("room_state")=="ready" and r.get("elements")]
    links=[]
    for left,right in combinations(plans,2):
        a,b=[(v.get("review") or {}).get("level") or v.get("level") for v in (left,right)]
        if not a or not b or a==b:
            continue
        scales=[(v.get("review") or {}).get("metres_per_unit") for v in (left,right)]
        if all(scales) and abs(scales[0]/scales[1]-1)>.01:
            continue
        pair=align(left,right)
        if pair:
            links.append(pair)
    report["floor_matches"]=links

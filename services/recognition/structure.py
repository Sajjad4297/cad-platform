"""Normalize straight runs and identify repeated flights and framed stair cores."""
from collections import defaultdict
from math import atan2, cos, dist, pi, sin
import re

from shapely import Point, LineString, Polygon, STRtree, union_all


def axis(a, b):
    angle = round(atan2(b[1]-a[1], b[0]-a[0]) % pi, 9)
    if angle == round(pi, 9):
        angle = 0.
    return angle, complex(cos(angle), sin(angle))


def normalize(runs):
    """Union only overlapping intervals of equal depth on the same axis."""
    groups = defaultdict(list)
    result = []
    for w in runs:
        if w["kind"] != "wall" or w.get("virtual"):
            result.append(w)
            continue
        a,b = w["start"], w["end"]
        angle,u = axis(a,b)
        p,q = complex(*a)/u, complex(*b)/u
        key = angle, round((p.imag+q.imag)/2, 5), round(w["thickness"], 5)
        groups[key].append((min(p.real,q.real), max(p.real,q.real), w))
    for rows in groups.values():
        current = None
        for lo,hi,w in sorted(rows, key=lambda row:row[:2]):
            if current is None or lo >= end-1e-7:
                current,end = w,hi
                result.append(w)
                continue
            if hi > end:
                a,b = current["start"], current["end"]
                p,q = w["start"], w["end"]
                current["start"],current["end"] = max(
                    ((i,j) for i in (a,b) for j in (p,q)),key=lambda pair:dist(*pair))
                current["span"] = dist(current["start"],current["end"])
                end = hi
            current["handles"] = sorted(set(current["handles"]+w["handles"]))
            current["evidence"] = list(dict.fromkeys(current["evidence"]+w["evidence"]+["merged_overlap"]))
    return result


def flights(edges):
    groups = defaultdict(dict)
    for a,b,h,layer in edges:
        angle,u = axis(a,b)
        p,q = complex(*a)/u, complex(*b)/u
        key = layer,angle,round(min(p.real,q.real),4),round(max(p.real,q.real),4)
        groups[key][round((p.imag+q.imag)/2,4)] = (a,b,h)
    for (layer,angle,lo,hi),rows in groups.items():
        keys = sorted(rows)
        start = 0
        while start+4 < len(keys):
            pitch = keys[start+1]-keys[start]
            if not 2.5*pitch <= hi-lo <= 9*pitch:
                start += 1
                continue
            stop = start+2
            while stop<len(keys) and abs(keys[stop]-keys[stop-1]-pitch)<=pitch*.04:
                stop += 1
            if stop-start < 5:
                start += 1
                continue
            steps = [rows[y] for y in keys[start:stop]]
            shape = union_all([LineString([a,b]) for a,b,_ in steps]).convex_hull
            yield shape, [h for _,_,h in steps], pitch, angle, layer
            start = stop


def feature(kind, shapes, handles, evidence):
    shape = union_all(shapes)
    a,b,c,*_ = shape.minimum_rotated_rectangle.exterior.coords
    length,width = dist(a,b),dist(b,c)
    u = (complex(*b)-complex(*a))/length
    if width > length:
        length,width,u = width,length,u*1j
    center = complex(*shape.minimum_rotated_rectangle.centroid.coords[0])
    ends = [center + sign*u*length/2 for sign in (-1,1)]
    return dict(kind=kind, handles=sorted(set(handles)), evidence=evidence, decision="pending",
                start=[ends[0].real,ends[0].imag], end=[ends[1].real,ends[1].imag],
                span=length, thickness=width, bounds=shape.bounds,
                rings=[list(p.exterior.coords) for p in shapes])


def circulation(edges, items, walls):
    """Flights need matching neighbours, explicit layer evidence or a framed central void."""
    banks = list(flights(edges))
    if not banks or len(banks)>256:
        return []
    faces = [w for w in walls if w["kind"]=="wall"]
    lines = [LineString([w["start"],w["end"]]) for w in faces]
    tree = STRtree(lines)
    groups = [{i} for i in range(len(banks))]
    result = []
    supported = set()
    for i,(poly,_,pitch,angle,layer) in enumerate(banks):
        if re.search("stair|پله",layer,re.I):
            supported.add(i)
        for j,(other,_,step,direction,_) in enumerate(banks[:i]):
            if abs(step-pitch)>.08*pitch or poly.distance(other)>6*pitch:
                continue
            if abs(sin(direction-angle))>.02 or poly.distance(other)<pitch:
                continue
            delta = complex(*(other.centroid.coords[0]))-complex(*poly.centroid.coords[0])
            if abs((delta/complex(cos(angle),sin(angle))).imag)<pitch:
                combined = groups[i] | groups[j]
                for k in combined:
                    groups[k] = combined
                supported.update(combined)
    for e in items:
        if (e["type"]!="LWPOLYLINE" or not e.get("closed") or e.get("elevation")
                or e.get("extrusion",[0,0,1]) != [0,0,1]):
            continue
        pts = e["vertices"]
        if len(pts)!=4 or any(v[2] for v in pts):
            continue
        core = Polygon([p[:2] for p in pts])
        if not core.is_valid or core.area<=0 or core.area < .999*core.minimum_rotated_rectangle.area:
            continue
        a,b,c,*_ = core.exterior.coords
        small,large = sorted((dist(a,b),dist(b,c)))
        if large>2*small:
            continue
        near = [i for i,(poly,_,step,_,_) in enumerate(banks)
                if 2*step<=small<=8*step and 0<poly.distance(core)<=step]
        if not near:
            continue
        # Two opposing wall faces must bracket the inner rectangle.
        support = []
        corners = list(core.exterior.coords)
        for p,q in zip(corners,corners[1:]):
            side = LineString([p,q])
            support.append([int(i) for i in tree.query(side,predicate="dwithin",distance=small*.25)
                            if lines[i].distance(core)>0 and
                            max(lines[i].distance(Point(x)) for x in (p,q)) <= small*.25])
        pairs = [(i,j) for k in (0,1) for i in support[k] for j in support[k+2] if i!=j]
        if not pairs:
            continue
        indices = {i for pair in pairs for i in pair}
        shaft = feature("shaft",[core],[e["handle"]]+[h for i in indices for h in faces[i]["handles"]],
                        ["framed_core","near_flights"])
        result.append(shaft)
        supported.update(near)
        combined = set().union(*(groups[i] for i in near))
        for k in combined:
            groups[k] = combined
    for i in sorted(supported):
        if i != min(groups[i]):
            continue
        group = [banks[k] for k in sorted(groups[i])]
        obj = feature("stair",[g[0] for g in group],[h for g in group for h in g[1]],["regular_treads"])
        obj.update(flight_count=len(group), tread_lines=sum(len(g[1]) for g in group))
        result.append(obj)
    return result

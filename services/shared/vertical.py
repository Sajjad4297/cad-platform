"""Infer local vertical dimensions. Never change plan elevations or quantities."""
import re
from collections import Counter, defaultdict


def frame(block, insert):
    """Largest rectangular outline rooted at the insert, excluding projecting trim."""
    sx, sy = abs(insert.get("xscale", 1)), insert.get("yscale", 1)
    if abs(insert.get("rotation", 0)) > .001 or sy <= 0:
        return
    base = block.get("base_point", (0, 0))
    boxes = []
    for obj in block.get("entities", []):
        if obj.get("type") not in ("LWPOLYLINE", "POLYLINE"):
            continue
        points = {(round((x-base[0])*sx, 5), round((y-base[1])*sy, 5))
                  for x, y, *_ in obj.get("vertices", [])}
        if len(points) != 4:
            continue
        xs, ys = zip(*points)
        if len(set(xs)) == len(set(ys)) == 2 and min(ys) >= 0:
            boxes.append((max(xs)-min(xs), min(ys), max(ys)))
    outer = max((b for b in boxes if b[1] == 0), key=lambda b:b[0]*b[2], default=None)
    if not outer:
        return
    width, _, height = outer
    # Locate the rail between repeated lower and upper glazing frames.
    tops = Counter(b for w, a, b in boxes if .35*height < b < .75*height)
    bottoms = Counter(a for w, a, b in boxes if .35*height < a < .75*height)
    rails = {(b+a)/2 for b in tops for a in bottoms if min(tops[b], bottoms[a]) >= 2
             and 0 < a-b < .1*height}
    return width, height, next(iter(rails)) if len(rails) == 1 else None


def collect_view(items, blocks, section):
    frames, lines = [], []
    for e in items:
        if section and e["type"] == "LINE":
            x, y = e["start"][:2]
            u, v = e["end"][:2]
            if abs(v-y) < .001 and abs(x-u) > 0:
                lines.append([min(x,u), max(x,u), y, e["handle"]])
        if e["type"] != "INSERT":
            continue
        name = e.get("name", "")
        match = re.match(r"^(W(?:IN(?:DOW)?)?|D(?:N|OOR)?|پنجره|در)[-_ ]?\d", name, re.I)
        if not match:
            continue
        size = frame(blocks.get(name, {}), e)
        if size:
            kind = "window" if name.upper().startswith(("W", "پنجره")) else "door"
            frames.append([kind, name, e["handle"], *e["insert"][:2], *size])
    return dict(frames=frames, lines=lines)


def section_dimensions(lines, levels, scale):
    # A slab needs a coincident top edge and a parallel underside, repeated on
    # multiple floors. A parapet is a long line above the marked roof.
    spans = [(a,b,y,h) for a,b,y,h in lines if (b-a)*scale >= 3]
    depths = defaultdict(dict)
    caps = defaultdict(list)
    for y in levels:
        top = [(a,b,h) for a,b,t,h in spans if abs(t-y)*scale < .015]
        for u,v,z,key in spans:
            delta = round((y-z)*scale, 3)
            if not (.1 <= delta <= .5 or (y == levels[-1] and -1.6 <= delta <= -.45)):
                continue
            for a,b,h in top:
                if (min(b,v)-max(a,u))*scale >= 3:
                    if delta > 0:
                        depths[delta][y] = [h,key]
                    else:
                        caps[-delta].append(key)
                    break
    return {d for d, rows in depths.items() if len(rows) >= 3}, set(caps)


def infer_vertical(report):
    result = report["reconstruction"]
    sections = [e for e in result["evidence"] if e["kind"] == "section"]
    if not sections or not result["instances"] or result["status"]=="conflict":
        return
    regions = {r["id"]:r for r in report["regions"]}
    scales = {(regions[i["plan_id"]].get("scale_estimate") or {}).get("metres_per_unit")
              for i in result["instances"]}
    if len(scales) != 1 or not next(iter(scales)):
        return
    scale = scales.pop()
    sources = report["storey_sources"]
    dims = []
    profiles = defaultdict(list)
    views = []
    for section in sections:
        key = section["region_id"]
        src = sources[key]
        marks = {m["handle"]:m["y"] for m in src["marks"]}
        levels = [marks[h] for h in section["handles"]]
        # Check at least one annotated height against the drawing scale.
        if not any(abs((b-a)*scale-rise) < .04
                   for a,b,rise in zip(levels,levels[1:],section["rises"])):
            continue
        dims.append(section_dimensions(src.get("lines", []), levels, scale))
        views.append(key)
        for kind,name,h,x,y,w,height,rail in src.get("frames", []):
            floor = max((z for z in levels[:-1] if z <= y+.01/scale), default=None)
            if floor is None:
                continue
            sill = round((y-floor)*scale, 2)
            if (kind == "door" and abs(sill) > .01) or (kind == "window" and not .25 <= sill <= 1.4):
                continue
            profile = (kind,name,round(w*scale,3),round(height*scale,3),sill,
                       round(rail*scale,3) if rail else None)
            profiles[profile].append((key,h,floor))
    if not views:
        return
    data = result["vertical"] = dict(sections=views, facades=[], profiles=[])
    for i,label in enumerate(("slab_m","parapet_m")):
        values = [row[i] for row in dims if row[i]]
        if len(values) >= 2 and len(set.union(*values)) == 1:
            data[label] = next(iter(values[0]))
    for (kind,name,width,height,sill,rail), samples in profiles.items():
        if len({z for _,_,z in samples}) < 2 or len({k for k,_,_ in samples}) < 2:
            continue
        if not (.5 <= width <= 5 and .5 <= height <= 3):
            continue
        matches = {}
        if kind == "window":
            for key,src in sources.items():
                if key not in regions:
                    continue
                r = regions[key]
                review = r.get("review") or {}
                if review.get("kind", r["kind"]) != "elevation" or review.get("include") is False:
                    continue
                columns = defaultdict(dict)
                for _,block,h,x,y,w,t,_ in src.get("frames", []):
                    if block == name and abs(w*scale-width)+abs(t*scale-height) < .01:
                        columns[round(x*scale,2)][round(y*scale,2)] = h
                for column in columns.values():
                    ys = sorted(column)
                    if len(ys) >= 3 and all(any(abs(b-a-s["step"]*scale) < .03 for s in sections)
                                            for a,b in zip(ys,ys[1:])):
                        matches.setdefault(key, []).extend(column.values())
            if not matches:
                continue
            data["facades"] = sorted(set(data["facades"]) | set(matches))
        data["profiles"].append(dict(kind=kind, block=name, width_m=width, height_m=height,
                                     sill_m=sill, rail_m=rail, facade_handles=matches,
                                     section_handles=[h for _,h,_ in samples]))

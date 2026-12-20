"""Register orthographic opening rows to aligned plans without modifying takeoff."""
from collections import defaultdict
from statistics import median
import re


def collect_projection(items, blocks, kind):
    lines, panels, inserts = [], [], []
    for e in items:
        if e["type"] == "LINE":
            a,b = e["start"],e["end"]
            if abs(a[1]-b[1]) < .001:
                lines.append([min(a[0],b[0]), max(a[0],b[0]), a[1], e["handle"]])
        if kind != "elevation":
            continue
        if e["type"] == "LWPOLYLINE" and e.get("closed") and len(e["vertices"]) == 4:
            x,y = zip(*(p[:2] for p in e["vertices"]))
            if len(set(map(round6,x))) == len(set(map(round6,y))) == 2:
                panels.append([min(x),max(x),min(y),max(y),e["handle"]])
        if e["type"] != "INSERT" or abs(e.get("rotation",0)) > .001:
            continue
        name = e.get("name","")
        if not re.match(r"^(W(?:D|IN(?:DOW)?)?|پنجره)[-_ ]?\d", name, re.I):
            continue
        block = blocks.get(name,{})
        base = block.get("base_point",[0,0])
        xs = [(pt[0]-base[0])*e.get("xscale",1) for obj in block.get("entities",[])
              for pt in obj.get("vertices",[])]
        if xs:
            x,y = e["insert"][:2]
            inserts.append([name,e["handle"],x+min(xs),x+max(xs),y])
    return dict(horizontal=lines, panels=panels, projected=inserts)


def round6(x):
    return round(x,6)


def rows_for(src, profiles, scale, steps, count):
    # Anchor rows to a section-confirmed family. Preserve missing rows as
    # unknown instead of shifting the remaining elevations by one storey.
    rows = []
    for name,h,a,b,y in sorted(src.get("projected",[]),key=lambda t:t[-1]):
        p = profiles.get(name)
        if not p or abs((b-a)*scale-p["width_m"]) > .05:
            continue
        if not rows or (y-rows[-1][0])*scale > .1:
            rows.append((y,[]))
        rows[-1][1].append((name,h,(a+b)/2))
    if len(rows)!=count or count<3:
        return []
    if any(not any(abs(b-a-step)*scale<.12 for step in steps)
           for (a,_),(b,_) in zip(rows,rows[1:])):
        return []
    return rows


def candidates(plan,axis,scale):
    for e in plan.get("elements",[]):
        if e["kind"]!="window" or e.get("decision")=="rejected" or e.get("virtual"):
            continue
        a,b = e["start"],e["end"]
        if abs(a[1-axis]-b[1-axis])*scale < .03:
            yield e, (a[axis]+b[axis])/2, abs(a[axis]-b[axis])*scale


def register(pairs):
    # Each distinct plan/column gets one vote, regardless of floor repeats.
    # Compare both viewing directions. Ties are intentionally unresolved.
    if not pairs or len(pairs)>500:
        return
    hypotheses = {}
    for sign in (1,-1):
        values = [(x-sign*u,key) for x,u,key in pairs]
        for seed,_ in values:
            subset = [(d,k) for d,k in values if abs(d-seed)<=.45]
            centre = median(d for d,k in subset)
            selected = {k for d,k in values if abs(d-centre)<=.45}
            if len(selected)<3 or len({k[1] for k in selected})<3:
                continue
            if len({(k[0],k[2]) for k in selected}) != len(selected) or len({k[:2] for k in selected}) != len(selected):
                continue
            error = sum(abs(d-centre) for d,k in values if k in selected)/len(selected)
            hypotheses[sign,frozenset(selected)] = (len(selected),-error,sign,centre)
    ranked = sorted(hypotheses.values(),reverse=True)
    if not ranked or (len(ranked)>1 and ranked[0][0]==ranked[1][0]
                      and ranked[0][1]-ranked[1][1]<.08):
        return
    return ranked[0][2:]


def balcony(src,plan,lines,row,scale):
    # A short front panel and a tall surround must share the same base
    # and width, with a window and door block in the same bay.
    y,windows = row
    found = []
    for a,b,z,top,key in src.get("panels",[]):
        if not (.6 <= (top-z)*scale <= 1.25 and 1.5 <= (b-a)*scale <= 7):
            continue
        if not .3 < (y-z)*scale < 1.5:
            continue
        if not any(abs(l-a)+abs(r-b)+abs(t-z)<.03/scale and 2<(u-t)*scale<3.7
                   for l,r,t,u,_ in src["panels"]):
            continue
        doors = [(h,l,r) for n,h,l,r,t in src["projected"] if n.upper().startswith("WD")
                 and abs(z-t)*scale<.04 and a-.03/scale<=l<r<=b+.03/scale]
        wins = [(h,x) for _,h,x in windows if a<x<b]
        if len(doors)!=1 or len(wins)!=1:
            continue
        dh,l,r = doors[0]
        for e,mid,width in candidates(plan,0,scale):
            if abs(width-(b-a)*scale)>.45:
                continue
            for left,right,front,handle in lines:
                depth = (e["start"][1]-front)*scale
                if not (.65<depth<2.5 and abs((right-left)-(b-a))*scale<.04
                        and abs(mid-(left+right)/2)*scale<.25):
                    continue
                found.append(dict(element=e["id"],handles=[wins[0][0],dh,key,handle],
                                  front=[[left,front],[right,front]],height_m=round((top-z)*scale,3),
                                  depth_m=round(depth,3),door_right=l>wins[0][1],
                                  projected_left=a,door_ratio=round((r-l)/(b-a),3)))
    if len(found)==1:
        return found[0]


def match_facades(report):
    result = report["reconstruction"]
    v = result.get("vertical")
    if not v:
        return
    regions = {r["id"]:r for r in report["regions"]}
    sources = report["storey_sources"]
    floors = [f for f in result["instances"] if f["role"] in ("typical","ground")]
    if not floors or any(f["plan_level_m"] is None for f in floors):
        return
    floors.sort(key=lambda f:f["plan_level_m"])
    base = floors[-1]["plan_id"]
    scale = regions[base]["scale_estimate"]["metres_per_unit"]
    offsets = {base:(0,0)}
    for m in report.get("floor_matches",[]):
        if len(m["pairs"])<3:
            continue
        if m["target"]==base:
            offsets[m["source"]] = m["translation"]
        elif m["source"]==base:
            offsets[m["target"]] = [-t for t in m["translation"]]
    steps = [s["step"] for s in result["evidence"] if s["kind"]=="section"]
    v.update(matches=[],registrations=[],unresolved=[])
    for key in v["facades"]:
        src = sources[key]
        profiles = {p["block"]:p for p in v["profiles"] if key in p["facade_handles"]}
        rows = rows_for(src,profiles,scale,steps,len(floors))
        if not rows:
            continue
        for axis in (0,1):
            pairs = set()
            for f,(_,windows) in zip(floors,rows):
                pid = f["plan_id"]
                if pid not in offsets:
                    continue
                for e,mid,width in candidates(regions[pid],axis,scale):
                    for name,h,x in windows:
                        if abs(width-profiles[name]["width_m"])<=.43:
                            pairs.add((x*scale,(mid+offsets[pid][axis])*scale,
                                       (pid,e["id"],round(x*scale,2))))
            fit = register(sorted(pairs))
            # A complete roof edge independently anchors a narrow façade.
            if not fit and axis==0:
                shell = regions[base].get("envelope",{}).get("components",[])
                if len(shell)==1:
                    xs = [p[0] for p in shell[0]["rings"][0]]
                    origins = [(a+b-min(xs)-max(xs))*scale/2 for a,b,y,_ in src["horizontal"]
                               if y>rows[-1][0] and abs(b-a-max(xs)+min(xs))*scale<.15]
                    if origins and max(origins)-min(origins)<.08:
                        fit = (1,median(origins))
            if not fit:
                continue
            sign,shift = fit
            matches, pending = [],[]
            for f,row in zip(floors,rows):
                pid = f["plan_id"]
                if pid not in offsets:
                    continue
                plan = regions[pid]
                bay = balcony(src,plan,sources.get(pid,{}).get("horizontal",[]),row,scale) if axis==0 and sign==1 else None
                common = dict(view=key,instance=f["id"])
                if bay:
                    bay["offset_m"] = round((bay.pop("projected_left")-bay["front"][0][0]-offsets[pid][0])*scale-shift,3)
                    if abs(bay["offset_m"])>1.5:
                        bay = None
                if bay:
                    matches.append(dict(**common,**bay,kind="balcony"))
                proposals = defaultdict(list)
                for name,h,x in row[1]:
                    if bay and h in bay["handles"]:
                        continue
                    options = []
                    for e,mid,width in candidates(plan,axis,scale):
                        delta = abs(x*scale-shift-sign*(mid+offsets[pid][axis])*scale)
                        if delta<=.45 and abs(width-profiles[name]["width_m"])<=.43:
                            options.append((e["id"],delta))
                    if len(options)==1:
                        eid,delta = options[0]
                        proposals[eid].append(dict(**common,kind="window",element=eid,block=name,
                                                   handles=[h],residual_m=round(delta,3)))
                    else:
                        pending.append(dict(**common,handle=h))
                matches.extend(group[0] for group in proposals.values() if len(group)==1)
            if len({m["element"] for m in matches if m["kind"]=="window"})<2:
                continue
            v["registrations"].append(dict(view=key,axis=axis,direction=sign,offset_m=round(shift,3)))
            v["matches"].extend(matches)
            v["unresolved"].extend(pending)
    # Withhold views competing for the same plan opening or CAD block.
    by_source = defaultdict(list)
    for m in v["matches"]:
        by_source[m["instance"],m["element"]].append(m)
        by_source[m["instance"],m["handles"][0]].append(m)
    conflicts = {id(m) for group in by_source.values() if len(group)>1 for m in group}
    v["matches"] = [m for m in v["matches"] if id(m) not in conflicts]

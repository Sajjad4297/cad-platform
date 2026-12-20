"""Reconstruct drawn storeys without changing calibrated takeoff or plan review."""
from facade_match import collect_projection, match_facades
from vertical import collect_view, infer_vertical
import re
from collections import Counter, defaultdict
from statistics import median

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫−", "01234567890123456789.-")


def level(text):
    s = re.sub(r"\s+", "", text.translate(DIGITS).lower()).replace("%%p","±")
    m = re.fullmatch(r"([+±-])(\d{1,5}(?:[.,]\d{1,3})?)(mm|cm|m)?",s)
    if not m:
        return
    n = float(m[2].replace(",","."))
    if m[1]=="±" and n:
        return
    # Unqualified +440 and +4.40 are common alternatives. Accept inferred
    # units only with matching level series in independent views.
    unit = m[3] or ("cm" if n>=100 and n.is_integer() else "m")
    return round((-1 if m[1]=="-" else 1)*n*{"cm":.01,"m":1,"mm":.001}[unit],3)


def regular(values, low=2.2, high=5.5):
    gaps = [b-a for a,b in zip(values,values[1:])]
    return bool(gaps) and all(low<=d<=high for d in gaps) and max(gaps)-min(gaps)<=.55


def facade(items):
    # Repeated openings on the same vertical axis. Ignore isolated annotations.
    columns = defaultdict(list)
    for e in items:
        if e["type"]=="INSERT" and re.match(r"^(?:W|WINDOW|WIN|WD|پنجره)[-_ ]?\d",e["name"],re.I):
            columns[e["name"],round(e["insert"][0],2)].append(e)
    rows = []
    for group in columns.values():
        by_y = {round(e["insert"][1],3):e["handle"] for e in group}
        ys = sorted(by_y)
        if len(ys)<3:
            continue
        gaps = [b-a for a,b in zip(ys,ys[1:])]
        if max(gaps)<=1.08*min(gaps):
            rows.append(dict(count=len(ys),step=median(gaps),handles=[by_y[y] for y in ys]))
    return rows


def collect_storeys(cad, report):
    entities = {e["handle"]:e for e in cad["entities"]}
    sources = {}
    for r in report["regions"]:
        kind = r["kind"]
        if kind not in ("plan","section","elevation","structure","roof"):
            continue
        items = [entities[i] for i in r.get("handles",[]) if i in entities]
        src = dict(marks=[])
        if kind in ("plan","elevation"):
            src.update(collect_projection(items, cad.get("blocks",{}), kind))
        if kind=="elevation":
            src["windows"] = facade(items)
        if kind=="structure":
            title = r.get("title","").upper().translate(DIGITS)
            # Only floor framing titles, never individual detail or beam labels.
            if re.search(r"FLOOR\s+FRAMING|تیرریزی.*طب",title):
                src["ordinals"] = [int(n) for n in re.findall(r"(?<!\d)\d{1,2}(?!\d)",title)]
        if kind in ("plan","section","roof"):
            for e in items:
                if e["type"] in ("TEXT","MTEXT"):
                    texts = [e.get("text","")]
                elif e["type"]=="INSERT":
                    texts = [v.get("text","") for v in e.get("attributes",[])]
                else:
                    continue
                for text in texts:
                    n = level(text)
                    if n is not None and e.get("insert"):
                        src["marks"].append(dict(handle=e["handle"],label=text,metres=n,
                                                x=e["insert"][0],y=e["insert"][1]))
        if kind=="elevation" or (kind=="section" and len(src["marks"])>=3):
            src.update(collect_view(items, cad.get("blocks", {}), kind=="section"))
        if any(src.values()):
            sources[r["id"]] = src
    report["storey_sources"] = sources


def marks(source):
    return sorted({m["metres"] for m in source.get("marks",[])})


def section_stack(source, ground, roof):
    # The street datum is not a floor. A roof annotation bounds the stack.
    columns = defaultdict(list)
    for m in source.get("marks",[]):
        columns[round(m["x"],1)].append(m)
    stacks = []
    for group in columns.values():
        above = sorted((m for m in group if m["metres"]>=ground-.02),key=lambda m:m["y"])
        values = [m["metres"] for m in above]
        if (len(values)<3 or abs(values[0]-ground)>.02 or abs(values[-1]-roof)>.5
                or not regular(values)):
            continue
        gaps = [b["y"]-a["y"] for a,b in zip(above,above[1:])]
        if min(gaps)<=0 or max(gaps)>1.25*min(gaps):
            continue
        stacks.append(dict(upper=values[1:-1], roof=values[-1],step=median(gaps),
                           rises=[round(b-a,3) for a,b in zip(values,values[1:])],
                           uniform_geometry=max(gaps)<1.01*min(gaps),
                           basement=sorted({m["metres"] for m in group if m["metres"]<0}),
                           handles=[m["handle"] for m in above]))
    return stacks


def totals(floors, regions, counts):
    uses = Counter()
    apartments = inside = 0
    area = 0
    measured = True
    for f in floors:
        key = f["plan_id"]
        count = counts[key]
        r = regions[key]
        for obj in r.get("elements",[]):
            if obj["kind"]=="room" and obj.get("decision")!="rejected":
                uses[r.get("room_types",{}).get(obj["id"],{}).get("use","unknown")] += count
        for unit in f["apartments"]:
            apartments += count
            inside += count*len(unit["room_ids"])
            value = unit["estimated_area_m2"]
            if value is None:
                measured = False
            else:
                area += count*value
    return dict(storeys=sum(counts.values()),apartment_candidates=apartments,
                spaces=sum(uses.values()),space_uses=dict(uses),apartment_spaces=inside,
                estimated_apartment_area_m2=round(area,2) if measured and apartments else None)


def reconstruct(report):
    sources = report.get("storey_sources",{})
    floors = report["hierarchy"]["floors"]
    regions = {r["id"]:r for r in report["regions"]}
    result = report["reconstruction"] = dict(version=1,status="insufficient",warnings=[],
                                             instances=[],evidence=[],totals=None)
    if not floors:
        return
    roles = defaultdict(list)
    for f in floors:
        roles[regions[f["plan_id"]].get("level")].append(f["plan_id"])
    def active(kind):
        return [k for k,r in regions.items() if (r.get("review") or {}).get("kind",r["kind"])==kind
                and (r.get("review") or {}).get("include") is not False]
    def levels(k):
        return marks(sources.get(k,{}))
    reviewed = {f["plan_id"]:f["repeats"] for f in floors if f["repeats"]}
    counts = dict(reviewed)
    heights = {}
    # Avoid distributing an aggregate count between ambiguous plan variants.
    eligible = (len(roles["ground"])==len(roles["typical"])==1 and len(roles["basement"])<=1
                and len(floors)==2+len(roles["basement"]))
    if eligible:
        g,t = roles["ground"][0],roles["typical"][0]
        ground,upper = levels(g),levels(t)
        roofs = active("roof")
        roof = levels(roofs[0]) if len(roofs)==1 else []
        if len(ground)==len(roof)==1 and 0<len(upper)<=500 and ground[0]>=0 and regular(ground+upper+roof):
            sections = [(k,s) for k in active("section")
                        for s in section_stack(sources.get(k,{}),ground[0],roof[0])]
            result["evidence"] = [dict(kind="plan_levels",region_id=k,levels_m=levels(k))
                                  for k in [g,t,roofs[0],*roles["basement"]]]
            # Similarity supports the layout assignment, never a repeat count.
            for match in report["hierarchy"].get("layout_matches",[]):
                result["evidence"].append(dict(kind="layout",source=match["source"],
                    target=match["target"],overlap=match["overlap"]))
            result["evidence"].extend(dict(kind="section",region_id=k,**s) for k,s in sections)
            framing = {k:sources[k]["ordinals"] for k in active("structure") if sources.get(k,{}).get("ordinals")}
            numbers = sorted({i for ns in framing.values() for i in ns if i>0})
            if numbers:
                result["evidence"].append(dict(kind="framing",region_ids=list(framing),ordinals=numbers))
            for k in active("elevation"):
                columns = [v for v in sources.get(k,{}).get("windows",[])
                           if v["count"]==len(upper)+1 and any(abs(v["step"]/s["step"]-1)<.08 for _,s in sections)]
                if columns:
                    result["evidence"].append(dict(kind="facade",region_id=k,columns=columns))
            if any(s["upper"]!=upper for _,s in sections) or (numbers and max(numbers)>len(upper)):
                result["status"]="conflict"
                result["warnings"].append("conflicting_floor_counts")
            elif sections:
                for k,n,values in [(g,1,ground),(t,len(upper),upper)]:
                    counts.setdefault(k,n)
                    if counts[k]==n:
                        heights[k]=values
                    else:
                        result["warnings"].append("review_overrides_count")
                if any(max(s["rises"])-min(s["rises"])>.1 and s["uniform_geometry"] for _,s in sections):
                    result["warnings"].append("section_spacing_mismatch")
                if any(abs(s["roof"]-roof[0])>.01 for _,s in sections):
                    result["warnings"].append("roof_level_mismatch")
                if roles["basement"]:
                    b = roles["basement"][0]
                    basement = levels(b)
                    if (len(basement)==1 and basement[0]<0 and
                        all(len(s["basement"])==1 and abs(s["basement"][0]-basement[0])<=.5 for _,s in sections)):
                        counts.setdefault(b,1)
                        heights[b]=basement
                        if any(s["basement"]!=basement for _,s in sections):
                            result["warnings"].append("basement_level_mismatch")
                elif any(s["basement"] for _,s in sections):
                    result["warnings"].append("missing_basement_plan")
                    return
    if len(counts)!=len(floors):
        return
    if any(regions[f["plan_id"]].get("room_state") in ("failed","limited") for f in floors):
        result["warnings"].append("partial_room_data")
        return
    result["status"] = "reviewed" if len(reviewed)==len(floors) else "inferred"
    result["counts"] = counts
    result["totals"] = totals(floors,regions,counts)
    if eligible:
        result["totals"]["above_ground"] = counts[g]+counts[t]
    for f in floors:
        k=f["plan_id"]
        for i in range(counts[k]):
            values=heights.get(k,[])
            result["instances"].append(dict(id=f"{k}-level-{i+1}",plan_id=k,index=i+1,
                role=regions[k].get("level"),method="review" if k in reviewed else "inferred",
                plan_level_m=values[i] if len(values)==counts[k] else None))
    infer_vertical(report)
    match_facades(report)

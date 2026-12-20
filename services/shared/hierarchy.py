"""Infer apartment membership from access paths. Never multiply drawn floors."""
from collections import Counter, defaultdict
from shapely import Polygon, union_all
from shapely.affinity import translate


def components(neighbors):
    seen = set()
    for seed in sorted(neighbors):
        if seed in seen:
            continue
        group = [seed]
        seen.add(seed)
        for key in group:
            for other in sorted(neighbors[key] - seen):
                group.append(other)
                seen.add(other)
        yield set(group)


def floor(region, aligned_stairs):
    review = region.get("review") or {}
    pid = region["id"]
    objects = {o["id"]:o for o in region.get("elements", []) if o.get("decision") != "rejected"}
    rooms = {k for k,o in objects.items() if o["kind"] == "room"}
    types = region.get("room_types", {})
    uses = {k:types.get(k, {}).get("use","unknown") for k in rooms}
    cores = {k for k in rooms if uses[k]=="stairs" and any(
        objects.get(i,{}).get("kind")=="stair" for i in types[k].get("stair_ids", []))}
    # Interior stairs alone can be private to a duplex. Require another
    # access clue before treating a stair room as common circulation.
    outlets = defaultdict(set)
    open_access = set()
    for edge in region.get("room_graph",{}).get("edges",[]):
        if objects.get(edge["door_id"],{}).get("kind")!="door":
            continue
        a,b = edge["source"],edge["target"]
        if edge["kind"]=="open_side":
            open_access.add(a)
        elif edge["kind"]=="between_rooms" and a in rooms and b in rooms:
            outlets[a].add(b)
            outlets[b].add(a)
    cores = {k for k in cores if k in open_access or len(outlets[k])>=2
             or aligned_stairs.intersection(types[k]["stair_ids"])}
    indoor = rooms - cores - {k for k in rooms if uses[k] in ("stairs","patio","balcony")}
    neighbors = {k:set() for k in indoor}
    entrances = defaultdict(list)
    unresolved = set()
    for edge in region.get("room_graph",{}).get("edges",[]):
        door = edge["door_id"]
        if objects.get(door,{}).get("kind") != "door":
            continue
        a,b = edge["source"],edge["target"]
        if edge["kind"]=="open_side":
            unresolved.add(a)
        elif edge["kind"]=="between_rooms":
            if a in indoor and b in indoor:
                neighbors[a].add(b)
                neighbors[b].add(a)
            elif a in cores and b in indoor:
                entrances[b].append((door,a))
            elif b in cores and a in indoor:
                entrances[a].append((door,b))

    scale = region.get("scale_estimate",{}).get("metres_per_unit")
    shapes = {}
    for k in indoor:
        rings = objects[k].get("rings")
        if rings:
            p = Polygon(rings[0],rings[1:])
            if p.is_valid and p.area:
                shapes[k] = p
    units, assigned = [], set()
    for group in components(neighbors):
        entries = [(door,core,k) for k in group for door,core in entrances[k]]
        if len(entries)!=1 or group & unresolved or not group.issubset(shapes):
            continue
        if any(types.get(k,{}).get("status")=="conflict" for k in group):
            continue
        counts = Counter(uses[k] for k in sorted(group))
        if not (counts["living"]==1 and (counts["bedroom"] or counts["kitchen"])
                and (counts["bathroom"] or counts["toilet"])):
            continue
        door,core,entry = entries[0]
        polygons = [shapes[k] for k in sorted(group)]
        area = union_all(polygons).area
        if area < .999*sum(p.area for p in polygons):
            continue
        units.append(dict(id=pid+"-unit-"+door, status="candidate",
            entry_door_id=door, entry_room_id=entry, common_room_id=core,
            room_ids=sorted(group), room_uses=dict(counts), area=area,
            estimated_area_m2=area*scale**2 if scale else None,
            inferred_use_ids=sorted(k for k in group if types.get(k,{}).get("status")=="inferred"),
            evidence=["single_stair_access","connected_rooms","residential_uses"]))
        assigned.update(group)
    result = dict(plan_id=pid, level=review.get("level") or region.get("level"),
                  repeats=review.get("repeats"), apartments=sorted(units,key=lambda u:u["entry_door_id"]),
                  common_room_ids=sorted(cores), unassigned_room_ids=sorted(rooms-cores-assigned))
    return result, (shapes, neighbors, uses, scale)


def correspondence(a, b, source, target, offset):
    """Match translated rooms one-to-one, including the entrance and internal doors."""
    ps, links, uses, scale = source
    qs, other, labels, factor = target
    if not scale or scale!=factor or len(a["room_ids"])!=len(b["room_ids"]):
        return
    mapping = {}
    intersection = total = 0
    for i in a["room_ids"]:
        shape = translate(ps[i], *offset)
        hits = []
        for j in b["room_ids"]:
            if uses[i]!=labels[j] and "unknown" not in (uses[i],labels[j]):
                continue
            overlap = shape.intersection(qs[j]).area
            union = shape.area + qs[j].area - overlap
            if overlap/union >= .65:
                hits.append((j,overlap,union))
        if len(hits)!=1:
            return
        j,overlap,union = hits[0]
        mapping[i] = j
        intersection += overlap
        total += union
    if len(set(mapping.values()))!=len(mapping) or mapping[a["entry_room_id"]]!=b["entry_room_id"]:
        return
    if any({mapping[k] for k in links[i]}!=other[j] for i,j in mapping.items()):
        return
    if intersection/total >= .8:
        return dict(source=a["id"],target=b["id"],room_pairs=mapping,
                    overlap=round(intersection/total,4),status="similar_layout")


def build_hierarchy(report):
    floors, contexts = {}, {}
    aligned_stairs = {p[side] for m in report.get("floor_matches",[]) for p in m["pairs"]
                      if p.get("kind")=="stair" for side in ("source","target")}
    for r in report["regions"]:
        review = r.get("review") or {}
        if review.get("kind",r["kind"])=="plan" and review.get("include") is not False:
            floors[r["id"]],contexts[r["id"]] = floor(r, aligned_stairs)
    matches = []
    for pair in report.get("floor_matches",[]):
        a,b = pair["source"],pair["target"]
        if a not in floors or b not in floors or len(pair["pairs"])<3:
            continue
        candidates = []
        for left in floors[a]["apartments"]:
            for right in floors[b]["apartments"]:
                hit = correspondence(left,right,contexts[a],contexts[b],pair["translation"])
                if hit:
                    candidates.append(hit)
        counts = Counter(c[k] for c in candidates for k in ("source","target"))
        matches.extend(c for c in candidates if counts[c["source"]]==counts[c["target"]]==1)
    report["hierarchy"] = dict(version=1, scope="drawn_plans_once", floors=list(floors.values()),
        apartment_candidates=sum(len(v["apartments"]) for v in floors.values()),layout_matches=matches)

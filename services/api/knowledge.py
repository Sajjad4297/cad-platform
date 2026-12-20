"""Read-only, revision-scoped projection of the persisted recognition report."""
from collections import Counter, defaultdict


def build_graph(job_id, revision, report):
    nodes, edges, seen = {}, [], set()

    def add(key, kind, **props):
        nodes[key] = dict(id=key, kind=kind, **props)

    def link(source, relation, target, **props):
        if source not in nodes or target not in nodes or source == target:
            return
        key = (source, relation, target, props.get("door_id"))
        if key in seen:
            return
        seen.add(key)
        # Endpoint review is distinct from verifying a relationship.
        reviewed = all(nodes[n].get("decision") == "accepted" for n in (source,target))
        edges.append(dict(source=source, relation=relation, target=target,
                          endpoints_accepted=reviewed, **props))

    add(job_id, "building")
    plans = []
    excluded = 0
    for r in report.get("regions", []):
        setting = r.get("review") or {}
        if setting.get("kind", r["kind"]) != "plan":
            continue
        plans.append(r)
        pid = r["id"]
        scale = setting.get("metres_per_unit") if setting.get("include") else None
        add(pid, "plan", title=r.get("title"), level=setting.get("level") or r.get("level"),
            scale_estimate=r.get("scale_estimate"), repeats=setting.get("repeats"), metres_per_unit=scale,
            decision="accepted" if setting.get("include") else "pending")
        link(job_id,"has_plan",pid)
        for obj in r.get("elements", []):
            if obj.get("decision")=="rejected":
                excluded += 1
                continue
            fields = ("confidence","decision","handles","source_region","symbol_type","label","block",
                      "evidence","bounds","start","end","span","thickness","area","perimeter",
                      "flight_count","tread_lines","virtual","layer")
            attrs = {k:obj[k] for k in fields if k in obj}
            factor = scale or r.get("scale_estimate", {}).get("metres_per_unit")
            if factor:
                prefix = "" if scale else "estimated_"
                for k in ("span","thickness","perimeter","area"):
                    if k in attrs:
                        attrs[prefix+k+("_m2" if k=="area" else "_m")] = attrs[k]*factor**(2 if k=="area" else 1)
            if obj["kind"]=="room":
                suggestion = r.get("room_types",{}).get(obj["id"],{})
                attrs.update(use=suggestion.get("use","unknown"),use_status=suggestion.get("status","insufficient"),
                             use_score=suggestion.get("score"), use_context=suggestion.get("context"),
                             text_handles=suggestion.get("text_handles",[]))
            add(obj["id"],obj["kind"],plan_id=pid,**attrs)
            link(pid,"contains",obj["id"])

    for r in plans:
        pid = r["id"]
        for obj in r.get("elements",[]):
            oid = obj["id"]
            if oid not in nodes:
                continue
            for other in obj.get("boundary_ids",[]):
                link(oid,"bounded_by",other)
            for other in obj.get("circulation_ids",[]):
                link(oid,"overlaps",other)
            for other in obj.get("adjacent_runs",[]):
                link(oid,"hosted_by",other)
            for other in obj.get("connected_ids",[]):
                link(min(oid,other),"touches",max(oid,other))
            if obj.get("room_id"):
                link(obj["room_id"],"has_fixture",oid)
        for edge in r.get("room_graph",{}).get("edges",[]):
            door,a,b = edge["door_id"],edge["source"],edge["target"]
            if door not in nodes or a not in nodes:
                continue
            if edge["kind"]=="open_side":
                add(b,"open_side",plan_id=pid,point=edge["point"])
            if b not in nodes:
                continue
            link(door,"opens_to",a)
            link(door,"opens_to",b)
            if edge["kind"]=="between_rooms":
                link(min(a,b),"door_connection",max(a,b),door_id=door)
        for zone in r.get("functional_zones", []):
            if zone["room_id"] not in nodes or any(i not in nodes for i in zone["source_ids"]):
                continue
            zid = zone["id"]
            add(zid, "functional_zone", plan_id=pid, **{k:v for k,v in zone.items() if k!="id"})
            link(zone["room_id"], "has_zone", zid)
            for key in zone["source_ids"]:
                link(zid, "supported_by", key)
        for zone in r.get("open_spaces",[]):
            zid=zone["id"]
            add(zid,"open_space",plan_id=pid,use=zone["kind"],area=zone["area"],
                handles=[zone["threshold_handle"]])
            link(pid,"contains",zid)
            for door in zone.get("door_ids",[]):
                link(door,"borders",zid)
            if zone.get("ramp"):
                ramp=zone["ramp"]
                add(zid+":ramp","ramp",plan_id=pid,area=ramp["area"],
                    handles=[ramp["axis_handle"],ramp["note"]["handle"]],label=ramp["note"]["text"])
                link(zid,"contains",zid+":ramp")
            for car in zone.get("cars",[]):
                cid=zid+":"+car["handle"]
                add(cid,"vehicle_symbol",plan_id=pid,handles=[car["handle"]])
                link(zid,"contains",cid)

    hierarchy = report.get("hierarchy", {})
    for floor in hierarchy.get("floors", []):
        pid = floor["plan_id"]
        if pid not in nodes:
            continue
        for room in floor["unassigned_room_ids"]:
            if room in nodes:
                nodes[room]["access_role"] = "unassigned"
        for room in floor["common_room_ids"]:
            if room in nodes:
                nodes[room]["access_role"] = "common_candidate"
            link(pid,"common_circulation",room)
        for unit in floor["apartments"]:
            entry = unit["entry_door_id"]
            if any(i not in nodes for i in [entry,unit["common_room_id"],*unit["room_ids"]]):
                continue
            key = unit["id"]
            add(key,"apartment_candidate",plan_id=pid,**{k:v for k,v in unit.items() if k!="id"})
            link(pid,"has_apartment",key)
            link(key,"entered_through",entry)
            for room in unit["room_ids"]:
                nodes[room].update(apartment_id=key, access_role="private_candidate")
                link(key,"includes_room",room)
    for match in hierarchy.get("layout_matches", []):
        link(match["source"],"similar_layout",match["target"],overlap=match["overlap"],
             room_pairs=match["room_pairs"])

    reconstruction = report.get("reconstruction", {})
    for storey in reconstruction.get("instances", []):
        key, pid = storey["id"], storey["plan_id"]
        if pid not in nodes:
            continue
        add(key, "storey", **{k:v for k,v in storey.items() if k!="id"})
        link(job_id, "has_storey", key)
        link(key, "uses_plan", pid)
        for floor in hierarchy.get("floors", []):
            if floor["plan_id"] != pid:
                continue
            for unit in floor["apartments"]:
                if unit["id"] in nodes:
                    instance = key + ":" + unit["id"]
                    add(instance, "apartment_instance", plan_id=pid, status="projected",
                        estimated_area_m2=unit["estimated_area_m2"])
                    link(key, "projects_apartment", instance)
                    link(instance, "uses_layout", unit["id"])
    for pair in report.get("floor_matches",[]):
        for match in pair["pairs"]:
            a,b=match["source"],match["target"]
            if a in nodes and b in nodes and nodes[a]["kind"]==nodes[b]["kind"]==match["kind"]:
                link(a,"aligned_with",b,translation=pair["translation"],
                     **{k:match[k] for k in ("offset_error","overlap") if k in match})

    return dict(schema="building-graph.v1",job_id=job_id,revision=revision,
                engine_version=report.get("engine_version"),state=report.get("state"),
                scope="drawn plans once, storeys and apartment instances projected separately",
                reconstruction=reconstruction,
                units="native model coordinates, estimated_ metrics are previews, unprefixed metrics require calibration",
                nodes=list(nodes.values()),edges=edges,excluded_rejected=excluded,
                counts=dict(nodes=dict(Counter(n["kind"] for n in nodes.values())),
                            edges=dict(Counter(e["relation"] for e in edges))),
                queries=examples(nodes,edges))


def examples(nodes,edges):
    plumbing,living,aligned=defaultdict(list),defaultdict(list),defaultdict(set)
    for e in edges:
        a,b=e["source"],e["target"]
        if e["relation"]=="has_fixture" and nodes[b].get("symbol_type") in {
            "toilet","basin","shower","bathtub","sink"}:
            plumbing[a].append(b)
        if e["relation"]=="opens_to" and nodes[b].get("use")=="living":
            living[b].append(a)
        if e["relation"]=="aligned_with" and nodes[a]["kind"]=="column":
            aligned[a].add(b)
            aligned[b].add(a)
    # Only report complete, unambiguous pairwise matches across all plans.
    plans={n["id"] for n in nodes.values() if n["kind"]=="plan"}
    stacks=[]
    for key in sorted(aligned):
        group=sorted(aligned[key]|{key})
        if key!=group[0] or len(group)!=len(plans) or {nodes[n]["plan_id"] for n in group}!=plans:
            continue
        if all(aligned[n]==set(group)-{n} for n in group):
            stacks.append(group)
    return dict(plumbing_rooms=dict(plumbing),living_room_doors=dict(living),
                columns_across_all_plans=stacks)

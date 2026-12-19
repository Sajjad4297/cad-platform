"""Evidence-backed subareas of a room. All distances below are in metres."""
from collections import defaultdict
from heapq import heappush, heappop
from math import dist

from shapely import LineString, Point, Polygon, prepare, union_all
from shapely.ops import nearest_points


def parts(shape):
    if shape.is_empty:
        return
    if shape.geom_type == "Polygon":
        yield shape
    elif hasattr(shape, "geoms"):
        for child in shape.geoms:
            yield from parts(child)


def route(space, start, end):
    """Shortest visible segments through inset free space, including bends."""
    p = nearest_points(space, start)[0]
    q = nearest_points(space, end)[0]
    if p.equals(q):
        return
    a, b = p.coords[0], q.coords[0]
    prepare(space)
    direct = LineString([a, b])
    if space.covers(direct):
        return direct
    vertices = [v for ring in [space.exterior, *space.interiors] for v in list(ring.coords)[:-1]]
    if len(vertices) > 160:
        return
    pending = [(0, a, [a])]
    best = {a: 0}
    while pending:
        length, u, path = heappop(pending)
        if u == b:
            return LineString(path)
        if length > best[u]:
            continue
        for v in [b, *vertices]:
            total = length + dist(u, v)
            if total < best.get(v, float("inf")) and space.covers(LineString([u, v])):
                best[v] = total
                heappush(pending, (total, v, path+[v]))


def arrangements(symbols, scale):
    """A seat can support only its closest compatible table."""
    for table, seats, use, required in [
        ("coffee_table", {"armchair", "sofa"}, "seating", 2),
        ("dining_table", {"dining_chair"}, "dining", 3),
    ]:
        anchors = [k for k, (typ, _) in symbols.items() if typ == table]
        groups = defaultdict(list)
        for key, (typ, poly) in symbols.items():
            if typ not in seats or not anchors:
                continue
            gap, anchor = min((poly.distance(symbols[k][1]), k) for k in anchors)
            if gap*scale <= 1.05:
                groups[anchor].append(key)
        for anchor, keys in groups.items():
            if len(keys) >= required and (use != "seating" or any(symbols[k][0]=="sofa" for k in keys)):
                yield use, [anchor, *keys], "table_and_seats"
    cooking = [k for k, (typ, _) in symbols.items() if typ in ("stove", "sink", "fridge", "cabinet_run")]
    for anchor in cooking:
        keys = [k for k in cooking if symbols[k][1].distance(symbols[anchor][1])*scale <= 1.8]
        kinds = {symbols[k][0] for k in keys}
        if len(kinds) >= 2 and ("stove" in kinds or {"sink","cabinet_run"} <= kinds):
            yield "kitchen", keys, "appliance_cluster"
            break


def subdivide(room, poly, symbols, doors, scale):
    free = poly
    zones = []

    def add(use, shape, evidence, ids, minimum):
        nonlocal free
        for piece in parts(free.intersection(shape)):
            if piece.area*scale**2 < minimum:
                continue
            center = piece.representative_point()
            zones.append(dict(id=room["id"]+"-Z"+str(len(zones)+1), room_id=room["id"],
                use=use, status="inferred", evidence=evidence, source_ids=sorted(ids),
                rings=[list(r.coords) for r in [piece.exterior, *piece.interiors]],
                point=[center.x,center.y], area=piece.area, estimated_area_m2=piece.area*scale**2))
            free = free.difference(piece)

    for use, ids, evidence in arrangements(symbols, scale):
        group = union_all([symbols[i][1] for i in ids])
        hull = group.convex_hull
        # Avoid bridging a wall, courtyard or a zone already claimed.
        overlap = free.intersection(hull)
        if (overlap.area < .94*hull.area or overlap.geom_type != "Polygon"
                or overlap.interiors):
            continue
        margin = .65 if use=="kitchen" else .22
        add(use, hull.buffer(margin/scale, quad_segs=3), evidence, ids, 1.2)

    entries = [key for key, (_, stairs) in doors.items() if stairs]
    if len(entries) != 1:
        return zones
    entry = entries[0]
    origin = doors[entry][0]
    free = free.difference(union_all([p for _,p in symbols.values()]))
    paths, sources = [], [entry]
    spaces = list(parts(free.buffer(-.22/scale, join_style="mitre")))
    for key, (target, _) in doors.items():
        if key == entry:
            continue
        for space in spaces:
            if max(space.distance(origin), space.distance(target))*scale > .42:
                continue
            path = route(space, origin, target)
            if path is not None:
                paths.append(path)
                sources.append(key)
                break
    entry_area = free.intersection(origin.buffer(1.25/scale, quad_segs=8))
    for component in parts(entry_area):
        if component.distance(origin)*scale < .18:
            add("entrance", component, "stair_door", [entry], .6)
            break
    if paths:
        add("circulation", union_all(paths).buffer(.42/scale, quad_segs=4),
            "door_routes", sources, .6)
    return zones


def zone_plan(region):
    region.pop("functional_zones", None)
    scale = region.get("scale_estimate", {}).get("metres_per_unit")
    if not scale:
        return
    active = {o["id"]:o for o in region.get("elements", []) if o.get("decision")!="rejected"}
    types = region.get("room_types", {})
    zones = []
    for key, room in active.items():
        if room["kind"] != "room" or not room.get("rings"):
            continue
        poly = Polygon(room["rings"][0], room["rings"][1:])
        if not poly.is_valid or poly.area*scale**2 < 12:
            continue
        symbols = {}
        for i, obj in active.items():
            if obj["kind"]=="symbol" and obj.get("room_id")==key and obj.get("rings"):
                footprint = Polygon(obj["rings"][0])
                if footprint.is_valid and footprint.area:
                    symbols[i] = obj["symbol_type"], footprint
        doors = {}
        for edge in region.get("room_graph", {}).get("edges", []):
            a, b, i = edge["source"], edge["target"], edge["door_id"]
            if key not in (a,b) or i not in active or edge["kind"]!="between_rooms":
                continue
            neighbor = b if a==key else a
            if neighbor in active and edge.get("point"):
                doors[i] = Point(edge["point"]), types.get(neighbor, {}).get("use")=="stairs"
        if len(symbols) <= 150 and len(doors) <= 16:
            zones.extend(subdivide(room, poly, symbols, doors, scale))
    region["functional_zones"] = zones

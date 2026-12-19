"""Build tentative enclosed spaces from wall faces in native CAD coordinates."""
from topology import topology
from room_types import classify_rooms
from building import open_spaces
from hashlib import sha256
from math import dist
from statistics import median
from shapely import Polygon, LineString, Point, STRtree, box, get_parts, union_all, difference
from shapely.errors import GEOSException


def infer(region):
    region.pop("room_graph",None)
    region.pop("room_types",None)
    region["open_spaces"]=[]
    region.pop("envelope",None)
    previous = {e["id"]: e["decision"] for e in region["elements"] if e["kind"] == "room"}
    base = [e for e in region["elements"] if e["kind"] != "room"]
    region["elements"] = base
    region["missing_boundaries"] = []
    for e in base:
        e.pop("connected_ids", None)
    active = [e for e in base if e["decision"] != "rejected" and e["thickness"] > 0
              and e["kind"] in ("wall","column","door","window")]
    cores = [e for e in base if e["decision"] != "rejected" and e["kind"] in ("stair","shaft")]
    for e in base:
        e.pop("boundary_alerts", None)
    if (region.get("review") or {}).get("kind", region["kind"]) != "plan":
        region["room_state"] = "not_plan"
        return
    if len(active) > 2000 or region.get("search_limited"):
        region["room_state"] = "limited"
        return
    try:
        rooms, gaps, solids, outside, grid = enclosed(active, region["id"], region.get("labels", ()))
    except (GEOSException, ValueError, ArithmeticError):
        region["room_state"] = "failed"
        return
    for room in rooms:
        room["decision"] = previous.get(room["id"], "pending")
    base.extend(rooms)
    # A stair symbol is evidence of circulation, never a solid wall.
    for obj in cores:
        footprint = union_all([Polygon(r) for r in obj["rings"]])
        for room in rooms:
            poly = Polygon(room["rings"][0],room["rings"][1:])
            if poly.intersection(footprint).area > footprint.area*.5:
                room.setdefault("circulation_ids", []).append(obj["id"])
                if "circulation" not in room["evidence"]:
                    room["evidence"].append("circulation")
        if obj["kind"] == "shaft":
            frame = footprint.buffer(min(obj["span"],obj["thickness"])*.25)
            obj["boundary_alerts"] = [g for g in gaps if g["kind"]=="gap" and
                                      frame.covers(LineString([g["start"],g["end"]]))]
            gaps = [g for g in gaps if g not in obj["boundary_alerts"]]
    region["missing_boundaries"] = gaps
    try:
        classify_rooms(region)
        topology(region,active,solids,outside,grid)
        region["open_spaces"]=open_spaces(region,active,outside,grid)
    except (GEOSException,ValueError,ArithmeticError):
        region["room_state"]="failed"
        return
    region["room_state"] = "ready"


def enclosed(items, prefix, labels=()):
    depths = [e["thickness"] for e in items if e["kind"] in ("wall","column")]
    if not depths:
        return [], [], [], Polygon(), 0
    typical = median(depths)
    grid = typical * 1e-6
    axes = [LineString([e["start"], e["end"]]) for e in items]
    radii = [e["thickness"]/2 for e in items]
    # Extend ends at transverse junctions (with exact miter reach for angled walls)
    # and seal hairline collinear drafting tolerances; never bridge door-sized gaps.
    tree = STRtree(axes)
    solids = []
    ext_axes = []
    largest = max(radii)
    for i, axis in enumerate(axes):
        a,b = axis.coords
        length = dist(a,b)
        dx,dy = (b[0]-a[0])/length, (b[1]-a[1])/length
        ends = [0., length]
        for j in tree.query(axis, predicate="dwithin", distance=2.5*(radii[i]+largest)+grid):
            if i == j:
                continue
            c,d = axes[j].coords
            other_len = dist(c,d)
            if other_len <= 0:
                continue
            ux,uy = d[0]-c[0], d[1]-c[1]
            cross = dx*uy-dy*ux
            sin_t = abs(cross)/other_len
            if sin_t < .1:
                # Hairline collinear tolerance (<= 5% of wall thickness, never a real opening).
                perp = abs((c[0]-a[0])*(-dy)+(c[1]-a[1])*dx)
                if perp <= (radii[i]+radii[j])*.5:
                    tol = min(radii[i], radii[j])*.1 + grid
                    for pt in (c, d):
                        proj = (pt[0]-a[0])*dx+(pt[1]-a[1])*dy
                        if -tol <= proj < ends[0]:
                            ends[0] = proj
                        elif ends[1] < proj <= length + tol:
                            ends[1] = proj
                continue
            if sin_t < .5:
                continue
            cos_t = abs(dx*ux+dy*uy)/other_len
            reach_i = min((radii[j] + radii[i]*cos_t)/sin_t, 2.5*(radii[i]+radii[j]))
            reach_j = min((radii[i] + radii[j]*cos_t)/sin_t, 2.5*(radii[i]+radii[j]))
            x,y = c[0]-a[0], c[1]-a[1]
            t = (x*uy-y*ux)/cross
            s = (x*dy-y*dx)/cross
            if max(-s,s-1)*other_len > reach_j*1.05+grid:
                continue
            if max(-t,t-length) > reach_i*1.05+grid:
                continue
            ends = [min(ends[0], t), max(ends[1], t)]
        extended = LineString([(a[0]+dx*t,a[1]+dy*t) for t in ends])
        ext_axes.append(extended)
        solids.append(extended.buffer(radii[i], cap_style="flat"))
    tree = STRtree(solids)
    for i, solid in enumerate(solids):
        items[i]["connected_ids"] = sorted(items[j]["id"] for j in
            tree.query(solid, predicate="dwithin", distance=grid*2) if i != j)
    # Detect open boundary ends and pair nearby unclosed gaps.
    open_pts = []
    for i, ext in enumerate(ext_axes):
        a, b = ext.coords
        length = dist(a, b)
        ux, uy = ((b[0]-a[0])/length, (b[1]-a[1])/length) if length > 0 else (1.0, 0.0)
        for idx, (pt, out_dir) in enumerate(((a, (-ux, -uy)), (b, (ux, uy)))):
            p = Point(pt)
            hits = [j for j in tree.query(p, predicate="dwithin", distance=radii[i]*.25+grid*2) if j != i]
            if not hits:
                open_pts.append((i, idx, pt, out_dir))
    missing = []
    paired = set()
    max_gap = typical * 25
    pairs = []
    for a_idx in range(len(open_pts)):
        i1, _, p1, d1 = open_pts[a_idx]
        for b_idx in range(a_idx+1, len(open_pts)):
            i2, _, p2, d2 = open_pts[b_idx]
            if i1 == i2:
                continue
            g = dist(p1, p2)
            if 0 < g <= max_gap:
                pairs.append((g, a_idx, b_idx))
    pairs.sort()
    for g, a_idx, b_idx in pairs:
        if a_idx in paired or b_idx in paired:
            continue
        i1, _, p1, d1 = open_pts[a_idx]
        i2, _, p2, d2 = open_pts[b_idx]
        bridge = LineString([p1, p2])
        # Ignore bridges that cut through an existing wall/opening solid.
        if any(j not in (i1, i2) and solids[j].intersects(bridge)
               for j in tree.query(bridge)):
            continue
        vx, vy = (p2[0]-p1[0])/g, (p2[1]-p1[1])/g
        align1 = d1[0]*vx + d1[1]*vy
        align2 = -(d2[0]*vx + d2[1]*vy)
        reason = "collinear_gap" if align1 > .95 and align2 > .95 else "open_gap"
        missing.append(dict(kind="gap", start=list(p1), end=list(p2), span=g,
                            element_ids=[items[i1]["id"], items[i2]["id"]], reason=reason))
        paired.add(a_idx)
        paired.add(b_idx)
    for idx, (i1, _, p1, _) in enumerate(open_pts):
        if idx not in paired:
            missing.append(dict(kind="open_end", point=list(p1),
                                element_ids=[items[i1]["id"]], reason="unconnected_end"))
    walls = union_all(solids, grid_size=grid)
    frame = box(*walls.bounds).buffer(typical).envelope
    spaces = difference(frame, walls, grid_size=grid)
    rooms = []
    for space in get_parts(spaces):
        if space.geom_type != "Polygon" or space.distance(frame.boundary) <= grid*2:
            continue
        if space.area < 9*typical**2 or space.buffer(-typical).is_empty:
            continue
        indices = tree.query(space.boundary, predicate="dwithin", distance=grid*2)
        support = [items[i] for i in indices]
        if sum(e["kind"]=="wall" for e in support) < 3:
            continue
        ids = sorted(e["id"] for e in support)
        key = sha256(space.normalize().wkb + repr(ids).encode()).hexdigest()[:12]
        matched = [lbl for lbl in labels if space.contains(Point(lbl["point"]))]
        if not matched:
            matched = [lbl for lbl in labels if space.distance(Point(lbl["point"])) <= typical]
        center = space.representative_point()
        primary = min(matched, key=lambda l: center.distance(Point(l["point"])), default=None)
        ev = ["closed_faces"]
        if any(e["kind"] in ("door","window") for e in support):
            ev.append("opening_boundary")
        if primary:
            ev.append("text_label")
        rm = dict(kind="room", id=prefix+"-R"+key,
            rings=[list(r.coords) for r in [space.exterior,*space.interiors]],
            area=space.area, perimeter=space.length, bounds=space.bounds,
            boundary_ids=ids, handles=sorted({h for e in support for h in e["handles"]}),
            evidence=ev)
        if primary:
            rm["label"] = primary["text"]
            rm["text_handles"] = [l["handle"] for l in matched]
        rooms.append(rm)
    outside = union_all([p for p in get_parts(spaces) if p.distance(frame.boundary)<=grid*2])
    return sorted(rooms, key=lambda e: e["bounds"]), missing, solids, outside, grid

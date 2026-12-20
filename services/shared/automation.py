"""Derived previews only. Scores are evidence weights, not probabilities."""
import re
from collections import defaultdict
from math import isclose

from shapely.affinity import translate
from shapely.geometry import Polygon
from zoning import zone_plan
from hierarchy import build_hierarchy
from storeys import reconstruct

FACTORS = (1, .3048, .1, .0254, .01, .001)
UNITS = {"m": 1, "cm": .01, "mm": .001}


def collect_dimensions(cad, report):
    """Use axis-aligned definition points in the same plan as the metric label."""
    regions = [r for r in report["regions"] if r.get("elements") and r.get("bounds")]
    for r in regions:
        r["dimension_evidence"] = []
    for name, block in cad.get("blocks", {}).items():
        if not name.startswith("*D"):
            continue
        items = block["entities"]
        points = [e["location"] for e in items if e["type"] == "POINT"]
        labels = [e for e in items if e["type"] in ("TEXT", "MTEXT")]
        if len(points) != 3 or len(labels) != 1:
            continue
        label = labels[0]
        match = re.fullmatch(r"[^\d]*?(\d+(?:\.\d+)?)\s*(mm|cm|m)\s*", label["text"], re.I)
        if not match or not label.get("insert"):
            continue
        a, b, c = points
        spans = [abs(a[i]-b[i]) for i in (0, 1) if abs(b[i]-c[i]) < 1e-5]
        if len(spans) != 1 or spans[0] < 1e-5:
            continue
        ratio = float(match[1])*UNITS[match[2].lower()]/spans[0]
        for r in regions:
            x, y, X, Y = r["bounds"]
            if all(x <= p[0] <= X and y <= p[1] <= Y for p in points+[label["insert"]]):
                r["dimension_evidence"].append(dict(handle=label.get("handle"),
                    text=label["text"], span=spans[0], metres_per_unit=ratio))


def estimate(r, objects, header):
    doors = [o["span"] for o in objects if o["kind"] == "door"]
    walls = [o["thickness"] for o in objects if o["kind"] == "wall" and not o.get("virtual")]
    dims = r.get("dimension_evidence", [])
    manual = (r.get("review") or {}).get("metres_per_unit")

    def result(value, method, score):
        return dict(metres_per_unit=value, method=method, score=score,
                    doors=len(doors), walls=len(walls), dimensions=len(dims),
                    header_conflict=bool(header and value and not isclose(header, value, rel_tol=.01)))

    if manual:
        return result(manual, "review", 100)
    candidates = [f for f in FACTORS
                  if (len(doors) < 2 or sum(.6 <= v*f <= 1.6 for v in doors) >= .8*len(doors))
                  and (len(walls) < 3 or sum(.07 <= v*f <= .4 for v in walls) >= .8*len(walls))]
    if dims:
        candidates = [f for f in candidates if all(
            isclose(f, d["metres_per_unit"], rel_tol=.02) for d in dims)]
    if not candidates:
        return result(None, "conflict", 0)
    if len(candidates) == 1:
        if len(doors) >= 2 and len(walls) >= 3:
            return result(candidates[0], "geometry_dimensions" if dims else "geometry", 95 if dims else 80)
        if len(dims) >= 2:
            return result(candidates[0], "dimensions", 85)
    return result(None, "insufficient", 0)


def strength(o, matched):
    reasons = list(dict.fromkeys(o.get("evidence", [])))
    score = 25 + min(45, 15*len(reasons))
    if o.get("connected_ids") or o.get("boundary_ids"):
        score += 10
        reasons.append("connected")
    if o["id"] in matched:
        score += 15
        reasons.append("floor_match")
    if o.get("boundary_alerts"):
        score -= 15
        reasons.append("boundary_alert")
    if o.get("virtual"):
        score = 0
    return dict(score=score, reasons=reasons)


def automate(report):
    """Recompute after each edit. Never use inferred room types as floor donors."""
    matched = {p[k] for m in report.get("floor_matches", []) for p in m["pairs"]
               for k in ("source", "target")}
    plans = {}
    rooms = defaultdict(dict)
    for r in report["regions"]:
        r.pop("scale_estimate", None)
        review = r.get("review") or {}
        types = r.get("room_types", {})
        for t in types.values():
            if t["status"] == "inferred":
                t.update(use="unknown", status="insufficient")
            t.pop("context", None)
            t["score"] = (90 if t.get("text_handles") or t.get("stair_ids") else 75) if t["status"] == "suggested" else 0
        if review.get("kind", r["kind"]) != "plan" or review.get("include") is False:
            continue
        objects = {o["id"]: o for o in r.get("elements", []) if o.get("decision") != "rejected"}
        r["scale_estimate"] = estimate(r, objects.values(), report.get("declared_metres_per_unit"))
        factor = r["scale_estimate"]["metres_per_unit"]
        plans[r["id"]] = r
        for key, o in objects.items():
            o["confidence"] = strength(o, matched)
            if not factor or key not in types or not o.get("rings"):
                continue
            boundary = [objects[i] for i in o["boundary_ids"] if i in objects]
            if any(e.get("virtual") for e in boundary):
                continue
            shape = Polygon(o["rings"][0], o["rings"][1:])
            if not shape.is_valid or not shape.area:
                continue
            doors = sorted(round(e["span"]*factor, 2) for e in boundary if e["kind"] == "door")
            window = any(e["kind"] == "window" for e in boundary)
            rooms[r["id"]][key] = (shape, doors, window, shape.area*factor**2)

    votes = defaultdict(list)
    for m in report.get("floor_matches", []):
        a, b = m["source"], m["target"]
        if a not in plans or b not in plans or len(m["pairs"]) < 3:
            continue
        if plans[a]["scale_estimate"]["metres_per_unit"] != plans[b]["scale_estimate"]["metres_per_unit"]:
            continue
        for i, (shape, doors, window, _) in rooms[a].items():
            moved = translate(shape, *m["translation"])
            for j, (other, widths, glazed, _) in rooms[b].items():
                if not doors or doors != widths or window != glazed or not moved.intersects(other):
                    continue
                overlap = moved.intersection(other).area
                iou = overlap/(shape.area+other.area-overlap)
                if iou < .82:
                    continue
                for src, dest, donor, key in ((a,b,i,j), (b,a,j,i)):
                    t = plans[src]["room_types"][donor]
                    if t["status"] == "suggested" and t["use"] in ("bedroom","living","bathroom","toilet","kitchen"):
                        votes[dest,key].append((t["use"], donor, round(iou, 3), t["score"]))

    for pid, group in rooms.items():
        r = plans[pid]
        types = r["room_types"]
        neighbors = defaultdict(set)
        for edge in r["room_graph"]["edges"]:
            if edge["kind"] == "between_rooms":
                a, b = edge["source"], edge["target"]
                neighbors[a].add(b)
                neighbors[b].add(a)
        for key, (_, doors, window, area) in group.items():
            t = types[key]
            if t["status"] != "insufficient":
                continue
            options = votes[pid,key]
            if options:
                if len({v[0] for v in options}) == 1:
                    use, donor, iou, score = max(options, key=lambda v: v[2])
                    t.update(use=use, status="inferred", score=round(score*iou),
                             context=dict(method="floor", source=donor, overlap=iou))
                else:
                    t["context"] = dict(method="disagreement", sources=[v[1] for v in options])
            elif len(neighbors[key]) >= 3 and len(doors) >= 3 and not window and .6 <= area <= 4:
                t.update(use="vestibule", status="inferred", score=65,
                         context=dict(method="adjacency", neighbors=sorted(neighbors[key])))
        if (r.get("review") or {}).get("level", r.get("level")) != "basement":
            continue
        for space in r.get("open_spaces", []):
            if space["kind"] != "parking_candidate":
                continue
            linked = {e["source"] for e in r["room_graph"]["edges"]
                      if e["kind"] == "open_side" and e["door_id"] in space["door_ids"]}
            cluster = [k for k, (_, doors, window, area) in group.items()
                       if k in linked and not window and len(doors)==1 and 2 <= area <= 8
                       and types[k]["status"] == "insufficient" and not types[k].get("context")]
            if len(cluster) >= 3:
                for k in cluster:
                    types[k].update(use="storage", status="inferred", score=45,
                                    context=dict(method="parking", space=space["id"], count=len(cluster)))

    for region in report["regions"]:
        zone_plan(region)
    build_hierarchy(report)
    reconstruct(report)

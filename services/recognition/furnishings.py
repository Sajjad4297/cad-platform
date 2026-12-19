"""Recognize exploded, plan-scale furniture without layer names or block IDs."""
from collections import defaultdict
from cmath import rect
from math import dist, tau

from shapely import LineString, MultiPoint, Polygon, STRtree
from shapely.ops import polygonize


def curve(e, points):
    if e["type"] != "ELLIPSE":
        return points(e)
    # DXF ellipse parameters are radians in the plane of the extrusion.
    axis = complex(*e["major_axis"][:2])
    center = complex(*e["center"][:2])
    start = e.get("start_param", 0)
    sweep = (e.get("end_param", tau) - start) % tau or tau
    ratio = e.get("ratio", 1) * e.get("extrusion", [0, 0, 1])[2]
    path = []
    for j in range(25):
        v = rect(1, start + sweep*j/24)
        p = center + axis*complex(v.real, v.imag*ratio)
        path.append([p.real, p.imag])
    if abs(sweep-tau)<1e-8:
        path[-1] = path[0]
    return path


def components(lines, tree, gap):
    seen = set()
    for i in range(len(lines)):
        if i in seen:
            continue
        seen.add(i)
        group = [i]
        for k in group:
            for j in tree.query(lines[k], predicate="dwithin", distance=gap):
                if j not in seen:
                    seen.add(j)
                    group.append(int(j))
        if 16 <= len(group) <= 250:
            yield group


def dimensions(box, scale):
    a, b, c = list(box.exterior.coords)[:3]
    return sorted((dist(a,b)*scale, dist(b,c)*scale))


def seating(rows, lines, tree, scale):
    # Repeated short perpendicular strokes centered on each other indicate
    # upholstery buttons. Require a rounded outline at furniture scale too.
    for group in components(lines, tree, .083/scale):
        curves = [i for i in group if rows[i]["type"] in ("ARC", "ELLIPSE")]
        if len(curves) < 4:
            continue
        strokes = [i for i in group if rows[i]["type"] == "LINE" and .05 <= lines[i].length*scale <= .14]
        crosses = set()
        for i in strokes:
            a, b = [complex(*p) for p in lines[i].coords]
            for j in strokes:
                if i >= j:
                    continue
                c, d = [complex(*p) for p in lines[j].coords]
                ratio = (b-a)/(d-c)
                if abs(a+b-c-d)*scale < .02 and abs(ratio.real) < .1 and .8 < abs(ratio) < 1.25:
                    crosses.add((round((a+b).real*scale/2, 2), round((a+b).imag*scale/2, 2)))
        if len(crosses) < 4:
            continue
        box = MultiPoint([p for i in group for p in lines[i].coords]).minimum_rotated_rectangle
        if box.geom_type != "Polygon":
            continue
        short, long = dimensions(box, scale)
        if .55 <= short <= long <= 1.05 and len(crosses) <= 6:
            yield "armchair", group, "tufted_seat"
        elif .55 <= short <= 1.1 and 1.1 <= long <= 3.2 and len(crosses) >= 8:
            yield "sofa", group, "tufted_seat"
        elif 1.3 <= short <= long <= 3.5 and len(crosses) >= 12 and len(curves) >= 12:
            yield "sofa", group, "sectional_seat"


def rectangles(rows, lines, scale):
    # Look for intact outlines, either polylines or independent LINE edges.
    edges = defaultdict(list)
    for i, e in enumerate(rows):
        if e["type"] == "LINE":
            edges[tuple(sorted(lines[i].coords))].append(i)
        elif e["type"] == "LWPOLYLINE" and lines[i].is_ring and len(lines[i].coords) == 5:
            if not any(len(p)>2 and p[2] for p in e["vertices"]):
                yield Polygon(lines[i]), [i]
    for poly in polygonize([LineString(pair) for pair in edges]):
        pts = list(poly.exterior.coords)
        if len(pts) == 5:
            yield Polygon(pts), [i for a,b in zip(pts,pts[1:]) for i in edges[tuple(sorted((a,b)))]]


def fixtures(rows, lines, tree, scale, seats):
    boxes = []
    for poly, ids in rectangles(rows, lines, scale):
        box = poly.minimum_rotated_rectangle
        if box.geom_type == "Polygon" and poly.area >= .995*box.area:
            boxes.append((poly, ids, *dimensions(box, scale)))
    box_tree = STRtree([b[0] for b in boxes])
    chairs = STRtree(seats)
    appliances, cabinets = [], []
    for poly, ids, short, long in boxes:
        if not (.28 <= short <= 2.2 and long <= 2.4):
            continue
        hits = tree.query(poly, predicate="contains")
        rings = [i for i in hits if rows[i]["type"] == "CIRCLE"]
        burners = [i for i in rings if .045 <= rows[i]["radius"]*scale <= .14]
        if .4 <= short <= .85 and long <= 1.1 and len(burners) == 4:
            centers = MultiPoint([rows[i]["center"][:2] for i in burners]).convex_hull
            if (centers.geom_type == "Polygon" and len(centers.exterior.coords)==5
                    and centers.area > .18*poly.area and centers.area > .88*centers.minimum_rotated_rectangle.area):
                appliances.append(poly)
                yield "stove", ids+burners, "burner_array"
                continue
        inner = [boxes[j] for j in box_tree.query(poly, predicate="contains")
                 if boxes[j][0].area < .9*poly.area]
        if .4 <= short <= .8 and .55 <= long <= 1.5:
            bowls = [(p, edges) for p, edges, w, h in inner if .25 <= w <= h <= .7
                     and p.area > .15*poly.area and any(.012 <= rows[i]["radius"]*scale <= .055
                     and p.contains(lines[i]) for i in rings)]
            if len(bowls)==2 and bowls[0][0].disjoint(bowls[1][0]):
                appliances.append(poly)
                yield "sink", ids+bowls[0][1]+bowls[1][1]+rings, "double_bowl"
                continue
        if .35 <= short <= .65 and .45 <= long <= .95:
            bowls = [i for i in hits if rows[i]["type"] == "ELLIPSE" and lines[i].is_ring
                     and .3 < Polygon(lines[i]).area/poly.area < .85]
            drains = [i for i in rings if .012 <= rows[i]["radius"]*scale <= .05]
            if len(bowls)==1 and len(drains)==1 and Polygon(lines[bowls[0]]).contains(lines[drains[0]]):
                yield "basin", ids+bowls+drains, "oval_drain"
                continue
        if not len(hits) and .48 <= short <= .67 and long <= 1.15:
            cabinets.append((poly, ids))
        if .8 <= short <= 2.1 and 1.8 <= long <= 2.3:
            pillows = [(p, edges) for p, edges, w, h in inner if .28 <= w <= .55 and .48 <= h <= .85]
            pts = list(poly.exterior.coords)
            for a,b in zip(pts,pts[1:]):
                if dist(a,b)*scale > short+.01:
                    continue
                near = [(p, edges) for p, edges in pillows if p.centroid.distance(LineString([a,b]))*scale < .4]
                if len(near)==2 and near[0][0].disjoint(near[1][0]):
                    yield "bed", ids+near[0][1]+near[1][1], "paired_pillows"
                    break
        # Context disambiguates plain rectangles from columns and cabinets.
        nearby = [seats[i] for i in chairs.query(poly, predicate="dwithin", distance=.8/scale)
                  if seats[i].disjoint(poly)]
        if .43 <= short <= .92 and .7 <= long <= 1.6 and len(nearby)>=2:
            vectors = [complex(s.centroid.x-poly.centroid.x, s.centroid.y-poly.centroid.y) for s in nearby]
            if any((a/b).real < -.4*abs(a/b) for a in vectors for b in vectors if b):
                yield "coffee_table", ids+[int(i) for i in hits if rows[i]["type"]=="ARC"], "between_seats"
        elif .3 <= short <= long <= .55 and short/long > .9 and not len(hits):
            if any(s.distance(poly)*scale < .25 for s in nearby):
                yield "side_table", ids, "beside_seat"


    # Require two adjacent modules in a run touching a recognized appliance.
    modules = STRtree([p for p, _ in cabinets])
    for anchor in appliances:
        for i in modules.query(anchor, predicate="dwithin", distance=.04/scale):
            first, ids = cabinets[i]
            if anchor.intersection(first).area:
                continue
            for j in modules.query(first, predicate="dwithin", distance=.04/scale):
                second, other = cabinets[j]
                if i == j or first.intersection(second).area or anchor.intersection(second).area:
                    continue
                run = MultiPoint([p for shape in (anchor, first, second)
                                  for p in shape.exterior.coords]).minimum_rotated_rectangle
                if run.area < 1.15*(anchor.area+first.area+second.area):
                    yield "cabinet_run", list(dict.fromkeys(ids+other)), "appliance_run"
                    break


def detect_furnishings(items, scale, seats, points):
    layers = defaultdict(list)
    for e in items:
        path = curve(e, points)
        if len(path) >= 2:
            line = LineString(path)
            if 0 < line.length*scale <= 10:
                layers[e.get("layer","0")].append((e, line))
    groups = []
    for layer in layers.values():
        if len(layer)>4000:
            continue
        rows, lines = zip(*layer)
        tree = STRtree(lines)
        groups.append((rows, lines, tree))
        for kind, ids, reason in seating(rows, lines, tree, scale):
            yield kind, [rows[i] for i in ids], reason
    for rows, lines, tree in groups:
        for kind, ids, reason in fixtures(rows, lines, tree, scale, seats):
            yield kind, [rows[i] for i in sorted(set(ids))], reason

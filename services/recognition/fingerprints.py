"""Versioned shape keys for review hints only. Never reuse dimensions."""
from cmath import rect
from hashlib import sha256
from math import radians
import json


def point(coords):
    x, y, *extra = coords
    if any(extra):
        raise ValueError("non-planar point or curved polyline")
    return complex(x, y)


def fingerprint(block):
    try:
        return shape_key(block["entities"])
    except (KeyError, TypeError, ArithmeticError, ValueError):
        return None


def shape_key(entities):
    if len(entities) > 64:
        return None
    lines, arcs = [], []
    for e in entities:
        if e.get("elevation") or e.get("extrusion", [0, 0, 1]) != [0, 0, 1]:
            return None
        if e["type"] == "LINE":
            lines.append((point(e["start"]), point(e["end"])))
        elif e["type"] == "LWPOLYLINE":
            if not e["closed"] or not 3 <= len(e["vertices"]) <= 64:
                return None
            pts = list(map(point, e["vertices"]))
            lines.extend(zip(pts, pts[1:] + pts[:1]))
        elif e["type"] == "ARC":
            center, radius = point(e["center"]), e["radius"]
            start = e["start_angle"]
            sweep = (e["end_angle"] - start) % 360
            if not sweep or radius <= 0:
                return None
            # The midpoint distinguishes complementary arcs with identical ends.
            arcs.append([center] + [center + rect(radius, radians(start + t*sweep))
                                    for t in (0, .5, 1)])
        else:
            return None
    if not arcs or not lines or len(lines) > 128:
        return None
    longest = max(abs(b-a) for a, b in lines)
    if not longest:
        return None

    def encode(origin, axis, mirror):
        def xy(p):
            z = (p-origin)/axis
            return round(z.real*100000), round(mirror*z.imag*100000)
        segments = sorted(sorted((xy(a), xy(b))) for a, b in lines)
        curves = sorted((xy(c), xy(mid), sorted((xy(a), xy(b)))) for c,a,mid,b in arcs)
        return segments, curves

    # Consider tied axes, reversed endpoints and both handednesses.
    canonical = min(encode(o, p-o, sign) for a,b in lines
                    if abs(b-a) >= longest*(1-1e-8)
                    for o,p in ((a,b),(b,a)) for sign in (-1,1))
    return "door-v1-" + sha256(json.dumps(canonical).encode()).hexdigest()


def enrich(cad, regions):
    keys = {}
    for region in regions:
        for item in region.get("elements", []):
            name = item.get("block")
            if item["kind"] != "door" or not name:
                continue
            if name not in keys:
                keys[name] = fingerprint(cad["blocks"].get(name, {}))
            if keys[name]:
                item["fingerprint"] = keys[name]

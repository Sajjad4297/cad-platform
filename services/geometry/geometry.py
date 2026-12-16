"""Turn planar cad.v1 linework into noded edges and bounded faces."""
import json
import math
import sys
from collections import Counter

from shapely import LineString, get_parts, node, polygonize_full, set_precision
from shapely.geometry import MultiLineString, mapping

# DXF INSUNITS to metres per drawing unit.
METRES = {1: .0254, 2: .3048, 3: 1609.344, 4: .001, 5: .01, 6: 1.,
          7: 1000., 10: .9144, 13: 1e-6, 14: .1, 21: 1200 / 3937}


def compute(doc):
    if doc["schema"] != "cad.v1":
        raise ValueError("expected cad.v1")
    factor = METRES.get(doc["units"]["code"])
    scale = factor if factor is not None else 1.
    grid = 1e-7 if factor is not None else 1e-9
    blocks = {k.casefold(): b for k, b in doc["blocks"].items()}
    skipped = Counter()
    lines = []
    sources = []
    visited = 0

    def walk(entities, transform, parent, stack, handles):
        nonlocal visited
        for e in entities:
            visited += 1
            if visited > 100000 or len(stack) > 32:
                raise ValueError("block expansion limit exceeded")
            kind = e["type"]
            layer = parent if e["layer"] == "0" else e["layer"]
            path = handles + [e.get("handle")]
            if e.get("extrusion", [0, 0, 1]) != [0, 0, 1]:
                skipped["nondefault_extrusion"] += 1
                continue
            if kind == "INSERT":
                key = e["name"].casefold()
                block = blocks.get(key)
                if not block or not block["entities"] or key in stack:
                    skipped["unresolved_or_cyclic_insert"] += 1
                    continue
                if e.get("row_count", 1) != 1 or e.get("column_count", 1) != 1:
                    skipped["array_insert"] += 1
                    continue
                bx, by, bz = block["base_point"]
                x, y, z = e["insert"]
                if bz or z:
                    skipped["nonplanar_insert"] += 1
                    continue
                angle = math.radians(e.get("rotation", 0))
                c, s = math.cos(angle), math.sin(angle)
                sx, sy = e.get("xscale", 1), e.get("yscale", 1)

                def local(u, v):
                    dx, dy = (u - bx) * sx, (v - by) * sy
                    return transform(x + c * dx - s * dy, y + s * dx + c * dy)

                walk(block["entities"], local, layer, stack + [key], path)
                continue
            if kind == "LINE":
                pts = [e["start"], e["end"]]
                nonplanar = any(p[2] for p in pts)
            elif kind in ("LWPOLYLINE", "POLYLINE"):
                pts = e["vertices"][:]
                if any(p[-1] for p in pts):
                    skipped["bulged_polyline"] += 1
                    continue
                if kind == "POLYLINE":
                    nonplanar = (any(e.get("elevation", [0, 0, 0]))
                                 or any(p[2] for p in pts) or e["flags"] & 126)
                else:
                    nonplanar = e.get("elevation", 0)
                if pts and e["closed"]:
                    pts.append(pts[0])
            else:
                skipped[kind] += 1
                continue
            if nonplanar or len(pts) < 2:
                skipped["nonplanar_or_empty"] += 1
                continue
            coords = [transform(p[0], p[1]) for p in pts]
            if not all(math.isfinite(n) for xy in coords for n in xy):
                raise ValueError("invalid coordinate")
            line = set_precision(LineString(coords), grid)
            if line.is_empty:
                skipped["degenerate"] += 1
                continue
            lines.append(line)
            sources.append(dict(layer=layer, handles=path, coordinates=list(line.coords)))

    walk(doc["entities"], lambda x, y: (x * scale, y * scale), "0", [], [])
    edges = node(MultiLineString(lines))
    faces, cuts, dangles, invalid = polygonize_full(get_parts(edges))
    return {
        "schema": "geometry.v1",
        "source_units": doc["units"],
        "units": "m" if factor is not None else "drawing_unit",
        "precision_grid": grid,
        "linework": sources,
        "edges": mapping(edges),
        "faces": [{"area": p.area, "perimeter": p.length, "geometry": mapping(p)}
                  for p in faces.geoms],
        "diagnostics": {"skipped": skipped, "cuts": len(cuts.geoms),
                        "dangles": len(dangles.geoms), "invalid": len(invalid.geoms)},
    }


if __name__ == "__main__":
    try:
        json.dump(compute(json.load(sys.stdin)), sys.stdout, allow_nan=False)
        print()
    except (KeyError, TypeError, ValueError) as error:
        sys.exit(f"Geometry failed: {error}")

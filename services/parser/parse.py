"""Extract native DXF coordinates, preserving block definitions separately."""
import json
from tempfile import TemporaryDirectory
from convert import convert
import sys
from collections import Counter
from pathlib import Path

import ezdxf
from ezdxf import units

fields = {
    "LINE": "start end",
    "CIRCLE": "center radius",
    "ARC": "center radius start_angle end_angle",
    "ELLIPSE": "center major_axis ratio start_param end_param",
    "POINT": "location",
    "TEXT": "insert text height rotation",
    "MTEXT": "insert char_height rotation",
    "INSERT": "name insert rotation xscale yscale zscale row_count column_count row_spacing column_spacing",
    "LWPOLYLINE": "elevation",
    "POLYLINE": "elevation flags",
}
unsupported = Counter()
used_layers = set()


def value(item):
    return item if isinstance(item, (int, float, str, type(None))) else list(item)


def entity(e):
    kind = e.dxftype()
    used_layers.add(e.dxf.layer)
    obj = dict(type=kind, handle=e.dxf.handle, layer=e.dxf.layer)
    if kind not in fields:
        unsupported[kind] += 1
        return dict(obj, geometry_omitted=True)
    for field in fields[kind].split():
        obj[field] = value(getattr(e.dxf, field))
    if e.dxf.hasattr("extrusion"):
        obj["extrusion"] = list(e.dxf.extrusion)
    if kind == "LWPOLYLINE":
        obj.update(closed=e.closed, vertices=[list(p) for p in e.get_points("xyb")])
    elif kind == "POLYLINE":
        obj.update(closed=e.is_closed, vertices=[
            [*v.dxf.location, v.dxf.bulge] for v in e.vertices])
    elif kind == "MTEXT":
        obj["text"] = e.plain_text()
    elif kind == "INSERT":
        obj["attributes"] = [{"tag": a.dxf.tag, "text": a.dxf.text} for a in e.attribs]
    return obj


def parse(path):
    doc = ezdxf.readfile(path)
    code = doc.header.get("$INSUNITS", 0)
    model = [entity(e) for e in doc.modelspace()]
    blocks = {b.name: {"base_point": list(b.block.dxf.base_point),
                       "entities": [entity(e) for e in b]}
              for b in doc.blocks if not b.is_any_layout}
    return {
        "schema": "cad.v1",
        "source_format": source.suffix[1:],
        "dxf_version": doc.dxfversion,
        "units": {"code": code, "name": units.unit_name(code) if code else "unspecified"},
        "layers": sorted(used_layers.union(layer.dxf.name for layer in doc.layers)),
        "counts": Counter(e["type"] for e in model),
        "entities": model,
        "blocks": blocks,
        "omitted_geometry_counts": unsupported,
    }


if __name__ == "__main__":
    source = Path(sys.argv[1])
    with TemporaryDirectory() as folder:
        json.dump(parse(convert(source, Path(folder))), sys.stdout, allow_nan=False)
        print()

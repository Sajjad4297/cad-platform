"""Collect source evidence needed for reconstruction after a review."""
from hashlib import sha256
from math import radians
from cmath import rect
import json
import re


def key(block):
    pieces = [{k:v for k,v in e.items() if k not in ("handle","layer")} for e in block["entities"]]
    return sha256(json.dumps(pieces,sort_keys=True).encode()).hexdigest()


# Geometry of a plan-view car inspected in the reference drawing.
CAR = "18abdae6ac3c462a8e3ed964907fdeb93ce8dc12cc5efceab3d274a54eb64737"


def vehicle(e, blocks, known):
    for _ in range(6):
        block = blocks.get(e["name"])
        if not block or e.get("row_count",1)!=1 or e.get("column_count",1)!=1:
            return
        if abs(abs(e.get("xscale",1))-abs(e.get("yscale",1)))>1e-6:
            return
        # Compose the affine transforms so a mirrored outer insert is preserved.
        a = rect(e.get("xscale",1),radians(e.get("rotation",0)))
        b = rect(e.get("yscale",1),radians(e.get("rotation",0)))*1j
        origin = complex(*e["insert"][:2])
        base = complex(*block["base_point"][:2])
        def local(p,origin=origin,a=a,b=b,base=base):
            return origin+a*(p-base).real+b*(p-base).imag
        if _ == 0:
            transform = local
        else:
            transform = lambda p,prev=transform,f=local:prev(f(p))
        if e["name"] in known:
            points = [transform(complex(*line[k][:2])) for line in block["entities"]
                      if line["type"]=="LINE" for k in ("start","end")]
            return [[p.real,p.imag] for p in points]
        if len(block["entities"])!=1 or block["entities"][0]["type"]!="INSERT":
            return
        e=block["entities"][0]


def collect(cad,regions):
    from shapely import MultiPoint
    known={name for name,b in cad["blocks"].items() if len(b["entities"])==154 and key(b)==CAR}
    src={e["handle"]:e for e in cad["entities"]}
    for r in regions:
        if not r.get("elements"):
            continue
        data=dict(lines=[],notes=[],cars=[])
        for h in r["handles"]:
            e=src.get(h)
            if not e:
                continue
            if e["type"]=="LINE" and not any((e["start"][2],e["end"][2])) and not re.search(
                    r"axis|^ax$|grid|dim|hatch|text",e.get("layer",""),re.I):
                data["lines"].append([h,e["start"][:2],e["end"][:2]])
            elif e["type"] in ("TEXT","MTEXT") and re.search(r"slope|ramp|parking|شیب|رمپ|پارکینگ",e["text"],re.I):
                data["notes"].append(dict(handle=h,point=e["insert"][:2],text=e["text"][:100]))
            elif e["type"]=="INSERT":
                pts=vehicle(e,cad["blocks"],known)
                if pts:
                    poly=MultiPoint(pts).minimum_rotated_rectangle
                    if poly.area>0:
                        data["cars"].append(dict(handle=h,ring=list(poly.exterior.coords)))
        r["site_evidence"]=data

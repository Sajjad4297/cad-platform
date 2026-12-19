"""Reviewable model-space measurements and deterministic bill of quantities."""
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP
import math
import re

from shapely import LineString, Polygon

SCALE = {1:.0254,2:.3048,3:1609.344,4:.001,5:.01,6:1,7:1000,10:.9144,
         13:1e-6,14:.1,21:1200/3937}
UNITS = {"each","m","m2","m3","kg","ton","lump"}


def category(name):
    if re.fullmatch(r"(?:D|DN)\d+|DOOR.*|درب.*", name, re.I):
        return "door"
    if re.fullmatch(r"(?:W|WB|WD)\d+|WINDOW.*|پنجره.*", name, re.I):
        return "window"
    return "block"


def measure(cad, scale_override=None):
    scale = scale_override if scale_override is not None else SCALE.get(cad["units"]["code"])
    groups = defaultdict(list)
    skipped = Counter()
    for e in cad["entities"]:
        kind = e["type"]
        if kind == "INSERT":
            groups[("count",e["name"])].append((e,1))
            continue
        if kind not in ("LINE","LWPOLYLINE","POLYLINE") or not scale:
            skipped[kind] += 1
            continue
        if kind == "LINE":
            pts = [e["start"],e["end"]]
            unsupported = any(p[2] for p in pts)
        else:
            pts = e["vertices"]
            unsupported = any(p[-1] for p in pts)
            if kind == "POLYLINE":
                unsupported |= bool(e["flags"] & 126 or any(e["elevation"]) or any(p[2] for p in pts))
            else:
                unsupported |= bool(e["elevation"])
        if unsupported or e.get("extrusion",[0,0,1]) != [0,0,1] or len(pts)<2:
            skipped[kind] += 1
            continue
        xy = [(p[0]*scale,p[1]*scale) for p in pts]
        if e.get("closed") and xy[0]!=xy[-1]:
            xy.append(xy[0])
        length = LineString(xy).length
        if math.isfinite(length) and length > 0:
            groups[("length",e["layer"])].append((e,length))
        if len(xy)>=4 and xy[0]==xy[-1]:
            poly = Polygon(xy)
            if poly.is_valid and poly.area>0:
                groups[("area",e["layer"])].append((e,poly.area))
            else:
                skipped["invalid_ring"] += 1
    rows = []
    for (method,name), entries in groups.items():
        amount = round(math.fsum(v for e,v in entries),6)
        if not amount:
            continue
        rows.append(dict(id=method+":"+name, method=method, name=name,
            candidate=category(name) if method=="count" else method,
            quantity=amount, unit={"count":"each","area":"m2","length":"m"}[method],
            layers=sorted(set(e["layer"] for e,v in entries)),
            handles=[e["handle"] for e,v in entries]))
    rows.sort(key=lambda r: (["door","window","block","area","length"].index(r["candidate"]),-r["quantity"]))
    return dict(drawing_units=cad["units"],metres_per_unit=scale, measurements=rows,
                excluded=dict(skipped))


def measure_elements(report):
    """Aggregate accepted architectural elements on calibrated, approved floor plans."""
    if not report or not isinstance(report.get("regions"), list):
        return []
    groups = defaultdict(list)
    for region in report["regions"]:
        rev = region.get("review") or {}
        if not rev.get("include"):
            continue
        scale = rev.get("metres_per_unit")
        repeats = rev.get("repeats", 1)
        level = rev.get("level", region["id"])
        if not scale or scale <= 0:
            continue
        for obj in region.get("elements", []):
            if obj.get("decision") != "accepted" or obj.get("virtual"):
                continue
            kind = obj["kind"]
            handles = obj.get("handles", [])
            if kind == "column" or "structural_column" in obj.get("evidence", []):
                groups[("column", "ستون", "each")].append((repeats, handles))
            elif kind == "wall":
                t_cm = max(1, round(obj["thickness"] * scale * 100))
                groups[("wall", f"دیوار {t_cm}cm", "m")].append((obj["span"] * scale * repeats, handles))
            elif kind == "door":
                w_cm = max(1, round(obj["span"] * scale * 100))
                groups[("door", f"درب {w_cm}cm", "each")].append((repeats, handles))
            elif kind == "window":
                w_cm = max(1, round(obj["span"] * scale * 100))
                groups[("window", f"پنجره {w_cm}cm", "each")].append((repeats, handles))
            elif kind == "room":
                tag = obj.get("label") or level
                groups[("room_area", f"{tag} ({level})", "m2")].append((obj["area"] * scale * scale * repeats, handles))
                groups[("room_perimeter", f"{tag} ({level})", "m")].append((obj["perimeter"] * scale * repeats, handles))
    rows = []
    order = ["wall", "column", "door", "window", "room_area", "room_perimeter"]
    for (cand, name, unit), entries in groups.items():
        amount = round(math.fsum(v for v, _ in entries), 6)
        if not amount:
            continue
        all_handles = sorted({h for _, hs in entries for h in hs})
        rows.append(dict(id=f"verified:{cand}:{name}", method="verified", name=name,
                         candidate=cand, quantity=amount, unit=unit,
                         layers=[], handles=all_handles))
    rows.sort(key=lambda r: (order.index(r["candidate"]), -r["quantity"]))
    return rows


def decimal(value):
    if not re.fullmatch(r"[0-9]{1,12}(?:[.][0-9]{1,6})?",str(value)):
        raise ValueError("invalid number")
    return Decimal(str(value))


def price(sources, items):
    if not isinstance(items,list) or len(items)>500:
        raise ValueError("invalid bill")
    refs={r["id"]:r for r in sources["measurements"]}
    result=[]
    total=0
    missing=0
    for row in items:
        if not isinstance(row,dict):
            raise ValueError("invalid line")
        name=row.get("name")
        unit=row.get("unit")
        source=row.get("source")
        if not isinstance(name,str) or not name.strip() or len(name)>160 or not isinstance(unit,str) or unit not in UNITS:
            raise ValueError("invalid name or unit")
        if source is not None and (not isinstance(source,str) or source not in refs):
            raise ValueError("invalid reference")
        qty=decimal(row.get("quantity"))
        rate=None if row.get("rate") in ("",None) else decimal(row["rate"])
        if qty<=0 or (rate is not None and rate!=int(rate)):
            raise ValueError("invalid quantity or price")
        amount=None
        if rate is None:
            missing+=1
        else:
            amount=int((qty*rate).quantize(Decimal(1), rounding=ROUND_HALF_UP))
            total+=amount
        if total>9007199254740991:
            raise ValueError("amount too large")
        ref=refs.get(source)
        adjusted=ref is None or unit!=ref["unit"] or qty!=Decimal(str(ref["quantity"]))
        result.append(dict(source=source,name=name.strip(),unit=unit,quantity=str(qty),
                           rate=None if rate is None else int(rate),amount=amount,
                           basis="manual" if not ref else "adjusted" if adjusted else "measured"))
    return dict(items=result,priced_subtotal=total,unpriced_count=missing,
                selected_total=total if result and not missing else None)

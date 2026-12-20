"""Rebuild recognition with conservative migration of manual review decisions."""
from collections import defaultdict
from copy import deepcopy
from shapely import Polygon
from recognize import analyze
from elements import detect
from fingerprints import enrich
from rooms import infer

from site_features import collect
from building import match_floors
from automation import automate, collect_dimensions

from symbols import recognize_symbols
from storeys import collect_storeys

VERSION = 12


def signature(obj):
    kind = obj["kind"]
    if kind == "room":
        rings = obj["rings"]
        return kind, Polygon(rings[0],rings[1:]).simplify(0).normalize().wkb
    if "structural_column" in obj["evidence"]:
        kind = "column"
    ends = sorted(tuple(round(v,6) for v in obj[k]) for k in ("start","end"))
    return kind,obj.get("symbol_type"),tuple(ends),round(obj["thickness"],6),tuple(sorted(obj["handles"]))


def transfer(old, new, rooms=False):
    source, target = defaultdict(list),defaultdict(list)
    for group,items in ((source,old),(target,new)):
        for e in items:
            if (e["kind"]=="room")==rooms and not e.get("virtual"):
                group[signature(e)].append(e)
    pending = []
    for key, originals in source.items():
        reviewed = [e for e in originals if e["decision"]!="pending"]
        if not reviewed:
            continue
        if len(originals)==len(target[key])==1:
            target[key][0]["decision"] = reviewed[0]["decision"]
        else:
            pending.extend(e["id"] for e in reviewed)
    return pending


def rebuild(cad, previous=None):
    fresh = analyze(cad)
    report = deepcopy(previous) if previous and previous.get("regions") else fresh
    labels = {v["id"]:v.get("labels",[]) for v in fresh["regions"]}
    originals = {r["id"]:r.pop("elements",[]) for r in report["regions"]}
    detect(cad, report["regions"])
    collect(cad,report["regions"])
    recognize_symbols(cad,report["regions"])
    for region in report["regions"]:
        old = originals[region["id"]]
        region["labels"] = labels.get(region["id"],[])
        if "elements" not in region:
            if old:
                region["elements"] = old
            continue
        new = region["elements"]
        new.extend(e for e in old if e.get("virtual"))
        pending = transfer(old,new)
        infer(region)
        if region["room_state"]=="failed":
            raise ValueError("room reconstruction failed")
        pending.extend(transfer(old,region["elements"],rooms=True))
        if any(e["kind"]=="room" and e["decision"]=="rejected" for e in region["elements"]):
            infer(region)
        region["unmatched_review_ids"] = pending
    match_floors(report)
    enrich(cad,report["regions"])
    collect_dimensions(cad, report)
    collect_storeys(cad, report)
    automate(report)
    report.update(engine_version=VERSION,element_engine=f"geometry-v{VERSION}",
                  zone_version=1,symbol_version=3,room_version=3,element_state="ready")
    report.pop("failed_engine_version",None)
    return report

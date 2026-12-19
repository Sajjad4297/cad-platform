"""Conservative, explainable room use suggestions. Never override human decisions."""
import re
from collections import Counter
from shapely import Polygon, Point, STRtree

WORDS={"bedroom":"bed ?room|اتاق خواب|خواب","kitchen":"kitchen|آشپزخانه",
       "living":"living room|lounge|پذیرایی|نشیمن","toilet":"wc|toilet|سرویس بهداشتی",
       "bathroom":"bathroom|bath|حمام","patio":"patio|پاسیو|حیاط",
       "balcony":"balcony|terrace|تراس|بالکن","storage":"storage|store room|انباری",
       "stairs":"stairs|staircase|راه پله"}


def classify_rooms(region):
    symbols=[]
    rooms=[]
    for e in region.get("elements",[]):
        e.pop("room_id",None)
        if e["decision"]=="rejected":
            continue
        if e["kind"]=="symbol":
            symbols.append(e)
        if e["kind"]=="room":
            rooms.append(e)
    polys=[Polygon(r["rings"][0],r["rings"][1:]) for r in rooms]
    tree=STRtree(polys)
    for obj in symbols:
        footprint=Polygon(obj["rings"][0])
        hits=[i for i in tree.query(footprint) if polys[i].contains(footprint.centroid)
              and polys[i].intersection(footprint).area>=footprint.area*.8]
        if len(hits)==1:
            obj["room_id"]=rooms[hits[0]]["id"]
    types={}
    stairs={e["id"] for e in region["elements"] if e["kind"]=="stair" and e["decision"]!="rejected"}
    for room,poly in zip(rooms,polys):
        assigned=[s for s in symbols if s.get("room_id")==room["id"]]
        counts=Counter(e["symbol_type"] for e in assigned)
        votes=set()
        labels=[]
        for lbl in region.get("labels",[]):
            if not poly.contains(Point(lbl["point"])):
                continue
            for typ,pattern in WORDS.items():
                if re.fullmatch(r"(?:"+pattern+r")(?:\s*\d+)?",lbl["text"].strip(),re.I):
                    votes.add(typ)
                    labels.append(lbl["handle"])
        if counts["bed"]:
            votes.add("bedroom")
        if counts["shower"] or counts["bathtub"]:
            votes.add("bathroom")
        elif counts["toilet"]:
            votes.add("toilet")
        if counts["stove"] or (counts["sink"] and counts["fridge"]):
            votes.add("kitchen")
        if counts["sofa"] and counts["sofa"]+counts["armchair"]>=2:
            votes.add("living")
        stair_ids=sorted(stairs.intersection(room.get("circulation_ids",[])))
        if stair_ids:
            votes.add("stairs")
        if votes=={"bathroom","toilet"}:
            votes={"bathroom"}
        types[room["id"]]=dict(use=next(iter(votes)) if len(votes)==1 else "unknown",
            status="suggested" if len(votes)==1 else "conflict" if votes else "insufficient",
            symbol_ids=[o["id"] for o in assigned],text_handles=labels,stair_ids=stair_ids)
    region["room_types"]=types

"""Review a single view at a time. Never infer floor multiplicity from symbols."""
import json
from collections import Counter
from math import dist, isfinite
from statistics import median
from psycopg.types.json import Jsonb
from jobs import BUCKET, connect, store
from takeoff import measure
from rooms import infer
from knowledge import build_graph
from building import match_floors
from automation import automate

KINDS = {"plan","section","elevation","structure","roof","furniture","site","detail","unknown"}


def review(region, body, declared):
    if body.get("clear") is True:
        region["review"] = None
        return
    kind = body.get("kind")
    if not isinstance(kind,str) or kind not in KINDS:
        raise ValueError("invalid view type")
    if kind != "plan":
        region["review"] = dict(kind=kind,include=False)
        return
    name, repeats = body.get("level"),body.get("repeats")
    if not isinstance(name,str) or not 0<len(name.strip())<=100 or type(repeats)!=int or not 1<=repeats<=500:
        raise ValueError("level and repeat count required")
    ref = next((r for r in region["references"] if r["id"]==body.get("reference")),None)
    length = body.get("metres")
    if not ref or type(length) not in (float,int) or not 0<length<=100000:
        raise ValueError("a known length is required")
    factor = length/ref["length"]
    if not isfinite(factor) or factor<=0:
        raise ValueError("invalid calibration")
    region["review"] = dict(kind=kind,include=True,level=name.strip(),repeats=repeats,
        reference=ref["id"],metres=length,metres_per_unit=factor,
        differs_from_header=abs(factor/declared-1)>.01 if declared else None)


def quantities(key,report,revision):
    accepted=[r for r in report["regions"] if (r["review"] or {}).get("include")]
    parts=[]
    if accepted:
        obj=store.get_object(BUCKET,key+"/parser.json")
        try:
            cad=json.load(obj)
        finally:
            obj.close()
            obj.release_conn()
        for region in accepted:
            handles=set(region["handles"])
            scoped=dict(cad,entities=[e for e in cad["entities"] if e["handle"] in handles])
            settings=region["review"]
            q=measure(scoped,settings["metres_per_unit"])
            for m in q["measurements"]:
                m["quantity_all_repeats"]=round(m["quantity"]*settings["repeats"],6)
            parts.append({"region_id":region["id"], **settings, **q})
    return dict(schema="levels.v1",job_id=key,revision=revision,levels=parts,
        scope="reviewed plan regions only; candidates require item review")


def recognition(key, action, body=None):
    with connect() as db:
        row=db.execute("SELECT * FROM pipeline.recognition WHERE job_id=%s",(key,)).fetchone()
        if not row:
            job=db.execute("SELECT state FROM pipeline.jobs WHERE id=%s",(key,)).fetchone()
            if not job:
                return 404,dict(error="unknown job")
            return 202,dict(state="pending" if job["state"]!="failed" else "failed")
        report=row["report"]
        revision=row["revision"]
        if action=="graph":
            return 200,build_graph(key,revision,report)
        if action=="elements":
            views=[]
            for region in report["regions"]:
                if not (region.get("review") or {}).get("include"):
                    continue
                setting=region["review"]
                accepted={o["id"] for o in region.get("elements",[]) if o["decision"]=="accepted"}
                objects=[]
                for obj in region.get("elements",[]):
                    if obj["id"] not in accepted:
                        continue
                    scale=setting["metres_per_unit"]
                    if obj["kind"]=="room":
                        obj["area_m2"]=obj["area"]*scale**2
                        obj["perimeter_m"]=obj["perimeter"]*scale
                        obj["boundary_review_complete"]=all(i in accepted for i in obj["boundary_ids"])
                    else:
                        obj["span_m"]=obj["span"]*scale
                        obj["thickness_m"]=obj["thickness"]*scale
                    obj.pop("boundary_alerts",None)
                    if obj.get("room_id") not in accepted:
                        obj.pop("room_id",None)
                    if "circulation_ids" in obj:
                        obj["circulation_ids"]=[i for i in obj["circulation_ids"] if i in accepted]
                    if "connected_ids" in obj:
                        obj["connected_ids"]=[i for i in obj["connected_ids"] if i in accepted]
                    if "adjacent_runs" in obj:
                        obj["adjacent_runs"]=[i for i in obj["adjacent_runs"] if i in accepted]
                    objects.append(obj)
                graph=region.get("room_graph",{})
                nodes=[n for n in graph.get("nodes",[]) if n["id"] in accepted]
                links=[e for e in graph.get("edges",[]) if e["door_id"] in accepted
                       and e["source"] in accepted and (e["kind"]=="open_side" or e["target"] in accepted)]
                ends={e["target"] for e in links}
                terminals=[n for n in graph.get("terminals",[]) if n["id"] in ends]
                outline=region.get("envelope")
                extra={}
                if outline and outline["components"] and all(i in accepted for i in outline["boundary_ids"]) and all(
                        n["id"] in accepted for n in graph.get("nodes",[])):
                    extra["envelope"]=dict(outline,area_m2=outline["area"]*setting["metres_per_unit"]**2,
                        perimeter_m=outline["perimeter"]*setting["metres_per_unit"])
                views.append(dict(room_graph=dict(nodes=nodes,edges=links,terminals=terminals),**extra,region_id=region["id"],level=setting["level"],repeats=setting["repeats"],
                                  metres_per_unit=setting["metres_per_unit"],elements=objects))
            return 200,dict(schema="elements.v1",engine_version=report.get("engine_version",1),revision=revision,job_id=key,
                            coordinates="native model space",scope="accepted objects on calibrated plans",views=views)
        if action=="levels":
            return 200,quantities(key,report,revision)
        if body is not None:
            if type(body.get("revision"))!=int or body["revision"]!=revision:
                return 409,dict(error="stale revision")
            region=next((r for r in report["regions"] if r["id"]==body.get("id")),None)
            if not region:
                raise ValueError("unknown region")
            if "element_id" in body:
                item=next((e for e in region.get("elements",[]) if e["id"]==body["element_id"]),None)
                if not item or body.get("decision") not in ("accepted","rejected","pending"):
                    raise ValueError("unknown element or decision")
                item["decision"]=body["decision"]
            elif "close_gap" in body:
                gaps=region.get("missing_boundaries",[])
                spec=body["close_gap"]
                if type(spec)==int:
                    if not 0<=spec<len(gaps) or gaps[spec].get("kind")!="gap":
                        raise ValueError("invalid gap index")
                    start,end=gaps[spec]["start"],gaps[spec]["end"]
                elif isinstance(spec,dict) and isinstance(spec.get("start"),list) and isinstance(spec.get("end"),list):
                    start,end=spec["start"][:2],spec["end"][:2]
                    if len(start)!=2 or len(end)!=2 or not all(isinstance(v,(int,float)) and isfinite(v) for v in start+end):
                        raise ValueError("invalid gap coordinates")
                else:
                    raise ValueError("invalid close_gap")
                span=dist(start,end)
                if span<=1e-6:
                    raise ValueError("zero-length gap")
                wall_ts=[e["thickness"] for e in region.get("elements",[]) if e["kind"]=="wall" and e.get("thickness",0)>0]
                thick=median(wall_ts) if wall_ts else 10.0
                existing={e["id"] for e in region.get("elements",[])}
                n=1
                while f"{region['id']}-V{n}" in existing:
                    n+=1
                region.setdefault("elements",[]).append(dict(
                    id=f"{region['id']}-V{n}",kind="wall",handles=[],start=list(start),end=list(end),
                    span=span,thickness=thick,evidence=["virtual_boundary"],decision="accepted",virtual=True))
                item=region["elements"][-1]
            else:
                review(region,body,report["declared_metres_per_unit"])
            if "room_state" in region:
                infer(region)
                match_floors(report)
            automate(report)
            seen=set()
            for item in report["regions"]:
                if (item["review"] or {}).get("include"):
                    if seen.intersection(item["handles"]):
                        raise ValueError("overlapping entities")
                    seen.update(item["handles"])
            updated=db.execute("""UPDATE pipeline.recognition SET report=%s,revision=revision+1
                WHERE job_id=%s AND revision=%s RETURNING revision""",(Jsonb(report),key,revision)).fetchone()
            if not updated:
                return 409,dict(error="stale revision")
            revision=updated["revision"]
        for v in report["regions"]:
            v.pop("site_evidence",None)
        review_hints(db, report)
        return 200,dict(job_id=key,revision=revision,**report)


def review_hints(db, report):
    """Attach live review counts after persistence so undo cannot leave stale hints."""
    items = [e for r in report["regions"] for e in r.get("elements", []) if e.get("fingerprint")]
    counts = Counter(e["fingerprint"] for e in items)
    if not counts:
        return
    rows = db.execute("""SELECT e->>'fingerprint' AS fp,
        count(*) FILTER (WHERE e->>'decision'='accepted') AS accepted,
        count(*) FILTER (WHERE e->>'decision'='rejected') AS rejected
        FROM pipeline.recognition r
        CROSS JOIN LATERAL jsonb_array_elements(r.report->'regions') AS views(v)
        CROSS JOIN LATERAL jsonb_array_elements(v->'elements') AS objects(e)
        WHERE e->>'fingerprint'=ANY(%s) AND e->>'decision' IN ('accepted','rejected')
        GROUP BY 1""", (list(counts),))
    history = {row["fp"]: row for row in rows}
    for item in items:
        if item["decision"] == "pending":
            fp = item["fingerprint"]
            row = history.get(fp, {})
            item["matches"] = dict(in_drawing=counts[fp], accepted=row.get("accepted", 0),
                                   rejected=row.get("rejected", 0))

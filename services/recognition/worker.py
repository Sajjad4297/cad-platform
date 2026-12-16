"""Process parsed jobs independently so recognition can backfill older drawings."""
import json
from pathlib import Path
import sys
import time
import traceback
from psycopg.types.json import Jsonb
from jobs import BUCKET, connect, initialize, store
from recognize import analyze
from elements import detect
from fingerprints import enrich
from rooms import infer


def run():
    initialize()
    db = connect()
    db.execute("SELECT pg_advisory_lock(72374)")
    while True:
        Path("/tmp/heartbeat").touch()
        job = db.execute("""SELECT j.id,r.report,r.revision FROM pipeline.jobs j LEFT JOIN pipeline.recognition r ON r.job_id=j.id
           WHERE (state IN ('geometry','geometry_running','complete') OR error='geometry failed')
           AND (r.job_id IS NULL OR r.report->>'element_engine' IS NULL OR r.report->>'symbol_version' IS NULL OR r.report->>'room_version' IS NULL)
           ORDER BY created DESC LIMIT 1""").fetchone()
        if not job:
            time.sleep(1)
            continue
        key = job["id"]
        obj = store.get_object(BUCKET,key+"/parser.json")
        try:
            cad = json.load(obj)
            report = job["report"] or analyze(cad)
            if not report.get("element_engine"):
                detect(cad,report["regions"])
                report["element_state"]="ready"
            enrich(cad, report["regions"])
            for region in report["regions"]:
                if "elements" in region:
                    infer(region)
            report["room_version"]=1
        except (ValueError, KeyError, TypeError, ArithmeticError):
            traceback.print_exc()
            report = job["report"] or dict(schema="recognition.v1",state="failed",regions=[])
            report["element_state"]="failed"
        finally:
            obj.close()
            obj.release_conn()
        report.setdefault("room_version",0)
        report["symbol_version"]=1
        report.setdefault("element_engine","geometry-v1")
        if job["report"]:
            db.execute("""UPDATE pipeline.recognition SET report=%s,revision=revision+1
                        WHERE job_id=%s AND revision=%s""",(Jsonb(report),key,job["revision"]))
        else:
            db.execute("INSERT INTO pipeline.recognition(job_id,report) VALUES(%s,%s)",
                       (key,Jsonb(report)))
        print(key, report["state"], len(report["regions"]))


if __name__ == "__main__":
    if sys.argv[1:] == ["health"]:
        sys.exit(time.time()-Path("/tmp/heartbeat").stat().st_mtime>200)
    run()

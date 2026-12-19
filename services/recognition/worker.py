"""Process parsed jobs independently so recognition can backfill older drawings."""
import json
from pathlib import Path
import sys
import time
import traceback
from psycopg.types.json import Jsonb
from jobs import BUCKET, connect, initialize, store
from upgrade import rebuild, VERSION


def run():
    initialize()
    db = connect()
    db.execute("SELECT pg_advisory_lock(72374)")
    while True:
        Path("/tmp/heartbeat").touch()
        job = db.execute("""SELECT j.id,r.report,r.revision FROM pipeline.jobs j LEFT JOIN pipeline.recognition r ON r.job_id=j.id
           WHERE (state IN ('geometry','geometry_running','complete') OR error='geometry failed')
           AND coalesce((r.report->>'engine_version')::integer,0)<%s
           AND coalesce((r.report->>'failed_engine_version')::integer,0)<>%s
           ORDER BY created DESC LIMIT 1""",(VERSION,VERSION)).fetchone()
        if not job:
            time.sleep(1)
            continue
        key = job["id"]
        obj = store.get_object(BUCKET,key+"/parser.json")
        try:
            cad = json.load(obj)
            report = rebuild(cad, job["report"])
        except Exception:
            traceback.print_exc()
            report = dict(job["report"] or dict(schema="recognition.v1",state="failed",
                                                element_state="failed",regions=[]))
            report["failed_engine_version"]=VERSION
        finally:
            obj.close()
            obj.release_conn()
        if job["report"]:
            with db.transaction():
                updated=db.execute("""UPDATE pipeline.recognition SET report=%s,revision=revision+1
                    WHERE job_id=%s AND revision=%s""",(Jsonb(report),key,job["revision"]))
                if updated.rowcount:
                    db.execute("""INSERT INTO pipeline.recognition_history(job_id,revision,report)
                        VALUES (%s,%s,%s)""",(key,job["revision"],Jsonb(job["report"])))
        else:
            db.execute("INSERT INTO pipeline.recognition(job_id,report) VALUES(%s,%s)",
                       (key,Jsonb(report)))
        print(key, report["state"], len(report["regions"]))


if __name__ == "__main__":
    if sys.argv[1:] == ["health"]:
        sys.exit(time.time()-Path("/tmp/heartbeat").stat().st_mtime>200)
    run()

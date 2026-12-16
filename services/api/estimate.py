import json
from psycopg.types.json import Jsonb
from jobs import BUCKET, store, connect
from takeoff import measure, measure_elements, price


def estimate(key, update=None):
    with connect() as db:
        job=db.execute("SELECT * FROM pipeline.jobs WHERE id=%s",(key,)).fetchone()
        if not job:
            return 404,dict(error="unknown job")
        if job["state"] not in ("geometry","geometry_running","complete") and job["error"]!="geometry failed":
            return 409,dict(error="drawing not parsed")
        row=db.execute("SELECT * FROM pipeline.estimates WHERE job_id=%s",(key,)).fetchone()
        if not row:
            obj=store.get_object(BUCKET,key+"/parser.json")
            try:
                sources=measure(json.load(obj))
            finally:
                obj.close()
                obj.release_conn()
            db.execute("INSERT INTO pipeline.estimates(job_id,sources) VALUES(%s,%s) ON CONFLICT DO NOTHING",(key,Jsonb(sources)))
            row=db.execute("SELECT * FROM pipeline.estimates WHERE job_id=%s",(key,)).fetchone()
        rec=db.execute("SELECT report FROM pipeline.recognition WHERE job_id=%s",(key,)).fetchone()
        verified=measure_elements(rec["report"]) if rec else []
        combined=dict(row["sources"],measurements=row["sources"]["measurements"]+verified)
        if update is not None:
            if not isinstance(update,dict) or type(update.get("revision"))!=int:
                raise ValueError("revision required")
            bill=price(combined,update.get("items"))
            row=db.execute("""UPDATE pipeline.estimates SET revision=revision+1,items=%s
                WHERE job_id=%s AND revision=%s RETURNING *""",
                (Jsonb(bill["items"]),key,update["revision"])).fetchone()
            if not row:
                return 409,dict(error="revision conflict")
        else:
            bill=price(combined,row["items"])
        return 200,dict(schema="estimate.v1",job_id=key,filename=job["filename"],
            currency="TOMAN",revision=row["revision"],scope="selected_items_only",
            rules=["Top-level model space only. Block names are unverified hints. Counts are INSERT references.",
                   "Lengths include outlines. Areas sum individual closed paths without overlap or hole correction.",
                   "Review scale, repeated views, exclusions and manual quantities before pricing."],
            verified_measurements=verified,
            **row["sources"],**bill)

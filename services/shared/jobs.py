"""Postgres stores job state and spatial data. MinIO holds immutable artifacts."""
import json
import os
from pathlib import Path
import time

import psycopg
from psycopg.rows import dict_row
from minio import Minio

LIMIT = 64 * 1024**2
BUCKET = "cad-drawings"
store = Minio("minio:9000", access_key=os.environ["S3_USER"],
              secret_key=os.environ["S3_PASSWORD"], secure=False, region="us-east-1")


def connect():
    return psycopg.connect(host="postgres", dbname="drawings", user="cad",
                           password=os.environ["CAD_PASSWORD"], connect_timeout=5,
                           autocommit=True, row_factory=dict_row)


def initialize():
    for attempt in range(30):
        try:
            with connect() as db, db.transaction():
                db.execute("SELECT pg_advisory_xact_lock(72371)")
                db.execute(Path("schema.sql").read_text())
                if not store.bucket_exists(BUCKET):
                    store.make_bucket(BUCKET)
            return
        except Exception:
            if attempt == 29:
                raise
            time.sleep(2)


def upload(key, file):
    store.fput_object(BUCKET, key + "/" + file.name, str(file))


def index_faces(db, key, path):
    doc = json.loads(path.read_bytes())
    db.execute("DELETE FROM geometry.faces WHERE job_id=%s", (key,))
    with db.cursor() as cur:
        cur.executemany("""INSERT INTO geometry.faces VALUES
            (%s,%s,ST_SetSRID(ST_GeomFromGeoJSON(%s),0))""",
            ((key, i, json.dumps(f["geometry"])) for i, f in enumerate(doc["faces"])))
    db.execute("UPDATE pipeline.jobs SET face_count=%s, units=%s WHERE id=%s",
               (len(doc["faces"]), doc["units"], key))

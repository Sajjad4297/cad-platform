"""Postgres advisory locks serialize recovery for each single-consumer stage."""
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path
from tempfile import TemporaryDirectory
from jobs import BUCKET, connect, index_faces, initialize, store, upload


def process(stage, job, db):
    key = job["id"]
    with TemporaryDirectory() as tmp:
        if stage == "parser":
            src = Path(tmp) / ("source." + job["format"])
            cmd = [sys.executable, "parse.py", str(src)]
        else:
            src = Path(tmp) / "parser.json"
            cmd = [sys.executable, "geometry.py"]
        store.fget_object(BUCKET, key + "/" + src.name, str(src))
        dest = Path(tmp) / (stage + ".json")
        env = {k: os.environ[k] for k in ("HOME", "PATH", "OPENBLAS_NUM_THREADS",
                                          "PYTHONDONTWRITEBYTECODE")}
        with src.open("rb") as data, dest.open("wb") as out:
            subprocess.run(cmd, stdin=data, stdout=out, timeout=180, check=True, env=env)
        upload(key, dest)
        state = "complete" if stage == job["target"] else "geometry"
        with db.transaction():
            if stage == "geometry":
                index_faces(db, key, dest)
            db.execute("UPDATE pipeline.jobs SET state=%s WHERE id=%s", (state, key))
        print(key, stage, "->", state)


def consume(stage):
    initialize()
    db = connect()
    db.execute("SELECT pg_advisory_lock(%s)", (72372 if stage == "parser" else 72373,))
    running = stage + "_running"
    db.execute("UPDATE pipeline.jobs SET state=%s WHERE state=%s", (stage, running))
    while True:
        Path("/tmp/heartbeat").touch()
        job = db.execute("""UPDATE pipeline.jobs SET state=%s WHERE id=(
            SELECT id FROM pipeline.jobs WHERE state=%s
            ORDER BY created,id FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING *""",
            (running, stage)).fetchone()
        if not job:
            time.sleep(.4)
            continue
        try:
            process(stage, job, db)
        except Exception:
            traceback.print_exc()
            db.execute("UPDATE pipeline.jobs SET state='failed', error=%s WHERE id=%s",
                       (stage + " failed", job["id"]))


if __name__ == "__main__":
    if sys.argv[1] == "health":
        sys.exit(time.time() - Path("/tmp/heartbeat").stat().st_mtime > 200)
    consume(sys.argv[1])

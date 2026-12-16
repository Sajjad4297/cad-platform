"""Import from the original read-only volume before enabling new workers."""
import hashlib
import sqlite3
from pathlib import Path
from jobs import BUCKET, connect, initialize, index_faces, store, upload

initialize()
legacy = sqlite3.connect("file:/legacy/jobs.sqlite?mode=ro", uri=True)
legacy.row_factory = sqlite3.Row
files = 0
with connect() as db, db.transaction():
    for row in legacy.execute("SELECT * FROM jobs"):
        key = row["id"]
        root = Path("/legacy") / key
        src = root / ("source." + row["format"])
        state = row["state"].removesuffix("_running")
        if state == "complete":
            assert (root / (row["target"] + ".json")).exists()
        db.execute("""INSERT INTO pipeline.jobs
            (id, filename, format, target, state, created, error, bytes)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(id) DO UPDATE SET state=excluded.state,error=excluded.error""",
            (key, "Drawing " + key[:6] + "." + row["format"], row["format"],
             row["target"], state, row["created"], row["error"], src.stat().st_size))
        for path in [src, *root.glob("*.json")]:
            upload(key, path)
            obj = store.get_object(BUCKET, key + "/" + path.name)
            try:
                digest = hashlib.sha256()
                for chunk in obj.stream(65536):
                    digest.update(chunk)
                with path.open("rb") as f:
                    if hashlib.file_digest(f, "sha256").digest() != digest.digest():
                        raise ValueError("Checksum mismatch")
            finally:
                obj.close()
                obj.release_conn()
            files += 1
            if path.name == "geometry.json":
                index_faces(db, key, path)
    print(files, "files verified")
    print(db.execute("SELECT state,count(*) FROM pipeline.jobs GROUP BY state").fetchall())
    print(db.execute("SELECT count(*),sum(ST_Area(boundary)) FROM geometry.faces").fetchone())

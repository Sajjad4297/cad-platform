"""Local drawing API."""
import json
from estimate import estimate
from regions import recognition
import re
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote
from jobs import LIMIT, BUCKET, connect, initialize, store, upload


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def send(self, code, kind, size):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def reply(self, code, **payload):
        body = json.dumps(payload, default=str).encode()
        self.send(code, "application/json", len(body))
        self.wfile.write(body)

    def do_POST(self):
        route = re.fullmatch(r"/jobs/([a-f0-9]{32})/(estimate|recognition)", self.path)
        if route:
            if self.headers.get_content_type() != "application/json":
                return self.reply(415, error="expected JSON")
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 < n <= 1048576:
                    raise ValueError("invalid size")
                update = json.loads(self.rfile.read(n))
                if not isinstance(update, dict):
                    raise ValueError("expected object")
                code, result = estimate(route[1], update) if route[2]=="estimate" else recognition(route[1],route[2],update)
                return self.reply(code, **result)
            except ValueError as exc:
                return self.reply(400, error=str(exc))
        match = re.fullmatch(r"/jobs/(dwg|dxf)/(parser|geometry)", self.path)
        if not match:
            return self.reply(404, error="Unknown format or target")
        if self.headers.get_content_type() != "application/octet-stream":
            return self.reply(415, error="Expected application/octet-stream")
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            size = 0
        if not 0 < size <= LIMIT:
            return self.reply(413, error="Choose a file between 1 byte and 64 MiB")
        fmt, target = match.groups()
        key = uuid.uuid4().hex
        name = unquote(self.headers.get("X-Filename","")).replace(chr(0),"")[:255]
        with TemporaryDirectory() as tmp:
            src = Path(tmp) / ("source." + fmt)
            with src.open("wb") as f:
                remaining = size
                while remaining:
                    chunk = self.rfile.read(min(remaining, 1024**2))
                    if not chunk:
                        return self.reply(400, error="Incomplete upload")
                    f.write(chunk)
                    remaining -= len(chunk)
            upload(key, src)
            with connect() as db:
                db.execute("""INSERT INTO pipeline.jobs(id,filename,format,target,state,bytes)
                          VALUES(%s,%s,%s,%s,'parser',%s)""",
                           (key, name or src.name, fmt, target, size))
        self.reply(202, id=key)

    def do_GET(self):
        route = re.fullmatch(r"/jobs/([a-f0-9]{32})/(estimate|recognition|levels|elements|graph)", self.path)
        if route:
            code, result = estimate(route[1]) if route[2]=="estimate" else recognition(route[1],route[2])
            return self.reply(code, **result)
        with connect() as db:
            if self.path == "/health":
                db.execute("SELECT 1")
                ok = store.bucket_exists(BUCKET)
                return self.reply(200 if ok else 503, status="ok" if ok else "unavailable")
            if self.path == "/jobs":
                return self.reply(200, jobs=db.execute(
                    "SELECT * FROM pipeline.jobs ORDER BY created DESC,id DESC LIMIT 100").fetchall())
            match = re.fullmatch(r"/jobs/([a-f0-9]{32})(/result|/parsed)?", self.path)
            if not match:
                return self.reply(404, error="Unknown endpoint")
            key, result = match.groups()
            job = db.execute("SELECT * FROM pipeline.jobs WHERE id=%s", (key,)).fetchone()
        if not job:
            return self.reply(404, error="Unknown job")
        if not result:
            return self.reply(200, **job)
        stage = job["target"]
        if result == "/parsed":
            if job["state"] not in {"geometry", "geometry_running", "complete"} and job["error"] != "geometry failed":
                return self.reply(409, **job)
            stage = "parser"
        elif job["state"] != "complete":
            return self.reply(409, **job)
        obj = store.get_object(BUCKET, key + "/" + stage + ".json")
        try:
            self.send(200, "application/json", obj.headers["Content-Length"])
            for chunk in obj.stream(65536):
                self.wfile.write(chunk)
        finally:
            obj.close()
            obj.release_conn()


if __name__ == "__main__":
    initialize()
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()

"""Score reader web service: one API for every app.

POST /read   multipart field "file" (photo, scan, PDF, MusicXML, MIDI, ABC, kern, MEI, MuseScore*)
             or form field "url" (a link to such a file)
             optional form field "fast=1" skips the extra readings (about 3x faster, no cross-check)
             optional form field "strict=1" = safe mode: also flags every bar where the reader
             was even slightly unsure (about 1 bar in 4 to check; no unflagged error on the
             7,995 test bars). Use it for demos and anything that must be exact.
Returns JSON:
  { ok, musicxml, summary: {bars, sure, doubtful, staves, readers_used, seconds},
    bars: [{staff, bar, number, status: "ok"|"doubtful", reasons: [...]}] }
Apps should show every "doubtful" bar to the user for a quick check; "ok" bars passed the
rhythm check AND the readings agreed.

GET /health  -> {"ok": true}
Run: uvicorn service:app --host 0.0.0.0 --port 8077   (set SCORE_READER_KEY to require an X-Api-Key header)
"""
import os, tempfile, threading, time, urllib.request
from pathlib import Path
from fastapi import FastAPI, File, Form, UploadFile, HTTPException, Header
from fastapi.concurrency import run_in_threadpool

from pipeline import read_score

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Score Reader", version="1.0")
KEY = os.environ.get("SCORE_READER_KEY")
MAX_BYTES = 40 * 1024 * 1024
# web pages that may call the reader from a browser (comma separated; "*" = any)
ORIGINS = [o.strip() for o in os.environ.get("ALLOW_ORIGINS", "https://villaincellist.github.io,http://localhost:8765,http://127.0.0.1:8765").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["GET", "POST"], allow_headers=["X-Api-Key"], max_age=86400)
# keep a free hosting plan free: at most DAILY_PAGES readings a day (0 = no cap); the app then reads on the device
DAILY_PAGES = int(os.environ.get("DAILY_PAGES", "0"))
_count = {"day": "", "n": 0}
_lock = threading.Lock()


def _take_page():
    if not DAILY_PAGES:
        return True
    with _lock:
        d = time.strftime("%Y-%m-%d", time.gmtime())
        if _count["day"] != d:
            _count.update(day=d, n=0)
        if _count["n"] >= DAILY_PAGES:
            return False
        _count["n"] += 1
        return True


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/read")
async def read(file: UploadFile | None = File(None), url: str | None = Form(None), fast: int = Form(0),
               strict: int = Form(0),
               x_api_key: str | None = Header(None)):
    if KEY and x_api_key != KEY:
        raise HTTPException(401, "bad or missing X-Api-Key")
    if not file and not url:
        raise HTTPException(400, "send a file or a url")
    if not _take_page():
        raise HTTPException(429, "daily page limit reached; try again tomorrow")
    with tempfile.TemporaryDirectory() as td:
        if file:
            name = Path(file.filename or "upload.png").name
            data = await file.read()
        else:
            if not url.startswith(("https://", "http://")):
                raise HTTPException(400, "url must be http(s)")
            name = Path(url.split("?")[0]).name or "download"
            with urllib.request.urlopen(url, timeout=30) as r:
                data = r.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "file too large (40 MB max)")
        p = Path(td) / name
        p.write_bytes(data)
        try:
            return await run_in_threadpool(read_score, p, second_reading=not fast, strict=bool(strict))
        except RuntimeError as e:
            raise HTTPException(422, str(e))

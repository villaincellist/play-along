#!/usr/bin/env python3
"""Free score scanner for play-along: POST a photo, scan or PDF of a score to /read and get MusicXML (.mxl) back.
Runs Audiveris (open-source OMR, AGPL) in batch mode. One job at a time; CORS open so the web page can call it."""
import http.server, os, shutil, subprocess, tempfile, threading, glob, json, time

AUDIVERIS = os.environ.get("AUDIVERIS", "/opt/audiveris/bin/Audiveris")
PORT = int(os.environ.get("PORT", "7860"))
MAX = 25 * 1024 * 1024
LOCK = threading.Lock()
EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/tiff": ".tif", "application/pdf": ".pdf"}

def enlarge(path):
    # small photos read much better enlarged (tested: a blurred 1550 px page went from 1 to 6 of 6 bars right)
    try:
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(path)).convert("L"); big = max(im.size)
        if big >= 2600: return path
        f = min(2.5, 2600 / big); im = im.resize((round(im.width * f), round(im.height * f)), Image.LANCZOS)
        p2 = path.rsplit(".", 1)[0] + "_big.png"; im.save(p2); return p2
    except Exception:
        return path

class H(http.server.BaseHTTPRequestHandler):
    def cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Expose-Headers", "X-Pages, X-Seconds")
    def reply(self, code, body, ctype="application/json", extra=None):
        self.send_response(code); self.cors(); self.send_header("Content-Type", ctype)
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_OPTIONS(self): self.reply(204, b"")
    def do_GET(self): self.reply(200, json.dumps({"ok": True, "busy": LOCK.locked()}).encode())
    def do_POST(self):
        if self.path.split("?")[0] != "/read": return self.reply(404, b'{"error":"not found"}')
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > MAX: return self.reply(413, b'{"error":"file too big or empty"}')
        data = self.rfile.read(n)
        ext = EXT.get((self.headers.get("Content-Type") or "").split(";")[0].strip(), ".jpg")
        if data[:4] == b"%PDF": ext = ".pdf"
        t0 = time.time()
        with LOCK:
            work = tempfile.mkdtemp()
            try:
                src = os.path.join(work, "score" + ext); out = os.path.join(work, "out")
                open(src, "wb").write(data); os.makedirs(out)
                if ext != ".pdf": src = enlarge(src)
                p = subprocess.run([AUDIVERIS, "-batch", "-export", "-output", out, "--", src],
                                   capture_output=True, timeout=240, text=True)
                mxl = sorted(glob.glob(os.path.join(out, "**", "*.mxl"), recursive=True))
                if not mxl:
                    tail = (p.stdout + p.stderr)[-1500:]
                    return self.reply(422, json.dumps({"error": "no music found", "log": tail}).encode())
                # several movements come as score.mvt1.mxl, score.mvt2.mxl...; send the first (whole page for one piece)
                body = open(mxl[0], "rb").read()
                return self.reply(200, body, "application/vnd.recordare.musicxml",
                                  {"X-Pages": str(len(mxl)), "X-Seconds": "%.1f" % (time.time() - t0)})
            except subprocess.TimeoutExpired:
                return self.reply(504, b'{"error":"took too long"}')
            finally:
                shutil.rmtree(work, ignore_errors=True)
    def log_message(self, *a): pass

if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()

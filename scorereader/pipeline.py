"""Score reader pipeline: read a score file or image, check every bar, flag doubtful bars.

read_score(path) -> dict with:
  musicxml: best reading as MusicXML text
  bars: per staff, per bar: {"staff", "bar", "status": "ok"|"doubtful", "reasons": [...]}
  summary: counts
"""
import copy, os, shutil, subprocess, tempfile, time
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np
from music21 import converter, note, chord, stream, meter

ROOT = Path(__file__).resolve().parent.parent
HOMR_PY = os.environ.get("HOMR_PYTHON", str(ROOT / "venv-homr/bin/python"))  # Python that has homr installed
HOMR_CONF = str(Path(__file__).resolve().parent / "homr_conf.py")
AUDIVERIS = os.environ.get("AUDIVERIS_BIN", str(Path.home() / "audiveris/audiveris/app/build/install/app/bin/Audiveris"))

SYMBOLIC = {".musicxml", ".xml", ".mxl", ".mid", ".midi", ".abc", ".krn", ".mei", ".capx", ".mscz", ".mscx", ".gp", ".gpx", ".gp5", ".gp4", ".gp3"}
MUSESCORE_ONLY = {".mscz", ".mscx", ".capx", ".gp", ".gpx", ".gp5", ".gp4", ".gp3"}
IMAGES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".heic"}


# ---------------------------------------------------------------- readers
def _run(cmd, cwd, timeout=900):
    try:
        subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout,
                       env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "OMP_NUM_THREADS": os.environ.get("OMR_THREADS", "4")})
    except subprocess.TimeoutExpired:
        pass


def read_homr(img_path):
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / ("page" + Path(img_path).suffix)
        shutil.copy(img_path, tmp)
        _run([HOMR_PY, HOMR_CONF, str(tmp)], td)
        out = Path(td) / "page.musicxml"
        return out.read_text() if out.exists() else None


def read_audiveris(img_path):
    if not Path(AUDIVERIS).exists():
        return None
    with tempfile.TemporaryDirectory() as td:
        _run([AUDIVERIS, "-batch", "-export", "-output", td, "--", str(img_path)], td, timeout=900)
        for f in list(Path(td).rglob("*.mxl")) + list(Path(td).rglob("*.musicxml")):
            try:
                s = converter.parse(str(f))
                from music21.musicxml.m21ToXml import GeneralObjectExporter
                return GeneralObjectExporter(s).parse().decode()
            except Exception:
                continue
    return None


def _order(pts):
    pts = pts.reshape(4, 2).astype(np.float32)
    s, d = pts.sum(1), np.diff(pts, axis=1).ravel()
    return np.float32([pts[s.argmin()], pts[d.argmin()], pts[s.argmax()], pts[d.argmax()]])


def _quad_from_mask(th, min_frac):
    th = cv2.morphologyEx(th, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    th = cv2.morphologyEx(th, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    cs, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cs:
        return None
    c = max(cs, key=cv2.contourArea)
    if cv2.contourArea(c) < min_frac * th.shape[0] * th.shape[1]:
        return None
    hull = cv2.convexHull(c)
    for eps in (0.02, 0.03, 0.05):
        ap = cv2.approxPolyDP(hull, eps * cv2.arcLength(hull, True), True)
        if len(ap) == 4 and cv2.contourArea(ap) > 0.9 * cv2.contourArea(hull):
            return _order(ap)
    return None


def find_page(img):
    """Corners of the sheet of paper in a colour photo, or None if not clearly visible.
    Paper is told apart from the table by colour (paper is nearly grey/white), which
    keeps working where a shadow darkens part of the page."""
    f = 1000 / max(img.shape[:2])
    sm = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    sm = cv2.GaussianBlur(sm, (7, 7), 0)
    hsv = cv2.cvtColor(sm, cv2.COLOR_BGR2HSV)
    cands = []
    sat = hsv[..., 1]
    if sat.max() - sat.min() > 40:
        _, th = cv2.threshold(sat, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        cands.append(th)
    _, th = cv2.threshold(hsv[..., 2], 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    cands.append(th)
    for th in cands:
        q = _quad_from_mask(th, 0.3)
        if q is not None:
            return q / f
    return None


def enhance(img_path, dst, variant=1):
    """Second-look version of a photo: cut out and flatten the page, even out lighting and
    shadows, remove sensor noise. Gives the reader a genuinely different view of the same
    page, so its mistakes differ from the first reading."""
    color = cv2.imread(str(img_path), cv2.IMREAD_COLOR)
    gray = cv2.cvtColor(color, cv2.COLOR_BGR2GRAY)
    q = find_page(color)
    if q is not None:
        wt = np.linalg.norm(q[1] - q[0]); wb = np.linalg.norm(q[2] - q[3])
        hl = np.linalg.norm(q[3] - q[0]); hr = np.linalg.norm(q[2] - q[1])
        W, H = int(max(wt, wb)), int(max(hl, hr))
        M = cv2.getPerspectiveTransform(q, np.float32([[0, 0], [W, 0], [W, H], [0, H]]))
        gray = cv2.warpPerspective(gray, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    h, w = gray.shape
    f = (2480 if variant == 1 else 1900) / w
    if abs(f - 1) > 0.05:
        gray = cv2.resize(gray, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC if f > 1 else cv2.INTER_AREA)
    gray = cv2.fastNlMeansDenoising(gray, None, h=12, templateWindowSize=7, searchWindowSize=15)
    bg = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)))
    bg = cv2.GaussianBlur(bg, (0, 0), 15)
    flat = cv2.divide(gray, bg, scale=245)
    flat = cv2.normalize(flat, None, 0, 255, cv2.NORM_MINMAX)
    if variant == 2:  # third look: smaller, darker ink (gamma), so symbols merge/split differently
        lut = np.array([255 * (i / 255) ** 1.8 for i in range(256)], np.uint8)
        flat = cv2.LUT(flat, lut)
    cv2.imwrite(str(dst), flat)
    return dst


# ---------------------------------------------------------------- bar analysis
def _q(x):
    return Fraction(x).limit_denominator(24)


def bar_signature(m):
    notes, rests = [], []
    for el in m.recurse().notesAndRests:
        if el.duration.isGrace or el.quarterLength == 0 or el.style.hideObjectOnPrint:
            continue
        off, dur = _q(el.getOffsetInHierarchy(m)), _q(el.quarterLength)
        if isinstance(el, note.Rest):
            if not el.style.hideObjectOnPrint:
                rests.append((off, dur))
        elif isinstance(el, chord.Chord):
            notes += [(off, dur, p.midi) for p in el.pitches]
        else:
            notes.append((off, dur, el.pitch.midi))
    if not notes and len(rests) == 1:
        rests = [("whole-bar rest",)]
    return (tuple(sorted(notes)), tuple(sorted(rests)))


def rhythm_problem(m, ts_len, is_first, is_last):
    """Return a reason string if the bar's rhythm doesn't add up, else None."""
    if ts_len is None:
        return None
    voices = m.voices if m.voices else [m]
    lens = []
    for v in voices:
        tot = sum(_q(el.quarterLength) for el in v.notesAndRests if not el.duration.isGrace)
        if tot > 0:
            lens.append(tot)
    if not lens:
        return "empty bar"
    nr = list(m.recurse().notesAndRests)
    if len(nr) == 1 and isinstance(nr[0], note.Rest):
        return None  # a lone (whole) rest fills the bar in any metre
    full = max(lens)
    if full > ts_len:
        return f"bar too long ({float(full):g} of {float(ts_len):g} beats)"
    if full < ts_len and not (is_first or is_last):
        return f"bar too short ({float(full):g} of {float(ts_len):g} beats)"
    return None


def _bar_len(m):
    voices = m.voices if m.voices else [m]
    return max((sum(_q(el.quarterLength) for el in v.notesAndRests if not el.duration.isGrace) for v in voices), default=0)


def analyse(score):
    """List of staves; each a list of (measure, signature, rhythm_reason)."""
    staves = []
    for p in score.parts:
        ms = list(p.getElementsByClass(stream.Measure))
        ts_len = None
        out = []
        for i, m in enumerate(ms):
            tss = m.getElementsByClass(meter.TimeSignature)
            if tss:
                ts_len = _q(tss[0].barDuration.quarterLength)
            elif ts_len is None:
                ctx = m.getContextByClass(meter.TimeSignature)
                ts_len = _q(ctx.barDuration.quarterLength) if ctx else None
            out.append([m, bar_signature(m), rhythm_problem(m, ts_len, i == 0, i == len(ms) - 1), ts_len])
        # a bar split in two by a repeat sign (or a short bar before a repeat): the two halves together are fine
        for i in range(len(out) - 1):
            a, b = out[i], out[i + 1]
            if a[2] and b[2] and "too short" in a[2] and "too short" in b[2] and a[3] == b[3]:
                if _bar_len(a[0]) + _bar_len(b[0]) == a[3]:
                    a[2] = b[2] = None
        staves.append([tuple(x[:3]) for x in out])
    return staves


def align(a, b):
    """Needleman-Wunsch on bar signatures. Returns list of (i or None, j or None)."""
    n, m = len(a), len(b)
    S = np.zeros((n + 1, m + 1)); S[:, 0] = -np.arange(n + 1); S[0, :] = -np.arange(m + 1)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            S[i, j] = max(S[i - 1, j - 1] + (2 if a[i - 1] == b[j - 1] else 0), S[i - 1, j] - 1, S[i, j - 1] - 1)
    i, j, path = n, m, []
    while i > 0 or j > 0:
        if i > 0 and j > 0 and S[i, j] == S[i - 1, j - 1] + (2 if a[i - 1] == b[j - 1] else 0):
            path.append((i - 1, j - 1)); i -= 1; j -= 1
        elif i > 0 and S[i, j] == S[i - 1, j] - 1:
            path.append((i - 1, None)); i -= 1
        else:
            path.append((None, j - 1)); j -= 1
    return path[::-1]


# ---------------------------------------------------------------- main entry
def _xml(score):
    """MusicXML text of a score, written exactly as read: no re-notation, so an overfull bar is
    never "fixed" by pushing notes into the next bar."""
    from music21.musicxml.m21ToXml import GeneralObjectExporter
    try:
        e = GeneralObjectExporter(score)
        e.makeNotation = False
        return e.parse().decode("utf-8")
    except Exception:
        return GeneralObjectExporter(score).parse().decode("utf-8")


def _parse(xml):
    if not xml:
        return None
    try:
        return converter.parseData(xml, format="musicxml")
    except Exception:
        return None


def read_symbolic(path):
    ext = Path(path).suffix.lower()
    if ext in MUSESCORE_ONLY:
        ms = shutil.which("mscore") or shutil.which("musescore") or shutil.which("mscore4portable") or shutil.which("mscore3")
        if not ms:
            raise RuntimeError(f"{ext} files need MuseScore installed on the server")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out.musicxml"
            _run([ms, "-o", str(out), str(path)], td)
            return out.read_text()
    return _xml(converter.parse(str(path)))


def read_image(path, second_reading=True, use_audiveris=True, strict=False):
    t0 = time.time()
    from concurrent.futures import ThreadPoolExecutor
    with tempfile.TemporaryDirectory() as td:
        jobs = {"A": lambda: read_homr(path)}
        if second_reading:
            e1 = enhance(path, Path(td) / "enhanced.png")
            e2 = enhance(path, Path(td) / "enhanced2.png", variant=2)
            jobs["B"] = lambda: read_homr(e1)
            jobs["C"] = lambda: read_homr(e2)
        if use_audiveris:
            jobs["D"] = lambda: read_audiveris(path)
        with ThreadPoolExecutor(len(jobs)) as ex:  # the readings run side by side
            futs = {k: ex.submit(f) for k, f in jobs.items()}
            texts = {k: f.result() for k, f in futs.items()}
    readings = {k: _parse(t) for k, t in texts.items()}
    conf = {}
    for k, t in texts.items():
        try:
            conf[k] = bar_confidence(t) if t and "conf:" in t else None
        except Exception:
            conf[k] = None
    readings = {k: v for k, v in readings.items() if v is not None and len(v.parts)}
    if not readings:
        return {"ok": False, "error": "no reader could find music on this page"}
    return combine(readings, t0, min_agree=1, conf=conf, conf_t=SAFE_T if strict else None)


SAFE_T = (0.80, 0.9999, 0.9999)  # "safe" mode: no unflagged error on the 7,995 test bars
# minimum model probability for (rhythm, pitch, accidental); the rhythm head tops out near 0.90
CONF_T = tuple(float(x) for x in os.environ.get("SCORE_READER_CONF", "0.80,0.999,0.999").split(","))


def combine(readings, t0=None, min_agree=None, conf=None, conf_t=None):
    """Merge readings. A bar is sure when it adds up, at least `min_agree` other readings
    (default 1) agree on every note and rest, and the reader was at least `conf_t` sure of the
    rhythm, pitch and accidental of every note in it (when confidences are available)."""
    conf = conf or {}
    conf_t = CONF_T if conf_t is None else conf_t
    an = {k: analyse(s) for k, s in readings.items()}
    # primary = the reading whose bars most often add up (ties: A, then B, then C)
    def fails(k):
        return sum(1 for st in an[k] for b in st if b[2])
    # ties (and near-ties) go to the cleaned-up reading B, which is the more accurate one on photos
    pref = {"B": 0, "A": 1, "C": 2}
    order = sorted(readings, key=lambda k: (fails(k) + (0 if k == "B" else 2.5), pref.get(k, 3)))
    pk = order[0]
    primary = readings[pk]
    others = [k for k in order[1:]]
    report = []
    for si, staff in enumerate(an[pk]):
        alts = {}
        for ok in others:
            if len(an[ok]) == len(an[pk]):
                st2 = an[ok][si]
                for i, j in align([b[1] for b in staff], [b[1] for b in st2]):
                    if i is not None:
                        alts.setdefault(i, {})[ok] = st2[j] if j is not None else None
        for i, (m, sig, rr) in enumerate(staff):
            reasons, replaced = [], None
            agree = [ok for ok, b in alts.get(i, {}).items() if b is not None and b[1] == sig]
            disagree = [ok for ok in others if ok not in agree]
            if rr:
                # try to repair from another reading whose same bar does add up
                for ok, b in alts.get(i, {}).items():
                    if b is not None and b[2] is None:
                        new = copy.deepcopy(b[0]); new.number = m.number
                        primary.parts[si].replace(m, new)
                        replaced = ok
                        break
                reasons.append(rr + (f"; replaced with second reading" if replaced else ""))
            need = min_agree or int(os.environ.get("SCORE_READER_MIN_AGREE", "1"))
            if others and len(agree) < min(need, len(others)) and not replaced:
                reasons.append("readings disagree")
            pc = conf.get(pk)
            if pc is not None and len(pc) == len(an[pk]) and not replaced:
                c = pc[si].get(i)
                low = [k for k in range(3) if c is not None and c[k] < conf_t[k]]
                if low:
                    what = " and ".join(["a rhythm", "a pitch", "a sharp/flat/natural"][k] for k in low)
                    reasons.append(f"reader unsure of {what}")
            status = "ok" if not reasons else "doubtful"
            report.append({"staff": si + 1, "bar": i + 1, "number": str(m.number), "status": status,
                           "reasons": reasons, "agree": len(agree) + 1, "readings": 1 + len(others)})
    n = len(report)
    d = sum(1 for r in report if r["status"] != "ok")
    out = {"ok": True, "musicxml": _xml(primary), "bars": report,
           "summary": {"staves": len(an[pk]), "bars": n, "doubtful": d, "sure": n - d,
                       "readers_used": sorted(readings)}}
    if t0:
        out["summary"]["seconds"] = round(time.time() - t0, 1)
    return out


def read_score(path, **kw):
    ext = Path(path).suffix.lower()
    if ext in SYMBOLIC:
        xml = read_symbolic(path)
        s = _parse(xml)
        res = combine({"file": s})
        res["summary"]["source"] = "file (exact, no image reading)"
        return res
    if ext == ".pdf":
        with tempfile.TemporaryDirectory() as td:
            subprocess.run(["pdftoppm", "-r", "300", "-png", str(path), f"{td}/p"], check=True)
            pages = sorted(Path(td).glob("p*.png"))
            results = [read_image(p, **kw) for p in pages]
            return {"ok": all(r.get("ok") for r in results), "pages": results}
    return read_image(path, **kw)


if __name__ == "__main__":
    import sys, json
    r = read_score(sys.argv[1])
    xml = r.pop("musicxml", None)
    if xml and len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(xml)
    print(json.dumps(r["summary"] if "summary" in r else r, indent=1))


def bar_confidence(xml_text):
    """Per part, per measure: lowest model confidence (rhythm, pitch, accidental) of its notes,
    read from the <!-- conf: r p l --> comments that homr_conf.py writes."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml_text, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    out = []
    for part in root.iter("part"):
        # one entry per staff: homr writes grand staffs as one part with <staff> numbers
        staves = {}
        for mi, meas in enumerate(part.iter("measure")):
            for n in meas.iter("note"):
                st = n.findtext("staff") or "1"
                d = staves.setdefault(st, {})
                for c in n:
                    if c.tag is ET.Comment and c.text.strip().startswith("conf:"):
                        vals = tuple(float(x) for x in c.text.split()[1:4])
                        prev = d.get(mi, (1.0, 1.0, 1.0))
                        d[mi] = tuple(min(a, b) for a, b in zip(prev, vals))
        for st in sorted(staves):
            out.append(staves[st])
    return out

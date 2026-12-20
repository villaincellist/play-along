"""Build a test set of known-answer score images from free (public-domain) scores.

Each item: gt.musicxml (the answer key) + clean.png (rendered page) + photo_<level>.jpg
(degraded "phone photo" versions). Sources: the music21 corpus (public-domain works,
freely licensed encodings).
"""
import json, random, sys, copy, io
from pathlib import Path
import verovio, cairosvg
from music21 import corpus, converter, stream, metadata

sys.path.insert(0, str(Path(__file__).parent))
from degrade import degrade, LEVELS

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "testset")
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 7
rng = random.Random(SEED)


def core(name_part, fname=None):
    ps = [p for p in corpus.getCorePaths() if name_part in str(p)]
    if fname:
        ps = [p for p in ps if p.name == fname]
    return ps


def render(xml_text, page_w=2100, page_h=2970):
    tk = verovio.toolkit()
    tk.setOptions({"pageWidth": page_w, "pageHeight": page_h, "scale": rng.choice([40, 45, 50]),
                   "pageMarginLeft": 100, "pageMarginRight": 100,
                   "pageMarginTop": 120, "pageMarginBottom": 120,
                   "header": "auto", "footer": "none", "breaks": "auto",
                   "adjustPageHeight": False, "font": rng.choice(["Leipzig", "Bravura", "Leland", "Petaluma"]) })
    if not tk.loadData(xml_text):
        return None, 0
    n = tk.getPageCount()
    svg = tk.renderToSVG(1)
    return svg, n


def excerpt(score, part_idx, start, n):
    s = stream.Score()
    s.metadata = metadata.Metadata()
    s.metadata.title = score.metadata.title if score.metadata and score.metadata.title else ""
    for i in part_idx:
        p = score.parts[i].measures(start, start + n - 1)
        s.insert(0, p)
    return s


def to_xml(s):
    from music21.musicxml.m21ToXml import GeneralObjectExporter
    return GeneralObjectExporter(s).parse().decode("utf-8")


def fit_page(score, part_idx, start, n_max, n_min=4):
    n = n_max
    while n >= n_min:
        s = excerpt(score, part_idx, start, n)
        xml = to_xml(s)
        svg, pages = render(xml)
        if svg and pages == 1:
            return xml, svg, n
        n = int(n * 0.85)
    return None, None, 0


def items():
    """Yield (id, kind, score, part_idx, start, n_max)."""
    out = []
    # single-staff instrumental parts from string quartets
    for name in ["haydn", "beethoven", "schumann_robert/opus41", "mozart"]:
        for p in core(name.split("/")[0]):
            if p.suffix != ".mxl" or (len(name.split("/")) > 1 and name.split("/")[1] not in str(p)):
                continue
            out.append(("q", p))
    # chorales: soprano part and full score
    chor = [p for p in core("bach") if p.suffix in (".mxl", ".xml")]
    rng.shuffle(chor)
    for p in chor[:14]:
        out.append(("chorale", p))
    # piano / voice+piano
    for nm, fn in [("joplin", None), ("k545", None), ("cpebach", None), ("beach", None),
                   ("schubert", None), ("schumann_robert", "dichterliebe_no2.xml"),
                   ("liliuokalani", None), ("johnson_j_r", None), ("leadSheet", None),
                   ("weber", "concertino_clarinet.mxl"), ("corelli", None)]:
        for p in core(nm, fn):
            out.append(("piano", p))
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []
    srcs = items()
    rng.shuffle(srcs)
    count = {"mono": 0, "piano": 0, "multi": 0}
    target = {"mono": 30, "piano": 18, "multi": 8}
    for kind, path in srcs:
        try:
            sc = converter.parse(str(path))
        except Exception as e:
            print("skip", path, e); continue
        if not hasattr(sc, "parts") or len(sc.parts) == 0:
            continue
        nmeas = len(sc.parts[0].getElementsByClass("Measure"))
        if nmeas < 6:
            continue
        jobs = []
        if kind == "q":
            for pi in rng.sample(range(len(sc.parts)), min(2, len(sc.parts))):
                jobs.append(("mono", [pi], 64))
        elif kind == "chorale":
            jobs.append(("mono", [0], 40))
            jobs.append(("multi", list(range(len(sc.parts))), 20))
        else:
            jobs.append(("piano", list(range(len(sc.parts))), 36))
        for cat, pidx, nmax in jobs:
            if count[cat] >= target[cat]:
                continue
            start = rng.randint(1, max(1, nmeas - nmax)) if rng.random() < 0.6 else 1
            try:
                xml, svg, n = fit_page(sc, pidx, start, nmax)
            except Exception as e:
                print("fail", path, e); continue
            if not xml:
                continue
            iid = f"{cat}_{count[cat]:03d}"
            d = OUT / iid
            d.mkdir(exist_ok=True)
            (d / "gt.musicxml").write_text(xml)
            cairosvg.svg2png(bytestring=svg.encode(), write_to=str(d / "clean.png"),
                             output_width=2480, background_color="white")
            for lvl in LEVELS:
                degrade(str(d / "clean.png"), str(d / f"photo_{lvl}.jpg"), lvl,
                        seed=rng.randint(0, 10**6))
            manifest.append({"id": iid, "kind": cat, "source": str(path).split("corpus/")[-1],
                             "parts": pidx, "start": start, "bars": n})
            count[cat] += 1
            print(iid, path.name, start, n, flush=True)
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(count)


if __name__ == "__main__":
    main()

"""Run one OMR engine over the test set. Usage: run_reader.py <engine> <testset> <outdir> [levels] [jobs] [ids]"""
import json, subprocess, sys, time, shutil, os, tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parent.parent
ENGINES = {
    "homr": lambda img, out: [str(ROOT / "venv-homr/bin/homr"), str(img)],
    "homr_enh": lambda img, out: [str(ROOT / "venv-homr/bin/homr"), str(img)],
    "homr_enh2": lambda img, out: [str(ROOT / "venv-homr/bin/homr"), str(img)],
    "homrc_enh": lambda img, out: [str(ROOT / "venv-homr/bin/python"), str(ROOT / "scorereader/homr_conf.py"), str(img)],
    "homrc": lambda img, out: [str(ROOT / "venv-homr/bin/python"), str(ROOT / "scorereader/homr_conf.py"), str(img)],
    "oemer": lambda img, out: [str(ROOT / "venv-oemer/bin/oemer"), str(img), "-o", str(out.parent)],
}


def run_one(engine, img, dst):
    if dst.exists():
        return
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / ("in" + img.suffix)
        shutil.copy(img, tmp)
        if engine in ("homr_enh", "homr_enh2", "homrc_enh"):
            sys.path.insert(0, str(Path(__file__).parent))
            from pipeline import enhance
            tmp = enhance(tmp, Path(td) / "in.png", variant=2 if engine == "homr_enh2" else 1)
        out = Path(td) / "in.musicxml"
        t = time.time()
        try:
            subprocess.run(ENGINES[engine](tmp, out), cwd=td, capture_output=True, timeout=1800,
                           env={**os.environ, "OMP_NUM_THREADS": "2"})
        except subprocess.TimeoutExpired:
            pass
        dt = time.time() - t
        cands = list(Path(td).glob("*.musicxml")) + list(Path(td).glob("*.mxl"))
        if cands:
            shutil.copy(cands[0], dst)
        (dst.with_suffix(".time")).write_text(f"{dt:.1f}")
        print(engine, dst.name, f"{dt:.0f}s", "ok" if cands else "FAIL", flush=True)


def main():
    engine, ts, outdir = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    levels = sys.argv[4].split(",") if len(sys.argv) > 4 else ["clean", "scan", "photo", "hard"]
    jobs = int(sys.argv[5]) if len(sys.argv) > 5 else 2
    only = set(sys.argv[6].split(",")) if len(sys.argv) > 6 and sys.argv[6] else None
    outdir.mkdir(parents=True, exist_ok=True)
    man = json.loads((ts / "manifest.json").read_text())
    tasks = []
    for lvl in levels:  # level-major so partial runs still cover every item
        for it in man:
            if only and it["id"] not in only:
                continue
            img = ts / it["id"] / ("clean.png" if lvl == "clean" else f"photo_{lvl}.jpg")
            tasks.append((img, outdir / f"{it['id']}__{lvl}.musicxml"))
    with ThreadPoolExecutor(jobs) as ex:
        list(ex.map(lambda a: run_one(engine, *a), tasks))


if __name__ == "__main__":
    main()

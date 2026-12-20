"""Score all reader outputs against the answer keys. Usage: bench.py <testset> <resultsdir> [engine...]"""
import json, sys
from collections import defaultdict
from pathlib import Path
from evaluate import compare

ts, rd = Path(sys.argv[1]), Path(sys.argv[2])
engines = sys.argv[3:] or sorted(p.name for p in rd.iterdir() if p.is_dir())
man = {m["id"]: m for m in json.loads((ts / "manifest.json").read_text())}
rows = []
for eng in engines:
    for f in sorted((rd / eng).glob("*.time")):
        iid, lvl = f.stem.split("__")
        pred = f.with_suffix(".musicxml")
        r = compare(ts / iid / "gt.musicxml", pred) if pred.exists() else compare(ts / iid / "gt.musicxml", "/nonexistent")
        r.update(engine=eng, id=iid, level=lvl, kind=man[iid]["kind"], seconds=float(f.read_text()))
        rows.append(r)
(rd / "scores.json").write_text(json.dumps(rows, indent=0, default=str))
agg = defaultdict(lambda: [0, 0, 0, 0, 0])
for r in rows:
    for key in [(r["engine"], r["level"], "all"), (r["engine"], r["level"], r["kind"])]:
        a = agg[key]; a[0] += r["bars"]; a[1] += r["full"]; a[2] += r["pitch"]; a[3] += r["rhythm"]; a[4] += 1
print(f"{'engine':8} {'level':6} {'kind':6} {'pages':>5} {'bars':>5} {'exact%':>7} {'pitch%':>7} {'rhythm%':>7}")
for k in sorted(agg):
    b, fu, pi, rh, n = agg[k]
    print(f"{k[0]:8} {k[1]:6} {k[2]:6} {n:5d} {b:5d} {100*fu/b:7.1f} {100*pi/b:7.1f} {100*rh/b:7.1f}")

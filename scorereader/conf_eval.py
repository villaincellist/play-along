"""Tune and check the "reader unsure" flag.

Readings: A = homr, B = homrc_enh (cleaned photo, with confidences), C = homr_enh2.
Pages are split in two halves (alternate pages): the threshold is chosen on the TUNE half and
the numbers are reported on the CHECK half, so the result is not fitted to the pages it is
measured on. Usage: conf_eval.py <testset> <results>
"""
import json, sys
from collections import defaultdict
from pathlib import Path
from music21 import converter
from evaluate import staff_measures
import pipeline, os
DEBUG = os.environ.get("DEBUG")

ts, rd = Path(sys.argv[1] if len(sys.argv) > 1 else "../testset"), Path(sys.argv[2] if len(sys.argv) > 2 else "../results")
man = json.loads((ts / "manifest.json").read_text())
half = {m["id"]: ("tune" if i % 2 == 0 else "check") for i, m in enumerate(sorted(man, key=lambda m: m["id"]))}


def matched_pred(a, b):
    n, m = len(a), len(b)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            dp[i][j] = dp[i + 1][j + 1] + 1 if a[i] == b[j] else max(dp[i + 1][j], dp[i][j + 1])
    i = j = 0; hit = set()
    while i < n and j < m:
        if a[i] == b[j]:
            hit.add(j); i += 1; j += 1
        elif dp[i + 1][j] >= dp[i][j + 1]:
            i += 1
        else:
            j += 1
    return hit


cache = []
for m in man:
    for lvl in ["scan", "photo", "hard"]:
        f = {k: rd / d / f"{m['id']}__{lvl}.musicxml" for k, d in [("A", "homr"), ("B", "homrc_enh"), ("C", "homr_enh2")]}
        if not (rd / "homrc_enh" / f"{m['id']}__{lvl}.time").exists():
            continue
        texts = {k: (p.read_text() if p.exists() else None) for k, p in f.items()}
        cache.append((m["id"], lvl, texts))


def run(T, min_agree=1, sel=None):
    agg = defaultdict(lambda: defaultdict(int))
    for iid, lvl, texts in cache:
        if sel and half[iid] != sel:
            continue
        rs = {k: converter.parseData(t, format="musicxml") for k, t in texts.items() if t}
        rs = {k: v for k, v in rs.items() if len(v.parts)}
        conf = {k: pipeline.bar_confidence(t) for k, t in texts.items() if t and "conf:" in t}
        a = agg[lvl]
        G = [staff_measures(p, True) for p in converter.parse(str(ts / iid / "gt.musicxml")).parts]
        a["pages"] += 1; a["gt_bars"] += sum(len(g) for g in G)
        if not rs:
            continue
        res = pipeline.combine(rs, min_agree=min_agree, conf=conf, conf_t=T)
        P = [staff_measures(p) for p in converter.parseData(res["musicxml"], format="musicxml").parts]
        fl = {(b["staff"] - 1, b["bar"] - 1) for b in res["bars"] if b["status"] != "ok"}
        a["pred"] += sum(len(p) for p in P); a["flagged"] += len(fl)
        if len(G) != len(P):
            a["staffmismatch"] += 1; a["right"] += 0
            a["wrong"] += sum(len(p) for p in P); a["wrong_flagged"] += sum(len(p) for p in P)
            continue
        for g, p, si in zip(G, P, range(len(P))):
            hit = matched_pred([x["full"] for x in g], [x["full"] for x in p])
            a["right"] += len(hit)
            for j in range(len(p)):
                ok, f = j in hit, (si, j) in fl
                a["sure"] += not f; a["sure_wrong"] += (not ok and not f)
                if not ok and not f and DEBUG:
                    fm = lambda x: [(float(y[0]), float(y[1]), y[2]) for y in x[0]] + [str(x[1])] if x else None
                    print("MISS", iid, lvl, "staff", si + 1, "bar", j + 1, "\n   GT", fm(g[j]["full"]) if j < len(g) else None, "\n   PR", fm(p[j]["full"]))
                a["wrong"] += not ok; a["wrong_flagged"] += (f and not ok)
    return agg


def show(title, agg):
    print(title)
    tot = defaultdict(int)
    for lvl in ["scan", "photo", "hard"]:
        a = agg[lvl]
        for k, v in a.items():
            tot[k] += v
        if a["pages"]:
            print(f"  {lvl:6} pages {a['pages']:3d} bars {a['gt_bars']:5d}  exact {100*a['right']/a['gt_bars']:5.1f}%  "
                  f"flagged {100*a['flagged']/max(a['pred'],1):5.1f}%  wrong-but-unflagged {a['sure_wrong']:3d} "
                  f"({100*a['sure_wrong']/max(a['sure'],1):.2f}% of sure bars)  caught {100*a['wrong_flagged']/max(a['wrong'],1):5.1f}%")
    return tot


if __name__ == "__main__":
    mode = sys.argv[3] if len(sys.argv) > 3 else "sweep"
    if mode == "sweep":
        grid = [(0, 0, 0)] + [(r, q, q) for r in (0, 0.7, 0.8, 0.85) for q in (0, 0.99, 0.999, 0.9999) if (r, q) != (0, 0)]
        for T in grid:
            t = show(f"TUNE half, threshold {T}", run(T, sel="tune"))
            print(f"  -> total flagged {t['flagged']} of {t['pred']}, wrong-but-unflagged {t['sure_wrong']}")
    else:
        T = tuple(float(x) for x in mode.split(","))
        for sel in ["check", None]:
            for ma in [1, 2]:
                t = show(f"{sel or 'ALL'} pages, threshold {T}, min_agree {ma}", run(T, ma, sel))
                print(f"  -> total flagged {t['flagged']} of {t['pred']}, wrong-but-unflagged {t['sure_wrong']}")

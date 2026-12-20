"""Measure the full pipeline (reading A + second reading B + rhythm check) on the test set.

Reports per photo level:
  exact%      bars exactly right in the final output
  flagged%    bars marked doubtful (what the user must glance at)
  sure-right% of the bars NOT flagged, how many are exactly right (the trust number)
  caught%     of the wrong bars, how many were flagged
Usage: combo_eval.py <testset> <results> [engineA] [engineB]
"""
import json, sys
from collections import defaultdict
from pathlib import Path
from music21 import converter
from evaluate import staff_measures
import pipeline

ts, rd = Path(sys.argv[1]), Path(sys.argv[2])
EA = sys.argv[3] if len(sys.argv) > 3 else "homr"
EB = sys.argv[4] if len(sys.argv) > 4 else "homr_enh"
man = {m["id"]: m for m in json.loads((ts / "manifest.json").read_text())}


def matched_pred(g, p, key="full"):
    a, b = [x[key] for x in g], [x[key] for x in p]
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


def load(path):
    try:
        return converter.parse(str(path))
    except Exception:
        return None


agg = defaultdict(lambda: defaultdict(int))
details = []
EC = "homr_enh2"
for mode in ["A only", "B only", "A+B", "A+B+C"]:
    for fa in sorted((rd / EA).glob("*.time")):
        iid, lvl = fa.stem.split("__")
        fa = fa.with_suffix(".musicxml")
        if lvl == "clean":
            continue
        fb = rd / EB / fa.name
        fc = rd / EC / fa.name
        if "B" in mode and not fb.with_suffix(".time").exists():
            continue
        if "C" in mode and not fc.with_suffix(".time").exists():
            continue
        readings = {}
        if "A" in mode:
            readings["A"] = load(fa) if fa.exists() else None
        if "B" in mode:
            readings["B"] = load(fb) if fb.exists() else None
        if "C" in mode:
            readings["C"] = load(fc) if fc.exists() else None
        readings = {k: v for k, v in readings.items() if v is not None and len(v.parts)}
        gt = converter.parse(str(ts / iid / "gt.musicxml"))
        G = [staff_measures(p, True) for p in gt.parts]
        nbars = sum(len(s) for s in G)
        k = (mode, lvl)
        agg[k]["pages"] += 1; agg[k]["gt_bars"] += nbars
        if not readings:
            agg[k]["missed"] += nbars; continue
        res = pipeline.combine(readings)
        final = converter.parseData(res["musicxml"], format="musicxml")
        P = [staff_measures(p) for p in final.parts]
        flags = defaultdict(set)
        for b in res["bars"]:
            if b["status"] != "ok":
                flags[b["staff"] - 1].add(b["bar"] - 1)
        pairs = list(zip(range(len(G)), range(len(P)))) if len(G) == len(P) else []
        right = 0; sure = sure_right = flagged = wrong_flagged = wrong = 0
        if pairs:
            for gi, pi in pairs:
                hit = matched_pred(G[gi], P[pi])
                right += len(hit)
                for j in range(len(P[pi])):
                    ok = j in hit; fl = j in flags[pi]
                    flagged += fl; sure += not fl; sure_right += (ok and not fl)
                    wrong += not ok; wrong_flagged += (fl and not ok)
        else:
            # staff count differs: treat the whole page as needing review
            flagged += sum(len(p) for p in P); wrong += sum(len(p) for p in P)
            wrong_flagged += sum(len(p) for p in P)
        for kk, v in dict(right=right, pred_bars=sum(len(p) for p in P), flagged=flagged, sure=sure,
                          sure_right=sure_right, wrong=wrong, wrong_flagged=wrong_flagged).items():
            agg[k][kk] += v
        details.append(dict(mode=mode, id=iid, level=lvl, gt_bars=nbars, right=right, flagged=flagged,
                            sure=sure, sure_right=sure_right))

print(f"{'mode':7} {'level':6} {'pages':>5} {'bars':>5} {'exact%':>7} {'flagged%':>8} {'sure-right%':>11} {'caught%':>8}")
for (mode, lvl), a in sorted(agg.items()):
    pb = max(a["pred_bars"], 1)
    print(f"{mode:7} {lvl:6} {a['pages']:5d} {a['gt_bars']:5d} {100*a['right']/a['gt_bars']:7.1f} {100*a['flagged']/pb:8.1f} "
          f"{100*a['sure_right']/max(a['sure'],1):11.2f} {100*a['wrong_flagged']/max(a['wrong'],1):8.1f}")
(rd / "combo.json").write_text(json.dumps(details, indent=0))

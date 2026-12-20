"""Pick demo pages: photos where the full pipeline reads every bar right AND flags nothing."""
import json, sys
from pathlib import Path
from music21 import converter
from evaluate import staff_measures
import pipeline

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



ts, rd = Path("../testset"), Path("../results")
out = []
for m in json.loads((ts / "manifest.json").read_text()):
    for lvl in ["photo", "hard"]:
        texts = {k: (rd / d / f"{m['id']}__{lvl}.musicxml") for k, d in [("A", "homr"), ("B", "homrc_enh"), ("C", "homr_enh2")]}
        texts = {k: p.read_text() for k, p in texts.items() if p.exists()}
        rs = {k: converter.parseData(t, format="musicxml") for k, t in texts.items()}
        conf = {k: pipeline.bar_confidence(t) for k, t in texts.items() if "conf:" in t}
        G = [staff_measures(p, True) for p in converter.parse(str(ts / m["id"] / "gt.musicxml")).parts]
        row = {"id": m["id"], "level": lvl, "kind": m["kind"], "source": m["source"], "bars": sum(len(g) for g in G)}
        for mode, T in [("standard", None), ("safe", pipeline.SAFE_T)]:
            res = pipeline.combine(dict(rs), conf=conf, conf_t=T)
            P = [staff_measures(p) for p in converter.parseData(res["musicxml"], format="musicxml").parts]
            right = sum(len(matched_pred([x["full"] for x in g], [x["full"] for x in p])) for g, p in zip(G, P)) if len(G) == len(P) else 0
            row[mode] = {"right": right, "flagged": res["summary"]["doubtful"]}
        out.append(row)
        print(row, flush=True)
Path("../demo_candidates.json").write_text(json.dumps(out, indent=1))

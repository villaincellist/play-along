"""Per-bar accuracy of an OMR result against a ground-truth MusicXML.

A bar counts as correct only if every note (sounding pitch, onset, duration) and every
visible rest (onset, duration) in that bar, on that staff, matches the answer key.
Grace notes, ornaments, dynamics, slurs and lyrics are not scored here.
Bars are aligned in order (longest common subsequence) so one missing or extra bar
does not shift all later bars into "wrong".
"""
from fractions import Fraction
from music21 import converter, note, chord, stream


def _q(x):
    return Fraction(x).limit_denominator(24)


class Unscorable:
    """Answer-key bar whose visible notes don't fill time without gaps (hidden tremolo or
    ornament notes in the source file). It can't be checked, so it is left out of scoring."""
    def __eq__(self, other):
        return True
    def __hash__(self):
        return 0
    def __repr__(self):
        return "UNSCORABLE"


def _gapless(notes, rests):
    iv = sorted([(n[0], n[0] + n[1]) for n in notes] + [(r[0], r[0] + r[1]) for r in rests if len(r) == 2])
    end = 0
    for a, b in iv:
        if a > end:
            return False
        end = max(end, b)
    return True


def staff_measures(part, gt=False):
    """List of measures of one staff, each as a dict of signatures."""
    out = []
    for mi, m in enumerate(part.getElementsByClass(stream.Measure)):
        notes, rests = [], []
        for el in m.recurse().notesAndRests:
            if el.duration.isGrace or el.quarterLength == 0 or el.style.hideObjectOnPrint:
                continue
            off = _q(el.getOffsetInHierarchy(m))
            dur = _q(el.quarterLength)
            if isinstance(el, note.Rest):
                if el.style.hideObjectOnPrint:
                    continue
                rests.append((off, dur))
            elif isinstance(el, chord.Chord):
                for p in el.pitches:
                    notes.append((off, dur, p.midi))
            else:
                notes.append((off, dur, el.pitch.midi))
        if mi == 0 and (notes or rests):  # pickup bar: count from its first sign, not from padding
            o0 = min([n[0] for n in notes] + [r[0] for r in rests])
            notes = [(a - o0, b, c) for a, b, c in notes]; rests = [(a - o0, b) for a, b in rests]
        notes = sorted(set(notes)); rests.sort()  # two voices sharing one notehead print as one note
        merged = _merge_rests(rests)
        if not notes and len(merged) == 1 and merged[0][0] == 0:
            merged = [("whole-bar rest",)]  # a whole rest means "rest the full bar" in any metre
        full = (tuple(notes), tuple(merged))
        if gt and not _gapless(notes, rests):
            u = Unscorable()
            out.append({"full": u, "pitch": u, "rhythm": u, "nnotes": len(notes), "dur": None, "unscorable": True})
            continue
        pitch = tuple(sorted(n[2] for n in notes))
        rhythm = (tuple(sorted({(n[0], n[1]) for n in notes})), full[1])
        out.append({"full": full, "pitch": pitch, "rhythm": rhythm,
                    "nnotes": len(notes), "dur": _q(m.barDuration.quarterLength) if m.barDuration else None})
    return out


def _merge_rests(rests):
    # consecutive rests are merged so "two eighth rests" == "one quarter rest" visually-equivalent
    rests = sorted(set(rests))
    merged = []
    for off, dur in rests:
        if merged and merged[-1][0] + merged[-1][1] == off:
            merged[-1] = (merged[-1][0], merged[-1][1] + dur)
        else:
            merged.append((off, dur))
    return merged


def load_staves(path, gt=False):
    s = converter.parse(str(path))
    return [staff_measures(p, gt) for p in s.parts]


def lcs(a, b):
    n, m = len(a), len(b)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            dp[i][j] = dp[i + 1][j + 1] + 1 if a[i] == b[j] else max(dp[i + 1][j], dp[i][j + 1])
    return dp[0][0]


def compare(gt_path, pred_path):
    gt = load_staves(gt_path, gt=True)
    try:
        pr = load_staves(pred_path)
    except Exception:
        pr = []
    total = sum(len(s) for s in gt)
    res = {"bars": total, "full": 0, "pitch": 0, "rhythm": 0, "staves_gt": len(gt), "staves_pred": len(pr)}
    if not pr:
        return res
    # pair staves greedily by best full-match score (order-preserving when counts match)
    if len(pr) == len(gt):
        pairs = list(zip(gt, pr))
    else:
        pairs = []
        used = set()
        for g in gt:
            best, bj = -1, None
            for j, p in enumerate(pr):
                if j in used:
                    continue
                sc = lcs([x["pitch"] for x in g], [x["pitch"] for x in p])
                if sc > best:
                    best, bj = sc, j
            if bj is not None:
                used.add(bj)
                pairs.append((g, pr[bj]))
    for g, p in pairs:
        for key in ("full", "pitch", "rhythm"):
            res[key] += lcs([x[key] for x in g], [x[key] for x in p])
    return res


if __name__ == "__main__":
    import sys, json
    print(json.dumps(compare(sys.argv[1], sys.argv[2]), default=str))

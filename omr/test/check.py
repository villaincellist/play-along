# compare the scanner's MusicXML with the known notes of the test pieces; prints bars that differ
import sys, re, zipfile, io, glob, os
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(__file__)); from pieces import P
KS = {"g \\major": {"F": "#"}, "a \\minor": {}, "bes \\major": {"B": "b", "E": "b"}}
def truth(n):
    p = P[n]; ks = KS[p["key"]]; out = []; last = 1
    for b in p["bars"]:
        notes = []
        for t in b.split():
            L, acc, octs, dur, dot, tie = re.match(r"([a-gr])(is|es|s)?([',]*)(\d+)?(\.)?(~)?$", t).groups()
            if dur: last = 4 / int(dur) * (1.5 if dot else 1)
            d = last
            if L == 'r': notes.append(f"r/{d:g}"); continue
            o = 3 + octs.count("'") - octs.count(",")
            a = {'is': '#', 'es': 'b', 's': 'b'}.get(acc, '') or ks.get(L.upper(), '')
            notes.append(f"{L.upper()}{a}{o}/{d:g}" + ("~" if tie else ""))
        out.append(" ".join(notes))
    return out
def read(path):
    z = zipfile.ZipFile(path); name = [f for f in z.namelist() if f.endswith('.xml') and not f.startswith('META')][0]
    root = ET.fromstring(z.read(name)); part = root.find('part'); bars = []; div = 1
    for m in part.findall('measure'):
        a = m.find('attributes')
        if a is not None and a.find('divisions') is not None: div = int(a.find('divisions').text)
        notes = []
        for n in m.findall('note'):
            if n.find('chord') is not None or n.find('grace') is not None: continue
            v = n.find('voice'); 
            if v is not None and v.text != '1': continue
            d = int(n.find('duration').text) / div if n.find('duration') is not None else 0
            if n.find('rest') is not None: notes.append(f"r/{d:g}"); continue
            p = n.find('pitch'); al = p.find('alter'); al = int(float(al.text)) if al is not None else 0
            tie = any(t.get('type') == 'start' for t in n.findall('tie'))
            notes.append(f"{p.find('step').text}{ {1:'#',-1:'b',2:'##',-2:'bb'}.get(al,'') }{p.find('octave').text}/{d:g}" + ("~" if tie else ""))
        bars.append(" ".join(notes))
    return bars
for f in sorted(glob.glob(sys.argv[1] + '/*.mxl')):
    n = os.path.basename(f).split('_')[0]; t = truth(n)
    try: g = read(f)
    except Exception as e: print(os.path.basename(f), 'unreadable', e); continue
    bad = [i for i in range(max(len(t), len(g))) if (t[i] if i < len(t) else None) != (g[i] if i < len(g) else None)]
    print(f"{os.path.basename(f)}: {len(t) - len([i for i in bad if i < len(t)])} of {len(t)} bars exact ({len(g)} bars read)")
    for i in bad[:8]: print(f"   bar {i+1} want {t[i] if i < len(t) else '-'}\n          got  {g[i] if i < len(g) else '-'}")

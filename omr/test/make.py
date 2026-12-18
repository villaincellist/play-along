import subprocess, json
from pieces import P
for n, p in P.items():
    body = " |\n".join(p["bars"])
    ly = f'''\\version "2.24.0"
\\header {{ tagline = ##f }}
\\paper {{ indent = 0 #(set-paper-size "a4") }}
\\score {{ {{ \\clef {p["clef"]} \\key {p["key"]} \\time {p["time"]} \\cadenzaOff
{body} \\bar "|." }} \\layout {{ }} }}
'''
    open(n + ".ly", "w").write(ly)
    subprocess.run(["lilypond", "-s", "--png", "-dresolution=300", "-o", n, n + ".ly"], check=True)

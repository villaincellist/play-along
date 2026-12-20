# Score reader

Reads sheet music (photo, scan, PDF, MusicXML, MIDI, MuseScore, ABC, kern, MEI) and returns MusicXML plus a verdict for every bar.
The play-along app sends photos here in safe mode (`strict=1`) and marks every doubtful bar red on its check screen.

Uses homr (https://github.com/liebharc/homr), AGPL-3.0 code and CC BY-SA 4.0 weights. This folder is published under the same terms.

- Put it online: paste into Google Cloud Shell
  `curl -fsSL https://raw.githubusercontent.com/villaincellist/play-along/main/scorereader/cloudrun.sh | bash`
- Call it: `curl -F "file=@page.jpg" -F strict=1 https://<host>/read`
- Environment: `ALLOW_ORIGINS` (web pages that may call it), `DAILY_PAGES` (cap per day, 0 = none), `SCORE_READER_KEY` (require X-Api-Key).
- Measured accuracy: see REPORT.md. Never a promise of 100% on photos: check the flagged bars.

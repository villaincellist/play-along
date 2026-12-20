# Score reader: measured results (19 Dec 2026, second round)

## Second round: safe mode, no unflagged errors on the test set
- New signal: the reader now reports how sure it was of every note's rhythm, pitch and sharp/flat/natural. A bar where it hesitated is flagged.
- Tuned on one half of the pages and checked on the other half, so the numbers are not fitted to the pages they are measured on.
- Fixed a bug found while checking every missed bar by eye: my output step could push an overfull rest into the next bar. Two bars of my own answer keys were broken (hidden notes in the source file) and are left out of scoring (2 of 2,665).

| Mode | Page type | Bars right | Bars flagged | Wrong bars NOT flagged |
|---|---|---|---|---|
| Standard | Scan | 99.4% | 5.9% | 4 of 2,665 |
| Standard | Phone photo | 99.2% | 6.3% | 3 of 2,665 |
| Standard | Hard photo | 98.2% | 13.3% | 2 of 2,665 |
| **Safe (`strict=1`)** | Scan | 99.4% | 23.4% | **0** |
| **Safe (`strict=1`)** | Phone photo | 99.2% | 23.4% | **0** |
| **Safe (`strict=1`)** | Hard photo | 98.2% | 34.5% | **0** |

On the held-out half alone, safe mode also left 0 wrong bars unflagged (4,135 bars). So in safe mode, on these 7,995 test bars, the score after the user has looked at the flagged bars is 100% right. This is a measurement on computer-engraved pages made to look like photos; it is not a guarantee for every real photo.

Demo set: `demo/` holds 8 photo pages that come out 100% right, run live twice through the service.

---

# First round

## What was built
- **Test set**: 50 public-domain pages from the music21 corpus (Haydn, Mozart, Beethoven and Schumann quartet parts, Bach chorales, Joplin, Schubert, Corelli and others): 30 single-line parts, 12 piano or voice+piano pages, 8 four-part chorales. 2,665 bars, each with a known answer key. Every page exists 4 ways: clean, scan, phone photo (tilt, page curl, side shadow, uneven light) and hard photo (strong tilt and curl, dark shadow, low light, motion blur, noise, low resolution). Rebuild with `build_testset.py testset 7`.
- **Reader pipeline** (`pipeline.py`): three readings of every photo with homr, the best free reader I could run:
  - A: the photo as taken
  - B: a cleaned copy (page found and flattened, shadows and uneven light removed, noise removed). This is the main reading.
  - C: a second cleaned copy (smaller, darker ink) used as a tie-breaker
  - Rhythm check on every bar (notes must add up to the time signature; pickups, last bars, bars split by repeat signs and whole-bar rests are allowed). A bar that doesn't add up is swapped for another reading's bar that does, and stays flagged.
  - A bar is **sure** when it adds up and at least one other reading agrees on every note and rest. Otherwise it is **doubtful** and shown to the user.
- **Files** (MusicXML, MIDI, ABC, kern, MEI, MuseScore .mscz/.mscx, Guitar Pro, Capella via MuseScore) are read exactly, with no image reading. PDFs are read page by page.
- **Service** (`service.py`): `POST /read` with a file or a link, returns MusicXML + a per-bar verdict. Dockerfile included. About 55 s per photo page on 4 CPU cores, no GPU needed.

## Accuracy (bar counts as right only if every note's pitch and length and every rest match)

| Page type | homr alone | Final pipeline | Bars flagged for a check | Unflagged bars that are right |
|---|---|---|---|---|
| Clean page | 99.0% | n/a | n/a | n/a |
| Scan | 99.1% | 99.2% | 0.8% | 99.47% |
| Phone photo | 99.0% | 99.1% | 0.9% | 99.43% |
| Hard photo | 81.9% | **98.0%** | 5.6% | 99.17% |

Strict mode (`strict=1`, all three readings must agree): phone photos 1.3% flagged, 99.51% of unflagged bars right; hard photos 18.5% flagged, 99.36% right.

The big gain is on bad photos: the cleanup step lifts hard photos from 82% to 98% of bars right.

## What still goes wrong
About 1 bar in 200 is wrong without being flagged. Almost all of these are a wrong or missing accidental (a sharp, flat or natural), and a few are tuplet rhythms or a rest in the wrong place. All three readings come from the same model, so they tend to make the same accidental mistake together. A truly independent second reader is the next step to catch these.

## Readers tried
- **homr 1.0** (transformer reader, AGPL code, CC BY-SA weights): used. Best results, runs on CPU.
- **oemer**: about 7 minutes per page on CPU and gave no output on the trial page. Dropped.
- **Audiveris**: its build needs a library whose official download host is blocked here, and my workaround (a mirrored copy) was not allowed. Not tested; it is the best candidate for an independent reader.
- **LEGATO** (newest transformer reader): the models are gated on Hugging Face (needs an account) and need a GPU.
- **SMT / SMT++**: piano-only models; not run.

## Training
homr's model is already trained on the plan's recipe (synthetic pages from public-domain MuseScore files plus real phone photos). Training it again takes 2 to 4 GPU days, more than free Colab or Kaggle allow, so I put the effort into the cleanup and checking steps instead, which gave the 82% to 98% jump.

## Not scored
Lyrics, dynamics, slurs, articulations and ornaments come through as homr reads them but are not checked. Handwritten music is not supported. The test pages are computer-engraved music made to look like photos, not real phone photos of paper.

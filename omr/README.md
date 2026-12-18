# Score scanner (free, open source)

A small web service that turns a photo, scan or PDF of printed music into MusicXML, using
[Audiveris](https://github.com/Audiveris/audiveris) (AGPL-3.0). The play-along page sends the
picture to it first and falls back to reading the picture on the device when it is not reachable.

* `POST /read` with the image or PDF as the body: returns `.mxl` (compressed MusicXML), or 422 when no music was found.
* `GET /` answers `{"ok": true}` (used to wake a sleeping server).
* Listens on `$PORT` (default 7860).

Run anywhere Docker runs: `docker build -t omr omr && docker run -p 7860:7860 omr`.
Then open the page once with `#omr=https://<scanner address>` (it is remembered on that device),
or set `OMR0` in `index.html` for everyone.

Test results on engraved pages with known notes (`omr/test`, run by `.github/workflows/omr-test.yml`):
clean pages exact or nearly exact; blurred, tilted, low-resolution photos lose some bars.

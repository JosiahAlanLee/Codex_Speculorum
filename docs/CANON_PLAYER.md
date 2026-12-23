# Offline Canon Player

## Open and control

After a full build, extract the complete `Codex-Speculorum-canon-player` CI artifact and open `index.html` in a current Firefox, Chrome, Edge, or Safari browser. No web server, installation, account, or network connection is needed. Keep `index.html`, `manifest.js`, `player.js`, `player.css`, and `media/` together.

Choose **Liber I** or **Liber II**, then use the native audio controls or **Play**. The seek slider, section buttons, and score-event buttons all seek the same audio element. When focus is outside a control, Space toggles playback and Left/Right Arrow seeks five seconds. The page uses `audio.currentTime` as its only clock; it does not maintain an independent animation timer.

The plate and section follow the score's contiguous section boundaries. **Latest articulated notes** shows the most recent score event for each voice. It is an onset score, not a spectral or amplitude analysis: a sustained note can remain audible after its display clears, and the continuous drone is not represented as another voice. Book II's small performance-time pan changes are not drawn as automation.

## Source of timing

The existing synthesis renderers write a `.score.json` sidecar beside each WAV. The sidecars use the same score rows, tempo constants, articulation conditions, and rounded sample positions as the audio render:

- `books/01_liber_primus/canon/out/canon_cancrizans_bhairav_koopman.score.json`
- `books/02_liber_secundus/canon/out/canon_polymetricus_sine_periodo.score.json`

`canon-player.json` connects those sidecars and WAVs to the native SVG plates. The player therefore follows the realized audio rather than a separately maintained approximate timeline.

## Validation and deterministic output

`python3 scripts/build_canon_player.py` checks:

- repository-relative paths, unique IDs, finite times, ordered events, known voices, and contiguous sections covering the full score;
- WAV channel count, sample rate, integer PCM width, and duration against the sidecar (within one sample);
- SVG parsing and rejection of scripts, foreign objects, external references, and external style imports;
- availability of every referenced input before replacing the generated output.

The builder copies only the declared WAV and SVG assets, writes `manifest.json` and the file://-compatible `manifest.js`, and generates `SHA256SUMS.txt` for every packaged file except the checksum list itself. Rebuilding with unchanged inputs produces identical bytes and removes stale generated files. The Content Security Policy disables network connections and allows only local scripts, styles, images, and media.

Run the focused tests with:

```sh
python3 -m unittest discover -s canon_player/tests -p 'test_*.py' -v
```

The Python tests use synthetic WAV/SVG fixtures and do not require NumPy, ReportLab, or Pillow. If Node.js is available, additional checks execute the browser-independent timing, duplicate-onset, formatting, and event-description functions and validate JavaScript syntax. A full `python3 scripts/build.py` additionally renders the real canons and validates their sidecars against the real WAVs.

Browser audio decoding and interactive playback still require a manual browser check; the unit tests do not claim to cover every browser's file:// media implementation.

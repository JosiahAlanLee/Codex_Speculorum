# Codex Speculorum

*Liber Canonum — Of Symmetry, Logic, Canon & Remainder*

Volume II of the Codex series uses the 7 × 10 in setting, native procedural plates, and Right of Reply register of [Codex Intervallorum](https://github.com/JosiahAlanLee/Codex-Intervallorum). The current draft contains the prologue, Books I–V, and the closing *Quaestio* and *Nota Clausa*.

## Read the current draft

Download it from the [latest release](https://github.com/JosiahAlanLee/Codex_Speculorum/releases/latest):

- [Illustrated edition](https://github.com/JosiahAlanLee/Codex_Speculorum/releases/latest/download/Codex_Speculorum_illustrated.pdf): the vellum-finished PDF.
- [Reading edition](https://github.com/JosiahAlanLee/Codex_Speculorum/releases/latest/download/Codex_Speculorum_reading.pdf): the same book on plain paper, a smaller PDF.
- [Offline canon player](https://github.com/JosiahAlanLee/Codex_Speculorum/releases/latest/download/Codex_Speculorum_canon_player.zip): unzip it all, then open `index.html` in a modern browser; keep `media/` beside it.

Each [Build Codex Speculorum run](https://github.com/JosiahAlanLee/Codex_Speculorum/actions/workflows/build.yml) also keeps the newest build of these, with binding logs, for signed-in GitHub users, plus:

- **Codex-Speculorum-components** contains the individual book proofs, plotter SVGs, washes, and the 48 kHz WAVs and Pure Data patches for the canons in Books I–II.

## Manuscript and source

| Place | Text | Source |
| --- | --- | --- |
| Prologue | De Officio Mensuratoris | [Manuscript](books/00_prologus/manuscript/prologus.md) |
| I | Speculum Cancrizans | [Manuscript](books/01_liber_primus/manuscript/reading-edition.md) · [Plates I–V](books/01_liber_primus/plates/tabulae.py) · [Canon](books/01_liber_primus/canon/play_koopman_canon.py) |
| II | Bibliotheca Sine Periodo | [Manuscript](books/02_liber_secundus/manuscript/reading-edition.md) · [Plate VI](books/02_liber_secundus/plates/tabulae.py) · [Canon](books/02_liber_secundus/canon/play_skew_vault_canon.py) |
| III | Cista Resonantiae | [Manuscript](books/03_liber_tertius/manuscript/reading-edition.md) · [Plate VII](books/03_liber_tertius/plates/tabulae.py) |
| IV | Testis Unicus | [Manuscript](books/04_liber_quartus/manuscript/reading-edition.md) · [Plate VIII](books/04_liber_quartus/plates/tabulae.py) |
| V | Mathematica Sine Auctore | [Manuscript](books/05_liber_quintus/manuscript/reading-edition.md) · [Plate IX](books/05_liber_quintus/plates/tabulae.py) |
| Closing gathering | Quaestio & Nota Clausa | [Quaestio](books/07_clausa/manuscript/quaestio.md) · [Regula](books/07_clausa/clausa/REGULA.md) · [Tabula](books/07_clausa/clausa/TABULA.md) |

The [volume manifest](volume.json) sets the binding order. The [bibliography](bibliography-records.json) supplies the shared backmatter, and [SOURCES.json](SOURCES.json) records the imported code and typefaces. See [AGENTS.md](AGENTS.md) for the Right of Reply and its [objections register](docs/objections/register.md).

## Build

Use Python 3.12 or later.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/build.py
```

The build runs the project checks and unit tests, generates the components, and binds and validates both editions. See the [build instructions](docs/BUILD.md) for output paths and vellum profiles and the [typeface inventory](common/fonts/README.md) for font sources and notices.

## Offline canon player

`python3 scripts/build_canon_player.py` validates the two renderer-generated score sidecars against their WAVs, copies the real canon plates, and writes `binding/out/canon-player/`. The page uses no network requests, external libraries, or server: its manifest is embedded in `manifest.js` so it also works over `file://`. Audio `currentTime` is the sole synchronization clock for section plates, latest notated voice onsets, the seek slider, and clickable score events.

The voice display describes score articulations, not a real-time amplitude analysis; sustained envelopes and the drone are not separate displayed voices. `SHA256SUMS.txt` covers the packaged files. See [the player guide](docs/CANON_PLAYER.md) for controls, validation, and rebuilding.

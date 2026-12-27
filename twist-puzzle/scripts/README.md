# Helper scripts

One-off tools used while building the app and preparing the 12.3 cm print. The app doesn't need them, the tests don't
run them, and they aren't in the Space or the desktop downloads. Many are experiments, kept as they were used, so expect
short names and fixed settings.

Run them from `twist-puzzle/`:

```sh
.venv/bin/python scripts/print/make7.py test
node scripts/browser/hero4.mjs OUTPUT_FOLDER
```

Results go to `print-files/work/`, which git ignores. Set `TWIST_WORK` to use another folder. `workdir.py` and
`workdir.mjs` handle this and let the scripts find each other.

The source pictures aren't in the repo. `pictures/`, and the parts of `print/` that build on it, expect them at
`illip-puzzle-results/pairs/pair-14-a.png` and `pair-14-b.png`, next to `twist-puzzle/`.

## `pictures/`: colors and lines

| Script | What it does |
| --- | --- |
| `sweep.py`, `robust.py`, `render.py`, `build.py` | Score 550 sets of two to four filaments, repeat the scores with shifted colors, draw them, and fill `page.html` |
| `merge.py`, `layers.py`, `smart.py`, `final.py`, `final2.py`, `build2.py` | Merge small color patches, plan filament changes, compare thresholds, and fill `page2.html` |
| `ink.py`, `sim.py`, `tune.py`, `tune2.py`, `fin.py`, `edge.py`, `make3.py` | Find the drawn lines in picture B, redraw them, and score the settings |
| `solfin.py`, `sl1.py` to `sl3.py`, `lost.py`, `lost2.py`, `make4.py`, `build4.py` | The same for picture A, and the comparison page |
| `blob.py`, `short.py`, `look1.py`, `look2.py`, `find.py`, `p4.mjs` | Quick looks and checks |

## `print/`: print files

| Script | What it does |
| --- | --- |
| `make6.py`, `finish6.py`, `chk6a.py`, `chk6b.py`, `path6.py` | Build and check the v6 files. `make6.py` also saves the ridge colors that v7 uses |
| `mk.py 1.3 1.75` | Build the tiles with thin grey and white skins over a chocolate core |
| `make7.py tiles`, `test`, `3.08` or `3.28` | Build and slice the Bambu P1S files |
| `chk7.py CASE`, `span.py CASE`, `chk7s.py` | Check colors, pin holes, unsupported stretches and shapes |
| `reopen7.py NAME FILE` | Slice a finished project again and report time, weight and waste |
| `b7.py`, `bprof.py` | Shared code: Bambu projects, profiles, slicing and filament use |
| `b7a.py` to `b7h.py`, `gf.py`, `bs.py` | The waste, support and infill experiments |
| `lay.py`, `fl.py`, `sec.py` | Draw layers, list the purge per layer, draw cross-sections |
| `sizes.py`, `small.py`, `small13.py`, `size.py`, `size2.py`, `check.py`, `check13.py`, `edges.py`, `edges13.py`, `v4.py` | Earlier sizes, v4 and v5 |
| `audit/` | A second set of checks on the G-code. Run `gcparse.py CASE` first |
| `cura/` | Slice with Cura's engine for `path6.py` |

The first v7 build is `make6.py`, then `mk.py 1.3 1.75`, then `make7.py`. Slicing needs Bambu Studio in
`~/Applications`; `cura/` needs UltiMaker Cura.

## `render/`: realistic preview

`build.py plate.gcode` turns sliced G-code into path-traced pictures of the assembled puzzle and a page to show them.
It needs its own environment with `mitsuba`, `numpy`, `scipy` and `pillow`, and a Mac with Metal. It also reads
`design-a.png`, `design-b.png` and `hinges.json` from the work folder's `render/`.

## `browser/`: website and phone checks

These drive Chrome through `web/tests/chrome.js`, mostly against a local server on the port written in each script.
`create/` and `play/` cover those two pages, `tap/` is touch input, and `webkit/` runs the app in a phone-sized Safari
engine window (`swiftc main.swift -o run`).

## `server/`: server and speed checks

| Script | What it does |
| --- | --- |
| `hosted_smoke.py`, `gradio_smoke.py`, `busy.py`, `serve.py` | Exercise the hosted app and the Space, with one or several visitors |
| `session/`, `serve_lead.py`, `runphone.py` | Run the app or its tests with another build of the pages |
| `load/`, `speed.py`, `sp2.py`, `profile_clear.py`, `gil.py` | Time and profile requests |
| `plates.py`, `same.py`, `rt.py` | Build example prints and check that saved shapes match fresh ones |
| `suite.sh`, `phones.sh`, `probe.sh`, `join.py` | Run the tests in parallel, wait for the phone jobs, join their screenshots |
| `numba_check.py` | Check a numba install. Needs `numba`, `pandas`, `pandas_ta` and `scikit-learn` |

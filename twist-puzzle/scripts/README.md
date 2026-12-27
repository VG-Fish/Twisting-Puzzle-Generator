# Helper scripts

One-off tools used while building the app. The app doesn't need them, the tests don't run them, and they aren't in the
Space or the desktop downloads. Many are experiments, kept as they were used, so expect short names and fixed settings.

Run them from `twist-puzzle/`:

```sh
node scripts/browser/hero4.mjs OUTPUT_FOLDER
bash scripts/server/suite.sh
```

Results go to a folder that git ignores. Set `TWIST_WORK` to use another one. `workdir.py` and `workdir.mjs` handle this
and let the scripts find the app.

## `browser/`: website and phone checks

These drive Chrome through `web/tests/chrome.js`, mostly against a local server on the port written in each script.
`create/` and `play/` cover those two pages, `tap/` is touch input, and `webkit/` runs the app in a phone-sized Safari
engine window (`swiftc main.swift -o run`, on a Mac).

## `server/`: server and speed checks

| Script | What it does |
| --- | --- |
| `hosted_smoke.py`, `gradio_smoke.py`, `busy.py`, `serve.py` | Exercise the hosted app and the Space, with one or several visitors |
| `session/`, `serve_lead.py`, `runphone.py` | Run the app or its tests with another build of the pages |
| `load/`, `speed.py`, `sp2.py`, `profile_clear.py`, `gil.py` | Time and profile requests |
| `plates.py`, `same.py`, `rt.py` | Build example prints and check that saved shapes match fresh ones |
| `suite.sh` | Run the tests in parallel |

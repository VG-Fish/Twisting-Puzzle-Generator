# Twist puzzle

Turns two character prompts into a printable tile puzzle: push the sheet from its sides, every
tile turns 90°, and character A becomes character B. The full design is in
`../Twist puzzle app build spec.md`.

**Built so far:** the geometry and the hinge test print (build steps 1 and 2), the viewer (step 3), the picture
generator (step 4), and batches, scoring, picking and the paper proof (steps 5 and 6). The hinge test hasn't been
printed yet.

```sh
uv run python -m export.print3d hinge-test                      # writes projects/default/exports/
uv run python -m export.print3d hinge-test --set pin_slack=0.4  # same, with a setting changed
uv run pytest                                                   # about 8 minutes
uv run pytest --ignore tests/test_motion.py                     # skips the twist simulation
```

## The viewer

```sh
(cd web && npm install && npm run build)                        # once, and after changing anything in web/
uv run python -m server.app                                     # opens http://127.0.0.1:8000
```

It shows the real print solids with a candidate's picture on them, or a numbered test picture. The twist slider
goes from character A (0°) to character B (90°). Changing a setting rebuilds the model straight away, but
`config.json` only changes when you press **Save settings**. The app works with up to 400 tiles, only answers
this Mac, and needs no internet.

Work down the panel on the right:

1. **Characters.** Describe both. You can also add your own picture of either one (see below).
2. **Make pictures** runs a batch. It goes on if you close the page or stop the server. It also stops the
   Mac from dozing off, but **keep it plugged in with the lid open**: closing the lid pauses the batch until you
   open it again, and eight pictures can use more than a full battery. The app warns you if a batch is running on
   battery.
   **Stop** and **Carry on** lose at most a few minutes of work.
3. **Pick a picture.** Every run so far is listed, newest first, with its best picture first. Click a run to open it
   and a picture to see it in 3D. Nothing is chosen until you press **Use no. 7** (`chosen.json`). A picture made on
   another grid is shown on its own grid, and **Go back to these settings** brings back what its run was made with.
4. **Paper proof** writes a PDF at exact size, to cut out and turn by hand.

Tests: `uv run pytest tests/test_viewer.py` uses the page in an invisible Chrome and compares what is on screen
with `core/twist.py`. `npm test` in `web/` checks the page's twist formula against positions written by Python;
after changing `core/twist.py`, refresh those with `uv run python -m export.glb`.

## Making pictures without the app

```sh
uv run --group generate python -m generate.batch --count 8    # eight candidates, each scored
uv run --group generate python -m generate.batch              # carry on with a stopped batch
uv run --group generate python -m generate.score              # score candidates that have no score, and list them all
uv run python -m export.proof --candidate 7                   # exports/paper-proof-7.pdf
uv run --group generate python -m generate.run --estimate     # time it without making anything
uv run --group generate python -m generate.run                # a new candidate with a random seed
uv run --group generate python -m generate.run --resume 7     # carry on with stopped candidate 7
```

Prompts and settings are in `projects/default/config.json`, which the first run creates. Each candidate gets a
folder in `projects/default/candidates/` with its exact settings, `preview.png` (both views, updated as it
runs), and at the end `a.png` and `b.png`. The base model is a 4.3 GB download, kept in `~/.cache/huggingface`.

The chosen picture so far is candidate 7, a diver that becomes an owl. The default settings are the ones that made
it, with `--seed 7`. `projects/` is not in git, so the picture itself is only on this Mac.

The **score** comes from CLIP, a separate model that compares pictures with words. Each view is scored on how much
better it matches its own description than the other one, and a candidate ranks by its weaker view. It is a rough
guide: it marks a view down when parts of the other character show, even if you can read it easily. Look before you
pick.

## Starting from your own pictures

Add one or two pictures in the app (PNG, JPEG, HEIC and most other kinds). Each is copied into `inputs/`.

With two pictures, **With two pictures of your own** decides what happens next.

**Change them as little as possible** (the default, `"own": "keep"`):

1. **Placing** (`generate/fit.py`, about a second). It tries many sizes and positions of both pictures. It keeps a
   pair where the important parts of one fall on tiles where the other has little to show, then brings their colours
   together.
2. **Joining.** Each patch of the sheet comes from one picture, untouched. Nothing is averaged, so nothing shows
   through. The app shows this straight away, with the share of detail each view keeps.
3. **Touch-up** (the generator, off by default). Each view is lightly repainted on its own. On the example paintings
   even a light one changed faces and hid no seams.

Every tile has to hold both pictures, so pieces of the other one always show somewhere, usually beside the subject.
Under **Making the picture**, **Space between own pictures** decides where: 0 lays the two over each other, and 5 (the
default) puts them side by side. At 5, both pairs of example paintings kept over 90% of their detail.

**Paint a new picture like them** (`"own": "redraw"`) is also what happens with only one picture:

1. **Fitting.** As above, but it looks for the pair whose tiles agree best, and the app says how well they agree.
2. **Making them one picture.** The rough-in starts from both fitted pictures, and the clean-up then repaints both
   views together. This gives a new picture of the same characters, not a copy.

The generator follows the descriptions and the style, so they have to suit the pictures. Each candidate in a batch
uses one of the four best ways to place the pictures. Similar poses on plain backgrounds work best.
`examples/` has two pairs of public-domain paintings to try, with descriptions.

Candidates that keep your pictures are scored against the pictures themselves instead of the descriptions, so don't
compare their scores with other candidates'.

## Where the code differs from the spec

**Clean-up.** The spec follows the Diffusion Illusions paper: repaint each view alone, then pull the shared
picture towards both copies. The two copies disagreed and the result came out blurred. By default both views are
now repainted together, agreeing on one picture at every step (`repaint_together` in `generate/refine.py`). Set
`"clean_up": "paper"`, `"rounds": 8` and `"strength_start": 0.7` in `config.json` for the spec's method.

**Setting limits.** `core/params.py` also refuses sizes outside 0 to 1000 mm, pins under 1 mm thick and pin heads
under 0.2 mm tall. The spec's checks accepted those, and the solids then couldn't be built.

**Hinges.** In `core/tiles.py`, the arm joining each lug to its tile stops `layer_gap` lower than in the spec.
The spec's version rubbed on the lug above it and left a 0.2 mm skin across part of each loose pin hole.
`tests/test_motion.py` covers both.

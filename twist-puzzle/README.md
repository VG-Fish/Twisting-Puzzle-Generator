# Twist puzzle

This guide covers the source-only prototype and its experiments. For the release app, see [Twisting Squares](../README.md).

![A 4 by 4 puzzle twisting from Arcimboldo's Summer to his Winter](../docs/images/twist.webp)

Turns two character prompts into a printable tile puzzle: push the sheet from its sides, every
tile turns 90°, and character A becomes character B. What still holds from the original design spec is under
[From the original design](#from-the-original-design).

The app has a picture generator, 3D viewer, paper proof, hinge-test export, and multi-filament exports for flat tiles
and square V-ridged tiles. A chosen diagonal V-ridge candidate also supports a playable jigsaw, a hinged preview of
the adjusted outlines, and single-filament Cura plates for testing the fit.

The chosen 4 × 4 adjusted jigsaw passed digital clearance checks over the full twist. Cura 5.13 read and sliced its
four tile plates and one pin plate. Physical fit and the two-picture print on the adjusted pieces remain untested.
See the [journal](../JOURNAL.md) for results and decisions.

```sh
uv run python -m export.print3d hinge-test                      # writes projects/default/exports/
uv run python -m export.print3d hinge-test --set pin_slack=0.4  # same, with a setting changed
uv run pytest                                                   # full test suite
uv run pytest --ignore tests/test_motion.py                     # skips the twist simulation
```

## The viewer

```sh
(cd web && npm install && npm run build)                        # once, and after changing anything in web/
uv run python -m server.app                                     # opens http://127.0.0.1:8000
```

It shows the real print solids with a candidate's picture on them, or a numbered test picture. The twist slider
goes from character A (0°) to character B (90°). Changing a setting rebuilds the model straight away, and
**Save settings** writes the changes to `config.json`. The app works with up to 400 tiles and serves this Mac.
Viewing, playing and exporting run locally. The first prompt-based generation downloads the image model.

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
5. **Print in filament** shows the puzzle in 2 to 8 filament colours and writes print files for them. See
   [Printing in filament colours](#printing-in-filament-colours).

Tests: `uv run pytest tests/test_viewer.py` uses the page in an invisible Chrome and compares what is on screen
with `core/twist.py`. `npm run types` in `web/` checks the page's types, and `npm test` its twist formula against positions written by Python;
after changing `core/twist.py`, refresh those with `uv run python -m export.glb`.

## Assemble the puzzle

Open [Assemble puzzle](http://127.0.0.1:8000/play/) from the editor. The jigsaw uses the chosen square-grid V-ridge
candidate and the filament settings saved with it. The loose pieces have complementary tabs and sockets with
straight outer edges. Each round shuffles the pieces and gives them random quarter turns.

Drag a piece onto the board, or select a piece and then its spot. **Rotate 90°** or **R** turns the selected piece.
A piece stays selected when you place it, so you can turn it on the board.
**Picture guide** shows A, and **Check placements** marks correct pieces, misplaced pieces and pieces that need turning.
Once A is complete, **Turn to picture B** rotates the assembled loose jigsaw as a whole to show its other picture.

**Auto solve** assembles the loose jigsaw and opens **Pinned 3D model**, the original square-tile assembly. It starts
from the hinge side. Drag to orbit, use the twist slider, or choose **Picture A** or **Picture B**. **Layers** opens
the adjusted jigsaw with the matching ridge caps, hinged bases and pins used for the Cura export.

### Inspect the adjusted twist

In **Layers**, **Separate layers** lifts the caps to expose the bases. **Play twist** turns both layers together with
or without the gap between them. **Hinge side** shows the pins. **Compare original outlines** shows how the original
loose-jigsaw cuts interfere on the hinges. **First collision** jumps to the first overlap found by quarter-degree sampling.

The adjusted design shares each rounded tab with the socket it faces at both 0° and 90°. Sides that meet the
frame in either pose stay straight. The chosen 4 × 4 design (candidate 944000) has 18 rounded interior seams. The
script checked 756 pairs over the continuous twist, excluding the 24 intentional press fits between the pins and
their gripping lugs. The cap footprint matches the base. The clearance check covers the digital geometry.

### Export and print

| Command from `twist-puzzle/` | Files in `projects/default/exports/jigsaw-<candidate>/` |
| --- | --- |
| `uv run python -m export.jigsaw` | `jigsaw.glb` and `pieces-*.3mf` for the loose jigsaw. The pieces have flat backs and separate parts for each filament colour. |
| `uv run python -m export.jigsaw --clearance` | `clearance.glb` for the textured adjusted assembly and `clearance.json` with its contours, positions and full-twist clearance results. |
| `uv run python -m export.jigsaw --cura --bed 220` | Single-filament `cura/tiles-*.3mf`, `cura/pins.3mf` and `cura/print-notes.txt`. Each tile is a closed solid with its ridge cap joined to its base. |

In **Layers**, **Download Cura print plates** bundles the 3MF files and notes for a 220 × 220 mm bed. Unzip it, then
open each plate in Cura at 100% scale. Keep the tiles ridges up and set **Support Placement** to **Everywhere** for the
hinge lugs. The pins sit on their heads on a separate plate. To test fit before printing the full set, select two
neighboring tiles and a pin. Check that support comes out of both lugs, the pin seats fully, and the loose lug turns
freely around it.

Use **Download textured preview (GLB)** to view both pictures on the adjusted assembly. Cura’s GLB reader imports the
separate textured surfaces as open meshes and loses the assembled placement. The 3MF plates use closed meshes in
their print positions. Printing both pictures on the adjusted hinged pieces would require a multi-filament export.

## Experiment results

Open **Experiments** in the viewer at `http://127.0.0.1:8000/experiments`. The page opens the most recently
updated report and lists the older ones. Each report has its own link.

For each new experiment, save or update a Markdown report under `projects/default/research/` (or the active
project's `research/` folder). Keep comparison images and measurements there too and link to them with relative
paths. The site picks up report changes on reload and previews linked images alongside the results.

## Making pictures without the app

```sh
uv run --group generate python -m generate.batch --count 8    # eight candidates, each scored
uv run --group generate python -m generate.batch              # carry on with a stopped batch
uv run --group generate python -m generate.score              # score candidates that have no score, and list them all
uv run python -m export.proof --candidate 7                   # exports/paper-proof-7.pdf
uv run python -m export.filament --candidate 7 --colours 4    # exports/filament-7-4/, print files in 4 filaments
uv run --group generate python -m generate.run --estimate     # time it without making anything
uv run --group generate python -m generate.run                # a new candidate with a random seed
uv run --group generate python -m generate.run --resume 7     # carry on with stopped candidate 7
```

Prompts and settings are in `projects/default/config.json`, which the first run creates. Each candidate gets a
folder in `projects/default/candidates/` with its exact settings, `preview.png` (both views, updated as it
runs), and at the end `a.png` and `b.png`. The base model is a 4.3 GB download, kept in `~/.cache/huggingface`.

The first picture chosen was candidate 7, a diver that becomes an owl, and the default settings are the ones that made
it, with `--seed 7`. The puzzle chosen to print is now candidate 944000: two of the owner's own black-and-white comic
pictures on V-ridges, in black and white filament (see `../JOURNAL.md`, 24 December). `projects/` is not in git, so
pictures, candidates and print files are only on this Mac. Copyrighted pictures must stay out of git.

The **score** comes from CLIP, a separate model that compares pictures with words. Each view is scored on how much
better it matches its own description than the other one, and a candidate ranks by its weaker view. It is a rough
guide: it marks a view down when parts of the other character show, even if you can read it easily. Look before you
pick.

## Starting from your own pictures

Add one or two pictures in the app (PNG, JPEG, HEIC and most other kinds). Each is copied into `inputs/`.

A flat tile shows the same face before and after the twist. So pieces of each picture always show in the other one's
view, whichever way you join them. With two pictures, **With two pictures of your own** decides where those pieces go. Three of
the choices show both pictures whole instead: saw-blade tiles or V-ridges in full colour, or flat tiles in two inks with a blue lamp.

**One large, one small** (the default, `"own": "inset"`):

- The large picture fills the puzzle in its own colours. The small one sits on a square of tiles that the large one can
  spare. After the twist, the small one is whole, and pieces of the large one surround it.
- If the small picture has a plain background, that takes the large one's colour. If not, it stays a whole square.
- **If one is small, it is** picks which one (`smaller`, B unless you change it).
- The app shows the result straight away, with the share of the large picture's subject and detail that stays uncovered. Look
  as well: a small part can matter a lot, such as a nose.

Use more tiles if you can. On 8 × 8 tiles of 25 mm the stray pieces look much more like a pattern than on the default
4 × 4 of 50 mm. The puzzle is the same size, but has 64 tiles and 112 pins to print instead of 16 and 24.

Two settings under **Making the picture** place the small one.

| Setting | Default | More of it |
| --- | --- | --- |
| **Size of the small picture** (`inset_size`) | 0.4 of the way across | Clearer small picture, and more of the large one covered |
| **Pull of the small picture to the middle** (`centred`) | 0.3 | Nearer the middle, and more likely to cover the large one's face |

For the exact middle on 8 × 8, use a size of 0.5 and a pull of 5. Only the first picture of every four lands there. On the
example paintings it covered most of the large one's face. With the default pull, one picture in four sometimes
came close to the middle and left the face whole.

**A lid for one large and one small** (`"lid": "frame"`, off by default) hides the stray pieces, so both pictures show
whole. Choose it under **Lid, if one is small**. The small picture then goes exactly in the middle, and the lid has two parts:

- The **plug** covers the middle tiles and completes the large picture.
- The **frame** covers all the other tiles in the other view, with a pattern of small copies of the small picture. The small
  picture shows through its window. Its rim also hides the lugs at the edges.

Both lie on the closed puzzle and come off to twist it. The 3D viewer shows them, and the **Lid** box switches them off.
Each candidate keeps its lid's pictures as `lid-a.png` and `lid-b.png`.

- It needs at least 3 rows and 3 columns, and the touch-up at 0. The size of the small picture is rounded to what fits
  exactly in the middle, which is 4 × 4 tiles on 8 × 8 with the default size.
- Crops never reach past the edges of your pictures. Each candidate in a batch uses another crop of the large one.
- Scores say little here, because each view shows your picture as it is.
- The solids are in `core/lid.py`. They fit the closed puzzle in both views in the tests, but there are no print files for
  them yet, and nothing holds the plug in place yet. The paper proof has the tiles only.

**Both whole, on saw-blade tiles** (`"own": "ridges"`):

- The top of each tile is a row of ridges. Their slopes carry picture A, and their steep walls carry picture B. Before the
  twist you look along the ridges and see only slopes. After it, every wall faces you and hides the slopes.
- **It works from a seat at the table, looking down at about 45°.** From straight above, B is scrambled. So **Show A** and
  **Show B** tilt the 3D view to that seat.
- **Viewing angle**, beside the puzzle, has a slider for how far down you look and one for how far to the side you sit. Green marks the good
  angles and white the best one. It also says how much of the wrong picture shows from there, worked out for an eye 550 mm away. The best angle
  depends on the ridges, and **Show A**, **Show B** and **Go to the best angle** all go to it. The pictures are laid out for 45°, so the
  further an angle is from it, the more it has to beat 45° by: 0.1% for each degree.
- Both pictures are cropped to the sheet, and about 2% is lost at the left and right edges. Nothing else is changed. The generator isn't used, so the touch-up has to be 0. Each
  candidate in a batch tries another crop. Scores say little, because each view shows your picture as it is.
- More tiles don't make it clearer, so the default 4 × 4 of 50 mm is fine. A sheet 400 mm wide is too big to look clean from 550 mm away.
- **Ridged tiles**, under Advanced, has four settings. They only change the solids, so you can change them after picking a picture.

| Setting | Default | What it does |
| --- | --- | --- |
| **Ridge width** (`ridge_width`) | 6.25 mm | Rounded so that a whole number fits: 8 on a 50 mm tile, 4 on a 25 mm one |
| **Ridge height** (`ridge_height`) | 1.5 times the width | Higher ridges hide A better after the twist, and make the tiles thicker: 24.3 mm instead of 15 mm |
| **Lean of the steep walls, saw-blades only** (`ridge_lean`) | 8° | Leaning out hides B better before the twist |
| **Rounded tips, V-ridges only** (`ridge_tip`) | 0 mm (sharp) | How wide the tip of each ridge is rounded. Printers can't make a sharp edge, and colour printers need about 0.8 mm. Each half of the rounded tip carries the picture of the face below it, but both views see both halves: with 0.8 mm, 3% of the wrong picture shows from 45° with 8 ridges, and 2% with 5 (`ridge_width` 10 mm), whose ridges are 14 mm high instead of 8.4 |

The solids are in `core/ridges.py`. V-ridges have [square-tile multi-filament exports](#printing-in-filament-colours)
and [adjusted jigsaw Cura plates](#export-and-print). Saw-blade print files are still open. The flat paper proof omits
both ridge styles. The hinge test is the same for both.

**Both whole, on diagonal V-ridges** (`"own": "vridges"`):

- The ridges run from corner to corner of each tile, and both faces of each ridge are equally steep (72° with the default height).
  Before the twist you see the ridges from one side, and after it from the other. On even tiles the faces leaning south-east carry A
  and those leaning north-west carry B; odd tiles are mirrored. Where the ridges end at the tile's edges, the ends carry whichever
  picture faces them.
- **Much less of the wrong picture shows than with saw-blades, from many more seats.** From 45° the viewer counts 0.1% of the
  wrong picture in each view of a 4 × 4 sheet, against 0.7% and 0.2% for saw-blades. Both pictures look clean from 10° to 60° down
  and up to 22.5° to either side. From straight above, the two are mixed. Above about 60° the faces turned away start to show.
- Everything else is as for saw-blades: the same width and height settings (the lean is for saw-blades only), the same crops,
  no generator and no paper proof. Print files are made only in filament colours. **The tips are sharp.** Rounding them to 0.8 mm, as a print would, shows
  3.5% of the wrong picture in simulation (`projects/default/research/shapes/tile-shapes.md`).

**Both whole, in two inks with a blue lamp** (`"own": "inks"`):

- The tiles are flat and have no lid. Picture A is mostly in cyan ink and picture B in yellow. A shows in daylight. After the
  twist, a blue lamp makes the yellow dark and the cyan pale, so B shows.
- **Show B** twists the tiles and switches the lamp on. **Show A** switches it off. The **Blue lamp** box, above the puzzle, works at
  any angle.
- **Both pictures lose their own colours.** In daylight A is as light and dark as it should be, but B tints it with patches of blue and
  yellow. Under the lamp B is blue all over, and about 5–7% of its fine detail belongs to A. That is with white light left in the room, 5% as bright as the lamp.
- **Strength of B's yellow ink** (`yellow`, 0.75), under **Making the picture**, can be from 0.2 to 1. More makes B clearer under the
  lamp, and makes A a little paler and more tinted.
- Both pictures are cropped to the sheet. The generator isn't used, so the touch-up has to be 0. Each candidate in a batch tries another
  crop. `a.png` is the sheet in daylight, and `b.png` is the twisted sheet under the lamp.
- **Nothing has been printed.** The inks in `core/inks.py` come from one published set of readings. A home printer mixes its own
  inks and may add black, so the paper proof shows the daylight colours but may not work under a lamp. The lamp on screen is also
  brighter than a real one would look.

**Both the same size, side by side** (`"own": "keep"`):

1. **Placing** (`generate/fit.py`, about a second). It tries many sizes and positions of both pictures. It keeps a
   pair where the important parts of one fall on tiles where the other has little to show, then brings their colours
   together.
2. **Joining.** Each patch of the sheet comes from one picture, untouched. Nothing is averaged, so nothing shows
   through. The app shows this straight away, with the share of detail each view keeps.

The other picture's pieces usually show beside the subject. Under **Making the picture**, **Space between own pictures of
the same size** (`apart`) decides where: 0 lays the two over each other, and 5 (the default) puts them side by side. At 5,
both pairs of example paintings kept over 90% of their detail.

The large-and-small and side-by-side ways leave the generator out too. **Touch-up** (`touch_up`, 0 by default) lets it lightly repaint each view at the end.
On the example paintings that changed faces, blurred the small picture and hid no seams.

**Paint a new picture like them** (`"own": "redraw"`) is also what happens with only one picture:

1. **Fitting.** As above, but it looks for the pair whose tiles agree best, and the app says how well they agree.
2. **Making them one picture.** The rough-in starts from both fitted pictures, and the clean-up then repaints both
   views together. This gives a new picture of the same characters, not a copy.

The generator follows the descriptions and the style, so they have to suit the pictures.

Whichever you choose, plain backgrounds work best, and each candidate in a batch uses one of the four best ways to place
the pictures. `examples/` has two pairs of public-domain paintings to try, with descriptions.

Candidates that keep your pictures are scored against the pictures themselves instead of the descriptions, and a small
picture only where it is. So don't compare their scores with other candidates'.

## Printing in filament colours

For a printer that changes filament (an AMS or an MMU), under **Print in filament**:

- **Filament colours** (`filament.colours`, 0 by default) turns it on: 2 to 8. The viewer and the paper proof then show
  the picture in only that many colours, with how far it is from the picture (in CIELAB, where 2.3 can just be seen).
- **Your filaments** (`filament.filaments`, optional) is a list of hex codes, such as `#ffffff #1a1a1a #f2c75c`. With
  more than the number of colours, the best few are used. Without it, the colours are picked from the picture, and
  may not be sold as filament.
- **Add a common filament** adds one of 21 colours most makers sell (white, black, greys, red, blue and so on) to your
  filaments. The codes are typical ones (`filament.COMMON`); spools vary, so type your own for an exact match.
- **Black and white** sets 2 colours, `#000000 #ffffff`, in one click. Each spot takes the nearer one, so black takes
  everything darker than mid-grey (L\* 50). It suits bold pictures with plain shapes, and spoils paintings. To cut
  somewhere else, make the picture pure black and white before adding it: the app then keeps your cut.
- **Find the best colours** picks the common filaments that show the picture on show best, as many as **Filament
  colours** says (4 if it is 0, as most filament changers hold 4), and puts them in **Your filaments**
  (`POST /api/filaments/best`). It takes about a third of a second.
- Under **More settings**: the **narrowest patch** of one colour (`narrowest`, 0.8 mm, about two nozzle widths), the
  **dot size** for working it out (`dot`, 0.1 mm), how **deep** the colours go into each face (`depth`, 0.6 mm), and
  the **printer bed** (`bed`, 256 mm).

How it works (`core/filament.py`): each face is cut from the sheet, and every dot takes the nearest colour, without
dithering. Then each colour is kept only where a disc as wide as the narrowest patch fits inside it, and the rest goes
to the nearest colour that does fit. Each face is done on its own, so no patch crosses a gap and view B is still view A
twisted. A few dots where three colours meet can stay narrower; the app says what share of the picture changed.

**Make the print files** writes `exports/filament-<no.>-<colours>/` (`export/filament.py`): `tiles-1.3mf` and on,
one per plate, each one object with a part for the base and one per colour; `pins.3mf`; a picture of where each
colour goes; and `print-notes.txt`, which says which part takes which filament. Tiles lie face down, so the colours are
the first few layers. Flat tiles without a lid, and V-ridges; saw-blade and two-ink tiles are refused. **Nothing has
been printed**, and the files haven't been opened in Bambu Studio, PrusaSlicer or OrcaSlicer yet.

**V-ridges** print the other way up: the tiles stand on their backs with the ridges up, because a ridge can't lie on
its tips. Each 0.2 mm layer then cuts across every ridge, and each side of each ridge is one colour along each run, in
the strips `core.filament.reduce_ridged` works out for the viewer. The coloured parts are the ridges cut along those
strips, solid from each tip line out to the valley, plus the top layer of the face plate, where neighbouring ridges
join. The base is the rest of the plate and the hinges. Every part is closed, even when a slicer joins corners in the
same place: where two strips of one colour would meet only along an edge, the hidden wall between colours is moved by
an eighth of a dot. `preview.png` shows both views as the seat would see the printed strips, and the notes count the
filament changes: at least one for each layer with two colours. For 4 × 4 tiles of 50 mm the plate takes about 5 seconds
and 7 MB. The narrowest patch should be one nozzle line (0.4 mm), so that less of each picture shows in the other.

## From the original design

The [15 December design spec](https://github.com/VG-Fish/Twisting-Puzzle-Generator/blob/cfc139b481a312bdcfa96cbbdf25c585ef0b6006/Twist%20puzzle%20app%20build%20spec.md)
describes the original square-tile puzzle. The adjusted jigsaw keeps its square grid, corner hinges and 90° motion.

**The owner's requirements**

- Tiles sit on a square grid and turn 90°.
- The output is 3D print files and the built-in 3D viewer, and the viewer moves the real print solids.
- Everything runs on this Mac, a MacBook with an M3 Pro and 36 GB of memory.
- **How settings behave:**
  - The simple settings come first, and the rest go under Advanced.
  - The viewer rebuilds as settings change.
  - A setting that can't be built is explained beside it, and blocks export (`Puzzle.problems()` in `core/params.py`).
  - A change that makes a picture outdated marks it and keeps it. Only the grid and the picture's settings do that
    (`core.config.changed`).
  - Sets of settings can be saved, copied and reset as presets.
  - Every candidate and export keeps its exact settings, and the command line takes the same `config.json`.

**How the twist works** (`core/twist.py`, used by the generator, the exports and the tests; the viewer copies its
`pose`)

- **Neighbouring tiles turn opposite ways,** like a checkerboard of gears. Tiles whose row and column add up to an even
  number turn counter-clockwise, and the rest clockwise. The sheet opens up halfway, then closes with every tile back in
  its place, rotated.
- **For flat tiles, picture B is picture A with each tile rotated in place.** Each tile keeps its average colour, so
  pairs with similar light and dark areas per tile work best. The V-ridges show different faces in the two poses.
- **Hinges at different depths.** Two hinges meet at the same corner in nine places on a closed 4 × 4 sheet, so they sit
  at different depths, in four hinge layers.
- **Image row 0 is the top of the picture,** and y points up.
- **Twist pixels, never latents.** Twist the pixels before the image model encodes them: rotating its latents causes
  artefacts.
- **Enlarge once.** Enlarge view A once and make view B from it with `twist`. Enlarging the two separately gives tiles that
  don't match.

**Rules for the generator on this Mac** (`generate/model.py` follows them)

- Run arm64 Python, not an Intel build under Rosetta.
- Turn on attention slicing, which Hugging Face recommends on Macs with under 64 GB of memory.
- Run one prompt at a time, because batches of prompts can crash on `mps`.
- Work in 32-bit precision. Try 16-bit only after results look right, and compare the two.
- Load the base model from `stable-diffusion-v1-5/stable-diffusion-v1-5`. The `runwayml` address in the original
  notebook was taken down.
- Don't copy code from the Diffusion Illusions repository, which has no licence file. It is a reference only.

**Not built yet**

- **The rest of the export:**
  - the three tile shapes and the pin as STL files, for any printer;
  - `stickers.pdf`, with the 16 face pictures 49.6 mm square;
  - a print list.

  It is done when every file opens in the owner's slicer at the chosen size, for the default puzzle and one uneven grid.
- **Character training,** only if prompts alone don't give a good enough likeness, and only with art the owner may use:
  - 10–20 images of each character, in varied poses and expressions, cropped to 512 px.
  - One LoRA for each character, with its own made-up trigger word, switched in before scoring that character's view.
  - Train with `train_dreambooth_lora.py` from the diffusers tag that matches the installed version, since the one on
    the main branch refuses release builds. Start at rank 8 and 800 steps, without mixed precision.
  - Before using one, make eight plain portraits with it. The owner should recognise the character in most of them.

**Still open**

- **The hinge test comes first.** It should print and twist fully both ways without tools. If the hinges are loose or
  stiff, change the hole sizes first, in steps of 0.1 mm.
- **Adjusted jigsaw fit.** Check the tabs, lugs and pin holes on a neighboring pair in a physical print. Try snap-in
  hinges once the pin fit is known.
- **Preview after auto solve.** The solve action opens the square-tile model. Showing the adjusted model there would
  connect the solve experience to the Cura plates.
- **Space.** The edge lugs stick out 5 mm past the picture in places, and the sheet needs about 300 mm of clear space to
  twist.
- **Licences, if the puzzle is ever sold or shared:** the base model's, and the pictures'. The pair chosen to print is
  copyrighted art for private use.
- **Slow generation.** If one candidate takes more than an hour, drop the first stage to 256 px, or ask the owner about
  renting a GPU.

**Sources**

- [Diffusion Illusions project page](https://diffusionillusions.com/) and [paper](https://arxiv.org/abs/2312.03817)
- [Twisting Squares notebook](https://github.com/RyannDaGreat/Diffusion-Illusions/blob/master/twisting_squares_colab.ipynb)
- [Hugging Face guide to Apple silicon](https://huggingface.co/docs/diffusers/v0.39.0/optimization/mps)
- [diffusers LoRA training script, version 0.43.0](https://github.com/huggingface/diffusers/blob/v0.43.0/examples/dreambooth/train_dreambooth_lora.py)

## Where the code differs from the original spec

**Clean-up.** The spec follows the Diffusion Illusions paper: repaint each view alone, then pull the shared
picture towards both copies. The two copies disagreed and the result came out blurred. By default both views are
now repainted together, agreeing on one picture at every step (`repaint_together` in `generate/refine.py`). Set
`"clean_up": "paper"`, `"rounds": 8` and `"strength_start": 0.7` in `config.json` for the spec's method.

**Setting limits.** `core/params.py` also refuses sizes outside 0 to 1000 mm, pins under 1 mm thick and pin heads
under 0.2 mm tall. The spec's checks accepted those, and the solids then couldn't be built.

**Hinges.** In `core/tiles.py`, the arm joining each lug to its tile stops `layer_gap` lower than in the spec.
The spec's version rubbed on the lug above it and left a 0.2 mm skin across part of each loose pin hole.
`tests/test_motion.py` covers both.

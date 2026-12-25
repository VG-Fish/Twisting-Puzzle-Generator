# Twist puzzle app: build spec

Dec 15, 2026 @VGopal

> **This is the original design, and the app has moved on.** See
> [where the code differs from the spec](twist-puzzle/README.md#where-the-code-differs-from-the-spec), and
> [JOURNAL.md](JOURNAL.md) for what was tried and decided since. Most of all: the puzzle chosen to print uses the owner's
> own pictures on diagonal V-ridge tiles instead of generated art, printed in filament colours, with no lid.

## What to build

Build a local Mac app that turns two character descriptions into a printable tile puzzle. Assembled correctly, the tiles show character A. Push the sheet from its sides and every tile turns 90°, so the same tiles show character B.

The app takes the user through five steps:

1. **Describe** two characters in text, with optional training images for each.
2. **Generate** a batch of candidate pictures that work in both positions.
3. **Pick** a winner, with scores to help and a paper proof to test it.
4. **Export** print-ready 3D files of the tiles, plus the picture for each tile face.
5. **View** the puzzle in 3D and drag a slider to play the twist.

It is done when someone can go from two prompts to a folder of print files without touching code, and the viewer shows exactly what will be printed.

## Decisions already made

| Topic    | Decision                                                      | Reason                                                                                                                                              |
| -------- | ------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| Grid     | 4 × 4 by default, adjustable                                  | Same grid as the original [Twisting Squares notebook](https://github.com/RyannDaGreat/Diffusion-Illusions/blob/master/twisting_squares_colab.ipynb) |
| Size     | 50 mm tiles by default, adjustable                            | Makes a 200 mm square puzzle                                                                                                                        |
| Art      | New art generated to work in both positions                   | Two finished drawings on the same tiles only blend into a ghosted mix                                                                               |
| Computer | MacBook with M3 Pro and 36 GB of memory                       | Everything, including training, runs locally                                                                                                        |
| Output   | 3D print files and a built-in 3D viewer                       | Required by the owner                                                                                                                               |
| Settings | Everything is adjustable except square tiles and the 90° turn | Required by the owner                                                                                                                               |

### Whose characters

Until the owner picks a pair, use this placeholder: a deep-sea diver with a round brass helmet, and a moth-winged courier in a lantern-lit hood. Frame both from the chest up in navy, brass and cream.

## Settings

Every value below is a setting, saved in the project's `config.json` and editable in the app or by hand. Only two things are fixed: tiles are square, and they turn 90°. The trick depends on both.

Numbers elsewhere in this doc describe the default settings. The app must calculate its own for any other settings.

| Setting                                     | Default                      | Choices                                                             | Changing it means         |
| ------------------------------------------- | ---------------------------- | ------------------------------------------------------------------- | ------------------------- |
| Rows and columns                            | 4 × 4                        | 2 or more of each; they can differ                                  | New picture               |
| Tile size                                   | 50 mm                        | 20 mm or more with the default hinges                               | New export                |
| Gap between faces                           | 0.4 mm                       | 0.1 mm or more                                                      | New export                |
| Prompts for A and B, style, things to avoid | Placeholder pair             | Any text                                                            | New picture               |
| Base model                                  | Stable Diffusion 1.5         | Any compatible diffusers model                                      | New training and picture  |
| Balance between A and B                     | 50/50                        | Any split                                                           | New picture               |
| Rough-in steps, clean-up rounds             | 500, 8                       | Any whole number                                                    | New picture               |
| Guidance, image-to-image strength           | 100, 0.7 to 0.3              | Any range the model accepts                                         | New picture               |
| Random seed, candidates per batch           | Random, 8                    | Any whole number                                                    | New picture               |
| Character training                          | Off                          | On or off per character, with images, rank, steps and learning rate | New training and picture  |
| Face plate, hinge layers, lugs, clearances  | In `params.py`               | Any set that passes the checks                                      | New export and hinge test |
| Pin diameter, head, grip and slack          | In `params.py`               | Any set that passes the checks                                      | New export and hinge test |
| Thinnest wall, bed size, number of colours  | 1.2 mm, owner's printer, 4   | Match the printer                                                   | New export                |
| Picture finish                              | Stickers                     | Stickers, built-in colour or blank                                  | New export                |
| Colour depth, smallest colour detail        | 0.6 mm, 0.8 mm               | Match the printer                                                   | New export                |
| Picture sharpness, paper size               | 300 dots per inch, US Letter | Any sharpness; Letter or A4                                         | New export                |

### How settings should behave

- **Simple first.** Show grid, tile size, prompts, finish and printer. Put the rest under Advanced.
- **Live preview.** Rebuild the viewer as sizes change. The 16 default tiles took 0.3 seconds to build in testing.
- **Clear limits.** Run the checks in `params.py` after every edit. Say what's wrong beside the setting, and block export until it's fixed.
- **No lost work.** When a change makes a picture or export out of date, mark it as outdated and keep it.
- **Presets.** Let the owner save, copy and reset sets of settings.
- **Repeatable.** Save the exact settings with every candidate and export. The command line accepts the same `config.json`.

## How the twist works

Neighbouring tiles turn 90° in opposite directions, like a checkerboard of gears. The sheet opens up halfway through, then closes with every tile back in its original place but rotated.

Three facts drive the design:

- **The picture is one image.** Character B is character A's image with each tile rotated in place.
- **Each tile keeps its average colour.** Pairs with similar light and dark areas in each tile are much easier to make.
- **Two hinges meet at the same corner** in nine places when the sheet is closed. They must sit at different depths or they collide.

Use this module everywhere: image generation, 3D export and tests. The viewer must follow the same `pose` formula. The round trip, hinge positions and layers have been checked on grids from 2 × 2 to 6 × 6, including uneven ones.

```python
# twist.py
import numpy as np

def sign(r, c):            # even tiles turn counter-clockwise, odd tiles clockwise
    return 1 if (r + c) % 2 == 0 else -1

def twist(img, rows=4, cols=4, back=False):
    """H x W x C image -> the picture after the twist. back=True undoes it."""
    s = img.shape[0] // rows
    assert img.shape[:2] == (rows * s, cols * s), "image must divide into square tiles"
    out = img.copy()
    for r in range(rows):
        for c in range(cols):
            k = -sign(r, c) if back else sign(r, c)
            box = np.s_[r*s:(r+1)*s, c*s:(c+1)*s]
            out[box] = np.rot90(img[box], k)
    return out

def pose(r, c, deg, p):
    """Tile centre (x right, y up, mm) and rotation in degrees, for twist angle 0-90."""
    t = np.deg2rad(deg)
    d = p.tile * (np.cos(t) + np.sin(t))
    return (c - (p.cols-1)/2) * d, ((p.rows-1)/2 - r) * d, sign(r, c) * deg

def lugs(r, c):
    """The four corners of a tile: (x, y, layer). Corner signs are in the tile's own
    frame at 0 degrees. Layers 0-3 count down from the back of the face plate."""
    s = sign(r, c)
    odd = 0 if s > 0 else 1
    side, updown = 2 * (r % 2) + odd, 2 * (c % 2) + odd
    return [(1, -s, side), (-1, s, side), (-s, -1, updown), (s, 1, updown)]
```

Image row 0 is the top of the picture and `y` points up. The generator needs a PyTorch version of `twist` that gradients can flow through; test it against this one. The argument p is the settings object defined under "Tiles and hinges". Work at a picture size that gives every tile a whole number of pixels.

## Setup on the MacBook

Use a Python backend for images and geometry, and a small local web page for the interface and viewer.

| Part                   | Use                            | Newest release on December 15, 2026 |
| ---------------------- | ------------------------------ | ----------------------------------- |
| Image model runtime    | PyTorch on Apple's GPU (`mps`) | torch 2.15.0                        |
| Diffusion and training | diffusers, peft, transformers  | 0.43.0, 0.22.0, 5.27.1              |
| Solid geometry         | manifold3d                     | 4.0.0                               |
| Mesh files             | trimesh                        | 5.2.5                               |
| Viewer                 | three.js with Vite             | 0.187.0                             |
| Local server           | FastAPI                        | Latest                              |

The versions have not been tested together. Install them, run a one-image test, then pin whatever works in a lock file.

### Rules for this Mac

- Run arm64 Python, not an Intel build under Rosetta.
- Turn on attention slicing. Hugging Face recommends it on Macs with under 64 GB of memory.
- Process one prompt at a time. Batches of prompts can crash on `mps`.
- Start in 32-bit precision. Try 16-bit only after results look right, and compare the two.
- Load the base model from `stable-diffusion-v1-5/stable-diffusion-v1-5`. The `runwayml` address in the original notebook was taken down.

### Project layout

```text
twist-puzzle/
  core/       params.py, twist.py, tiles.py, config.py
  generate/   image.py, distill.py, refine.py, score.py, train.py
  export/     print3d.py, faces.py, proof.py
  server/     app.py
  web/        viewer and interface
  tests/
  projects/<name>/   config.json, training images, candidates, exports
```

Write the generator from scratch, using the [Diffusion Illusions code](https://github.com/RyannDaGreat/Diffusion-Illusions) only as a reference. Its repository has no licence file, so do not copy code from it without asking the authors.

## Making the picture

Generate both characters together by optimising one image against two prompts. Start with text prompts alone, and add training only if the likeness isn't good enough.

### Generate

Follow the method in the [Diffusion Illusions paper](https://arxiv.org/abs/2312.03817), in two stages:

1. **Rough in.** Represent the image as a small Fourier feature network. At each step, pick view A or view B, render it at 512 px, and nudge it towards its prompt with score distillation. The paper's default is 500 steps.
2. **Clean up.** Every 1,000 steps, run image-to-image on each view to make a clean target. Pull the shared image towards both targets with equal SSIM and mean squared error losses. The paper's default is 8 rounds.

Starting settings from the original notebook are guidance 100 and a 0.1 noise coefficient. Image-to-image strength is ours to tune; try 0.7 falling to 0.3 over the rounds.

Apply the twist to pixels before the image model encodes them, never to the model's compressed latents. Rotating latents causes artifacts.

Save a preview every 50 steps and make every run resumable. The paper finished within 15 minutes on an Nvidia A100, and this Mac will be slower. Time 20 steps of each stage, then show an estimate before a batch starts.

### Train on a character (optional)

Use this only with art that meets the rule under "Whose characters".

- **Images:** 10–20 per character, with varied poses and expressions, cropped to 512 px.
- **Method:** one small LoRA add-on per character, each with its own made-up trigger word.
- **Script:** `train_dreambooth_lora.py` from the diffusers tag that matches the installed version. The script on the main branch refuses to run with release builds.
- **First settings:** rank 8, 800 steps, no mixed precision. These are guesses to tune.
- **Use:** switch to character A's add-on before scoring view A, and to B's before view B.

Before using an add-on, make eight plain portraits with it. If the owner can't recognise the character in most of them, fix the training first.

### Score and pick

Score each view with CLIP: how much better does it match its own prompt than the other one? Rank candidates by the weaker of their two views, so one strong picture can't hide a bad one. Show both views at thumbnail size, and let the owner choose.

### Enlarge

Aim for 2,400 px across, which is about 300 dots per inch at 200 mm. Upscale view A once, then make view B from it with `twist`. Upscaling the two separately would give tiles that no longer match.

### Paper proof

Export a US Letter PDF at exact size, with the picture cut into 16 squares of 50 mm. Add cut lines, a 50 mm check ruler, and a second page with both solutions. Spread larger puzzles over several pages. The owner approves this before any plastic is printed.

## Tiles and hinges

Each tile is a 3 mm face plate with a round hinge lug hanging below every corner. Separate pins push in from the back.

_Diagram: Two hinges share one corner by sitting at different depths (hinge cross-section · 4 layers, 2 pins)_

Simulations of the full twist, with pins in, found no collisions. They covered the default puzzle, seven other grids and sizes, and 60 random sets of valid settings. Nothing has been printed yet.

The default settings give these sizes:

| Measure                           | Value  |
| --------------------------------- | ------ |
| Tile spacing                      | 50 mm  |
| Gap between faces                 | 0.4 mm |
| Total thickness                   | 15 mm  |
| Sheet closed, picture only        | 200 mm |
| Sheet closed, including edge lugs | 210 mm |
| Widest point, at 45°              | 293 mm |
| Pins needed                       | 24     |

### What this means for the puzzle

- **Wrong tiles still fit.** Every tile has all four lugs, even at the edges, so there are only three tile shapes. Shape alone won't give away the answer.
- **Assemble it half open, at 45°.** Work from the top-left corner, sliding each tile in from the lower right. Once the sheet is closed, middle tiles can't be slid in.
- **Add pins at 45° too.** Every pin hole can be reached from the back at that angle.
- **Edge lugs show.** They stick out 5 mm past the picture in places. A shallow frame can hide them, but the sheet must come out of it to twist.

### Tested geometry code

`params.py` holds the physical settings and explains, in plain words, why a set can't be built.

```python
# params.py
from dataclasses import dataclass

@dataclass(frozen=True)
class Puzzle:
    rows: int = 4
    cols: int = 4
    tile: float = 50.0            # tile spacing (mm); picture = cols x rows tiles
    face_gap: float = 0.4         # gap between neighbouring faces
    plate: float = 3.0            # face plate thickness
    layer: float = 3.0            # height of one hinge layer
    layer_gap: float = 0.2        # air gap above each lug
    lug_radius: float = 5.0
    lug_clearance: float = 0.5    # space around each lug
    pin: float = 5.0              # pin diameter
    pin_grip: float = 0.05        # tight hole is this much smaller than the pin
    pin_slack: float = 0.3        # loose hole is this much bigger
    head: float = 7.0             # pin head diameter
    head_height: float = 1.0
    head_clearance: float = 0.4   # added to the head recess diameter
    min_wall: float = 1.2         # thinnest wall the printer can hold

    def problems(self):
        """Plain-language reasons these settings can't be built. Empty means OK."""
        p, out = self, []
        def need(ok, msg):
            if not ok: out.append(msg)
        need(p.rows >= 2 and p.cols >= 2, "Use at least 2 rows and 2 columns.")
        need(min(p.face_gap, p.layer_gap, p.lug_clearance) >= 0.1, "Gaps and clearances must be at least 0.1 mm.")
        need(p.plate >= 0.8, "The face plate must be at least 0.8 mm thick.")
        need(0 <= p.pin_grip <= 0.3 and 0.1 <= p.pin_slack <= 1 and p.head_clearance >= 0.1, "Pin fit is out of range.")
        need(p.head >= p.pin + 1, "The pin head must be at least 1 mm wider than the pin.")
        need((p.head + p.head_clearance) / 2 + p.min_wall <= p.lug_radius, "The lug is too small for the pin head.")
        need(p.pin + p.pin_slack < p.head + p.head_clearance, "The loose hole is wider than the head recess.")
        need(p.layer - p.layer_gap - p.head_height - 0.2 >= p.min_wall, "The layer is too thin for the pin head.")
        need(2 * (p.lug_radius + p.lug_clearance) + p.face_gap + 8 <= p.tile, "The tile is too small for its hinges.")
        return out
```

```python
# tiles.py
from manifold3d import Manifold, CrossSection
from twist import lugs

def cyl(x, y, d, z0, z1):
    return Manifold.cylinder(z1 - z0, d/2, d/2, 64).translate([x, y, z0])

def build_tile(r, c, p):
    """Face is the top of the plate (z = p.plate). Hinges hang below z = 0."""
    if p.problems():
        raise ValueError(" ".join(p.problems()))
    half, depth = p.tile / 2, 4 * p.layer
    cut = 2 * (p.lug_radius + p.lug_clearance)
    square = CrossSection.square([p.tile - p.face_gap] * 2, True)
    core = Manifold.extrude(square, depth).translate([0, 0, -depth])
    for x in (-half, half):
        for y in (-half, half):
            core -= cyl(x, y, cut, -depth - 1, 1)
    tile = Manifold.extrude(square, p.plate) + core
    for sx, sy, layer in lugs(r, c):
        x, y = sx * half, sy * half
        z1, z0 = -layer * p.layer, -(layer + 1) * p.layer
        slab = Manifold.extrude(square, p.layer).translate([0, 0, z0])
        tile += cyl(x, y, cut + 1, z0, z1) ^ slab                  # arm, inside the footprint
        tile += cyl(x, y, 2 * p.lug_radius, z0, z1 - p.layer_gap)  # round lug
        grips = layer % 2 == 0                                     # even tiles grip the pin
        hole = p.pin - p.pin_grip if grips else p.pin + p.pin_slack
        tile -= cyl(x, y, hole, z0 - .01, z1 - p.layer_gap)
        if not grips:
            tile -= cyl(x, y, p.head + p.head_clearance, z0 - .01, z0 + p.head_height + .2)
    return tile

def build_pin(p):
    """Head at z = 0. Push it in from the back of the puzzle."""
    length = 2 * p.layer - p.layer_gap - 0.4
    return cyl(0, 0, p.head, 0, p.head_height) + cyl(0, 0, p.pin, 0, length)
```

The default hole sizes and gaps are starting values for a home filament printer, and the 2 × 2 test print will correct them.

## 3D files

One export button writes everything to the project's `exports` folder.

| File                                                | Contents                                             | Used for                     |
| --------------------------------------------------- | ---------------------------------------------------- | ---------------------------- |
| `hinge-test.3mf`                                    | Four tiles from a 2 × 2 grid, plus 6 pins            | First print                  |
| `tile-a.stl`, `tile-b.stl`, `tile-c.stl`, `pin.stl` | The three tile shapes and the pin                    | Sticker version, any printer |
| `print-list.txt`                                    | How many of each: 4, 4 and 8 tiles, 28 pins          | Printing                     |
| `puzzle-colour.3mf`                                 | 16 tiles with the picture built in as coloured parts | Multi-colour printers        |
| `stickers.pdf`                                      | 16 face pictures, 49.6 mm square                     | Sticker version              |
| `puzzle.glb`                                        | Textured tiles and pins in millimetres               | Built-in viewer              |
| `print-notes.txt`                                   | Orientation, supports and pin order                  | Printing                     |

Build the sticker version first, since it works on any printer.

### Colour version

Reduce the picture to the printer's number of colours, four by default. Build each colour as its own solid, inlaid 0.6 mm deep into the face plate. Merge details narrower than 0.8 mm into their surroundings, because a standard nozzle can't print them. Show the owner the reduced picture in both positions before exporting.

### Printing rules

- Print tiles face down, so the picture side comes out flat.
- Turn on supports, because the lugs overhang the face plate.
- Do not mirror the picture. The solids already have the right orientation.
- Reject the export if any solid isn't watertight or a tile splits into more than one piece.

## Viewer

The viewer loads `puzzle.glb` and moves the real print geometry, not a simplified copy. It opens in the browser from the local server and needs no internet connection.

| Control          | What it does                                          |
| ---------------- | ----------------------------------------------------- |
| Twist slider     | Moves from 0° (character A) to 90° (character B)      |
| Play             | Runs the twist back and forth                         |
| Show A, Show B   | Jumps to either closed position, seen straight on     |
| Orbit and zoom   | Looks at the puzzle from any side, including the back |
| Pins             | Shows or hides the pins                               |
| Layers           | Spreads the hinge layers apart to show how they fit   |
| Candidate picker | Swaps in another generated picture on the same tiles  |
| Settings panel   | Changes any setting and updates the model as you go   |
| Export           | Writes the print files and opens the folder           |

Name each tile in the GLB `tile_<row>_<column>`, and place it with the same formula as `pose` in `twist.py`. Have Python write the expected positions at 0°, 30°, 45° and 90° to a test file. The viewer's tests then compare against it.

Add a practice mode later: shuffle the tiles, then drag and turn them into place on screen.

## Build order

Build in this order and don't start a step until the one before it passes. The hinge comes first because it needs no art and could change the tile size.

| Step | Build                                  | Passes when                                                                                                                                                       |
| ---- | -------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1    | `twist.py`, `tiles.py` and their tests | Twisting there and back returns the same image. No solids overlap at any whole degree from 0 to 90, on five different grids and 50 random sets of valid settings. |
| 2    | Hinge test export                      | The owner prints it, and it twists fully both ways without tools                                                                                                  |
| 3    | Viewer with a numbered test picture    | 0° and 90° match the output of `twist.py`                                                                                                                         |
| 4    | Generator with text prompts            | One candidate finishes on the Mac, and both views match their prompts                                                                                             |
| 5    | Batches, scoring and picker            | Eight candidates run overnight, and a stopped run resumes                                                                                                         |
| 6    | Paper proof                            | The check ruler measures 50 mm on paper                                                                                                                           |
| 7    | Full export                            | All files open in the owner's slicer at the chosen size, for the default puzzle and one uneven grid                                                               |
| 8    | Character training, only if needed     | The owner recognises each character in most of eight test portraits                                                                                               |

For step 1, also run the overlap test with every hinge forced to the same depth. It must report collisions; if it doesn't, the test isn't checking anything.

Stop and show the owner the result at steps 2, 4 and 6. Those are the points where the design may need to change.

## Risks and open questions

The picture is the biggest risk: many candidates will show one character clearly and the other poorly.

- **Weak likeness.** Choose pairs with matching poses and palettes before adding more training.
- **Slow generation.** If one candidate takes more than an hour on the Mac, drop to 256 px for the first stage, or ask the owner about renting a GPU.
- **Pins from the back.** The solver arranges the tiles face up, then has to flip the sheet to pin it. Plan a flat tray and lid for the flip. Try snap-in hinges once the pin version works.
- **Loose or stiff hinges.** Change the hole sizes first, in steps of 0.1 mm.

### Questions for the owner

- [ ] Which two original characters should replace the placeholder pair?
- [ ] Which 3D printer will you use, and can it print more than one colour?
- [ ] Is 200 mm the right size? The puzzle needs about 300 mm of clear space to twist.
- [ ] Do you plan to sell or share the puzzle? If so, check the licences of the base model and any training art.

### Sources

- [Diffusion Illusions project page](https://diffusionillusions.com/) and [paper](https://arxiv.org/abs/2312.03817)
- [Twisting Squares notebook](https://github.com/RyannDaGreat/Diffusion-Illusions/blob/master/twisting_squares_colab.ipynb)
- [Hugging Face guide to Apple silicon](https://huggingface.co/docs/diffusers/v0.39.0/optimization/mps)
- [diffusers LoRA training script, version 0.43.0](https://github.com/huggingface/diffusers/blob/v0.43.0/examples/dreambooth/train_dreambooth_lora.py)

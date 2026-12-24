# Context: choosing two manhwa panels for a twisting tile puzzle

## Your task

Find the best panels of **two characters** in a manhwa, one panel for each. They will become picture A and picture B of a
3D-printed twisting tile puzzle. Return a short ranked list of pairs, cropped and ready to load into the app. The rest of
this file explains what the puzzle does with the pictures, and so what makes a panel good or bad.

## The project in brief

- **The puzzle:** a sheet of 16 hinged square tiles (4 × 4, each 50 mm, 200 × 200 mm in all). Push the sheet and every
  tile turns 90°, neighbours in opposite directions, like a checkerboard of gears. Closed, the tiles show **character A**.
  After the twist, the same tiles show **character B**.
- **The app** runs on a Mac. It takes two pictures of your own, fits them to the tiles, and shows the puzzle in a 3D viewer.
  It can also print the puzzle in filament colours on a printer that changes filament, such as in black and white.
- **The goal:** a puzzle that works straight off a home 3D printer, with no lamp, lid or other loose parts.
- **How sure:** everything below was judged on screen or simulated on the computer. Nothing has been printed yet.

## How the two pictures are used

The tile top that best meets the goal is **diagonal V-ridges**. In the app it's called "Both whole, on diagonal V-ridges".
- **The tiles:** each tile's top is a row of small ridges running corner to corner.
- **Which face carries which picture:** one face of every ridge carries picture A, the other face carries picture B.
- **Where you sit:** at a table, looking down at about 45° from about 550 mm away.
- **What you see:** before the twist you see only the A faces. After it, you see only the B faces.

What that means for the pictures:

- **Both pictures stay whole.** The app only crops them. It doesn't repaint them or move parts of them. The owner wants it
  kept that way: the pictures should be changed only as far as the twist needs. **So pick panels that work as they
  are. Don't edit, filter, upscale or inpaint them.**
- **About 1% of the other picture shows** from the seat with print-ready ridges. Overall, each view looks very like its
  own picture. Flat cartoon-style art scored best in the tests, and busy detailed paintings scored worst. Manhwa colour
  art is a good fit.
- **The puzzle is square.** The app crops each picture to a square, and the seat doesn't quite see a strip at each edge
  (about 2% at the sides, about 3% at the top).
- **Tall pictures lose the face.** The app's crop was tested on a portrait three times taller than wide. It kept the hat
  and eyes and cut off the mouth and chin.
- **The app finds the character by its background.** It takes the colours along the top, left and right edges as the
  background. A plain background touching those edges helps it find the character.
- **Thin lines show along the tile edges,** at a quarter, half and three quarters of the way across and down.
- **The ridges cast their own light and shade in a room.** With the light to one side, a checkerboard of light and dark
  tiles, plus stripes along the ridges, lies over both pictures. Bold, high-contrast pictures stay readable through it;
  subtle ones don't.

## What makes a good panel

**Must have**

1. **One character, alone.** No other people, and no hands, shoulders or heads of others cutting into the frame.
2. **The face clearly visible.** Front or three-quarter view, eyes visible and not hidden by hair, effects or objects.
3. **The whole head inside a square crop, with margin.** Keep the face and hair at least about 5% in from every edge, and
   more at the top. No top of the head cut off.
4. **No text over the character.** No speech bubbles, captions, sound effects or watermarks over the head and body.
   Text in a corner is only fine if a square crop can leave it out.
5. **Enough pixels.** Aim for at least 700 pixels across the square crop, and 1000 or more if the source has it. The app
   keeps up to 1536. It refuses pictures under 64 pixels, or more than 8 times longer than wide. It reads PNG, JPEG,
   HEIC and most other formats.

**Strongly preferred**

- **Head-and-shoulders or chest-up framing,** with the head filling roughly a third to a half of the frame's height. A
  face only 20 mm tall on the 200 mm sheet is hard to read from 550 mm away. Avoid wide shots with small figures, and
  extreme close-ups of just the eyes.
- **A plain or simple background:** flat colour, a soft gradient or white space. Webtoon panels often have one.
- **Strong contrast** between the character and the background, and a clear silhouette: hair, face and clothes as large
  shapes of clearly different lightness.
- **Even, clean light on the face.** Avoid heavy glow, smoke, rain, motion lines, speed blur, screen effects and dark
  night scenes.
- **A neutral or characteristic expression.** The picture should read as "that character" at a glance.

**Avoid**

- Panels that would need retouching to work.
- Extreme angles: from far below, from far above, or seen from behind.
- Busy crowd or city backgrounds behind the face.
- Very dark or very washed-out panels.
- Censor blur, low-quality scans and heavy compression blocks.
- Fine hatching or thin line art as the only thing that shows the features.

## What makes a good pair

- **Matching framing.** Both the same kind of shot, with the heads about the same size and in about the same place.
  The puzzle reads as A turning into B, which works best when the two line up. The design spec's advice is "choose pairs
  with matching poses and palettes".
- **Similar overall brightness.** A dark picture paired with a bright one makes the stray bits of each show much more:
  about 6 times more, measured on the earlier saw-blade tiles. The same is expected, but not measured, on V-ridges.
- **Similar backgrounds help** for the same reason.
- **A pair that means something is a bonus:** rivals, partners, or one character before and after a change.
- **A is the closed puzzle and B is after the twist.** Make the character people should see first A.

## If the puzzle is printed in black and white filament

The app has a **Black and white** button. Each spot becomes black if it is darker than mid-grey (lightness L\* 50) and
white otherwise. Black and white was found good for bold pictures and poor for paintings. To suit it:

- **The features must survive the cut at mid-grey.** Check that the eyes, mouth and outline of the face are still there.
  Use the script below.
- **Important lines must be thick enough to print.** A patch of one colour narrower than 0.4–0.8 mm is merged into its
  neighbour. On the 200 mm sheet that is about 1/250 of the crop's width: 4 pixels in a 1000-pixel crop.
- **Large plain areas help.** On V-ridges in filament, thin dark lines from the other picture show along the ridges in
  white areas: 1–5% of the view in the best case. Pairs with large plain areas, which the two pictures share, showed
  the least of it.

## A quick check you can run

This writes a black-and-white version of a crop, cut where the app cuts, and gives two numbers to compare between the
pair.

```python
# Usage: python check.py crop.png   (needs Pillow and numpy)
import sys
import numpy as np
from PIL import Image

path = sys.argv[1]
image = Image.open(path).convert("RGB")
rgb = np.asarray(image, float) / 255
linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
y = linear @ [0.2126, 0.7152, 0.0722]
lightness = np.where(y > 216 / 24389, 116 * np.cbrt(y) - 16, y * 24389 / 27)  # CIE L*, 0 to 100
Image.fromarray(np.where(lightness >= 50, 255, 0).astype(np.uint8)).save(path.rsplit(".", 1)[0] + "-bw.png")
print(f"{image.size[0]} x {image.size[1]} px, mean lightness {lightness.mean():.0f}, white share {(lightness >= 50).mean():.0%}")
```

The closer the two pictures' mean lightness and white share are, the better. The project hasn't measured a limit.

## What to hand back

- **The top 3 to 5 pairs, ranked.** For each pair:
  - Two files, `pair-1-a.png` and `pair-1-b.png`: square crops from the panel at its own resolution, saved as PNG. Crop
    only; no resizing up, filters, sharpening or removing bubbles.
  - The source: series, episode or chapter, and where the panel is in the episode, so the owner can find it again.
  - The characters' names, and which is A and which is B.
  - One or two lines on why the pair fits, and any doubts: a bubble near the edge, a small face, low resolution, a
    dark background.
- **Optionally,** one sheet showing every pair side by side, and the `-bw.png` versions if black and white is a
  candidate.

The owner will load the two pictures into the app, choose **Both whole, on diagonal V-ridges**, and judge the pairs in
the 3D viewer.

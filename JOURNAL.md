# Journal

What was tried, what happened and what was decided. Newest first.

**How sure is it?** **Built** means in the app with tests. **Simulated** means worked out on the computer.
**Read about** refers to someone else's work. The adjusted jigsaw's 3MF plates have been sliced in Cura. Physical
printing and assembly are still untested.

## Where things stand (25 December 2026)

| Part | State |
| --- | --- |
| Hinges and hinge test file | Built, not printed |
| 3D viewer, picture generator, batches, paper proof | Built |
| Release app: Create, Play and Print | Built. Runs from source, as an unsigned Mac app, and as a public Hugging Face Space. Printing is a beta and nothing has been printed. |
| Playable jigsaw | Built. Shuffle, drag or select and place, rotate, check placements, auto solve, and turn the loose board to picture B. |
| Adjusted hinged jigsaw | Built. Matching ridge caps and bases twist together. The chosen 4 × 4 model clears the continuous 0–90° sweep, including the pins and allowing for their intended press fits. |
| Cura plates for the adjusted jigsaw | Four single-filament tile plates and one pin plate. Cura 5.13 read and sliced all five. Physical fit is untested. |
| Two pictures of your own: large and small, side by side, or repainted | Built |
| Lid | Built, off by default. The preference now is **no lid** |
| Saw-blade tile tops | **Built** in the 3D viewer, off by default. Two loose test caps and paper or vinyl artwork ready, unprinted |
| Diagonal V-ridges | **Built** in the 3D viewer, off by default. **The best result for a puzzle with nothing extra:** 0.1% wrong in each view from 45° in the viewer, clean from 10–60° down and ±22.5° to the side, with sharp tips. Rounded tips for printing are built too: with 0.8 mm, 3.4% from 45° with 8 ridges and 2.3% with 5. Not printed. **In room light (simulated) they look as designed only with the light behind you and above your eyes**: a window to one side lays a checkerboard over both pictures, and most rooms add stripes along the ridges |
| Lens sheet over a flat print | Simulated only. Cleanest on screen, from 60–77.5° down, but needs factory precision |
| Masks spanning two tiles | Simulated only. The only way found that works from straight above, but dim and gridded |
| Two inks and a blue lamp | **Built** in the 3D viewer, off by default. Flat tiles and no cover, but the pictures lose their own colours |
| Film cover that slides after the turn | Simulated only. The strongest result so far. Print-at-home test pages are ready, not printed |
| Both pictures invented for the twist, with DeepFloyd IF | Simulated. Flat tiles and nothing else. 12 sheets in the 3D viewer, and the best 7 enlarged to print size. Research-licence only |
| Filament colours in 2 to 8 plastics | Square-tile export built for flat tiles and V-ridges. The **Black and white** palette works best with bold art. On 5 rounded V-ridges the simulated wrong-picture share is 1–5% with one-line colour patches and 2–10% with two-line patches. |
| **The pair to print** | Candidate 944000, the owner's black-and-white comic pair on 4 × 4 tiles of 50 mm, with 5 V-ridges at a nominal 10 mm pitch and 0.8 mm tips. A multi-filament export exists for the square tiles. The adjusted jigsaw is ready for a single-filament fit test. |
| Print files for saw-blade, lid and two-ink tiles; character training (Stage 6) | Not started |

**Printing.** Start with two neighboring adjusted tiles and their pin to check support removal, press fit and free
rotation before printing the full set. The two-colour picture print on the adjusted jigsaw is a later milestone.

**Open questions**

- Can the adjusted hinge be assembled easily after removing the supports? Can the neighboring pieces turn without
  rubbing or binding at either closed pose?
- Should **Auto solve** open the adjusted Layers model? It currently opens the original square-tile model, while
  **Layers** shows the geometry exported to Cura.
- Should there be a setting to move where black turns to white? Dark paintings need the cut lower than mid-grey, but not every one (19 December).
  The pair to print needed one picture cut higher, at L\* 75, which was done before loading it (24 December).
- Is "sit with the main light behind you, above your eyes" an acceptable condition for a ridged puzzle? Elsewhere it shows a checkerboard or stripes (19 December).
- Which is better on screen: V-ridges in full colour from a seat at the table, or two-ink flat tiles from anywhere with a lamp?
- Should V-ridges default to 5 ridges with 0.8 mm tips, which suit a printer, instead of 8 sharp ones?
- How sharp can a colour print service make the V-ridge tips, and does the colour change within 0.1 mm of the top?
- Do the two test caps print sharply enough, and can the folded strips reach the bottoms of the grooves?
- How do they compare with the sliding film on paper? Film works from straight above but is a loose part.
- Will a colour printer accept the ridge profile and keep the two colours separate at each tip? In simulation a filament printer can't, near the tip: 4–26% of the ridges' faces must share one colour (24 December). Whether a slicer keeps one-line colour patches on a thin ridge decides how much. The print files for the pair to print are ready to try this.
- An eight-picture batch has not yet run to the end; the one tried was stopped with five finished.
- How much would the enlarger's grain and the faint tile-edge lines show on an invented sheet printed at full size?

## 25 December, evening: phones, a calmer look, and room for a crowd (Built, not tried on a real phone)

The owner couldn't open the Space on a phone and plans to post it on Reddit.

- **Why it didn't open.** The Space was private, so a browser that isn't signed in gets a 404. A second problem was waiting behind it: the app kept each visitor's workspace in a cookie, and browsers can drop cookies inside the frame on huggingface.co. Every request after the first then failed. The page now notices and carries the same token itself.
- **New look.** Create, Play and Print share one plain style (`web/src/base.css`): white, ink, and one plum for what turns or is chosen. Create opens with the example puzzle in 3D, from the seat where both pictures are clearest, and turns it once from Summer to Winter. On a phone the board and all the pieces fit on one screen, and a dragged piece floats above the finger.
- **Phone photos.** The Space couldn't read HEIC and refused files over 12 MB. The page now shrinks photos before sending them. A browser that can't open HEIC itself, such as Chrome, still can't use one on the Space.
- **Speed.** The shape of a puzzle doesn't depend on its pictures, so each 3D model is built once and the pictures are put in afterwards as JPEGs (`export/release_models.py`). With 40 visitors at once on this Mac, the slowest model went from about 15 s, with some refused, to 0.15 s. A picture went from 2.2 MB to 0.5 MB. On the Space itself, 15 visitors at once then waited 5 to 8 s for Create, so the example's pictures are now remembered (134 ms became 32 ms here) and up to four puzzles are made at a time. Print files have their own queue. A visitor's pictures leave memory when their workspace is deleted.
- **Crowd.** Opening the page used up one of 128 workspaces for a day. There is now room for 1,000, and empty ones make way first.
- **Tests.** `web/tests/phone.browser.js` goes through the whole app by touch at four screen sizes with cookies blocked. `web/tests/session.browser.js` does it inside a frame on another site. GitHub's checks had failed because Chrome couldn't start there; they also took half an hour and now run as six jobs.
- **Safari.** The app ran through in WebKit, Safari's engine, on this Mac at 390 x 664 without errors. Its sliders were gray with a small handle, so the sliders are now drawn by the page and look the same everywhere.
- **Holding a piece.** Phones treat a finger held on a picture as a request for a menu, which would end the drag. Holding a piece now picks it up. Only simulated so far.
- **GitHub.** With other fonts, the header was 27 px too wide at 320 px, so the narrowest phones show only the mark.
- **Look at a model before or after downloading it.** Each download on Print has a **Preview**, and **View a downloaded model** opens a ZIP, 3MF or GLB again without sending it anywhere. Plates lie on the chosen printer's bed with a line every 10 mm. One plate in four colors held 115 MB of text, more than a phone could load at once, so `web/src/model-file.js` reads it in pieces (1.7 s on this Mac).
- **On simulated phones.** GitHub now runs the whole app in Chrome on an Android emulator and in Safari in the iPhone simulator, with touches that come from the phone's own system (`web/tests/device.phone.js`). It found two faults, both fixed: a slow press on an iPhone selected a button's words and ignored the press, and the page jumped while a photo was being read.
- **Types.** The page's JavaScript is now checked for type errors (`npm run types`, part of `check.py`). There were 131 messages and there are none now.
- **Public.** The owner made the Space public that night. The touch tests then passed on it without signing in.
- **Still open:** a physical iPhone and Android phone, and everything listed below.

## 25 December, later: the release app (Built, Space private)

One app now covers Create, Play and Print, following `RELEASE-PLAN.md`. The license is MIT. `prototype-2026-12-25` tags the version before it.

- **Create and Play.** Crop an example or two pictures of your own, make a 4 × 4 V-ridge puzzle, and play it in full color with a mouse or keyboard. If 3D isn't available, both still work with flat pictures. A project downloads as a ZIP and reopens in any copy of the app.
- **Print.** It fits plates to a rectangular bed and picks the best few of your spools for the slots you have, judged by the worse of the two views. The printer list has 342 models and a generic setup. Nearly all sizes come from OrcaSlicer 2.5.4's profiles, not from measuring printers. The Bambu Lab X1 Carbon and P1S are left out because a corner of their bed is blocked.
- **Hosting: Gradio on ZeroGPU,** decided by the owner because Docker Spaces need a paid plan. The puzzle uses only the CPU. The hinge clearance check took 76–83 s and held up other visitors, so it now runs once for the default puzzle when the Space is packaged. The first model then took 1.3 s on this Mac. Other puzzle shapes still get the full check.
- **Checked on this Mac:** the test suite, the hosted build under Gradio with two separate visitors, and the Mac app's start, export, quit and restart.
- **Live Space: Built.** `VG-Fishy/twisting-squares` runs privately on ZeroGPU hardware. The hosted smoke test passed against it in 6.1 s: two sessions created puzzles at once, neither could read the other's files, and a downloaded project reopened. It has not been tested after a restart.
- **Still open:** signing certificates, Windows, clean computers, trying the live Space by hand in a browser, opening the new plates in slicers, first-time users, and every physical print.

## 25 December: the adjusted jigsaw and Cura plates

The assembly page shuffles the loose ridge jigsaw. The same jigsaw tabs interfered when placed on moving carriers.
The quarter-degree comparison samples first found overlap at 0.5°. The adjusted design groups seams so the same local
profile matches its neighbors in both closed poses. For candidate 944000 that gives nine seam cycles, 18 rounded seams,
and tabs about 6.4–8.2 mm deep. The ridge caps and bases use the same footprints.

The clearance script checked 756 pairs over the continuous twist, with the 24 intentional pin press fits excluded.
The caps and bases move together in **Layers**. **Separate layers** lifts the caps for inspection, and **Compare
original outlines** shows the earlier interference.

Cura reported open mesh sections when it read the textured GLB. The Cura export now uses closed 3MF models in print
position. The four tile plates each hold four tiles with their ridges up. The pin plate holds 24 pins and two spares.
Cura 5.13 read the 3MFs and sliced all five plates, using supports for the tile plates. The adjusted print plates use
one filament. Both pictures remain visible in the browser preview.

See the [assembly and print guide](twist-puzzle/README.md#assemble-the-puzzle) for regeneration commands. The exact
check is in `twist-puzzle/projects/default/exports/jigsaw-944000/clearance.json`. The tested Cura ZIP is local at
`print-files/v3/cura.zip`.

## 24 December, later: multi-filament print files for square V-ridged tiles (Built)

**Why.** The owner means to print a V-ridged pair in black and white filament. The viewer showed how it would look, but
the app refused to make print files for it.

**Built** (`export/filament.py`, `core/filament.py`). **Make the print files** now works for V-ridges:
- **On their backs.** The tiles stand ridges up, because a ridge can't lie on its tips. Each 0.2 mm layer cuts across
  every ridge, as `reduce_ridged` already assumed.
- **Strips.** `reduce_ridged` now keeps the colour of every strip (each side of each ridge, in each layer, along each
  run) as well as the picture from above. The print files are cut from the same strips the viewer shows.
- **Solid colour.** Each strip is solid plastic from its tip line out to the valley. The last colour is whatever the
  others leave, so between them the parts fill the ridges exactly. The base is the face plate and hinges.
- **Closed parts.** Above the plate, neighbouring ridges touch only along the bottoms of the valleys. Strips of one
  colour can also meet only along an edge, like the squares of a checkerboard. A slicer that joins corners in the same
  place would then find edges shared by four faces. Two changes fix that:
  - The colours start one layer down, in the top of the face plate, where the ridges join.
  - The hidden walls between colours move by an eighth of a dot, differently on each side and in odd and even layers.
    Strips then either share a face or don't touch.
- **The rest of the export.** `preview.png` shows both views as the seat would see the printed strips. The notes give
  the layer height, where the colours start (14.8 mm above the bed), supports for the lugs, a prime tower and the
  number of filament changes (at least one for each layer with two colours). The command line takes V-ridged
  candidates too.

**On a real pair** (a black-and-white comic pair on 5 ridges of 10 mm with 0.8 mm tips, 0.4 mm narrowest patch, 4 × 4
tiles of 50 mm): one plate in about 5 seconds, 7 MB, about 300,000 triangles for each colour. The tiles stand 29 mm
tall, and the plate needs at least 71 filament changes. The preview matches the viewer: clean line art in the
mostly-black view, and thin diagonal lines from the shared tops in the white parts of the other.

**Checks.** Each tile's base and colour parts add up to the ridged tile with nothing doubled. A probe just inside each
face finds its strip's colour. All parts stay closed after loading joins their corners, and each tile sits in its own
place and the right way round. There are tests for the preview, the change count, the server and the command line.
Refactoring `reduce_ridged` left its result for that pair identical, bit for bit. The full test suite passes (1035 tests), and the browser test now presses Print on a V-ridged candidate and fetches its files.

**Multi-filament print tests still open**

- Does the slicer keep each one-line patch near the tips in its own colour?
- How much does printing take, with a filament change in every layer of the ridges?

## 24 December: the pair to print (decided by the owner, judged on screen)

**Decision.** The owner will print candidate 944000 in black and white filament: their own pair of comic pictures, each one
character's face, on V-ridges. Both scenes are dark (mean lightness about L\* 43 and 42), which matches them closely.

- **Shape:** 5 ridges of 10 mm on 4 × 4 tiles of 50 mm, with tips rounded to 0.8 mm, as recommended for printing.
- **Filament:** `#000000 #ffffff`, with a 0.4 mm narrowest patch (one line of a 0.4 mm nozzle), which leaves fewer shared tops.
- **Picture A was cut at L\* 75 before it was loaded.** At the app's mid-grey cut (L\* 50) its line art read poorly. Making
  black everything darker than L\* 75 made the lines bolder and the face clearer in the viewer. Picture B kept the
  mid-grey cut, which the owner already found right. The app was not changed: a picture that is already pure black and
  white keeps its own cut.
- **From the print files:** 16.9 apart in CIELAB on average, 4.3% of the ridges' faces share one colour at the tips, and
  making every patch long enough to print changed 0.9% of the faces.

The pictures are copyrighted, so they, the candidate and the print files stay on this Mac, out of git (`.gitignore`).

## 24 December: V-ridges in black and white filament (Built in the viewer; Simulated in room light)

**Question.** Can a home printer that changes filament print V-ridges in black and white? Would the pictures still read
in an ordinary room? Bold black-and-white shapes are about 100 apart in lightness, against at most 29 for the ridges'
checkerboard in room light, so they might stand up to it.

**The catch: ridged tiles print standing up.** Every layer cuts across every ridge. Near the tip, a layer's ridge is too
thin for its A side and its B side to be two colour patches. There both sides take one colour, and both views see it.
With two-line patches (0.8 mm) that is the top 26% of 8 sharp ridges' faces, or 13% with one-line patches (0.4 mm).
With 5 rounded ridges it is 13% or 4%.

**Built.** V-ridge candidates can now be shown in filament colours:
- **Strips.** Each tile is worked out as strips along each side of each ridge, one per 0.2 mm layer (`core.filament.reduce_ridged`).
- **Colours.** Each strip takes its picture's colour as the seat sees it. Where the ridge is too thin for two colours,
  both sides take the darker one. Runs too short to print take the nearer colour along the ridge.
- **Viewer.** It lays the result on the ridges as a picture from straight above, so the twist carries it with the tiles.
  The filament note gives the share of shared tops and suggests a 0.4 mm narrowest patch.
- **Still refused.** Print files for V-ridges, and filament colours on saw-blade tiles, lids and two-ink tiles.
- **Best colours.** **Find the best colours** now suits both pictures.
- **Tests.** The ridge profile is checked against the solid, along with the split at the tips, each side's picture as
  the seat sees it, the run clean-up, and the server and page in a real browser.

**Simulated, from the seat at 45°** (`research/vfilament/`). The wrong picture, view A / view B, on 5 ridges with 0.8 mm
tips, the shape recommended for printing:

| Pair | Before (split exactly at the tips) | Printed, 0.4 mm narrowest | Printed, 0.8 mm |
| --- | --- | --- | --- |
| zebra / study | 0.9 / 1.0% | 4.5 / 2.8% | 9.8 / 6.8% |
| sunflower / yin-yang | 0.9 / 1.0% | 4.5 / 1.5% | 9.6 / 3.2% |
| cat / spaceman | 0.3 / 0.3% | 0.8 / 1.1% | 1.7 / 2.3% |
| owl / eagle | 0.9 / 1.1% | 3.5 / 3.1% | 7.7 / 6.8% |
| Vermeer pair | 0.5 / 0.5% | 2.7 / 1.4% | 5.2 / 2.9% |

- **8 sharp ridges, the default, are worse:** 1.4–7.9% at 0.4 mm and 3–16% at 0.8 mm.
- **It looks like** thin dark lines along the ridges, making diamonds in the white parts of each view in the shapes
  of the other picture's black parts. With 8 sharp ridges at 0.8 mm the yin-yang can be traced in the sunflower's
  petals. Pairs with large plain areas, like cat / spaceman, suffer least.
- **Giving the tops the lighter colour** moves the wrong picture from one view to the other without making less of it.
- **In room light the shapes stay readable in every room tried.** The ridges' light and shade is as strong as the
  picture where the light is low or to the side. With a window on the left, whites are L* 40 on half the tiles and
  77 on the rest, and deep in the grooves white is as dark as black at the tips. Only a lamp behind you, above your
  eyes, leaves it clean. Black and white helps against the checkerboard, but not enough to drop that condition.

**Checks.** The study's ridge shape agrees with the meshes on 99.4–99.97% of pixels. Its share of rays landing on the
other view's side matches 18 December (1.9–2.1% with 5 rounded ridges, 3.8% with 8). Black and white is assumed to be
80% and 5% reflectance. The full test suite passes.

**Not done:** print files (since built, as solid strips rather than thin skins: see above); trying a real slicer on a
thin ridge in two colours; counting the shared tops in the viewing angle's share of the wrong picture.

Report, sheets, app pictures and script: `twist-puzzle/projects/default/research/vfilament/`, on this Mac only, and on
the Experiments page under "Printing in filament colours".

## 19 December: black and white filament (Built, judged on screen)

**Question.** How does the puzzle look in two filaments, black and white, and what is the best way to make the picture
two colours? Before this, two colours had only been tried with colours picked from the picture (17 December).

**Built.** A **Black and white** button under **Print in filament** sets 2 filament colours, `#000000 #ffffff`. The
puzzle shows them at once, and the print files follow as for any filaments. Each spot takes whichever is nearer, so black
takes everything darker than mid-grey (L\* 50). There are tests for the setting, the server and the page in a real browser.

**Four ways compared on five candidates (Simulated).**

| Candidate | Picked 2 | Black and white, nearest | Cut at the picture's own middle | 1 mm dither |
| --- | --- | --- | --- | --- |
| 920102 diver and owl | Clean | Clean, like a woodcut | Same (cut at 51) | Grainy |
| 7, the chosen one | Clean | Clean, and **ghost-free** | Same (cut at 51) | Grainy |
| 918731 Vermeer pair | Silhouettes | Half of B's face goes black | **Whole face, with features** (cut at 32) | Most tone, grainy, tile seams |
| 941000 redrawn girl | Blobs | **B's profile clearest** | Face, scarf and dress merge (cut at 27) | Grainy |
| 931000 own diver, kept | Patches | Patches | Patches | Grainy |

- **Bold pictures with plain shapes work well.** The generator's "bold simple shapes" style already makes them. In
  no. 7 the faint ghost of the other picture and the pale fish in the background drop out entirely. Both views come out
  cleaner than in full colour, though the fish are lost.
- **Where to cut matters most, and no one rule suits every picture.** Otsu's threshold on lightness fixed the Vermeer
  pair but spoiled 941000. So the button keeps the plain mid-grey rule, and a cut-off setting to judge in the viewer is
  the next step.
- **The dither isn't worth adding.** It keeps the most tone but looks grainy, the edge of every tile shows as a seam,
  and fine lines turn to dots.
- Sheets, numbers and the script are in `twist-puzzle/projects/default/research/blackwhite/`, on this Mac only.

## 19 December: V-ridges in room light (Simulated)

**Why.** The 3D viewer draws the pictures unlit, so it has never shown what a room's light does to ridged tiles. A new simulation lights the
closed puzzle as a room would: a height map from the app's own tile meshes, rays from the 45° seat, and the ridges' own shadows and one
bounce across each groove. Every light is scaled so that a flat tile gets 1. The app is unchanged, apart from a topic for the report on the
Experiments page.

**Result: V-ridges look as designed only with the light behind you and above your eyes.** Elsewhere the ridges lay two patterns of their own over both pictures.

| Room | Light on the faces seen (flat tile 1) | Even / odd tiles | Checkerboard | Stripes |
| --- | --- | --- | --- | --- |
| **Lamp behind you, above your head** | 0.62 | same | 0 | **3.6** |
| Lamp straight above | 0.36 | same | 0 | 6.5 |
| Ceiling light only | 0.44 | same | 0 | 14.5 |
| Window on the left | 0.49 | 0.14 / 0.85 | 29 | 26 |
| Window behind you, on the left | 0.68 | 0.41 / 0.95 | 16 | 37 |
| Window behind you | 0.86 | same | 0 | 42 |

8 sharp ridges, view A; B is the same with even and odd swapped. The last two columns are steps in lightness for a mid-grey (CIELAB L*), where 1 is
just visible side by side and 10 is plain at a glance. 5 ridges with 0.8 mm tips come within 1.5 of every figure.

- **A checkerboard under side light.** The faces each view shows point south-east on even tiles and south-west on odd ones, which is how
  V-ridges hide the other picture. A window or lamp to one side lights one set and not the other, and the pattern swaps at the twist. The saw-blade
  had the same (0.20 / 0.96). Shallower faces barely help, and the picture can't correct it, because it depends on where the window is.
- **Stripes in most rooms.** The seat sees each face only from about 40% of the way up. The lower part is deep in a narrow groove, and in the ridge's
  shadow whenever the light is lower than your eyes. A light behind you and above your eyes hides its shadows from you, like a camera's flash.
  The viewer's unlit pictures are exactly that best case.
- **Dimmer than a flat print.** The faces catch 14–88% of a flat tile's light, depending on the room.
- **Robust.** Bounce light from 0% to 50% reflectance changes the stripes by at most 4 and the checkerboard by at most 2. Gloss, light from below the
  horizon and you blocking the window were not counted.

Report, script and picture sheets: `twist-puzzle/projects/default/research/roomlight/` (`room-light.md`, `vermeer.png`, `cartoon.png`), on this
Mac only, and on the Experiments page under "Ridged tiles in room light".

**Not tried:**
- showing these rooms in the 3D viewer;
- weakening the stripes in the picture, darkening each face towards its tip by the ceiling-light amount, at a cost in brightness.

## 18 December: rounded V-ridge tips, for printing (Built, judged on screen)

**What.** No printer makes a truly sharp ridge, and colour print services ask for about 0.8 mm. A new setting, **Rounded tips,
V-ridges only** (`ridge_tip`), rounds each tip with an arc that meets both faces. It is 0 (sharp) by default, and at most a
quarter of the ridge width. The faces stay where they were, so the ridges get a little lower: 9.3 mm becomes 8.4 mm with
0.8 mm tips. Each half of the arc carries the picture of the face below it. Code: `core/ridges.py` (`top`, `build_vridges`),
`core/params.py`, `export/glb.py`, the web page. Saw-blades ignore it.

**Why some of the wrong picture shows.** From the seat, both views see the top of every rounded tip, so the half that belongs
to the other view shows the other picture. On paper that is about 0.42 × the radius for each ridge, against a ridge that looks
0.82 × its width across: 3.3% for 8 ridges with 0.8 mm tips. Only wider ridges, so fewer of them, or narrower tips make it smaller.

**Measured in the real viewer**, with 0.8 mm tips on 4 × 4 tiles of 50 mm (`research/vtips/run.py`). *Wrong* is the seat
finder's share of the wrong picture in A / B. *Off* is how far the sheet seen from 45° is from the picture wanted, before / after
the twist: the mean difference out of 255, with the sheet shrunk to 64 dots across. The pairs are examples 942000 (Vermeer) and 942012 (cartoon).

| Ridges | Width | Puzzle thick | Wrong from 45° | Clean looking down | Wrong 10° / 20° to the side | Off, Vermeer | Off, cartoon |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 8, sharp | 6.25 mm | 24.3 mm | 0.2 / 0.2% | 10–60° | 0.6 / 2.5% | 0.8 / 0.5 | 0.4 / 0.5 |
| 8 | 6.25 mm | 23.4 mm | 3.4 / 3.3% | 10–52.5° | 3.7 / 5.8% | 2.0 / 1.9 | 1.3 / 1.5 |
| 6 | 8.25 mm | 26.5 mm | 2.6 / 2.7% | 10–55° | 3.2 / 4.9% | 1.7 / 1.5 | 1.1 / 1.3 |
| 5 | 10 mm | 29.0 mm | 2.3 / 2.3% | 10–55° | 2.4 / 4.6% | 1.6 / 1.4 | 1.0 / 1.2 |
| 4 | 12.5 mm | 32.7 mm | 1.8 / 1.7% | 10–57.5° | 2.2 / 3.9% | 1.7 / 1.6 | 1.1 / 1.4 |
| 4, sharp | 12.5 mm | 33.6 mm | 0.2 / 0.1% | 10–60° | 0.6 / 2.4% | 1.0 / 0.8 | 0.6 / 0.8 |

The figures for 8 ridges match the earlier simulation (3.5%). The 10° at the start of each range is the slider's end. In
screenshots at screen size, the slivers mostly blend with their neighbours: with plain red and blue pictures, 0.2% of the sheet is
the wrong colour, and 2.4% (8 ridges) or 1.4% (4 ridges) is a mix. Taller ridges are a little further off on real pictures even
when sharp, so 4 ridges are no better than 5 on the two pairs.

**By eye** (`research/vtips/compare-*.png`, the middle of the sheet enlarged): faint thin lines along the tips, in the colours of
the other picture, making diamonds across each tile. Hard to see on the Vermeer, and plain as fine lines on the cartoon's flat
colours. Fewer ridges give fewer lines, each no wider.

**Plain-coloured tips: worse, not added.** Colouring the whole tip one colour doubles what shows, because then both halves are
wrong for both views: 7.3% grey with 8 ridges, 3.9% with 4. The tips show as bold diamonds, and the real pairs end up further off:
with 8 ridges the Vermeer is 6.2 off with tips in the mean of both pictures and 6.3 with near-black, against 2.0 with split tips.

**If the colour lands off the tip** (simulated on 17 December, 75° faces): with the boundary 0.1 mm to one side, the worse view
shows 5.2% with 8 ridges, 3.9% with 6, 3.3% with 5 and 2.6% with 4. So 8 ridges leave no room for a colour printer's error.

**The best seat had to change.** With rounded tips the viewer's best seat went to 10° down, the slider's end, because the lower
you look, the less of each tip you see. But the pictures are laid out for 45°, so from 10° they would look squashed and out of
line, which the dot count doesn't see. Each degree away from that seat now counts as 0.1% more of the wrong picture
(`web/src/seat.js`). With tips 45° stays the best, and saw-blade ridges that need another seat still get one.

**Checks.** Rounded tiles are single watertight pieces, and rounding only ever takes material away, so no tiles collide during the twist
that didn't before. The rounded faces are split evenly between A and B, with no level piece at the top. In the browser, 0.8 mm tips
lower the ridges to 8.44 mm, the size says 23.4 mm thick, and the seat panel reads 3% in A and 3% in B, clean. Full test suite
passes (1016, with the browser tests).

**Recommended, not decided.** For printing: 5 ridges of 10 mm with 0.8 mm tips (`ridge_width` 10, `ridge_tip` 0.8). That is
2.3% wrong from 45°, clean from 10–55° down, and 3.3% if the colour lands 0.1 mm off. It makes the puzzle 29 mm thick instead of 24.3 mm.
The defaults stay sharp, with 8 ridges.

## 18 December: V-ridges in the app (Built)

**What.** A new choice for two pictures of your own: **Both whole, on diagonal V-ridges** (`"own": "vridges"`). The ridges run
from corner to corner, both faces equally steep, mirrored on odd tiles. They use the saw-blade's width and height settings
(8 ridges of 6.2 mm on a 50 mm tile, 9.3 mm tall, faces 72°), and are cut off square at the tile's edges. The faces leaning
south-east on even tiles carry A, those leaning north-west carry B, and each end carries the picture that faces it. Pictures are
fitted exactly as for saw-blades. Code: `core/ridges.py` (`build_vridges`, `on_b`), `export/glb.py`, `server/app.py`, the web page.

**Viewer fix, for both shapes.** Ridge faces are now split into triangles no longer than 6 mm, so the pictures follow the
perspective instead of being spread straight across 50 mm triangles. Busy test pictures seen from the seat are now off by
0.7 of 255 on V-ridges and 0.9–1.4 on saw-blades.

**Measured in the real viewer, from 45°** (browser tests in `tests/test_viewer.py`, plain red A and blue B):

| | Saw-blade | V-ridges |
| --- | --- | --- |
| Wrong picture, 4 × 4, before / after the twist | 0.7% / 0.2% | 0.1% / 0.1% |
| Wrong picture, 3 × 5 | 1.4% / 0.6% | 0.2% / 0.2% |
| Viewer's seat finder at 45° | 2% / 1% | 0.17% / 0.15% |
| Good seats, looking down | about 30–47.5° (simulated) | 10–60° (10° is the slider's end) |
| Good seats, to the side | ±7.5° (simulated) | ±22.5° |

At 55° down V-ridges show 1.7% / 0.6%, at 60° 4.1% / 3.2%, at 70° 15% / 14%: the faces turned away start to show.

**Checks.** Every V-ridged tile is one watertight piece with the same hinges, on the same puzzles as the saw-blade. No tiles
collide or rub at any whole degree of the twist on 4 × 4, 3 × 5, 3 × 3 and five random puzzles. Before the twist every A face
leans towards the seat and every B face away, and after it the other way round. A and B faces have the same area. A candidate
keeps its shape of ridge whatever the settings are now. Full test suite and browser tests pass.

**Examples.** 942000–942061: the 16 pairs of `research/ridgepics` on V-ridges, two crops each, made by `ridgepics/vcandidates.py`.
Their pictures are pixel for pixel those of the saw-blade examples 940000–940061, so the two can be set side by side.
The improved saw-blade examples 940100–940161 were pre-bent for the old 50 mm triangles; with the finer triangles they are now
off by up to about 0.4 mm the other way. Their crops still hold.

**Not done.** The tips are sharp; rounded to 0.8 mm for printing they show about 3.5% of the wrong picture in simulation. No
print files or paper proof. The saw-blade's "too low to hide A" rule also applies to V-ridges, which is stricter than they need.

## 18 December: six more directions, judged against "print it and it works" (Simulated and Read about)

Six research agents each took one direction. The test: room light, no lamp, lid or loose part, and your own two pictures changed only as the twist needs. Nothing
was printed, and the app is unchanged except for four new topics on the Experiments page. All reports are on this Mac only, under
`twist-puzzle/projects/default/research/`.

| Rank | Idea | Wrong picture | Where it works | What it costs |
| --- | --- | --- | --- | --- |
| 1 | **Diagonal V-ridges** (new) | 0.17% / 0.13% from 45° | 20–60° down, ±22.5° to the side | Same 9.3 mm height as the saw-blade; still a colour-printed relief |
| 2 | Saw-blade tiles (built), with better picture mapping | 1.9% / 0.8% | 30–47° down, ±7.5° | Picture B only 55% as bright as A in room light |
| 3 | Diagonal lens sheet over a flat print | 0.1% / 0.3% from 60° | 57.5–77.5° down, ±15° | Each square must sit within 0.02–0.05 mm of its print |
| 4 | Black masks spanning two tiles, which never turn | 0–0.2% from straight above | Everywhere | Only 35–39% of the light; a coarse black grid; one assembly step |
| — | DeepFloyd starting from your own pictures | — | — | Repaints both pictures; fails "changes nothing more" |

"Wrong picture" is the share of the view, with A red and B blue, before / after the twist, on 4 × 4 tiles of 50 mm with the eye 550 mm away.

**Settled: nothing fixed to the tiles works from straight above.** Seen straight down in even light, a turned tile looks exactly like its own top view turned. For the
saw-blade and the V-ridge, wrong before plus wrong after came to 100%, the flat-tile limit. A seat at an angle is needed, unless something stays still while the tiles turn
(idea 4). The published work agrees: Sakurai and others measured no contrast at all from straight above.

### Diagonal V-ridges (Simulated): the best result so far

Report: `shapes/tile-shapes.md`; start with `shapes/contact-redblue.png`.

- **The shape.** Ridges with two equal steep faces, running diagonally across each tile, mirrored on odd tiles. A goes on the faces that point south-east, B on the faces that
  point north-west. Before the twist the seat looks at a tile from its south; after it, from its west. So each face family is seen from one side only.
- **Against the saw-blade, at the same height.** 0.17% / 0.13% wrong from 45°, against 1.9% / 0.8%. The good region is 8 times larger: 20–60° down straight on, and ±22.5° to the side at 45°.
  Two eyes and ±5° of head movement stay under 0.71%, against 2.7% and 8.2%.
- **Better in other ways.** No face overhangs. The ridge ends carry the right picture in each view (2.9% of each), where the saw-blade's ends show A in both.
- **Its limit.** Above about 60° the faces turned away start to show: 8.9% / 6.8% at 65°. Steeper faces push this back, at the cost of height.
- **Printable tips cost most of the gain.** Rounded to 0.8 mm across, which colour-resin services need: 3.5% / 3.4% with 8 ridges at 8.4 mm, or 1.7% / 1.7% with 4 ridges at 22 mm.
  Grey tips give 0.24% / 0.17% wrong, plus 4.2% of grey lines in a diamond pattern; not yet judged by eye. No tip shape hides the flat, because both views see a level top.
- **It still twists.** Sharp, 0.8 mm and 4-ridge versions: every tile one watertight piece, and no collision at any whole degree. A test relief 1 mm too wide did collide.
- **Fins, fin grids, pyramids and blocks all lose:** each has a face, top or floor that both views see. Pyramids show 24% of the wrong picture.
- **Checked.** The agent's camera gives the app's own 2.13% / 0.91% for the saw-blade, and agrees at two resolutions to 0.02 points.

### Your own pictures on saw-blade tiles (Simulated)

Report: `ridgepics/own-pictures-on-ridges.md`. 28 pictures in 16 pairs went through the app's own steps. In all 16, each view looks more like its own picture than the other.

- **Biggest flaw: the viewer.** Each tile face is two large triangles, so a picture can land up to 0.37 mm off. Splitting the faces into 12.5 mm pieces sharpens the
  Vermeers from the seat (likeness 0.79 to 0.94 for A, 0.92 to 0.96 for B).
- **Colour the plate sides at the gaps** with the picture they face: colour error at the edges falls from 2.6 to 0.9.
- **Tall portraits.** A 1:3 portrait lost its mouth and chin in all four crops. A crop that keeps the face inside the part you can see fixes it.
- **In room light, B is 55% as bright as A,** because the steep walls catch less light. The viewer's headlight hides this. The V-ridges may not have it, as both faces lean equally.
- **Made things worse:** pre-sharpening, blurring for a band of seats, aiming the picture at a 40° seat, and plain-coloured ridge ends.
- **Candidates** 940000–940061 are as the app makes them; 940100–940161 have the fixes. Start with 940028 against 940128, where the tall portrait gets its face back.
  Their pictures are in `ridgepics/proj/inputs`. Copy them into the project's inputs before using "go back to these settings".

### Lens sheets on flat tiles (Simulated)

Report: `lenses/lens-sheets.md`; start with `lenses/contact-60.png`.

- **The idea.** A clear sheet of tiny cylindrical lenses glued on each flat tile, over a print of thin strips. The lenses run diagonally, mirrored on odd tiles, as the
  published-work agent suggested. After the turn the seat looks through each lens from the other side, so it sees the other strips.
- **The cleanest pictures so far, on screen.** From 60° down: 0.1% / 0.3% wrong, both Vermeers whole and in full colour. Good from 57.5° to 77.5° down and 15° to the side.
  So the seat is steeper than for ridges, closer to looking straight down.
- **But it isn't "print it and it works".** Each square must sit within 0.02–0.05 mm and 0.1–0.2° of its print, the print must match the lens spacing within 0.2%, and the
  glue can be at most about 0.025 mm thick, with no air. That is factory work. Lens squares for one puzzle are about $25–35, from search snippets only.
- At 45° the diagonal lenses fail (7–30% wrong). Lenses running along the rows or columns work at 45° but only from 45° to 52.5°. A fly's-eye sheet was no better.
- Checked against the focus formula, against working by hand, and with no lenses, where it gives the flat-tile 50%.

### Moving parts driven by the twist (Simulated)

Report: `mechanisms/twist-mechanisms.md`.

- **A useful fact.** The line between any two tile centres never turns during the twist. The centres only spread out (50 to 70.7 mm apart) and come back.
- **So one mask can span two tiles and never turn.** It pivots on a post at one tile's centre, and the other tile's post runs in a 20.7 mm slot. No gears. A black 6.25 mm checkerboard
  then shows A before and B after, even from straight above: 0–0.2% wrong there, 0.8–1.4% from the seat, still clean with 0.3 mm or 1° of error.
- **The cost.** Only 35–39% of the light comes through, and the black grid is the first thing you see. 8 masks for 4 × 4, 2.1 mm thick, snapped on once like the pins.
- **Impractical:** turning prisms like a billboard's (about 180 parts), tiles that tilt as they turn (38° of tilt), and gears (3° of play gives 7% wrong).

### DeepFloyd starting from your own pictures (Simulated): no

Report: `anagrams/own/own-pictures.md`. Five ways, 128 small sheets and 34 at 256 px, on both pairs.

- **Both views came out whole and believable, but as new paintings.** Only the colours and the rough place of the head survive. In none of 142 sheets were both views more like their own
  picture than the other. Gentle settings leave the other picture's pieces; settings that hide them repaint faces, poses and objects.
- Pulling each view toward its original changed nothing visible. Starting from the large-and-small layout broke the small picture.
- Candidates 941000, 941010, 941020, 941030, 941100, 941110, 941120 and 941200 (the best, Vermeer, enlarged).

### Published work and products (Read about)

Report: `papers/prior-art-december.md`.

- **No one was found putting two given pictures on twisting squares.** Hobby models use two-colour geometric patterns.
- **No published method keeps two given photos** in an anagram. All are led by words.
- **Closest working example:** Sakurai and others (2018) printed tiny walls with a print-shop UV printer and showed two unrelated pictures by turning a sheet 90°, in room light.
  No online service was found that takes such a file.
- **Other leads:** a UV printer with a lenticular mode (eufyMake E1, about $2,000) could print colour ridges about 0.5 mm high; EPFL's metal line prints swap two pictures on
  a turn but need a light reflected in them and are patented. Patents to check before selling are listed in the report.

**Suggested next step:** put diagonal V-ridges in the app as a second tile-top choice, with the viewer fixes above, and compare them with the saw-blade on screen.

## 17 December: moving cells (Simulated): no help

Tried the idea from the entry below on both example pairs, at 4 × 4 and 8 × 8. Both pictures were cut into 1.6 mm cells, which could swap places up to 6% of
the sheet away. Each cell had to stay half like what was originally in its place.

- **The numbers improved a little.** The share of the sheet where the two pictures disagree fell from 47–57% to 37–47%.
- **What you see didn't.** Each view still shows the other picture as strongly as a plain average does, about half.
- **The moved cells cut up the Vermeer faces.** The face finder lost the girl on the 4 × 4 sheet.
- **Letting cells match freely turns one picture into the other,** as in the original: view A became 96–100% picture B.
- **Why:** each cell can be used only once. A dark eye in one picture needs dark cells nearby in the other, and there are rarely enough. When any nearby
  colour could be copied instead, the 16 December bound left only 2% mismatched.

Not added to the app. The report, script and pictures are in `twist-puzzle/projects/default/research/amenable/moving-cells.md`, on this Mac only, and on the
Experiments page. The plain average and the best setting are candidates 930000 to 931101 in the 3D viewer.

## 17 December: rearranging pixels, from the "Obama algorithm" (Read about)

Spu7Nix's video [How I Invented the Obama Algorithm](https://www.youtube.com/watch?v=9q1uC5FilOs) (27 November 2026). Its transcript couldn't
be read, so this comes from the code, [Spu7Nix/obamify](https://github.com/Spu7Nix/obamify) (MIT licence), `src/app/calculate/`.

- **What it does.** It turns any picture into another by moving its pixels, without changing any colour. Both pictures are cut into a grid of cells (128 × 128 by default),
  and each cell of the first is given a place in the second. The cost of a place is the colour difference, times an importance weight, plus a charge for distance
  moved. The weights come from a hand-painted map for the built-in face, and are even for your own target. Raising **proximity importance** keeps cells
  near home, for a gentler change.
- **Two solvers.** The exact Hungarian method, which is very slow for large grids, and a fast one: swap two random cells when that lowers the total, within a distance
  that shrinks by 1% each round.
- **How it applies here.** The twist is a fixed rearrangement, so the method can't choose where pieces go. Each spot on a flat sheet must still serve two
  pictures, and moving cells doesn't change that. What could carry over is letting small cells of **your two pictures** move a little before they are joined,
  so that each spot's two colours agree, with a slider like proximity importance for how far they may go. An earlier bound (16 December, below) left at least
  9% of the Vermeer 4 × 4 sheet unmatched with moves of up to 8 pixels. Larger moves were never measured; they would make the pictures look more like
  mosaics. Not tried.

## 17 December: filament colours (Built, not printed)

For a printer that changes filament (an AMS or an MMU). Set **Filament colours** to 2–8 in the new **Print in filament** section; 0 turns it off.

- **What it does.** The picture is reduced to a few colours. They are picked from the picture, or from your own filaments given as hex codes; with more
  codes than colours, the best ones are chosen. There is no dithering, because a filament printer can't place dots finely enough to mix them.
- **Each tile face is worked out on its own**, so no patch crosses the gap between tiles, and B stays exactly A twisted.
- **Patches narrower than 0.8 mm** take the colour of the nearest patch wide enough to print. That changes 0.4–5% of the picture. A few dots can stay
  narrower where three colours meet.
- **Print files.** **Make the print files** writes one 3MF a plate into `exports/filament-<no.>-<colours>/`. Each tile lies face down, with the picture in
  its first 0.6 mm (3 layers), split into one part for each colour, plus a picture of each colour and print notes. Saw-blade tiles, two-ink tiles and
  lids are refused for now.
- **Results.** Diver and owl (no. 920102) reads well in 2 colours, like a screen print; 4 add gold but leave grey fringes. The Vermeer pair (no. 918731)
  needs 4: in 2, the small girl is only a silhouette. The mean colour error is 7–13 in CIELAB, where 2.3 is just visible side by side.
- **Not yet:** the 3MF files have only been checked in code. They haven't been opened in Bambu Studio, PrusaSlicer or OrcaSlicer, or printed.
- `scipy` was added to `pyproject.toml` for it. Comparison sheets are in `twist-puzzle/projects/default/research/filament/`, on this Mac only.
- **Filaments you can buy.** The colours picked from the picture are often not sold as filament. **Add a common filament** lists 21 colours most
  makers sell, with typical hex codes; real spools vary. **Find the best colours** picks the best of them for the picture, as many as the colours
  set. Diver and owl gets dark grey and gold in 2; the Vermeer pair gets black, grey, dark grey and dark brown in 4. A quick search does this in about
  0.3 s. Against trying every set, it found the best set in 53 of 54 tests, and the other was 0.4% further from the picture.

## 17 December: both pictures invented with a pixel image model (Simulated)

The method of Visual Anagrams and Factorized Diffusion (see [Related papers](PAPERS.md)), with their image model,
DeepFloyd IF, medium size. At every step the model
looks at the sheet as printed and after the twist, each with its own words, and the two are averaged. The twist is the app's own. Same three pairs, style
and number of tries as the Stable Diffusion 1.5 test below.

- **It works where Stable Diffusion 1.5 didn't.** By eye, both pictures can be recognised on 7 or 8 of 12 sheets, against none of 12 before. The best are a
  diver's face-plate whose two portholes become an owl's eyes (diver and owl, no. 2), two sunflowers in a vase that become an owl's eyes (flowers and owl,
  no. 1), and leaves with a cat's face hidden in them (jungle and cat, nos. 1 to 3).
- **This is the plain flat-tile puzzle**, with no ridges, lid, lamp or cover. Both pictures are one sheet, so any flat colour print would do.
- **The cost is choice.** It invents both pictures from words and cannot start from your own. The two share their big shapes, such as round eyes in the
  middle of both, and one side is often weaker: the owl is always clearer than the diver.
- **The CLIP judge can't rank these.** It gave the best flowers-and-owl sheet −5.7, and some weak sheets more. Judge them by eye.
- **Too small to print as made.** The sheets are 256 pixels across, about 33 dots per inch on the 200 mm puzzle: enough for the viewer, too coarse for paper.
- **Enlarged to print size.** The papers' own enlarging step, Stable Diffusion's 4× upscaler (1.74 GB, not gated, OpenRAIL++ licence), took the 7 best
  sheets to 1024 pixels, about 130 dots per inch, in about 165 seconds each. On 4 × 4 tiles each tile is a whole 256-pixel block, so the twist stays
  exact. Only B's look could suffer, because the enlarger sees A alone. By eye it didn't: all 7 still read as both pictures after the twist, with sharper
  edges than plain enlarging. Clearest are jungle and cat no. 3 and diver and owl nos. 1 and 2. The enlarger adds a fine scratchy grain, and the faint
  tile-edge lines stay.
- **Faint straight lines** show along some tile edges.
- **Licence.** DeepFloyd IF is released for research use. Read its licence before selling anything made with it.
- About 52 seconds a sheet on this Mac. The download is 13.2 GB, of which the 11.5 GB text model is only needed once, to turn the words into numbers.
  `sentencepiece` and `protobuf` were added to the app's environment for it, not to `pyproject.toml`.

In the app they are candidates 920100 to 920303, one run for each pair, and the enlarged ones 920110 to 920313. The app can show them but not make
more, because its generator is for Stable Diffusion. The script, sheets and scores are in `twist-puzzle/projects/default/research/anagrams/`, on this Mac only.

## 16 December: two-ink tiles and a blue lamp in the app (Built)

Choose **Both whole, in two inks with a blue lamp** under **With two pictures of your own**. The tiles are flat, with no lid. **Show B** twists them
and switches on the lamp, and the **Blue lamp** box does it by hand. Nothing has been printed, and the inks come from one published set of readings.

- **A correction.** The entry below first said 5–10% of the wrong picture shows. For A in daylight that was too kind, because it was compared with a
  low-contrast copy. Compared fairly, 12–17% of the light and dark belonged to B.
- **Fixed by working out both inks together at every point.** How bright a point looks in daylight now depends on A alone, and how much blue light it sends back depends
  on B alone. B's share of A's light and dark is 0% in the simulation. Its blue and yellow tint is still there, and plain to see.
- **Under the lamp 5–7% is still A,** because the test leaves some white light in the room, 5% as bright as the lamp.
- **The cost is contrast.** A's darkest parts are a mid grey-green, not black.
- The strength of the yellow ink is a setting, 0.75 to start with. More makes B clearer and A paler.

## 16 December: ideas from the papers (Simulated)

Read the seven papers in `PAPERS.md` and tried four ideas. In every test, view B is the one flat sheet after the actual twist.

- **A different ink for each picture works.** Painting A is in cyan and painting B in yellow. In daylight A is whole, with pale patches of B. After the twist, a blue
  lamp shows B whole. The wrong picture makes up about 5–6% of B, and 12–17% of the light and dark in A (corrected: see above). With a red lamp for A as well, that falls
  to 1% for A and 5% for B in a dim room.
- **The cost is colour.** A is green, yellow and blue, and B is shades of blue. Deep blue light is also dim and hard to see detail in, which the figures don't count. Xerox
  has shown two pictures on one sheet this way, without the twist.
- **One picture from afar and one up close:** both can be recognised, and neither is clean.
- **Painting the leftovers as cloth, flowers or fruit** with Stable Diffusion 1.5 failed in all eight trials. Gentle settings left the stray eyes, and strong ones damaged the faces.
- **Inventing both pictures** gave no good pair in 12 tries. The owl or cat nearly always came out well and its partner broke up. Easy partners (flowers, jungle) did no better
  than a diver, and repeating the middle steps, as LookingGlass does, made no clear difference.

**Not tried:** PTDiffusion's own method for hiding a given picture in a scene, and the pixel-based image model the first two papers used, which is a large download
(tried 17 December: see above).

The report (`twist-puzzle/projects/default/research/papers/ideas-from-papers.md`) and its pictures are on this Mac only. It also shows on the Experiments page.

## 16 December: follow the eyes through the twist (Simulated)

Marked the eyes, nose and mouth in the four paintings and tested the new experiments in order, using an exact twist for every preview.

1. **Choose the crop by where the other face lands.** The worst overlap on Vermeer 4 × 4 fell from 87% to 50%, but a stray eye went into the dark
   background. Scoring the actual renders and charging for fragments in quiet areas worked better. The worse view’s RGB error over eyes, nose and
   mouth fell from 24.15 to 23.45 on Vermeer 4 × 4 and 35.89 to 30.82 on Seasons 8 × 8, out of 255. Stray features still show.
2. **Correct the spots where faces cross.** The masks covered 4–7% of a sheet. Within them, 70–88% of pixels had at least one channel too far apart
   for one colour to come within 16 levels of both targets. Small corrections usually helped one view more than the other. Both sets of facial
   features improved in only one of eight cases.
3. **Denoise both views with the same local correction at every step.** Cached Stable Diffusion 1.5, tested on two pair and grid settings with
   two seeds each, changed the result of the simple colour repair by less than one RGB level RMS across the sheet.

The experiments and results (`twist-puzzle/projects/default/research/amenable/landmark-experiments.md`) and
the Vermeer render comparison (`twist-puzzle/projects/default/research/amenable/out/render-rerank-vermeer-4.png`) are on this Mac only.

## 16 December: small edits before making a flat puzzle (Simulated)

Tried shifting and lightly editing both original paintings before joining them, on Vermeer and Seasons at 4 × 4 and 8 × 8. Each preview
uses one flat sheet and the actual twist. The amount the two targets agree, the visible seams and the quality of the finished faces are separate checks.

| Input edit | Result |
| --- | --- |
| Pan up to 3%, scale up to 4%, rotate up to 3° | The Vermeer 4 × 4 targets’ RGB difference fell from .212 to .197. Both views’ seams softened. One Seasons seam score worsened. |
| Add smooth brightness offsets of at most 8 out of 255 | Tile-border error fell 17–24% at 384 pixels in the four fixed-crop cases. It fell 9–20% when the same offsets were applied at 768 pixels. |
| Combine framing and brightness | On Vermeer 4 × 4 the border error fell from 26.08 to 16.27 before the twist and from 33.66 to 24.44 after. Both faces still have stray features. |
| Limit local warps and pin prominent subjects | Less than 1.5% better target agreement with the subject pinned. Letting the entire subject move lowered the difference more and increased error in both finished views. |
| Learn a separate colour palette for each target | Larger changes made the inputs agree more and left the second view further from its original. The turned fragments still show. |
| Inpaint just the conflicting background with cached Stable Diffusion 1.5 | At two strengths and seed 0, simply matching broad background colours gave better agreement for both pairs. The finished pictures were nearly identical. |

Even an optimistic ±8-pixel shift in both originals and ±16 levels per colour channel leaves at least 9.05% of the Vermeer 4 × 4 sheet outside
that edit budget on the earlier generator crops. That calculation permits each pixel to move independently. Try scoring where stray eyes and mouths
land when choosing the crop. This would favour the frames that keep unwanted features clear of the intended face.

The report, scripts and measurements (`twist-puzzle/projects/default/research/amenable/new-input-edits.md`) and
the combined Vermeer comparison (`twist-puzzle/projects/default/research/amenable/out/new-combined-vermeer-4.png`) are on this Mac only.

## 16 December: can the generator keep both faces on flat tiles? (Simulated)

**Still no clean pair.** The earlier experiments bent the pictures, simplified their colours, protected the faces or turned the whole sheet after
the twist. On the 4 × 4 Vermeers, strong bending reduced the root mean square colour difference between the two targets on the same sheet
from 0.235 to 0.100 on a 0–1 scale. It also stretched the faces. Turning the whole sheet moved stray eyes onto clothing.

In all ten earlier Vermeer repaints, across 4 × 4 and 8 × 8 grids, the Mac found a face only in A. The unfinished second method now has
three trials on the same 4 × 4 crop, all with seed 0. Every result is one sheet shown before and after the actual twist.

| Repaint | Face detected | What shows |
| --- | --- | --- |
| Earlier version at strength 0.8 | A only | A keeps the blue turban. B is scrambled. |
| Give more weight to whichever view is further from its target and restore contrast | B only | B looks convincing, but its eyes and mouth lie sideways in A. |
| Also let each patch favour the picture that needs its detail | B only | Blue cloth cuts across B’s eye. A has a sideways mouth on the cheek. |
| Also mix 15% of each original crop back in at each step | Neither | Both faces are blurred and broken. |

This is one pair and one seed. The first new run changed two things at once. It shows the second portrait can win, but doesn't establish why.
The face detector missed both faces in the starting collage, so look at the pictures too. The app is unchanged.

## 16 December: two loose caps to try before making sixteen (Simulated, print files ready)

**Try this first for a puzzle without a cover.** In `twist-puzzle/projects/default/exports/cap-test/`, print `cap-pair.3mf` flat side down
and `cap-art.pdf` at actual size on Letter paper or printable vinyl. Check the 50 mm line. The page has the folds, two optional end pieces and instructions.
Use paper first to check the fit. Check that the eyes in *Girl with a Pearl Earring* line up across the strips. Lift the caps, turn them in opposite
directions and put them back 0.8 mm apart. Look for pieces of the face in *Summer*. Both are close-ups for this pair alone.

The caps are mirror images, each 49.2 mm square with a 1.5 mm base and eight sharp ridges 9.225 mm high. **No hinges or locating pegs.**
The file reopened as two watertight solids. A test encoded coordinates as colours in a PDF and checked 288 points across all 32 panels against the view from
45° and 550 mm. Real tip rounding, folds and adhesive thickness could still spoil it.

## 16 December: what happens when resin tips are flattened (Simulated)

**A 0.5 mm flat is a poor starting point.** Cutting 0.75 mm off all eight ridges on a 49.2 mm cap gives 0.5 mm across the six middle tops, but
0.395 and 0.605 mm at the ends. The height left is 8.475 mm. The flat tops show in both pictures. Even redrawing them all exactly 0.5 mm wide
and sharing them in the same proportion on every ridge leaves at least 5.55% wrong in the worse view at the original 8° wall lean.

On a 4 × 4 sheet, count how much visible coloured area belongs to the other picture. Aim for at most 5% in **each** view. For the flat tops
below, each picture continues halfway across the top from its own side.

| Ridges per cap | Tip width | Wall lean | Height above base | Wrong before / after at 45°, 550 mm | Worst before / after across the extra tests |
| --- | --- | --- | --- | --- | --- |
| 8 | Sharp | 8° | 9.225 mm | 2.34% / 1.07% | 3.10% / 1.23% (eye only) |
| 8 | 0.5 mm | 13° | 10.17 mm | 4.44% / 4.68% | 6.88% / 6.41% |
| 5 | 0.8 mm | 13° | 16.27 mm | 4.41% / 4.65% | 6.28% / 5.82% |
| 4 | 0.8 mm | 15° | 21.85 mm | 3.57% / 3.82% | 4.87% / 4.84% |

The extra tests moved the eye 4.7° either way (about 32 mm) and shifted every colour boundary on the tops by 0, ±0.05 or ±0.10 mm.
Each column takes its own worst result. These are assumed errors. Even with perfect colour placement the five-ridge version reached 5.33% before the turn
from the side. No glare, shadow, blurred ink or gaps in the artwork were counted.

**Cost of the extra margin.** The last design would use about 509 cm³ for 16 solid caps including the bases, up from 237 cm³ with sharp tips.
The earlier resin price estimate would no longer apply. Check a sample before ordering a set. The app still uses sharp ridges.

## 16 December: where to order the sharpest colour print (Read about)

For the 16 ridged caps in full-colour resin. No files were uploaded, so there are no real quotes yet. Figures are each company's own.

| Website | Printing | Takes our pictures as | Watch out for |
| --- | --- | --- | --- |
| **[Shapeways](https://www.shapeways.com/materials/high-definition-full-color)** (first choice) | Mimaki, over 10 million colours, [20 µm layers at best](https://mimaki.com/product/3d/3d-inkjet/3duj-553/specification.html) | [Zip of OBJ, MTL and PNG, under 64 MB](https://support.shapeways.com/hc/en-nl/articles/17000648918300-How-to-upload-your-3D-model) | No price published; details under 0.8 mm may not survive |
| [JLC3DP](https://jlc3dp.com/help/article/full-color-resin) | [About 10 million colours, 21 µm layers at best](https://jlc3dp.com/help/article/what-is-wjp-3d-printing) | [Zip of OBJ, MTL and PNG, or 3MF; 4K pictures advised](https://jlc3dp.com/help/article/instructions-for-placing-full-color-printing-orders) | US duty, 40% when last updated in March |
| [SNL Creative](https://snlcreative.com/services/3d-printing/polyjet/) | Stratasys PolyJet, over 500,000 colours, 14–20 µm layers, 600 dpi | 3MF, or zip of OBJ, MTL and picture | Instant quote tool or email |
| [Xometry](https://www.xometry.com/capabilities/3d-printing-service/polyjet-3d/) | Stratasys PolyJet, over 600,000 colours, 25 µm layers | [3MF online, other formats by review](https://www.xometry.com/resources/3d-printing/full-color-3d-printing/) | Asks for rigid features of 1.27 mm or more, so ridge tips may be refused |

**Why Shapeways.** [FacFox](https://facfox.com/docs/kb/full-color-3d-printing-showdown-5-technologies-compared), which sells all these kinds of print, puts Mimaki and JLC3DP's kind ahead of PolyJet for sharp colour, and Mimaki first on
faces. SNL's layers are the thinnest, but the difference is a few thousandths of a millimetre.

**Source detail also limits the print.** Across a 200 mm sheet the example paintings have at most 960 dots (about 120 per inch), and the second Vermeer only 534 (about 68). The app enlarges them to 1536, which adds
no detail. 4096 dots would be about 520 per inch.

**Correction after checking the guides.** None of these suppliers explicitly approves the proposed 0.5 mm tapered tips.
[Shapeways](https://www.shapeways.com/materials/high-definition-full-color) lists 0.8 mm relief and 1 mm walls.
[JLC3DP](https://jlc3dp.com/help/article/wjp-products-design-guidelines) lists 1.5 mm walls at 50 mm. Ask how the ridge is classified.
The resin version still needs a suitable tip profile and a coloured OBJ or 3MF export.

## 16 December: how to make saw-blade tiles, and the cost (Read about)

For one 4 × 4 puzzle, prices seen on 16 December 2026, for a buyer in the US. Totals are estimates from published rates, and hours are guesses.

| Way | Picture | Risk | Work by hand | Cost with a filament printer | Cost without |
| --- | --- | --- | --- | --- | --- |
| **One-colour caps with printed vinyl on them** | Sharp, thin seams | Fiddly | 7–9 h | **$35–55** | $55–160, printed at a library |
| Caps in four mixed filament colours | Grainy | Unproven | 2–3 h | $15–20, if it prints four colours | About $920 |
| **Caps in full-colour resin, ordered** | Best | Thin tips may break or be refused | 3 h | **$280–315** | $290–370 |
| Whole puzzle in full-colour resin | Best | Hinges likely to fail | 2 h | $830 or more | $830 or more |

**First choice: vinyl on separate caps.** Print the hinge tiles and the ridged tops apart, both in one colour. Print the pictures on vinyl, and cover each ridge with its own small piece, folded once
at the top. One long folded strip for a whole tile would add up 15 folding errors.

**If quality matters more: the same hinge tiles with resin caps.** Held on with thin tape, so the vinyl caps can be swapped for them later.

**What would change in the model** (not built)

- Caps as their own parts, on a 1.5 mm base, with the plate cut from 3 to 1.5 mm and two pegs to line them up.
- Caps 49.2 mm wide, not 49.6. Vinyl on two facing walls would otherwise close the 0.4 mm gap. Tried in the viewer: both pictures stay clean (2% and 1% wrong), but the seams between tiles show more. Black plastic
  should hide them better.
- The long folded strip would be 170 mm, not the 172 mm noted below.
- Only the front ends of the ridges show from the seat, so 16 end pieces are enough, not 32.

**Why not the others.** Coloured resin needs [1.5 mm around moving parts](https://jlc3dp.com/help/article/wjp-products-design-guidelines), and these hinges have 0.2–0.5 mm. Printing ink straight onto the ridges blurs
below the tips, and can't reach a wall that leans out. Heat transfer would soften the plastic.

**Weakest figure:** the resin price, $0.754 per cm³, is what [one figurine seller says it pays JLC3DP](https://nendo.world/articles/custom-figurine-cost). [FacFox](https://facfox.com/docs/kb/full-color-3d-printing-showdown-5-technologies-compared)
lists $1.20–1.50, which would make resin caps about $430–560. Both include [40% US duty](https://jlc3dp.com/help/article/us-tariff-policy-faq), last updated in March.

**Cheapest test, under $5:** print one cap of each mirror type, cover them with vinyl or paper, and turn them by hand.

The full report, with every source, is `twist-puzzle/projects/default/research/fabrication.md`.

## 16 December: the best angle for saw-blade tiles (Built)

**Viewing angle**, beside the 3D puzzle, has sliders for how far down you look and how far to the side you sit. It marks the good angles, where at most 5% of either view is the wrong
picture, and says how much shows from the angle you are at. It works this out by drawing the slopes red and the walls blue and counting dots, for an eye 550 mm away.

For the default tiles the best angle is **45° down, straight on**. Anything from 30° to 47° down, or up to about 7° to either side, is good.

| Looking down, straight on | Wrong picture before | Wrong picture after |
| --- | --- | --- |
| 30° | 4.9% | 0.3% |
| 40° | 2.8% | 0.3% |
| **45°** | **2.1%** | **0.9%** |
| 50° | 1.6% | 7.4% |
| 60° | 1.0% | 34.5% |
| 90°, straight above | 0.5% | 99.3% |

**It gets bad quickly above about 48°,** because you then look over the walls at the slopes behind them. Below 45° it gets worse slowly. So if in doubt, sit lower.

**The ridges change it**

| Ridges | Best angle | Good angles | Wrong picture at the best |
| --- | --- | --- | --- |
| Height 1.3 times the width | 42° | 27–45° | 2% and 1% |
| Height 1.5, walls leaning 8° (the default) | 45° | 30–47° | 2% and 1% |
| Height 2.5 | 55° | 40–57° | 2% and 1% |
| Height 1.5, walls leaning 15° | 37° | 20–42° | Under 1% in both |
| Height 1.5, upright walls | 45° | None | 9% and under 1% |

- **Walls leaning 15° are the cleanest found,** and forgive sitting up to 10° to the side. But the pictures are still laid out for 45°, so they would look a little jagged from 37°. Not looked at by eye.
- **A 400 mm sheet has no good angle** from 550 mm away: 10% and 8% at best. At 200 mm, 4 × 4 and 8 × 8 tiles are equally good.
- **A slip on the way:** the first count gave 2.2% after the twist at 45°, not 0.9%. The ridges lined up with the rows of dots. Tipping the drawing fixed it, and a count with six times finer dots agrees.

## 16 December: saw-blade tiles in the app (Built)

In the app, choose **Both whole, on saw-blade tiles**. It needs two pictures of your own. **Show A** and **Show B** tilt the view to the seat: 45° above the table, 550 mm away.

**Result.** Both painting pairs show whole from the seat, before and after the twist, on 4 × 4 tiles of 50 mm.

| In the real viewer, with a plain red A and a plain blue B | Wrong colour before | Wrong colour after |
| --- | --- | --- |
| 4 × 4 tiles of 50 mm | 0.7% | 0.2% |
| 3 × 5 tiles of 30 mm | 1.4% | 0.6% |

**By eye, from other angles**

- From 30° above the table, A is a little jagged and B is fine.
- From 25° to the side, A has streaks of B on every other tile. B has jagged edges.
- From straight above, A is readable but zigzag, and B is scrambled.
- From the seat, thin light or dark lines show where some tiles meet.

**It still twists.** At every whole degree, no two parts overlap, pins included. Gaps between tiles, measured every 15°, never
fall below the smallest one set. Tried on 4 × 4, 3 × 5, 3 × 3 small tiles and five random sizes.

**What was learned**

- **The picture has to be laid out for the seat.** Pasted on straight down, it would look stretched on the ridges. So each point takes the colour of a flat picture
  halfway up the ridges, as seen from the seat. That picture is a little larger than the sheet, so a strip of about 2% is lost at the left and right edges.
- **First try:** the picture was exactly as large as the sheet. The nearest walls reached past its lower edge, which left a smeared strip along the front of B.
- **More tiles don't make it clearer,** unlike the flat ways. The default 4 × 4 is enough.
- **The ends of the ridges show.** Their saw shape faces you before the twist. They cover 5.0% of view A on 4 × 4 tiles of 50 mm, and 7.9% on 8 × 8 of 25 mm. The model colours them with A, but a folded
  paper strip would not reach them.

Screenshots of both pairs are in `twist-puzzle/projects/default/research/`: `saw-blade-vermeer.png` and `saw-blade-seasons.png`.

## 16 December: a cover that slides after the turn (Simulated)

**Idea (the owner's).** Print the *difference* of the two pictures. After turning the tiles, slide a cover to bring back picture 1 or picture 2.

**Result: it works, if the cover slides by a whole number of tiles.** The cover is a see-through film printed with its own pattern. Film and tiles together show
picture A. Turn the tiles, slide the film, and they show picture B.

| Version | Wrong picture showing | Contrast kept | By eye |
| --- | --- | --- | --- |
| Flat tiles, no cover (plain average) | 15–55% | 56–67% | Both pictures at once |
| Film stays in one place | 15–38% | 41–68% | Plain patches of the other picture |
| Film slid half a tile | 0–9% | 48–74% | Patches and a plaid pattern remain |
| Film slid one tile | 0–3% | 53–79% | Clean on *Summer* and *Winter*, some patches on the faces |
| **Film slid two tiles** | **0–1%** | 54–86% | **Nearly clean on both pairs.** Dark areas turn dark grey |

Both painting pairs, on 4 × 4 and 8 × 8 tiles, 200 mm wide. "Wrong picture" is how strongly the other picture shows, compared with the right one.

- **Neither part gives the pictures away.** The film alone is a jumble (it matches the paintings 0.19–0.29, where 1 is perfect). The tiles alone are mostly a jumble too, though parts of
  picture A can be made out (0.55–0.61). This was the lid's weakness, and the film doesn't have it.
- **Why whole tiles.** Each slide and turn links points of the tiles and film into chains. If the film stays still, every chain is a closed ring, and a ring can match both
  pictures only by luck. At half a tile, 25% of the points are still in rings. At one and two tiles, none are, so with perfect ink both pictures would come back exactly.
- **What is left is an ink problem.** Ink can only darken, so some spots would need to be lighter than clear film. Making both pictures paler helps a little.
- **It must line up.** At 0.3 mm out of place, edges look engraved and thin lines show between tiles. The pictures are still whole. Finely detailed paintings suffer most.
- **The film is wider than the puzzle** by the distance it slides: 50 mm more for two tiles of 25 mm.

**A second kind: a checkerboard cover that never slides.** Half the squares are clear and half are black. Turning a tile 90° swaps the squares under the clear ones with those
under the black, so the turn does all the switching. With 2.5 mm squares it is exact when lined up, and shows 4–19% of the wrong picture at 0.3 mm off. It halves the light, and the squares are
easy to see up close. It needs an even number of squares across each tile.

**Corrected on the way.** The first run tried slides of 2.5 mm and half a tile. Half a tile scored well, but its picture still showed patches. The limits of ink were blamed first. Following the chains showed that the slide distance was the main cause.

**Not checked:** real printer inks and transparencies, glare, the gap between film and tiles, and how the cover is held and slid.

**Cheapest test: ready, not printed.** Two PDFs, one for paper and one for a see-through sheet. No 3D printer needed. Sheet 1 shows the tiles before the turn and sheet 2
shows them already turned, so the same film can be tried on both without cutting anything. Sheet 3 is a mat for cut-out tiles.

- **Checked on the computer only,** with a guess at three home printers (photo, plain and weak). The wrong picture showed 0%, but the pictures were paler: about 39–65% of the contrast was kept.
- **By eye,** faint patches of the other picture still show in the dark backgrounds.
- **Two grey strips** on the pages should join into one even grey. If they don't, real inks add up differently from the simulation.

## 16 December: saw-blade tile tops (Simulated, then built: see above)

**Idea.** The top of each tile is a row of ridges. Slopes carry picture A, steep walls carry picture B. The ridges run up and down the
page before the twist, so a person sitting at the table sees only slopes. After the twist the walls face them. Walls face
west on even tiles and east on odd ones, because the two kinds turn opposite ways.

**Result.** Both paintings show whole, in full colour, in ordinary light, with no loose part.

Best shape found: 8 ridges on a 50 mm tile (4 on a 25 mm one), ridges 1.5 times as tall as they are wide, walls leaning out 8°. Seen from 45°
and 550 mm away, the wrong picture covers 2.3% of the view before the twist and 1.2% after.

| Seat (rougher run) | Wrong picture before | Wrong picture after |
| --- | --- | --- |
| 35° above the table | 4.2% | 1.0% |
| 45° | 2.6% | 1.6% |
| 55° | 1.8% | 19.0% |
| 45°, and 12° to the side | 6.9% | 3.3% |
| 45°, and 25° to the side | 19.0% | 7.1% |
| Almost straight above | 0.7% | 96.2% |

**So it is a puzzle for a table and a seat.** It does not work flat on a wall, or from straight above.

**Does it twist?** Yes, in the solid model. On 4 × 4 and 3 × 5 tiles of 50 mm, and 8 × 8 of 25 mm, every tile is one solid piece and no two
overlap between 0° and 90°. Rubbing and pins were not checked.

**What went wrong on the way**

- Leaning the walls alone made the view after the twist worse, because the slope then showed under the next ridge. Taller ridges fixed it.
- The first solids fell into 5 and then 10 pieces. One clean outline, sunk 1 mm into the plate, made them whole.
- Small white gaps showed at some tile corners in the pictures. The app makes the outermost wall of each tile upright to close them.

**Still open**

- **Printing:** tiles print face down today, which ridges rule out. Print them another way up, or print the ridges as a cap and glue it on. (See the entry on cost above.)
- **Colour:** one folded paper strip per tile with strips of A and B in turn (about 172 × 50 mm for a 50 mm tile), or several filament colours.
- **Size:** ridges add 9.3 mm, so a tile is 24.3 mm thick, not 15 mm.

**Closest published work:** [Sakurai and others, 2018](http://ksakurai.sakura.ne.jp/SG18/SG18_pv/fabricating_reflector_sig2018_fin2.pdf). Small walls
over a colour floor show two unrelated pictures at exactly 0° and 90° in room light. It also fails from straight above. It was made on a
720 dpi colour printer, not a home filament one.

## 16 December: one-colour relief under a lamp (Simulated)

**Idea.** Thousands of tiny slopes catch light from one lamp. Each slope is set so its brightness gives A before the twist and B after it.

**Result.** Both paintings are recognisable from straight above, but grey, low in contrast and striped. With 2 mm cells, each view matches its own painting 0.74–0.82
and the other 0.37–0.51, where 1 is a perfect match. The two paintings already match each other 0.47 and 0.60. The relief was 9–11 mm
deep, and as little as 4.5–5.7 mm in other settings with similar scores.

**Verdict.** It needs a fixed lamp and a dim room, and gives up colour. Kept as a one-filament option.

**Published work:** [ShadowPix, 2012](https://cdfg.mit.edu/pdf/journal/2012-bermano-shadowpix-multiple-images-from-self-shadowing.pdf) uses wall shadows and shows up to
four pictures. No one was found to have done it on a home filament printer.

## 16 December: why flat tiles can't hide the stray pieces (Simulated)

A flat tile shows the same ink before and after the twist. Whatever is printed, the errors in the two views together can't
drop below half the difference between the two pictures, and a plain average already reaches that. So a flat sheet can only **move** stray pieces or **soften** them.

- **Dots, halftones and hatching don't help.** The eye blurs them to the same tone whichever way they are turned.
- **Fading the leftovers** was tested: each view keeps the edges that matter to it and the rest melts away. Edges are softer, but stray faces and
  cloth are still plainly visible.

There are two ways out: give the surface a shape, or put something on top.

## 16 December: what others have done (Read about)

Three searches: AI generators, classic picture mixing, and shaped surfaces. **No one was found who makes two chosen pictures appear on
twisting squares.** Pages were mostly read through a summarising tool, so check the wording before quoting. Nothing here was run on this Mac.

**AI generators.** All of them paint a new picture, and none keeps two given ones.

| Work | Why it matters | Catch |
| --- | --- | --- |
| [Visual Anagrams](https://github.com/dangeng/visual_anagrams) | Its code has this exact motion, called `square_hinge` | Text only; its image model is for research use and needs about 13 GB |
| [Diffusion Illusions](https://diffusionillusions.com) | Has a Twisting Squares notebook; this project's spec follows its paper | Text only, no licence file |
| [Making Images from Images](https://arxiv.org/html/2411.15925) | Keeps a real painting fixed | Tiles may move freely, and under 16 × 16 tiles it looked worse |
| [IP-Adapter](https://huggingface.co/h94/IP-Adapter) | Could steer each view by its own picture inside `repaint_together` | Untested; about 2.6 GB |
| [FLUX.2 klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) | Could bring both pictures to one palette and pose first | Untested; repaints both; 4.6 GB |

**Classic mixing.** Best ideas for softer leftovers: choose better seams and blend across them ([Digital Photomontage](https://grail.cs.washington.edu/projects/photomontage)), bend
both pictures a little until they agree ([Shadow Art](https://graphics.stanford.edu/~niloy/research/shadowArt/shadowArt_sigA_09.html)), and hide leftovers in texture
([Camouflage Images](https://ttwong12.github.io/papers/camouflage/camouflage.html)). None removes them.

**Shaped surfaces.** Beyond the two above: [print-line direction](https://xavierchermain.github.io/fdm_aa/) changes shine with angle but suits bold shapes, not photos. Raised wings built into the
tiles might switch about a quarter of the area. That one is only an estimate.

**Similar toys:** [4 × 4 twisting square toy](https://makerworld.com/en/models/120718). Its pages could not be opened, but it appears to use abstract patterns.

**Before selling anything,** check these patents, listed as active: [EPFL](https://patents.google.com/patent/US9876931), [Spanish Mint](https://patents.google.com/patent/US9682591B2/en) and
[Disney](https://patents.google.com/patent/US8952959B2/en).

## 16 December: a lid (Built, off by default)

A plug covers the middle tiles and completes the large picture. After the twist, a frame patterned with small copies of the small picture
covers all the other tiles. Both views are then clean.

- **Why it is off:** it is a loose part that does much of the work. The plug covers a quarter of one view, the frame three quarters of the other.
- **Tried first:** copies of the small picture as a pattern with no lid. They showed over the large face like a watermark.
- **A lid with a grid of holes** brought back both pictures at full size, but the lid alone already showed about 63% of each, and the grid stayed faintly visible.
- **Unsolved:** nothing holds the plug in place, the frame makes a 200 mm puzzle 211 mm wide, and there are no print files.
- **Fixed at the same time:** dark patches where a crop ran past the painting's edge. Pictures 748291, 534862 and 534863 were made before that and still have them.

## 15–16 December: one large picture, one small (Built, the default)

Same-size pictures left big parts of each view that made no sense. The idea was to make one picture small, with the rest as decor.

- The large picture keeps 84–99% of itself uncovered, and the small one is whole after the twist.
- In the exact middle the small picture looks best, but only 63–65% of the large one stays uncovered, and most of its face is hidden.
- **Still wrong:** after the twist, the pieces around the small picture are a chopped-up face. Fruit and leaves pass as decor, and eyes and lips don't.
- 8 × 8 tiles look much better than 4 × 4, but mean 64 tiles and 112 pins instead of 16 and 24.

## 15 December: your own pictures, joined without the generator (Built)

Tested on public-domain paintings. Even the lightest pass of the generator changed the faces and didn't hide the joins. So own
pictures are cropped, matched in colour and joined, and never repainted unless asked. Each view kept about 91–96% of its painting's detail.

## 15 December: the picture generator (Built)

- **The spec's clean-up blurred.** It repaints each view alone and then blends the two, which disagreed. Both views are now repainted together, agreeing at every step. A
  picture takes about 13 minutes instead of about 50.
- **Choice of characters matters most.** A diver and a hooded moth courier failed in all five tries. A diver and a hooded owl worked in one of four, no. 7, which was approved.
- **The first run stayed flat grey** because its starting canvas had almost no contrast. Fixed, with a test.
- **Scores are a rough guide.** One clear cat got a very low cat score.

## 15 December: hinges (Built, not printed)

- **The spec's hinge rubbed.** The arm beside each lug was 0.2 mm too tall. It touched the lug above, and left a skin of plastic across part of every loose pin hole. The
  spec's own overlap test can't see this, because touching solids share no volume. The arm is now shorter and a clearance test guards it.
- **Checked in simulation:** no collisions at any whole degree on five grids and 50 random sets of sizes.
- **Tiles are 15 mm blocks,** not the thin plates the spec's text suggests.
- The test file was sliced for an Ender 3 with supports, and not printed.

## Where the evidence is

From `twist-puzzle/`, run `.venv/bin/python -m research.cap_test` to remake the two-cap files and `.venv/bin/python -m research.cap_optics` to repeat
the viewing tests. The latter writes five tables in `projects/default/research/tips/`. See `tips/README.md` for the measurements and
`cap-requirements.md` alongside the folder for the printing guides.

In the same local research folder, `amenable/audit.md` checks the flat-tile trials. `amenable/out/balance-vermeer-4.png` compares the new runs
with the targets, the starting sheet and the earlier repaint. Each row shows the sheet on the left and its actual twist on the right, except the targets.

The film test pages are `film-test-paper.pdf` and `film-test-see-through.pdf` in `twist-puzzle/projects/default/exports/`, made by `cover_print.py` in the folder below.

Scripts, results and pictures from 16 December are on this Mac in `twist-puzzle/projects/default/research/`, which is not on GitHub. `mixing-options.png` compares flat,
saw-blade and relief. `cover-options.png` compares the covers, and `cover-alone.png` shows the film and the tiles apart. Most scripts need SciPy: run them with `uv run --with scipy python`.

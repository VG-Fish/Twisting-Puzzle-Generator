# Journal

What was tried, what happened and what was decided. Newest first.

**How sure is it?** Each entry is marked **Built** (in the app, with tests), **Simulated** (worked out on the computer only) or
**Read about** (someone else's work). Nothing has been printed yet, so nothing here is proven on a real puzzle.

## Where things stand (16 December 2026)

| Part | State |
| --- | --- |
| Hinges and hinge test file | Built, not printed |
| 3D viewer, picture generator, batches, paper proof | Built |
| Two pictures of your own: large and small, side by side, or repainted | Built |
| Lid | Built, off by default. The preference now is **no lid** |
| Saw-blade tile tops | **Built** in the 3D viewer, not the default. No print files yet |
| Film cover that slides after the turn | Simulated only. The strongest result so far. Print-at-home test pages are ready, not printed |
| Full set of print files (Stage 5), character training (Stage 6) | Not started |

**Open questions**

- Whether printed vinyl on saw-blade caps looks good enough. It is the cheapest sharp-looking way found to colour them, and is not tried yet.
- Whether to try the sliding film on paper before making print files for saw-blade tiles. It keeps tiles flat and works from straight above, but it is a loose part.
- An eight-picture batch has not yet run to the end; the one tried was stopped with five finished.
- The app uses picture no. 9, but no. 7 was the one approved.
- No licence has been chosen for the code.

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

The film test pages are `film-test-paper.pdf` and `film-test-see-through.pdf` in `twist-puzzle/projects/default/exports/`, made by `cover_print.py` in the folder below.

Scripts, results and pictures from 16 December are on this Mac in `twist-puzzle/projects/default/research/`, which is not on GitHub. `mixing-options.png` compares flat,
saw-blade and relief. `cover-options.png` compares the covers, and `cover-alone.png` shows the film and the tiles apart. Most scripts need SciPy: run them with `uv run --with scipy python`.

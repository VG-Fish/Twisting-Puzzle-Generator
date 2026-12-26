# Twisting Squares

Turn two pictures into one jigsaw. Put the first picture together, twist the puzzle, and every tile turns 90° to show the second.

**[Try it in your browser](https://vg-fishy-twisting-squares.hf.space)**, on a phone or a computer. There is nothing to install and no account to make.

<p align="center">
  <img src="docs/images/twist.webp" width="653" alt="A 4 by 4 puzzle showing Arcimboldo's Summer. Its hinged tiles turn, the sheet opens up, and it closes again showing Winter.">
</p>

The top of each tile is a row of diagonal ridges. One side of every ridge carries the first picture and the other side carries the second. Turning the tiles swaps which side faces you.

## What you can do

### Create

Pick two pictures, or start with the built-in paintings, and crop each one to a square. On a phone you can use photos straight from the camera. Nothing is redrawn by AI: the puzzle uses your pictures as they are.

<img src="docs/images/create.webp" width="720" alt="The crop screen, with Summer as picture A and Winter as picture B, each with sliders for position and zoom.">

### Play

Drag the 16 pieces into place with a finger or mouse, or use the keyboard. **Rotate 90°** or **R** turns a piece. When the first picture is done, turn the board to see the second. **Download project**, under the preview on the Create page, saves your puzzle as a ZIP that opens on another computer.

<img src="docs/images/play.webp" width="720" alt="The jigsaw half finished: eight ridged pieces on the board and eight in the tray.">

### Print (beta)

Choose your printer from 342 models, or enter your own bed size, then preview the plates in 3D and download them. **View a downloaded model** opens a saved file again, without uploading it.

| Your printer | What you can print |
| --- | --- |
| One filament | A hinged jigsaw, to test how the pieces fit and turn |
| Several filaments | Square tiles that show both pictures in your own spool colors |

The preview shows how each picture will look in the colors you own. This one uses five.

<img src="docs/images/print.webp" width="720" alt="Both paintings beside their print previews in white, black, gold, brown and blue filament.">

> [!NOTE]
> Nobody has printed one of these puzzles yet. The hinges pass a digital clearance check over the full twist, but the real fit is untested. Print the fit test first.

## Run it

The [online version](https://vg-fishy-twisting-squares.hf.space) needs no setup, but processes your pictures on its server and deletes them after a day without use. To keep them on your own computer, run it from source. There are no installers yet. You need [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/).

```sh
git clone https://github.com/VG-Fish/Twisting-Puzzle-Generator.git
cd Twisting-Puzzle-Generator/twist-puzzle
npm --prefix web ci
npm --prefix web run build
uv run --locked --no-dev python -m server.release
```

The app opens in your browser. Choose **Try an example** for the paintings above, or **Use my pictures** for your own. Everything runs on your computer, and your pictures stay there. Select **Quit** when you finish.

If you see `No module named …`, start the command with `uv run`. Plain `python` can pick up a different environment that lacks this project's libraries.

**Tips for choosing pictures**

- Keep the subject near the middle, because each picture is cropped to a square.
- For printing, bold shapes with a few strong colors work better than soft, detailed paintings.

## Learn more

| Guide | What it covers |
| --- | --- |
| [Prototype and experiments](twist-puzzle/README.md) | The original editor, making pictures from prompts, other tile shapes, and how the twist works |
| [Release guide](release/README.md) | Checks, packaging, the Hugging Face Space, self-hosting and the printer list |
| [Release plan](RELEASE-PLAN.md) | What the first release includes |
| [Development journal](JOURNAL.md) | Results and decisions, each marked as built, simulated or read about |
| [Related papers](PAPERS.md) | Research on pictures with two views |

## Credits and license

The pictures here show [*Summer*](https://commons.wikimedia.org/wiki/File:Arcimboldo_-_Les_saisons_-_L%27%C3%A9t%C3%A9.jpg) and [*Winter*](https://commons.wikimedia.org/wiki/File:Arcimboldo_-_Les_saisons_-_L%27hiver.jpg) by Giuseppe Arcimboldo, 1573, in the Louvre. Both are in the public domain. See [all the example art](twist-puzzle/examples/README.md).

The software is available under the [MIT License](LICENSE).

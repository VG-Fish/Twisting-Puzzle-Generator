# Twisting Squares

Create a jigsaw from two pictures. Assemble the first picture and twist the puzzle to reveal the second.

Choose **Try an example** to start with two Arcimboldo paintings, or choose **Use my pictures** to upload your own. Adjust both square crops, then choose **Create puzzle**. You can play in full color and save the puzzle as a ZIP to open on another computer.

**Print** is a beta workflow. A single-filament printer can make the hinged jigsaw fit test. A printer with a color changer can make a two-picture set of square tiles using a palette selected from your spools. The textured GLB is for viewing in 3D.

## Run from source

Install [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/), then run these commands.

```sh
cd twist-puzzle
npm --prefix web ci
npm --prefix web run build
uv run --locked --no-dev python -m server.release
```

The app starts on a free loopback port and opens in your browser. The example, picture crops, play and export use local CPU processing. You can select **Quit** when finished.

## Project links

- [Release checks, packaging and deployment](release/README.md)
- [Prototype, prompt generation and experiments](twist-puzzle/README.md)
- [Example art and attribution](twist-puzzle/examples/README.md)
- [Development journal](JOURNAL.md)
- [Related papers](PAPERS.md)

Software is available under the [MIT License](LICENSE). The example art is credited under its own terms.

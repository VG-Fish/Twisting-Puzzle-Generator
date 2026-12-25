# Twisting Puzzle Generator

One sheet of hinged tiles, two pictures. Push the sheet and every tile turns 90°, changing picture A into picture B.

Describe two characters or add your own pictures. The app builds a twisting puzzle, previews it in 3D, and runs locally
on your Mac. With a chosen diagonal V-ridge candidate on a square grid, **Assemble puzzle** opens a shuffled jigsaw
with drag-and-drop, rotation, and auto solve.

In **Layers**, the adjusted jigsaw's ridge caps and matching hinged bases twist together. The chosen 4 × 4 design
cleared the full 0–90° motion in the digital model. Cura 5.13 read and sliced its four single-filament tile plates and
separate pin plate. Physical fit and printing both pictures on the adjusted pieces are still open.

Your pictures, candidates and the project’s exports stay in `twist-puzzle/projects/`. That folder and the local
`print-files/` folder are excluded from Git.

## Run it

Needs an Apple Silicon Mac, [uv](https://docs.astral.sh/uv/) and [Node](https://nodejs.org).

```sh
cd twist-puzzle
uv sync --group generate
(cd web && npm install && npm run build)
uv run python -m server.app                   # opens http://127.0.0.1:8000
```

Generating a picture from prompts for the first time downloads the image model (4.3 GB). Using your own pictures on
V-ridges skips image generation.

## More

- [How it works and every command](twist-puzzle/README.md)
- [Assemble the jigsaw, preview the hinges, and export for Cura](twist-puzzle/README.md#assemble-the-puzzle)
- [Public-domain paintings to try](twist-puzzle/examples/README.md)
- [What still holds from the original design spec](twist-puzzle/README.md#from-the-original-design)
- [Journal and current project status](JOURNAL.md)
- [Related papers](PAPERS.md)

No licence has been chosen yet.

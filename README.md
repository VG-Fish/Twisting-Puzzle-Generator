# Twisting Puzzle Generator

One sheet of hinged square tiles, two pictures. Push the sheet and every tile turns 90°, changing character A into
character B.

Describe two characters, or add your own pictures, and this app makes a picture that works both ways. It shows the
puzzle in 3D and runs entirely on your Mac.

**Status:** the picture generator, 3D viewer, paper proof and hinge test print work, and so do print files in filament
colours for flat tiles and diagonal V-ridges. Nothing has been printed yet, and no print file has been opened in a
slicer. Print files for saw-blade, lid and two-ink tiles aren't built. The puzzle chosen to print is a pair of the
owner's own pictures on V-ridges in black and white filament.

Your pictures, candidates and print files stay on your Mac in `twist-puzzle/projects/`, which isn't in git.

## Run it

Needs an Apple Silicon Mac, [uv](https://docs.astral.sh/uv/) and [Node](https://nodejs.org).

```sh
cd twist-puzzle
uv sync --group generate
(cd web && npm install && npm run build)
uv run python -m server.app                   # opens http://127.0.0.1:8000
```

The first picture downloads the image model (4.3 GB).

## More

- [How it works, and every command](twist-puzzle/README.md)
- [Public-domain paintings to try](twist-puzzle/examples/README.md)
- [What still holds from the original design spec](twist-puzzle/README.md#from-the-original-design)
- [Journal: what was tried, what worked, and where things stand](JOURNAL.md)
- [Brief for an agent choosing two comic panels for the puzzle](context.md)
- [Related papers](PAPERS.md)

No licence has been chosen yet.

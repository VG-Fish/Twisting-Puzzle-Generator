# Twisting Puzzle Generator

One sheet of hinged square tiles, two pictures. Push the sheet and every tile turns 90°, changing character A into
character B.

Describe two characters, or add your own pictures, and this app makes a picture that works both ways. It shows the
puzzle in 3D and runs entirely on your Mac.

**Status:** picture generator, 3D viewer, paper proof and a hinge test print work. Full 3D-print export isn't built
yet, and the hinge hasn't been test printed.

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
- [Design spec](Twist%20puzzle%20app%20build%20spec.md)
- [Journal: what was tried, and what worked](JOURNAL.md)

No licence has been chosen yet.

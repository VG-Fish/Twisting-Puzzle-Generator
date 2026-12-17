"""Print files. Everything is in millimetres, picture side down, ready for a slicer.

    uv run python -m export.print3d hinge-test
    uv run python -m export.print3d hinge-test --set pin_slack=0.4
"""
import argparse
from dataclasses import asdict, fields, replace
from pathlib import Path
from typing import cast

import numpy as np
import trimesh

from core.params import Puzzle
from core.tiles import build_pin, build_tile, hinges

SPARE_PINS = 2
SPACING = 5.0  # mm between parts on the bed


def to_mesh(solid):
    """A checked triangle mesh, or an error if the solid couldn't be printed."""
    pieces = len(solid.decompose())
    if pieces != 1:
        raise ValueError(f"A part came out in {pieces} pieces instead of 1.")
    m = solid.to_mesh()
    mesh = trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=True)
    if not mesh.is_watertight:
        raise ValueError("A part isn't watertight.")
    return mesh


def write_hinge_test(p, folder):
    """Four tiles from a 2 x 2 grid and their pins. Returns the files written."""
    p = replace(p, rows=2, cols=2)
    scene = trimesh.Scene()

    def put(name, mesh, x, y):
        low, high = mesh.bounds
        mesh = mesh.copy()
        mesh.apply_translation([x - low[0], y - low[1], -low[2]])
        scene.add_geometry(mesh, node_name=name, geom_name=name)
        return high - low

    y = 0.0
    for r in range(2):
        x = deep = 0.0
        for c in range(2):
            # Turning a tile over is a rotation, so the picture isn't mirrored.
            size = put(f"tile_{r}_{c}", to_mesh(build_tile(r, c, p).rotate([180, 0, 0])), x, y)
            x, deep = x + size[0] + SPACING, max(deep, size[1])
        y += deep + SPACING
    pin, x = to_mesh(build_pin(p)), 0.0
    for n in range(len(hinges(p)) + SPARE_PINS):
        x += put(f"pin_{n + 1}", pin, x, y)[0] + SPACING

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    model, notes = folder / "hinge-test.3mf", folder / "print-notes.txt"
    scene.export(model)
    notes.write_text(hinge_test_notes(p, scene.extents))
    return [model, notes]


def hinge_test_notes(p, size):
    settings = "\n".join(f"  {k} = {v}" for k, v in asdict(p).items())
    return f"""HINGE TEST

Four tiles and {len(hinges(p)) + SPARE_PINS} pins ({SPARE_PINS} are spares).
Needs {np.ceil(size[0]):.0f} x {np.ceil(size[1]):.0f} mm of bed and {np.ceil(size[2]):.0f} mm of height.

PRINT
1. Keep the parts as they load: tiles with the flat face down, pins on their heads.
2. Turn supports on everywhere, not only from the bed. The lugs overhang the face.
3. Print at 100% size. Don't mirror anything.
4. Before lifting the tiles off, mark each one with its place on the bed.
5. Remove every bit of support from around the lugs and inside the holes.

PUT IT TOGETHER
The tiles lie on the bed in the right places, seen from the back of the puzzle.
1. Keep them face down, in the same places and the same way round.
2. Turn the front-left and back-right tiles 45 degrees clockwise, and the other two
   45 degrees anticlockwise.
3. Join them in this order: front-left, front-right, back-left, back-right. Slide each
   one flat along the table, coming from the back right. Don't drop them in from above.
4. Push a pin into each of the four joints from the back, in any order, until its head
   sits inside the wider hole. Use the blunt end of a pen for the deep ones.

CHECK
- Does the sheet open and close both ways by hand, without tools?
- Do the pins stay in when you shake it?
- Do the closed faces sit flat and level?

IF IT'S WRONG
Export again with a change, and add one --set for each:
  uv run python -m export.print3d hinge-test --set pin_slack={p.pin_slack + 0.1:.2f}

- Tiles turn stiffly:  --set pin_slack={p.pin_slack + 0.1:.2f}
- Tiles wobble:        --set pin_slack={max(0.1, p.pin_slack - 0.1):.2f}
- Pins fall out:       --set pin_grip={min(0.3, p.pin_grip + 0.1):.2f}
- Pins won't go in:    --set pin_grip={max(0.0, p.pin_grip - 0.05):.2f}, then --set pin={p.pin - 0.1:.2f}

SETTINGS USED
{settings}
"""


def with_changes(p, changes):
    kinds = {f.name: f.type for f in fields(p)}
    for change in changes:
        name, _, value = change.partition("=")
        if name not in kinds:
            raise SystemExit(f"There is no setting called {name!r}. Choose from: {', '.join(kinds)}.")
        convert = cast(type[int] | type[float], kinds[name])
        try:
            p = replace(p, **{name: convert(value)})
        except ValueError:
            raise SystemExit(f"{name} needs a number, not {value!r}.") from None
    if p.problems():
        raise SystemExit("These settings can't be built:\n- " + "\n- ".join(p.problems()))
    return p


def main(argv=None):
    ask = argparse.ArgumentParser(description="Write print files for the twist puzzle.")
    ask.add_argument("what", choices=["hinge-test"])
    ask.add_argument("--out", default="projects/default/exports", help="folder to write to")
    ask.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", help="change a setting")
    args = ask.parse_args(argv)
    for path in write_hinge_test(with_changes(Puzzle(), args.set), args.out):
        print(path)


if __name__ == "__main__":
    main()

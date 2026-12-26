"""Certify the pieces every new puzzle uses and print them as JSON. Run in the staged Space folder.

The check takes over a minute, holds up every other visitor, and would run again whenever the Space wakes.
"""
import json
import sys
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path.cwd()))

from core import project
from core.config import load
from core.jigsaw import clearance_design

with TemporaryDirectory() as folder:
    pictures = tuple((project.EXAMPLES / name).read_bytes() for name in project.ART)
    revision = project.create(Path(folder), pictures, ((.5, .5, 1), (.5, .5, 1)))
    puzzle, seed = load(revision / "config.json").puzzle, int((revision / "seed").read_text(encoding="ascii"))

cuts, report = clearance_design(puzzle, seed)
print(json.dumps({"puzzle": asdict(puzzle), "seed": seed, "report": report,
                  "outlines": [[contour.tolist() for contour in cut.to_polygons()] for cut in cuts]}))

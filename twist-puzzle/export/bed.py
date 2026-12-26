"""Arrange separate pin models and check physical print envelopes."""
import math
from collections.abc import Iterator

import numpy as np
import trimesh

from core.params import Puzzle
from core.printer import PrintSettings
from core.tiles import build_pin, hinges
from export.print3d import SPARE_PINS, to_mesh

MARGIN = 5.0
SPACING = 8.0


def capacity(available: float, piece: float, margin: float = MARGIN, spacing: float = SPACING) -> int:
    return math.floor((available - 2 * margin + spacing) / (piece + spacing))


def check(bounds, setup: PrintSettings, name: str, margin: float = MARGIN) -> None:
    low, high = np.array(bounds).reshape(2, 3)
    if np.any(low < np.array([margin, margin, 0]) - 1e-4) or np.any(
        high > np.array([setup.width - margin, setup.depth - margin, setup.height]) + 1e-4
    ):
        size = " x ".join(f"{side:.2f}" for side in high - low)
        raise ValueError(f"{name} ({size} mm) does not fit the usable bed and build height with {margin:g} mm margins.")


def pin_plates(puzzle: Puzzle, setup: PrintSettings) -> Iterator[tuple[str, trimesh.Scene]]:
    pin = to_mesh(build_pin(puzzle))
    pin.apply_translation(-pin.bounds[0])
    check(np.add(pin.bounds, [MARGIN, MARGIN, 0]), setup, "One pin")
    width, depth, _ = pin.extents
    across, down = capacity(setup.width, width), capacity(setup.depth, depth)
    if min(across, down) < 1:
        raise ValueError("One pin does not fit with the required bed margins.")
    total = len(hinges(puzzle)) + SPARE_PINS
    per_plate = across * down
    for number, first in enumerate(range(0, total, per_plate), 1):
        scene = trimesh.Scene()
        for index in range(first, min(first + per_plate, total)):
            row, col = divmod(index - first, across)
            placed = pin.copy()
            placed.apply_translation([MARGIN + col * (width + SPACING), MARGIN + row * (depth + SPACING), 0])
            name = f"pin-{index + 1}"
            scene.add_geometry(placed, node_name=name, geom_name=name)
        name = "pins.3mf" if total <= per_plate else f"pins-{number}.3mf"
        yield name, scene

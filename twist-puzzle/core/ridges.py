"""Saw-blade tile tops, so that two pictures can both show whole.

The face of each tile is a row of ridges that run up and down the page. Their slopes carry picture A and their steep
walls carry picture B. A person sitting at the table looks along the ridges and sees only slopes. After the twist
every wall faces them, and the walls hide the slopes. Walls face left on even tiles and right on odd ones, because
the two kinds turn opposite ways.
"""
from typing import NamedTuple

import numpy as np
from manifold3d import CrossSection, Manifold

from core.twist import sign

SEAT = 45.0    # how many degrees above the table the eye is, looking at the middle of the puzzle
AWAY = 550.0   # how far the eye is from there (mm)


class Shape(NamedTuple):
    count: int     # ridges on one tile
    width: float   # mm from one ridge to the next
    height: float
    under: float   # how far the foot of a wall is set back under its top edge


def shape(p):
    """The ridges of these settings. Their width is rounded so that a whole number fits on the tile."""
    across = p.tile - p.face_gap
    count = max(1, round(across / p.ridge_width))
    height = across / count * p.ridge_height
    return Shape(count, across / count, height, height * np.tan(np.radians(p.ridge_lean)))


def build_ridges(r, c, p):
    """The ridges of one tile, reaching a little way into its plate so that they become one piece with it.

    The outermost wall is upright. If it leaned like the others, its foot would leave a gap to the next tile."""
    count, width, height, under = shape(p)
    half, sunk = (p.tile - p.face_gap) / 2, min(1.0, p.plate / 2)  # never so deep that it reaches the hinges
    outline = [(-half, -sunk), (half, -sunk), (half, 0)]
    for n in range(count - 1, 0, -1):
        outline += [(-half + n * width, height), (-half + n * width + under, 0)]
    outline.append((-half, height))
    if sign(r, c) < 0:
        outline = [(-x, z) for x, z in reversed(outline)]
    solid = Manifold.extrude(CrossSection([np.array(outline)]), 2 * half)
    return solid.rotate([90, 0, 0]).translate([0, half, p.plate])


def seen_at(points, p):
    """Where on a flat picture a person at the table sees each point, as shares of the way across and up it. Points are
    (x, y, z) in the closed puzzle.

    The picture lies halfway up the ridges. It is a little larger than the sheet, so that it reaches from the foot of the
    nearest ridge to the top of the farthest one. That leaves out a thin strip at its left and right edges."""
    turn, high, deep = np.radians(SEAT), shape(p).height, p.rows * p.tile / 2
    eye = np.array([0, -AWAY * np.cos(turn), p.plate + AWAY * np.sin(turn)])

    def behind(points):
        return eye[:2] + (points[:, :2] - eye[:2]) * (eye[2] - p.plate - high / 2) / (eye[2] - points[:, 2:])

    near, far = behind(np.array([[0, -deep, p.plate], [0, deep, p.plate + high]]))[:, 1]
    spot = behind(points) - [0, (near + far) / 2]
    return spot / [(far - near) * p.cols / p.rows, far - near] + 0.5

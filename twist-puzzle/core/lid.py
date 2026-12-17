"""The lid for a puzzle with one large picture and one small one in the middle: a plug and a frame.

Before or after the twist, the plug covers the middle tiles and completes the large picture. In the other view
the frame covers all the other tiles, and the small picture shows through its window. Both lie on the closed
puzzle and have to come off before it twists.
"""
from typing import NamedTuple

from manifold3d import CrossSection, Manifold


class Place(NamedTuple):
    row: int      # first row and column of the middle tiles
    col: int
    across: int   # how many tiles they are across


class Lid(NamedTuple):
    place: Place
    plug: str     # the view the plug is for, "a" or "b". The frame is for the other one
    art: dict     # for each view, a picture the size of the sheet that is see-through where that part isn't


def middle(rows, cols, share):
    """The square of whole tiles in the middle that is nearest to this share of the sheet across. At least one
    tile is left all round for the frame. With an odd number of rows and an even number of columns, or the other
    way round, it has to sit half a tile off."""
    least = min(rows, cols)
    if least < 3:
        raise ValueError("A lid needs at least 3 rows and 3 columns.")
    sizes = range(least - 2, 0, -2)  # an even number of tiles has an even number in the middle
    across = min(sizes, key=lambda n: abs(n - share * least))
    return Place((rows - across) // 2, (cols - across) // 2, across)


def _square(width, height, z0, z1):
    return Manifold.extrude(CrossSection.square([width, height], True), z1 - z0).translate([0, 0, z0])


def _centre(p, place):
    half = (place.across - 1) / 2
    return (place.col + half - (p.cols - 1) / 2) * p.tile, ((p.rows - 1) / 2 - place.row - half) * p.tile


def outside(p) -> tuple[float, float]:
    """How wide and high the frame is (mm). It reaches past the lugs that stick out at the edges."""
    more = 2 * (p.lug_radius + p.lug_clearance)
    return p.cols * p.tile + more, p.rows * p.tile + more


def build_plug(p, place):
    side = place.across * p.tile - p.lid_play
    return _square(side, side, p.plate, p.plate + p.lid_plate).translate([*_centre(p, place), 0])


def frame_parts(p, place):
    """The flat part that carries the picture, and the rim round it with a lip that keeps it in place."""
    width, height, top = p.cols * p.tile, p.rows * p.tile, p.plate + p.lid_plate
    window = _square(place.across * p.tile, place.across * p.tile, 0, top + 1).translate([*_centre(p, place), 0])
    flat = _square(width, height, p.plate, top)
    room = _square(width + 2 * p.lid_play, height + 2 * p.lid_play, -1, p.plate)  # the puzzle fits in here
    return flat - window, _square(*outside(p), 0, top) - room - _square(width, height, p.plate, top + 1)


def build_frame(p, place):
    flat, rim = frame_parts(p, place)
    return flat + rim

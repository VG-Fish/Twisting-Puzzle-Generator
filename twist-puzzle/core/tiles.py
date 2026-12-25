"""Printable solids: the tiles, the pins, and where each one sits during the twist."""

from typing import NamedTuple

from manifold3d import CrossSection, Manifold

from core import ridges as ridged_tops
from core.twist import lugs, pose


def cyl(x, y, d, z0, z1):
    return Manifold.cylinder(z1 - z0, d/2, d/2, 64).translate([x, y, z0])

def build_tile(r, c, p, ridges=None, *, footprint=None):
    """Face is the top of the plate (z = p.plate). Hinges hang below z = 0. With ridges ("saw" or "v", see core/ridges.py)
    the face has ridges on it. A custom footprint is in the tile's local coordinates."""
    if p.problems():
        raise ValueError(" ".join(p.problems()))
    half, depth = p.tile / 2, 4 * p.layer
    cut = 2 * (p.lug_radius + p.lug_clearance)
    if footprint is None:
        footprint = CrossSection.square([p.tile - p.face_gap] * 2, True)
    core = footprint.extrude(depth).translate([0, 0, -depth])
    for x in (-half, half):
        for y in (-half, half):
            core -= cyl(x, y, cut, -depth - 1, 1)
    tile = footprint.extrude(p.plate) + core
    for sx, sy, layer in lugs(r, c):
        x, y = sx * half, sy * half
        z1, z0 = -layer * p.layer, -(layer + 1) * p.layer
        slab = footprint.extrude(p.layer).translate([0, 0, z0])
        # The arm stops level with its lug. Any taller and it rubs on the lug above and
        # leaves a skin across the pin hole. The top arm joins the plate, so it stays full.
        arm_top = z1 if layer == 0 else z1 - p.layer_gap
        tile += cyl(x, y, cut + 1, z0, arm_top) ^ slab             # arm, inside the footprint
        tile += cyl(x, y, 2 * p.lug_radius, z0, z1 - p.layer_gap)  # round lug
        grips = layer % 2 == 0                                     # even tiles grip the pin
        hole = p.pin - p.pin_grip if grips else p.pin + p.pin_slack
        tile -= cyl(x, y, hole, z0 - .01, z1 - p.layer_gap)
        if not grips:
            tile -= cyl(x, y, p.head + p.head_clearance, z0 - .01, z0 + p.head_height + .2)
    return tile + ridged_tops.build(r, c, p, ridges) if ridges else tile

def build_pin(p):
    """Head at z = 0. Push it in from the back of the puzzle."""
    length = 2 * p.layer - p.layer_gap - 0.4
    return cyl(0, 0, p.head, 0, p.head_height) + cyl(0, 0, p.pin, 0, length)


class Hinge(NamedTuple):
    grip: tuple[int, int]     # (row, col) of the tile that holds the pin tightly
    loose: tuple[int, int]    # (row, col) of the tile that turns on the pin
    corner: tuple[int, int]   # hinge corner signs in the gripping tile's own frame
    layer: int                # layer of the loose lug, where the pin head sits


def hinges(p):
    """Every place two tiles are pinned together."""
    found, waiting = [], {}
    for r in range(p.rows):
        for c in range(p.cols):
            for sx, sy, layer in lugs(r, c):
                spot = (2 * c + sx, -2 * r + sy, layer // 2)
                if spot not in waiting:
                    waiting[spot] = ((r, c), (sx, sy), layer)
                    continue
                pair = sorted([waiting.pop(spot), ((r, c), (sx, sy), layer)], key=lambda lug: lug[2])
                (grip, corner, _), (loose, _, below) = pair
                found.append(Hinge(grip, loose, corner, below))
    return found


def place_tile(tile: Manifold, r, c, deg, p) -> Manifold:
    """Move a tile from its own frame to its place in the sheet."""
    x, y, turn = pose(r, c, deg, p)
    return tile.rotate([0, 0, turn]).translate([x, y, 0])


def place_pin(pin: Manifold, hinge: Hinge, deg, p) -> Manifold:
    """Move a pin to its hinge. It turns with the tile that grips it."""
    sx, sy = hinge.corner
    in_tile = pin.translate([sx * p.tile / 2, sy * p.tile / 2, -(hinge.layer + 1) * p.layer])
    return place_tile(in_tile, *hinge.grip, deg, p)

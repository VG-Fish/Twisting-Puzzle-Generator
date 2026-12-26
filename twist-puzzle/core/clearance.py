"""Continuous clearance checks for the pinned carriers."""

from collections.abc import Iterable
from itertools import combinations
from math import cos, hypot, pi, radians, sin, sqrt
from typing import NamedTuple

from manifold3d import Manifold

from core.params import Puzzle
from core.tiles import build_pin, hinges, place_tile
from core.twist import sign

ROUNDING = 1e-4  # mm, reserved for numerical error in mesh distance queries
MAX_DEPTH = 18


class _Part(NamedTuple):
    name: str
    carrier: tuple[int, int]
    solid: Manifold
    pin: bool = False


def _motion_factor(first, second, bounds, p):
    """Multiply by sin(half the angular interval) to bound the relative travel."""
    r, c = first
    rr, cc = second
    dx, dy = (cc - c) * p.tile, (r - rr) * p.tile
    sense = sign(r, c)
    if sense == sign(rr, cc):
        # In the first carrier's frame, the second undergoes pure circular translation.
        return sqrt(2) * hypot(dx, dy)
    # Opposite carriers rotate by twice the twist about a fixed point. The point
    # in the second carrier's frame is (-d - sense * J d) / 2, where J turns 90°.
    cx, cy = (-dx + sense * dy) / 2, (-dy - sense * dx) / 2
    return 2 * hypot(max(abs(bounds[0] - cx), abs(bounds[3] - cx)),
                     max(abs(bounds[1] - cy), abs(bounds[4] - cy)))


def _fixed_gap(a, b, axis):
    return max(a[axis] - b[axis + 3], b[axis] - a[axis + 3])


def verify_hardware(p: Puzzle, carriers: Iterable[tuple[int, int, Manifold]]) -> dict[str, int | float]:
    """Certify positive nominal clearance from 0° to 90° for the bases and pins.

    ``carriers`` yields (row, column, local solid). A gripping pin and its own
    carrier are excluded because their press fit is intentional. For every other
    pair, the gap at the midpoint of an interval must exceed the largest possible
    travel within it. Ambiguous intervals are subdivided or rejected.
    """
    bases = {(r, c): solid for r, c, solid in carriers}
    expected = {(r, c) for r in range(p.rows) for c in range(p.cols)}
    if bases.keys() != expected or any(solid.is_empty() for solid in bases.values()):
        raise ValueError("Hardware verification needs a solid base at every grid position.")

    parts = [_Part(f"base {spot}", spot, base) for spot, base in bases.items()]
    pin = build_pin(p)
    joints = hinges(p)
    loose_fits = set()
    # build_pin uses regular 64-gon cylinders. The expanded cylinder covers every
    # rotation of the actual pin about its shared hinge axis.
    outer_pin = pin.scale((1 / cos(pi / 64), 1 / cos(pi / 64), 1))
    for hinge in joints:
        sx, sy = hinge.corner
        x, y, z = sx * p.tile / 2, sy * p.tile / 2, -(hinge.layer + 1) * p.layer
        local = pin.translate((x, y, z))
        r, c = hinge.grip
        rr, cc = hinge.loose
        envelope = outer_pin.translate((x + (c - cc) * p.tile, y + (rr - r) * p.tile, z))
        if bases[hinge.loose].min_gap(envelope, 2 * ROUNDING) >= 2 * ROUNDING:
            loose_fits.add((hinge.loose, len(parts)))
        parts.append(_Part(f"pin between {hinge.grip} and {hinge.loose}", hinge.grip, local, pin=True))

    bounds = [part.solid.bounding_box() for part in parts]
    pairs = []
    checked = 0
    for (i, a), (j, b) in combinations(enumerate(parts), 2):
        if b.pin and not a.pin and a.carrier == b.carrier:
            continue
        checked += 1
        if (a.carrier, j) in loose_fits and not a.pin:
            continue
        if _fixed_gap(bounds[i], bounds[j], 2) >= ROUNDING:
            continue  # Twist never moves a part vertically.
        pairs.append((i, j, _motion_factor(a.carrier, b.carrier, bounds[j], p)))

    def verify_interval(left, right, pairs, depth):
        middle = (left + right) / 2
        arc = sin(radians((right - left) / 2))
        posed = {}
        pending = []

        def at(index):
            if index not in posed:
                part = parts[index]
                r, c = part.carrier
                solid = place_tile(part.solid, r, c, middle, p)
                posed[index] = solid, solid.bounding_box()
            return posed[index]

        for i, j, factor in pairs:
            a, ab = at(i)
            b, bb = at(j)
            search = factor * arc + 2 * ROUNDING
            if max(_fixed_gap(ab, bb, 0), _fixed_gap(ab, bb, 1)) >= search:
                continue
            gap = a.min_gap(b, search)
            if gap >= search:
                continue
            if gap < ROUNDING or depth >= MAX_DEPTH:
                raise ValueError(f"Cannot certify clearance for {parts[i].name} and {parts[j].name} "
                                 f"near {middle:.6f}° (nominal gap {gap:.6f} mm).")
            pending.append((i, j, factor))
        if pending:
            verify_interval(left, middle, pending, depth + 1)
            verify_interval(middle, right, pending, depth + 1)

    # Start with a short sweep so distance queries don't include faraway triangles.
    for step in range(32):
        verify_interval(90 * step / 32, 90 * (step + 1) / 32, pairs, 5)
    return {"continuous": True, "checked_pairs": checked, "press_fit_pairs": len(joints)}

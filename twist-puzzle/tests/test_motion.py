"""Does the assembled puzzle move? These are the checks to trust before printing."""
import itertools
import random
from dataclasses import replace

import numpy as np
import pytest
from manifold3d import Manifold

import core.tiles
from core.params import Puzzle
from core.tiles import Hinge, build_pin, build_tile, cyl, hinges, place_pin, place_tile
from core.twist import lugs

GRIDS = [(2, 2), (3, 3), (4, 4), (3, 5), (6, 6)]
TOUCH = 1e-3   # mm3; below this is rounding, not a collision
ROUND = 0.02   # mm; cylinders are 64-sided, so curved gaps read slightly small


def boxes_meet(a, b, margin=0.0):
    a, b = a.bounding_box(), b.bounding_box()
    return all(a[i] - margin < b[i + 3] and b[i] - margin < a[i + 3] for i in range(3))


def build(p, ridged=False) -> tuple[dict[tuple[int, int], Manifold], Manifold, list[Hinge]]:
    tiles = {(r, c): build_tile(r, c, p, ridged) for r, c in itertools.product(range(p.rows), range(p.cols))}
    return tiles, build_pin(p), hinges(p)


def collisions(p, degrees, ridged=False):
    """(angle, part, part, mm3) for every pair of solids sharing space.

    A pin is meant to be squeezed by the tile that grips it, so for that pair only,
    the overlap may be as big as the squeeze and no bigger."""
    tiles, pin, joints = build(p, ridged)
    squeeze = np.pi / 4 * (p.pin**2 - (p.pin - p.pin_grip) ** 2) * p.layer + TOUCH
    out = []
    for deg in degrees:
        parts: list[tuple[tuple[int, int] | str, Manifold, tuple[int, int] | None]] = [
            (spot, place_tile(t, *spot, deg, p), None) for spot, t in tiles.items()]
        parts += [(f"pin {h.grip}-{h.loose}", place_pin(pin, h, deg, p), h.grip) for h in joints]
        for (na, a, ga), (nb, b, gb) in itertools.combinations(parts, 2):
            if boxes_meet(a, b):
                shared = (a ^ b).volume()
                if shared > (squeeze if na == gb or nb == ga else TOUCH):
                    out.append((deg, na, nb, round(shared, 4)))
    return out


def smallest_gap(p, degrees, ridged=False):
    tiles, _, _ = build(p, ridged)
    best = 5.0
    for deg in degrees:
        placed = [place_tile(t, *spot, deg, p) for spot, t in tiles.items()]
        for a, b in itertools.combinations(placed, 2):
            if boxes_meet(a, b, margin=1.0):
                best = min(best, a.min_gap(b, 5.0))
    return best


def random_puzzles(n, seed=1):
    rng, out = random.Random(seed), []
    while len(out) < n:
        p = Puzzle(
            rows=rng.randint(2, 4), cols=rng.randint(2, 4), tile=rng.uniform(20, 90),
            face_gap=rng.uniform(0.1, 1), plate=rng.uniform(0.8, 5), layer=rng.uniform(2.4, 6),
            layer_gap=rng.uniform(0.1, 0.6), lug_radius=rng.uniform(3, 10), lug_clearance=rng.uniform(0.1, 1),
            pin=rng.uniform(2, 10), pin_grip=rng.uniform(0, 0.3), pin_slack=rng.uniform(0.1, 1),
            head=rng.uniform(3, 14), head_height=rng.uniform(0.6, 2), head_clearance=rng.uniform(0.1, 1),
            min_wall=rng.uniform(0.8, 2),
        )
        if not p.problems():
            out.append(p)
    return out


@pytest.mark.parametrize("rows,cols", GRIDS)
def test_nothing_collides_at_any_whole_degree(rows, cols):
    assert collisions(Puzzle(rows=rows, cols=cols), range(91)) == []


@pytest.mark.parametrize("p", random_puzzles(50), ids=lambda p: f"{p.rows}x{p.cols}-{p.tile:.0f}mm")
def test_nothing_collides_with_random_valid_settings(p):
    assert collisions(p, range(91)) == []


def test_control_hinges_at_one_depth_do_collide(monkeypatch):
    """If this finds nothing, the collision tests above aren't checking anything."""
    monkeypatch.setattr(core.tiles, "lugs", lambda r, c: [(x, y, 1) for x, y, _ in lugs(r, c)])
    p = Puzzle()
    tiles = {(r, c): build_tile(r, c, p) for r, c in itertools.product(range(4), range(4))}
    for deg in range(91):
        placed = [place_tile(t, *spot, deg, p) for spot, t in tiles.items()]
        assert any((a ^ b).volume() > 1 for a, b in itertools.combinations(placed, 2) if boxes_meet(a, b)), deg


@pytest.mark.parametrize("p", [Puzzle(), Puzzle(rows=3, cols=5), *random_puzzles(10, seed=2)],
                         ids=lambda p: f"{p.rows}x{p.cols}-{p.tile:.0f}mm")
def test_tiles_never_come_closer_than_the_smallest_gap_setting(p):
    """Touching solids share no volume, so the collision tests can't see rubbing."""
    intended = min(p.face_gap, p.layer_gap, p.lug_clearance)
    assert smallest_gap(p, range(0, 91, 15)) >= intended - ROUND


@pytest.mark.parametrize("rows,cols", GRIDS)
def test_every_pin_can_be_pushed_in_from_the_back_at_45(rows, cols):
    p = Puzzle(rows=rows, cols=cols)
    tiles, _, joints = build(p)
    placed = [place_tile(t, *spot, 45, p) for spot, t in tiles.items()]
    path = cyl(0, 0, p.head, -8 * p.layer, 0)  # the head's way in, up to the mouth of its recess
    for h in joints:
        way_in = place_pin(path, h, 45, p)
        assert all((way_in ^ t).volume() < TOUCH for t in placed if boxes_meet(way_in, t)), h


@pytest.mark.parametrize("rows,cols", GRIDS)
def test_tiles_slide_in_from_the_lower_right_at_45(rows, cols):
    p = Puzzle(rows=rows, cols=cols)
    tiles, _, _ = build(p)
    down = []
    for spot, t in tiles.items():  # row by row from the top left
        home = place_tile(t, *spot, 45, p)
        for away in np.linspace(0, 1.5 * p.tile, 61):
            moving = home.translate([away, -away, 0])
            hit = [other for other, o in down if boxes_meet(moving, o) and (moving ^ o).volume() > TOUCH]
            assert not hit, f"tile {spot} hits {hit} when {away:.1f} mm from home"
        down.append((spot, home))

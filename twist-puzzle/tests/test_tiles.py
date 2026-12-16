import itertools
from dataclasses import replace

import numpy as np
import pytest
import trimesh

from core.params import Puzzle
from core.tiles import build_pin, build_tile, hinges

P = Puzzle()
SPOTS = list(itertools.product(range(4), range(4)))


def as_trimesh(solid):
    m = solid.to_mesh()
    return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=True)


def same_shape(a, b):
    return (a - b).volume() + (b - a).volume() < 0.01


@pytest.mark.parametrize("r,c", SPOTS)
def test_tile_is_one_watertight_piece(r, c):
    tile = build_tile(r, c, P)
    assert len(tile.decompose()) == 1
    mesh = as_trimesh(tile)
    assert mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0


def test_pin_is_one_watertight_piece():
    pin = build_pin(P)
    assert len(pin.decompose()) == 1
    assert as_trimesh(pin).is_watertight


def test_tile_has_the_documented_size():
    x0, y0, z0, x1, y1, z1 = build_tile(0, 0, P).bounding_box()
    assert np.allclose([z0, z1], [-12, 3])
    assert np.allclose([x0, y0, x1, y1], [-30, -30, 30, 30], atol=0.01)


def test_there_are_three_shapes_in_counts_4_4_8():
    shapes = []  # [solid, count]
    for r, c in SPOTS:
        tile = build_tile(r, c, P)
        for shape in shapes:
            if any(same_shape(shape[0], tile.rotate([0, 0, 90 * k])) for k in range(4)):
                shape[1] += 1
                break
        else:
            shapes.append([tile, 1])
    assert sorted(count for _, count in shapes) == [4, 4, 8]


def test_default_puzzle_needs_24_pins():
    assert len(hinges(P)) == 24


def test_impossible_settings_are_refused():
    with pytest.raises(ValueError, match="too small for its hinges"):
        build_tile(0, 0, replace(P, tile=15.0))

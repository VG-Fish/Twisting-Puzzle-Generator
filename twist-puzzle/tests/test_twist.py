import itertools

import numpy as np
import pytest

from core.params import Puzzle
from core.twist import lugs, pose, sign, twist

GRIDS = [(2, 2), (3, 3), (4, 4), (3, 5), (5, 2), (6, 6)]


def noise(rows, cols, px=8):
    return np.random.default_rng(0).integers(0, 255, (rows * px, cols * px, 3), np.uint8)


def corners(r, c, deg, p):
    """World position and layer of each lug of one tile."""
    x, y, a = pose(r, c, deg, p)
    a, h = np.deg2rad(a), p.tile / 2
    return [
        (x + h * (i * np.cos(a) - j * np.sin(a)), y + h * (i * np.sin(a) + j * np.cos(a)), layer)
        for i, j, layer in lugs(r, c)
    ]


@pytest.mark.parametrize("rows,cols", GRIDS)
def test_there_and_back_is_the_same_image(rows, cols):
    img = noise(rows, cols)
    there = twist(img, rows, cols)
    assert not np.array_equal(there, img)
    assert np.array_equal(twist(there, rows, cols, back=True), img)


def test_twist_refuses_tiles_that_are_not_square():
    with pytest.raises(AssertionError):
        twist(np.zeros((40, 50, 3)), 4, 4)


@pytest.mark.parametrize("rows,cols", GRIDS)
def test_pose_at_90_moves_pixels_where_twist_does(rows, cols):
    """Follow every pixel centre through the 3D pose and compare with twist()."""
    px = 8
    p = Puzzle(rows=rows, cols=cols, tile=float(px))  # one mm per pixel
    img = noise(rows, cols, px)
    out = np.zeros_like(img)
    for r, c in itertools.product(range(rows), range(cols)):
        x, y, a = pose(r, c, 90, p)
        a = np.deg2rad(a)
        for i, j in itertools.product(range(px), range(px)):
            u, v = j + 0.5 - px / 2, px / 2 - i - 0.5  # tile frame, y up
            wx = x + u * np.cos(a) - v * np.sin(a)
            wy = y + u * np.sin(a) + v * np.cos(a)
            row = int(np.floor(rows * px / 2 - wy))
            col = int(np.floor(wx + cols * px / 2))
            out[row, col] = img[r * px + i, c * px + j]
    assert np.array_equal(out, twist(img, rows, cols))


@pytest.mark.parametrize("rows,cols", GRIDS)
def test_sheet_closes_to_the_same_places(rows, cols):
    p = Puzzle(rows=rows, cols=cols)
    for r, c in itertools.product(range(rows), range(cols)):
        assert np.allclose(pose(r, c, 0, p)[:2], pose(r, c, 90, p)[:2])
        assert pose(r, c, 90, p)[2] == 90 * sign(r, c)


@pytest.mark.parametrize("rows,cols", GRIDS)
@pytest.mark.parametrize("deg", [0, 17, 45, 73, 90])
def test_each_neighbour_pair_shares_one_hinge_in_adjacent_layers(rows, cols, deg):
    p = Puzzle(rows=rows, cols=cols)
    points = [
        ((r, c), *corner)
        for r, c in itertools.product(range(rows), range(cols))
        for corner in corners(r, c, deg, p)
    ]
    hinges = set()
    for (ta, xa, ya, la), (tb, xb, yb, lb) in itertools.combinations(points, 2):
        if np.hypot(xa - xb, ya - yb) < 1e-6:
            assert la != lb, "two lugs in the same place at the same depth"
            if la // 2 == lb // 2:
                assert abs(ta[0] - tb[0]) + abs(ta[1] - tb[1]) == 1
                hinges.add(frozenset([ta, tb]))
    assert len(hinges) == rows * (cols - 1) + cols * (rows - 1)

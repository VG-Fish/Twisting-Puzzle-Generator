"""The twist itself. Images, 3D export and the viewer must all agree with this module."""

import numpy as np


def sign(r, c):            # even tiles turn counter-clockwise, odd tiles clockwise
    return 1 if (r + c) % 2 == 0 else -1

def twist(img, rows=4, cols=4, back=False):
    """H x W x C image -> the picture after the twist. back=True undoes it."""
    s = img.shape[0] // rows
    assert img.shape[:2] == (rows * s, cols * s), "image must divide into square tiles"
    out = img.copy()
    for r in range(rows):
        for c in range(cols):
            k = -sign(r, c) if back else sign(r, c)
            box = np.s_[r*s:(r+1)*s, c*s:(c+1)*s]
            out[box] = np.rot90(img[box], k)
    return out

def pose(r, c, deg, p):
    """Tile centre (x right, y up, mm) and rotation in degrees, for twist angle 0-90."""
    t = np.deg2rad(deg)
    d = p.tile * (np.cos(t) + np.sin(t))
    return (c - (p.cols-1)/2) * d, ((p.rows-1)/2 - r) * d, sign(r, c) * deg

def lugs(r, c):
    """The four corners of a tile: (x, y, layer). Corner signs are in the tile's own
    frame at 0 degrees. Layers 0-3 count down from the back of the face plate."""
    s = sign(r, c)
    odd = 0 if s > 0 else 1
    side, updown = 2 * (r % 2) + odd, 2 * (c % 2) + odd
    return [(1, -s, side), (-1, s, side), (-s, -1, updown), (s, 1, updown)]

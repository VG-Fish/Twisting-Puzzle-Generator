"""Find Ayeon's drawn lines, bridge the weak parts, and redraw them wide enough to print."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import smart as Z, merge as M
from smart import *
from functools import lru_cache

N = 800
MM = 123.4 / N
Z.DOT = MM
SOL = None
IMG = Image.open(P % "b").convert("RGB")
assert IMG.size == (N, N)
RGBB = np.asarray(IMG)
LB = F.lab(RGBB / 255).astype(np.float32)
L = LB[..., 0]
INKF = INK.astype(np.float32)
CHOC = 2


@lru_cache(None)
def ridge(sig):
    """Strength of dark lines about 2 x sig px wide, thinned to their middle (gamma-normalised second derivative of L*)."""
    g = lambda o: ndimage.gaussian_filter(L, sig, order=o, mode="nearest") * sig**2
    yy, xx, xy = g((2, 0)), g((0, 2)), g((1, 1))
    t = np.sqrt(((yy - xx) / 2) ** 2 + xy**2)
    big = (yy + xx) / 2 + t
    th = 0.5 * np.arctan2(2 * xy, xx - yy)  # th: across the line
    i, j = np.mgrid[:N, :N].astype(float)
    c, s = np.cos(th), np.sin(th)
    at = lambda k: ndimage.map_coordinates(big, [i + k * s, j + k * c], order=1, mode="nearest")
    return big, (big > 0) & (big >= at(1)) & (big > at(-1)), th


EIGHT = np.ones((3, 3))


def trace(sig, high, low, minlen):
    """Middle lines: start where the line is stronger than `high`, follow it while above `low`; drop those under minlen mm."""
    big, mid, th = ridge(sig)
    m = mid & (big > low)
    a, n = ndimage.label(ndimage.binary_dilation(m, EIGHT), EIGHT)
    a = a * m
    top = ndimage.maximum(np.where(m, big, 0), a, np.arange(n + 1))
    size = np.bincount(a.ravel(), minlength=n + 1) * MM
    ok = (top >= high) & (size >= minlen)
    ok[0] = False
    return ok[a]


def thin_out(m, sig, space):
    """Where lines run closer together than `space` mm (hair), keep the stronger ones."""
    if not space:
        return m
    big, _, th = ridge(sig)
    a, n = ndimage.label(m, EIGHT)
    s = ndimage.sum(big, a, np.arange(n + 1))
    order = np.argsort(-s[1:]) + 1
    at = ndimage.find_objects(a)
    r = int(np.ceil(space / MM))
    y, x = np.ogrid[-r : r + 1, -r : r + 1]
    disc = x * x + y * y <= r * r
    taken = np.zeros((N + 2 * r, N + 2 * r), bool)
    out = np.zeros_like(m)
    for k in order:
        i, j = np.nonzero(a[at[k - 1]] == k)
        i = i + at[k - 1][0].start
        j = j + at[k - 1][1].start
        free = ~taken[i + r, j + r]
        if free.mean() < 0.5:
            continue
        out[i[free], j[free]] = 1
        for u, v in zip(i[free], j[free]):
            taken[u : u + 2 * r + 1, v : v + 2 * r + 1] |= disc
    a, n = ndimage.label(ndimage.binary_dilation(out, EIGHT), EIGHT)
    a = a * out
    ok = np.bincount(a.ravel(), minlength=n + 1) * MM >= 1.5
    ok[0] = False
    return ok[a]  # no short dashes


def widen(m, w):
    return ndimage.distance_transform_edt(~m) * MM <= w / 2 if m.any() else m


@lru_cache(None)
def fill(clean, T=0.4):
    """Ayeon in three colors. clean: her thin lines are filled in first, so only whole areas are left."""
    x = LB
    if clean:
        lo = ndimage.grey_closing(
            L, footprint=np.hypot(*np.mgrid[-clean : clean + 1, -clean : clean + 1]) <= clean + 0.3
        )
        d = (lo - L) > 2
        i, j = ndimage.distance_transform_edt(d, return_distances=False, return_indices=True)
        x = ndimage.gaussian_filter(LB[i, j], (1, 1, 0))
    return smart(F.nearest(x, INKF), x, T) if T else F.nearest(x, INKF)


def ayeon(sig=1.5, high=8, low=3, minlen=3, width=0.6, space=0, clean=3):
    b = fill(clean).copy()
    if width:
        b[widen(thin_out(trace(sig, high, low, minlen), sig, space), width)] = CHOC
    return b


def pic(b):
    return Image.fromarray(PAL.astype(np.uint8)[b])

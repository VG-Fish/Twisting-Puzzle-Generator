"""Sol's lines redrawn the way Ayeon's were. Ayeon always has the redrawn lines chosen before."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from fin import *
import ink
from functools import lru_cache

AY = parts(4, 3, 0.45)[0]
SI = Image.open(P % "a").convert("RGB").resize((N, N), Image.Resampling.LANCZOS)
LS = F.lab(np.asarray(SI) / 255).astype(np.float32)
LA = LS[..., 0]
ink.L, ink.LB = LA, LS
ink.ridge.cache_clear()
ink.fill.cache_clear()  # from here on trace() and fill() look at Sol
sim.nobone = lambda l, w: NOBO[w]
NOBO = [None, AY[1]]


def big(m, least=250):
    a, n = ndimage.label(m)
    c = np.bincount(a.ravel())
    c[0] = 0
    return (c >= least)[a]


FIG = ndimage.binary_fill_holes(
    np.pad(
        ndimage.binary_closing(np.pad(big(ndimage.binary_opening(LA > 62, iterations=2)), 12), iterations=9)[
            12:-12, 12:-12
        ],
        ((0, 1), (0, 0)),
        constant_values=1,
    )
)[:-1]
FIG = ndimage.binary_dilation(FIG, iterations=5)  # skin, eyes, mouth and shirt with their outlines; not hair or wall
up = lambda x, k=UP: np.kron(x, np.ones((k, k), x.dtype))
to = lambda l, n: l[(np.arange(n) * l.shape[0] // n)[:, None], np.arange(n) * l.shape[0] // n]
OLD = sol()
OLDG = without(OLD, LABS[0], (1, 2))


@lru_cache(None)
def base(clean):
    f = fill(clean)
    return f, without(f, LS, (1, 2))


def sparts(high, low, width, area="fig", clean=3, sig=1.5, minlen=2):
    m = trace(sig, high, low, minlen)
    fine = N * UP
    if area == "fig":
        m = m & FIG
    pt = np.ones((fine + 1,) * 2, bool)
    i, j = np.nonzero(m)
    pt[i * UP + 1, j * UP + 1] = 0
    yy = ndimage.distance_transform_edt(pt) * MM / UP
    on = (yy[:-1, :-1] + yy[1:, 1:] + yy[:-1, 1:] + yy[1:, :-1]) / 4 <= width / 2
    o = []
    for x, old in zip(base(clean), (OLD, OLDG)):
        x = up(x)
        if area == "fig":
            x = np.where(up(FIG), x, to(old, fine))
        o.append(np.where(on, CHOC, x).astype(np.uint8))
    return tuple(o)


def laysol(ps, runs=2, h=H):
    NOBO[0] = ps[1]
    return lay2(ps[0], AY[0], h, runs)


BEFORE = (OLD, OLDG)


# reference lines, found the other way
def slines(depth=6, r=4, least=3):
    d = ndimage.grey_closing(LA, footprint=np.hypot(*np.mgrid[-r : r + 1, -r : r + 1]) <= r + 0.3) - LA
    m = (d > depth) & FIG
    m[715:, 80:155] = 0  # not the red arrow
    a, n = ndimage.label(m, EIGHT)
    ob = ndimage.find_objects(a)
    ext = np.array([0] + [np.hypot(s[0].stop - s[0].start, s[1].stop - s[1].start) * MM for s in ob])
    return np.where(ext[a] >= least, a, 0)


SR = {d: slines(d) for d in (4, 6, 10)}
SD = F.nearest(LS, INKF) == 2
y, x = np.mgrid[:N, :N]
HAND = ((x > 440) & (x < 505) & (y > 515) & (y < 660)) | ((x > 435) & (x < 645) & (y >= 640))
FACE = ~HAND & (y < 655) & (x < 600) & ~((x < 200) & (y > 600))
SREG = np.where(HAND, 1, np.where(FACE, 0, 2))


def SF(v, ref):
    c = v == 2
    near = ndimage.distance_transform_edt(~c) * MM <= 0.35
    busy = ndimage.uniform_filter(c.astype(np.float32), int(2.4 / MM) | 1)
    got = near & (busy < 0.6)
    m = ref > 0
    k = [float(got[m & (SREG == q)].mean()) for q in range(3)]
    al = 0.5 * k[0] + 0.3 * k[1] + 0.2 * k[2]
    cc = c & FIG & ~ndimage.binary_dilation(SD & ~m, iterations=2)
    cc[715:, 80:155] = 0
    on = float((cc & (ndimage.distance_transform_edt(~m) * MM <= 0.2)).sum() / max(1, cc.sum()))
    return 2 * al * on / (al + on), al, on, k


def sgo(a):
    ps = BEFORE if a is None else sparts(*a)
    o = {}
    for runs in (2, 3):
        st = laysol(ps, runs)
        v = view(st, which=(0,))[0]
        for d in (4, 6, 10) if runs == 2 else (6,):
            o[f"{runs}/{d}"] = SF(v, SR[d])
        if runs == 2:
            o.update(pieces=npieces(st), sol=solerr(st))
    return a, o


def line(a, o):
    print(
        a,
        " ".join(f"{k} {o[k][0]:.3f}" for k in ("2/6", "3/6", "2/4", "2/10")),
        "kept",
        [round(q, 2) for q in o["2/6"][3]],
        "on %.2f" % o["2/6"][2],
        o["pieces"],
        "sol %.2f" % o["sol"],
        flush=True,
    )

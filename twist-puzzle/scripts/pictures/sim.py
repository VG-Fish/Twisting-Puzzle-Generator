import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from ink import *
import math

H = 0.28


def sol():
    Z.DOT = 123.4 / 512
    l = smart(F.nearest(LABS[0], INKF), LABS[0], 0.4)
    Z.DOT = MM
    return l


def now():  # Ayeon exactly as on the last page
    Z.DOT = 123.4 / 512
    l = smart(F.nearest(LABS[1], INKF), LABS[1], 0.4)
    Z.DOT = MM
    return l


SEEN512 = [LABS[0], LABS[1]]
_G = {}


def geo(h):
    if h not in _G:
        laid = F.strips(Q, 0.2, h, on_printer=True)
        _G[h] = laid, [F._seen(r, c, Q, laid) for r, c in np.ndindex(4, 4)]
    return _G[h]


def nobone(l, which):
    x = LB if l.shape[0] == N else SEEN512[which]
    return without(l, x, (1, 2))


DARK = np.argsort(np.argsort(INK[:, 0]))


def lay2(a, b, h=H, runs=2):
    """core.filament.reduce_ridged for given label pictures of any size, no bone white where the ridge is too thin for two colors."""
    laid, G = geo(h)
    sh = laid.reach < 0.4
    two = [(a, nobone(a, 0)), (b, nobone(b, 1))]
    out = []
    for ins, views in G:
        made = np.zeros((2, *ins.shape), np.uint8)
        for v, (w, uv) in enumerate(views):
            for k in (0, 1):
                made[k][w] = two[v][k][F._pixel(uv, two[v][k].shape)]
        m = made[0]
        m[:, :, sh] = made[1][:, :, sh]
        n = m.shape[-1]
        lo, hi = m[:, 0][:, sh], m[:, 1][:, sh]
        both = np.where(DARK[lo] <= DARK[hi], lo, hi)
        m[:, 0][:, sh] = both
        m[:, 1][:, sh] = both  # as reduce_ridged does it
        both = m[:, 0][:, sh]
        com = ins[:, 0, sh] | ins[:, 1, sh]
        both = F._clean_runs(both.reshape(-1, n), com.reshape(-1, n), runs).reshape(both.shape)
        m = F._clean_runs(m.reshape(-1, n), ins.reshape(-1, n), runs).reshape(m.shape)
        m[:, 0, sh] = m[:, 1, sh] = both
        out.append(m)
    return np.stack(out).reshape(4, 4, *out[0].shape)


def view(st, h=H, size=(N, N), which=(0, 1)):
    laid, G = geo(h)
    o = []
    for v in which:
        cnt = np.zeros((*size, 3), np.int32)
        for (ins, views), m in zip(G, st.reshape(16, *st.shape[2:])):
            w, uv = views[v]
            np.add.at(cnt, (*F._pixel(uv, size), m[w]), 1)
        e = cnt.sum(-1) == 0
        i, j = ndimage.distance_transform_edt(e, return_distances=False, return_indices=True)
        o.append(cnt[i, j].argmax(-1).astype(np.uint8))
    return o


# ---- her lines, found another way: dark spots a closing fills in, not ridges
def lines(depth=6, r=4, least=3):
    d = ndimage.grey_closing(L, footprint=np.hypot(*np.mgrid[-r : r + 1, -r : r + 1]) <= r + 0.3) - L
    m = d > depth
    m &= ndimage.uniform_filter(L, 41) > 30  # not the dark background
    a, n = ndimage.label(m, EIGHT)
    ob = ndimage.find_objects(a)
    ext = np.array([0] + [np.hypot(s[0].stop - s[0].start, s[1].stop - s[1].start) * MM for s in ob])
    return np.where(ext[a] >= least, a, 0)


REF = lines()
D = F.nearest(LB, INKF) == 2
BOX = dict(face=(285, 285, 560, 530), hand=(80, 435, 510, 800))


def region():
    r = np.zeros((N, N), np.uint8) + 2
    x0, y0, x1, y1 = BOX["face"]
    r[y0:y1, x0:x1] = 0
    x0, y0, x1, y1 = BOX["hand"]
    y, x = np.mgrid[:N, :N]
    hand = (x >= x0) & (x < x1) & (y >= y0) & ~((x > 330) & (y < 560)) & ~((x > 400) & (y > 650))
    r[hand] = 1
    return r


REG = region()
DISC = (
    lambda mm: np.hypot(*np.mgrid[-int(mm / MM) - 1 : int(mm / MM) + 2, -int(mm / MM) - 1 : int(mm / MM) + 2]) * MM
    <= mm
)
SUBJ = ndimage.binary_opening(ndimage.uniform_filter(L, 41) > 30, iterations=2)


def score(v, ref=REF):
    c = v == 2
    near = ndimage.distance_transform_edt(~c) * MM <= 0.35
    busy = ndimage.uniform_filter(c.astype(np.float32), int(2.4 / MM) | 1)
    got = near & (busy < 0.6)
    m = ref > 0
    kept = [float(got[m & (REG == k)].mean()) for k in range(3)]
    n = np.bincount(ref.ravel())
    g = np.bincount(ref.ravel(), got.ravel())
    long = np.nonzero(n * MM * MM > 0.8)[0][1:]
    whole = float((g[long] / n[long] >= 0.9).mean())
    false = c & (ndimage.distance_transform_edt(~(m | D)) * MM > 0.6) & SUBJ
    return dict(
        kept=kept, whole=whole, false=float(false.sum() / SUBJ.sum()), dark=float((c & SUBJ).sum() / SUBJ.sum())
    )


def npieces(st, h=H):
    laid, G = geo(h)
    ins = np.stack([g[0] for g in G])
    a = np.moveaxis(st.reshape(16, *st.shape[2:]), 3, 2)
    i = np.moveaxis(ins, 3, 2)
    a = a.reshape(-1, 2, a.shape[-1])
    i = i.reshape(a.shape)
    s = np.zeros((3, 3, 3), int)
    s[1, 1] = 1
    s[1, :, 1] = 1
    return sum(ndimage.label((a == k) & i, s)[1] for k in range(3))


def solerr(st, h=H):
    laid, G = geo(h)
    e = n = 0
    for (ins, views), m in zip(G, st.reshape(16, *st.shape[2:])):
        w, uv = views[0]
        t = LABS[0][F._pixel(uv, (512, 512))]
        e += np.linalg.norm(t - INK[m[w]], axis=-1).sum()
        n += w.sum()
    return float(e / n)


def run(b, h=H, a=None):
    st = lay2(SOLM() if a is None else a, b, h)
    v = view(st, h, which=(1,))[0]
    return dict(**score(v), pieces=npieces(st, h), sol=solerr(st, h)), st, v


@lru_cache(None)
def SOLM():
    return sol()

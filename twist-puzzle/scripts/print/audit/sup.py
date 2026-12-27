import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from workdir import WORK

import sys

S = WORK + "/audit/"
import numpy as np, pickle
from ridge import ras
from scipy import ndimage
from core.twist import lugs

G = np.load(S + "final-tiles.npy").astype(float)
F = pickle.load(open(S + "final-tiles.pkl", "rb"))
s = np.isin(G[:, 6], [F[a] for a in ("Support", "Support interface", "Support transition")])
T = G[:, 6] == F["Prime tower"]
g = G.copy()
g[:, 7] = np.where(s, 1, 0)
g = g[~T]
P = 0.04
st = 43.05
zs = np.round(np.arange(1, 33) * 0.28, 2)
rep = {}
yy, xx = np.mgrid[:300, :300]
R = np.hypot(xx - 150, yy - 150) * P
for r in range(4):
    for c in range(4):
        for i, (sx, sy, L) in enumerate(lugs(r, c)):
            x, y = 128 + (c - 1.5) * st + sx * 15.425, 126 + (1.5 - r) * st + sy * 15.425
            q = g[(abs(g[:, 0] - x) < 9) & (abs(g[:, 1] - y) < 9)]
            ims = [ras(q[abs(q[:, 4] - z) < 0.02], x - 6, y - 6, 300) for z in zs]
            z0 = (3 - L) * 2.24
            hole = min(
                (np.where(a == 2, R, 9).min() for a, z in zip(ims, zs) if z0 + 0.01 < z < z0 + 1.97)
            )  # nearest support to axis inside lug's height
            corner = [(ims[k] == 2).sum() * P * P for k in (29, 30)]
            under = (ims[int(round(z0 / 0.28)) - 1] == 2).sum() * P * P if L < 3 else None
            under2 = (ims[int(round(z0 / 0.28)) - 2] == 2).sum() * P * P if L < 3 else None
            bed = (ims[0] == 2).sum() * P * P
            # connected columns: 3D label of support alone, look at its lowest layer and what is beneath
            V = np.stack([a == 2 for a in ims])
            B = np.stack([a > 0 for a in ims])
            lab, n = ndimage.label(ndimage.binary_dilation(V, structure=np.ones((1, 9, 9))))
            fl = []
            cols = []
            for k in range(1, n + 1):
                m = (lab == k) & V
                ks = np.flatnonzero(m.any((1, 2)))
                k0 = ks[0]
                a = m.sum((1, 2))[ks] * P * P
                held = 1.0 if k0 == 0 else (m[k0] & B[k0 - 1]).sum() / max(m[k0].sum(), 1)
                held2 = 1.0 if k0 < 2 else (m[k0] & (B[k0 - 1] | B[k0 - 2])).sum() / m[k0].sum()
                cols.append(
                    (
                        round(zs[k0], 2),
                        round(zs[ks[-1]], 2),
                        round(held, 2),
                        round(held2, 2),
                        round(a.min(), 1),
                        round(a[0], 1),
                    )
                )
            rep.setdefault(L, []).append(
                (round(float(hole), 2), [round(v, 1) for v in corner], under, under2, round(bed, 1), cols)
            )
for L in sorted(rep):
    v = rep[L]
    print(
        "LUG LAYER",
        L,
        "n",
        len(v),
        "nearest support to axis within lug height",
        min(a[0] for a in v),
        "| corner support area z8.40/8.68 min",
        np.min([a[1] for a in v], 0),
        "| under lug",
        None if v[0][2] is None else (round(min(a[2] for a in v), 1), round(min(a[3] for a in v), 1)),
        "| on bed min",
        min(a[4] for a in v),
    )
    for ex in sorted({str(a[5]) for a in v})[:4]:
        print("   columns (z from,to,held by layer below,held within 2 layers,min area,first area)", ex)
from scipy.spatial import cKDTree

b = G[~T]
t = G[T]
for z in (0.28, 0.56, 4.2):
    A = t[abs(t[:, 4] - z) < 0.02]
    B = b[abs(b[:, 4] - z) < 0.02]
    d = cKDTree(np.r_[B[:, :2], B[:, 2:4]]).query(A[:, :2])[0].min()
    print("tower gap edge to edge z", z, round(d - A[0, 5] / 2 - B[0, 5] / 2, 2))
print("tower first layer", t[abs(t[:, 4] - 0.28) < 0.02][:, :2].min(0), t[abs(t[:, 4] - 0.28) < 0.02][:, :2].max(0))

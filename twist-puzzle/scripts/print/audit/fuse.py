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

st = 43.05
G = np.load(S + "s1w90.npy")
F = pickle.load(open(S + "s1w90.pkl", "rb"))
sup = np.isin(G[:, 6], [F["Support"], F["Support interface"]])
g = G.copy()
g[:, 7] = sup
yy, xx = np.mgrid[:250, :250]
R = np.hypot(xx - 125, yy - 125) * 0.04
out = {}
for r in range(4):
    for c in range(4):
        for sx, sy, L in lugs(r, c):
            if L % 2 == 0:
                continue
            x, y = 128 + (c - 1.5) * st + sx * 15.425, 126 + (1.5 - r) * st + sy * 15.425
            z0 = (3 - L) * 2.24
            q = g[(abs(g[:, 0] - x) < 6) & (abs(g[:, 1] - y) < 6)]
            mg = 9
            ov = 0
            n = 0
            for k in range(7):
                a = ras(q[abs(q[:, 4] - (z0 + 0.28 * (k + 1))) < 0.02], x - 5, y - 5, 250)
                s = (a == 2) & (R < 2.6)
                w = a == 1
                if s.any():
                    n += 1
                    d = ndimage.distance_transform_edt(~w) * 0.04
                    mg = min(mg, d[s].min())
            out.setdefault(L, []).append((n, round(float(mg), 2)))
for L, v in out.items():
    print(
        "loose lug layer",
        L,
        "holes with support inside",
        sum(x[0] > 0 for x in v),
        "of",
        len(v),
        "layers",
        v[0][0],
        "closest support-to-wall gap mm",
        sorted(x[1] for x in v),
    )

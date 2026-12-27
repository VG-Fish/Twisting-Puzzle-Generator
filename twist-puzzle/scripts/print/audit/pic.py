import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from workdir import WORK

import sys

S = WORK + "/audit/"
import numpy as np, pickle
from PIL import Image, ImageDraw
from ridge import ras

G = np.load(S + "s1w90.npy")
F = pickle.load(open(S + "s1w90.pkl", "rb"))
st = 43.05
sup = np.isin(G[:, 6], [F["Support"], F["Support interface"]])
g = G.copy()
g[:, 7] = 0
g[sup, 7] = 1
g[g[:, 6] == F["Overhang wall"], 7] = 2
g[g[:, 6] == F["Bridge"], 7] = 2
g[g[:, 6] == F["Sparse infill"], 7] = 3
C = np.array([[255, 255, 255], [90, 62, 51], [90, 170, 90], [230, 60, 60], [230, 170, 60]], np.uint8)
from core.twist import lugs

rows = []
for r, c, i, zs in (
    (0, 1, 0, (4.2, 4.48, 4.76, 5.32, 5.6, 6.44, 8.68, 9.24)),
    (0, 1, 2, (0.28, 0.56, 1.12, 1.4, 1.96, 4.48, 8.68, 9.24)),
    (1, 1, 0, (1.96, 2.52, 3.36, 4.2, 4.48, 6.72, 8.68, 9.24)),
    (0, 0, 0, (6.44, 7.0, 7.28, 7.84, 8.4, 8.68, 8.96, 9.24)),
):
    sx, sy, L = lugs(r, c)[i]
    x, y = 128 + (c - 1.5) * st + sx * 15.425, 126 + (1.5 - r) * st + sy * 15.425
    q = g[(abs(g[:, 0] - x) < 9) & (abs(g[:, 1] - y) < 9)]
    ims = []
    for z in zs:
        im = ras(q[abs(q[:, 4] - z) < 0.02], x - 6, y - 6, 300)
        I = Image.fromarray(C[im][::-1])
        d = ImageDraw.Draw(I)
        d.text((4, 4), f"{r}{c} lug{L} z{z}", fill=(0, 0, 255))
        d.ellipse([150 - 41.6 - 0, 150 - 41.6, 150 + 41.6, 150 + 41.6], outline=(0, 0, 255))
        ims.append(np.asarray(I))
        a = im > 0
        yy, xx = np.mgrid[:300, :300]
        R = np.hypot(xx - 150, yy - 150) * 0.04
        an = (R < 3.55) & (R > 1.9)
        if z > (3 - L) * 2.24 + 0.8 and z < (3 - L) * 2.24 + 1.97:
            print((r, c), "lug", L, "z", z, "lug ring filled %.3f" % (a & an & (im != 2)).sum().__truediv__(an.sum()))
    rows.append(np.hstack(ims))
Image.fromarray(np.vstack(rows)).save(S + "lugs.png")

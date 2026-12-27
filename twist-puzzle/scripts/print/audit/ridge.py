"""Raster check of the ridge zone from real G-code: voids, contact between colors, what each color sits on."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from workdir import WORK

import sys
import numpy as np, pickle
from scipy import ndimage

S = WORK + "/audit/"
P = 0.04


def ras(q, x0, y0, n):
    """tool id map of extruded area, 0 none"""
    im = np.zeros((n, n), np.uint8)
    yy, xx = np.mgrid[:n, :n]
    X = x0 + (xx + 0.5) * P
    Y = y0 + (yy + 0.5) * P
    for s in q:
        r = s[5] / 2
        i0, i1 = int((min(s[1], s[3]) - r - y0) / P), int((max(s[1], s[3]) + r - y0) / P) + 1
        j0, j1 = int((min(s[0], s[2]) - r - x0) / P), int((max(s[0], s[2]) + r - x0) / P) + 1
        i0, j0 = max(i0, 0), max(j0, 0)
        i1, j1 = min(i1, n), min(j1, n)
        if i0 >= i1 or j0 >= j1:
            continue
        a, b = X[i0:i1, j0:j1], Y[i0:i1, j0:j1]
        dx, dy = s[2] - s[0], s[3] - s[1]
        L = dx * dx + dy * dy
        t = np.clip(((a - s[0]) * dx + (b - s[1]) * dy) / max(L, 1e-9), 0, 1)
        m = (a - s[0] - t * dx) ** 2 + (b - s[1] - t * dy) ** 2 <= r * r
        im[i0:i1, j0:j1][m] = int(s[7]) + 1
    return im


if __name__ == "__main__":
    for case in sys.argv[1:]:
        G = np.load(S + case + ".npy")
        F = pickle.load(open(S + case + ".pkl", "rb"))
        G = G[(G[:, 6] != F["Prime tower"]) & (G[:, 4] > 10)]
        st = 43.05
        zs = np.unique(G[:, 4])
        for r, c in ((1, 1), (1, 2)):
            cx, cy = 128 + (c - 1.5) * st, 126 + (1.5 - r) * st
            n = 800
            x0, y0 = cx - 16, cy - 16
            prev = None
            tot = []
            g = G[(abs(G[:, 0] - cx) < 18) & (abs(G[:, 1] - cy) < 18)]
            for z in zs:
                im = ras(g[g[:, 4] == z], x0, y0, n)
                sol = im > 0
                fill = ndimage.binary_fill_holes(sol)
                if z < 11.1:
                    prev = im
                    continue
                row = [
                    round(float(z), 2),
                    int(sol.sum() * P * P),
                    round(float((fill & ~sol).sum() / max(fill.sum(), 1)), 3),
                ]
                for k in (1, 2, 3):
                    m = im == k
                    if not m.any():
                        row.append(None)
                        continue
                    lab, cnt = ndimage.label(m)
                    on = (m & (prev > 0)).sum() / m.sum()
                    per = ndimage.mean(prev > 0, lab, range(1, cnt + 1))
                    ar = ndimage.sum(m, lab, range(1, cnt + 1)) * P * P
                    row.append(
                        (
                            round(float(m.sum() * P * P), 1),
                            "on plastic %.2f" % on,
                            "pieces %d" % cnt,
                            "weak(<40%% held, >.05mm2) %d" % int(((np.array(per) < 0.4) & (ar > 0.05)).sum()),
                            "smallest %.2f" % ar.min(),
                        )
                    )
                prev = im
                tot.append(row)
            print(case, "tile", r, c)
            [print("  ", *t) for t in tot[::3]]

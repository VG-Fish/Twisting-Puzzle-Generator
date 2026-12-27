import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from workdir import WORK

import sys

S = WORK + "/audit/"
import numpy as np, pickle
from ridge import ras
from scipy import ndimage

G = np.load(S + "final-tiles.npy").astype(float)
F = pickle.load(open(S + "final-tiles.pkl", "rb"))
N = {v: k for k, v in F.items()}
G = G[G[:, 6] != F["Prime tower"]]
st = 43.05
for z in (10.36, 10.64, 10.92, 11.2, 11.48, 17.64, 18.76):
    q = G[abs(G[:, 4] - z) < 0.02]
    print(
        z,
        {
            f"{N[int(k)]}/{'cgw'[int(t)]}": (
                round(q[(q[:, 6] == k) & (q[:, 7] == t)][:, 8].sum() * 2.405),
                round(np.median(q[(q[:, 6] == k) & (q[:, 7] == t)][:, 10]) / 60),
            )
            for k in np.unique(q[:, 6])
            for t in (0, 1, 2)
            if ((q[:, 6] == k) & (q[:, 7] == t)).any()
        },
    )
# unsupported visible-wall runs at 10.92 and 17.64: where, how long
for z in (10.92, 11.2, 17.64, 18.48):
    allr = []
    for r in range(4):
        for c in range(4):
            cx, cy = 128 + (c - 1.5) * st, 126 + (1.5 - r) * st
            g = G[(abs(G[:, 0] - cx) < 18) & (abs(G[:, 1] - cy) < 18)]
            p = ras(g[abs(g[:, 4] - z + 0.28) < 0.02], cx - 16, cy - 16, 640) > 0
            o = g[(abs(g[:, 4] - z) < 0.02) & np.isin(g[:, 6], [F["Outer wall"], F["Overhang wall"], F["Top surface"]])]
            L = np.hypot(o[:, 2] - o[:, 0], o[:, 3] - o[:, 1])
            n = np.maximum(1, (L / 0.1).astype(int))
            run = 0
            last = None
            for a, k, l in zip(o, n, L):
                if last is None or abs(a[0] - last[0]) + abs(a[1] - last[1]) > 0.05:
                    if run > 1:
                        allr.append((run, int(a[7])))
                    run = 0
                for t in (np.arange(k) + 0.5) / k:
                    x = a[0] + t * (a[2] - a[0])
                    y = a[1] + t * (a[3] - a[1])
                    i, j = int((y - cy + 16) / 0.05), int((x - cx + 16) / 0.05)
                    h = p[max(i - 3, 0) : i + 4, max(j - 3, 0) : j + 4].any()
                    if h:
                        if run > 1:
                            allr.append((run, int(a[7])))
                        run = 0
                    else:
                        run += l / k
                last = a[2:4]
    R = np.array([a[0] for a in allr])
    print(
        "z",
        z,
        "wall runs over air >1 mm:",
        len(R),
        "longest",
        R.max(initial=0).round(1),
        "total mm",
        R.sum().round(),
        ">3mm",
        (R > 3).sum(),
        "by color",
        {k: sum(1 for a in allr if a[1] == k) for k in (0, 1, 2)},
    )

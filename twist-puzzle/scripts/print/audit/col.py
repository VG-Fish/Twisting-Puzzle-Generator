import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from workdir import WORK

import sys

S = WORK + "/audit/"
import numpy as np, pickle
from ridge import ras
from scipy import ndimage
from PIL import Image

G = np.load(S + "final-tiles.npy").astype(float)
F = pickle.load(open(S + "final-tiles.pkl", "rb"))
G = G[(G[:, 6] != F["Prime tower"]) & (G[:, 4] > 9.9)]
st = 43.05
P = 0.04
n = 800
tot = {}
bigs = []
C = np.array([[255, 255, 255], [90, 62, 51], [140, 143, 145], [227, 220, 203]], np.uint8)
sk = [F[a] for a in ("Outer wall", "Overhang wall", "Top surface")]
for r in range(4):
    for c in range(4):
        cx, cy = 128 + (c - 1.5) * st, 126 + (1.5 - r) * st
        g = G[(abs(G[:, 0] - cx) < 18) & (abs(G[:, 1] - cy) < 18)]
        prev = None
        for z in np.round(np.arange(36, 69) * 0.28, 2):
            q = g[abs(g[:, 4] - z) < 0.02]
            im = ras(q, cx - 16, cy - 16, n)
            if prev is not None and z > 10.6:
                w = q[np.isin(q[:, 6], sk)]
                vis = ras(w, cx - 16, cy - 16, n) > 0
                for k in (1, 2, 3):
                    m = im == k
                    if not m.any():
                        continue
                    lab, cnt = ndimage.label(m, np.ones((3, 3)))
                    idx = range(1, cnt + 1)
                    held = np.atleast_1d(ndimage.mean(prev, lab, idx))
                    ar = np.atleast_1d(ndimage.sum(m, lab, idx)) * P * P
                    a = tot.setdefault((z, k), [0, 0, 0, 0, 1.0])
                    a[0] += ar.sum()
                    a[1] += (held * ar).sum()
                    a[2] += cnt
                    a[3] += int(((held < 0.4) & (ar > 0.05)).sum())
                    a[4] = min(a[4], held[ar > 0.3].min(initial=1))
                # unsupported spots in walls you see: how far from support
                un = vis & ~prev
                d = ndimage.distance_transform_edt(~prev) * P
                tot.setdefault((z, "v"), []).append((un.sum() / max(vis.sum(), 1), d[vis].max(initial=0)))
                if z in (10.64, 10.92, 11.2, 11.48):
                    bigs.append((z, round(float((ndimage.distance_transform_edt(~prev) * P)[im > 0].max()), 2)))
            if (r, c) == (1, 1) and z in (10.36, 10.64, 10.92, 11.2, 11.48, 13.16):
                Image.fromarray(C[im][::-1]).save(S + f"l{z}.png")
            prev = im > 0
for z in np.round(np.arange(38, 69) * 0.28, 2):
    print(
        z,
        {
            k: "%.0f mm2 held %.2f pieces %d weak %d worst %.2f"
            % (tot[z, k][0], tot[z, k][1] / tot[z, k][0], tot[z, k][2], tot[z, k][3], tot[z, k][4])
            for k in (1, 2, 3)
            if (z, k) in tot
        },
        "visible walls unheld %.3f, farthest %.2f"
        % (np.mean([a for a, _ in tot[z, "v"]]), max(b for _, b in tot[z, "v"])),
    )
for z in (10.64, 10.92, 11.2, 11.48):
    print("farthest point from plastic below at", z, max(b for a, b in bigs if a == z))

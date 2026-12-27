import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from workdir import WORK

import sys
import numpy as np, pickle
from core.twist import lugs

S = WORK + "/audit/"
case = sys.argv[1]
G = np.load(S + case + ".npy")
F = pickle.load(open(S + case + ".pkl", "rb"))
N = {v: k for k, v in F.items()}
st = 2 * (30.85 / 2 + 3.6) + 5
print("layers", np.unique(G[:, 4].round(2))[:4], len(np.unique(G[:, 4])), "first height", G[0, 9])
sup = {F[k] for k in ("Support", "Support interface") if k in F}
res = {}


def seg_dist(P, A):  # nearest distance of point to segments
    d = A[:, 2:4] - A[:, :2]
    t = np.clip(((P - A[:, :2]) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1)
    return np.linalg.norm(A[:, :2] + t[:, None] * d - P, axis=1)


for r in range(4):
    for c in range(4):
        X = 128 + (c - 1.5) * st
        Y = 126 + (1.5 - r) * st
        for sx, sy, L in lugs(r, c):
            P = np.array([X + sx * 15.425, Y + sy * 15.425])
            z0 = (3 - L) * 2.24
            near = G[(abs(G[:, :2] - P).max(1) < 4.5)]
            for k in range(8):
                zt = round(z0 + (k + 1) * 0.28, 2)
                q = near[abs(near[:, 4] - zt) < 0.06]
                m = q[~np.isin(q[:, 6], list(sup))]
                if not len(m):
                    continue
                d = seg_dist(P, m)
                i = d - m[:, 5] / 2
                inn = 2 * i.min()
                ring = m[(d < 4.0)]
                w = m[d - m[:, 5] / 2 < i.min() + 0.05, 5]
                rt = seg_dist(P, q[np.isin(q[:, 6], list(sup))]) if len(q) > len(m) else np.array([9.0])
                res.setdefault((L, k), []).append((inn, w.mean(), rt.min(), sorted({N[int(f)] for f in ring[:, 6]})))
for (L, k), v in sorted(res.items()):
    kind = "grip" if L % 2 == 0 else "loose"
    nom = 3.33 if kind == "grip" else (4.78 if k * 0.28 + 0.14 < 0.76 else 3.68)
    a = np.array([x[0] for x in v])
    fs = sorted({f for x in v for f in x[3]})
    print(
        f"layer {L} {kind} slice {k + 1} n={len(v)} hole nominal {nom:.2f} gcode {a.min():.3f}-{a.max():.3f} mean {a.mean():.3f} width {np.mean([x[1] for x in v]):.2f} nearest support line to axis {min(x[2] for x in v):.2f}",
        fs,
    )

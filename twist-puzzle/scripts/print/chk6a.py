import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import WORK

import sys

sys.dont_write_bytecode = True
import numpy as np, trimesh
from dataclasses import replace
from manifold3d import Manifold, Mesh
from server.release import USUAL
from core.tiles import build_tile

S = WORK
D = S + "/v6new/twisting-squares-multicolor/"
Q = replace(
    USUAL.puzzle,
    tile=30.85,
    ridge_width=30.85 / 5,
    plate=1.96,
    layer=2.24,
    lug_radius=3.6,
    pin=3.38,
    head=4.38,
    layer_gap=0.28,
    head_height=0.56,
)
s = trimesh.load(D + "tiles-1.3mf")
g = list(s.geometry.items())
print("plate size", s.extents.round(2))
M = [Manifold(Mesh(np.asarray(x.vertices, np.float32), np.asarray(x.faces, np.uint32))) for _, x in g]
for (n, x), m in zip(g, M):
    print(
        n,
        "closed",
        x.is_watertight,
        x.is_volume,
        m.status().name,
        "grams %.1f" % (x.volume * 1.24 / 1000),
        x.bounds.round(2).tolist(),
    )
print(
    "overlap",
    [(M[i] ^ M[j]).volume() for i, j in ((0, 1), (0, 2), (1, 2))],
    "plastic vs design",
    sum(x.volume for _, x in g),
    sum(build_tile(r, c, Q, "v").volume() for r, c in np.ndindex(4, 4)),
)
A = np.array([[m.slice((k + 0.5) * 0.28).area() for k in range(69)] for m in M])
for k in range(37, 69):
    print(k, round((k + 1) * 0.28, 2), A[:, k].round(1).tolist())
print("real filament changes in ridge layers", int(((A[:, 38:] > 0.05).sum(0).clip(1) - 1).sum()))
p = trimesh.load(D + "pins.3mf")
print(
    "pins",
    len(p.geometry),
    p.extents.round(2),
    all(x.is_volume for x in p.geometry.values()),
    "grams %.1f" % (sum(x.volume for x in p.geometry.values()) * 1.24 / 1000),
)

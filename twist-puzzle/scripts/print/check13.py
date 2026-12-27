import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys

sys.dont_write_bytecode = True
from dataclasses import replace
import numpy as np, trimesh
from itertools import combinations
from manifold3d import Manifold, Mesh
from server.release import USUAL
from core.tiles import build_tile, build_pin, hinges, place_tile, place_pin
from core.twist import pose

P = USUAL.puzzle
Q = replace(
    P, tile=30.85, ridge_width=30.85 / 5, plate=2.0, layer=2.2, lug_radius=3.6, pin=3.38, head=4.38, head_height=0.6
)
d = sys.argv[1] + "/v5new/twisting-squares-multicolor/"
s = trimesh.load(d + "tiles-1.3mf")
print(s.extents)
solid = {}
for n, g in s.geometry.items():
    print(n, g.is_watertight, g.is_volume, g.bounds.round(2).tolist(), round(g.volume))
pn = trimesh.load(d + "pins.3mf")
print(
    "pins",
    len(pn.geometry),
    pn.extents,
    all(g.is_volume for g in pn.geometry.values()),
    list(pn.geometry.values())[0].extents,
)
a, b = s.geometry.values()
A, B = [Manifold(Mesh(np.asarray(g.vertices, np.float32), np.asarray(g.faces, np.uint32))) for g in (a, b)]
print(A.status(), B.status(), "overlap of the two colors mm3", (A ^ B).volume())
want = sum(build_tile(r, c, Q, "v").volume() for r, c in np.ndindex(4, 4))
print("plastic vs design", a.volume + b.volume, want)
for name, p in (("v4 size", P), ("small", Q)):
    tiles = {(r, c): build_tile(r, c, p, "v") for r, c in np.ndindex(4, 4)}
    pin = build_pin(p)
    H = hinges(p)
    worst = 0
    wp = 0
    for deg in range(0, 91, 5):
        T = {k: place_tile(t, *k, deg, p) for k, t in tiles.items()}
        for i, j in combinations(T, 2):
            if max(abs(i[0] - j[0]), abs(i[1] - j[1])) <= 1:
                worst = max(worst, (T[i] ^ T[j]).volume())
        for h in H:
            q = place_pin(pin, h, deg, p)
            wp = max(wp, (q ^ T[h.loose]).volume())
    T0 = {k: place_tile(t, *k, 45, p) for k, t in tiles.items()}
    gaps = [
        min(T[i].min_gap(T[j], 2) for i, j in combinations(T, 2) if abs(i[0] - j[0]) + abs(i[1] - j[1]) == 1)
        for T in ({k: place_tile(t, *k, g, p) for k, t in tiles.items()} for g in (0, 20, 45, 70, 90))
    ]
    print(
        name,
        "tile overlap",
        worst,
        "pin in loose lug",
        wp,
        "pin length",
        pin.bounding_box()[5],
        "smallest gap at 0/20/45/70/90",
        np.round(gaps, 3),
    )
    for g in (0, 45, 90):
        m = [place_tile(t, *k, g, p).bounding_box() for k, t in tiles.items()]
        print("   ", g, [round(max(x[i + 3] for x in m) - min(x[i] for x in m), 1) for i in range(3)])

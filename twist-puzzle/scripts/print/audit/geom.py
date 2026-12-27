import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import sys

sys.dont_write_bytecode = True
import numpy as np
from dataclasses import replace
from server.release import USUAL
from core.tiles import *
from core.twist import lugs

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
print(Q)
H = hinges(Q)
print("hinges", len(H))
pin = build_pin(Q)
print(
    "pin vol g",
    pin.volume() * 1.24 / 1000,
    "one tile g",
    [round(build_tile(r, c, Q, "v").volume() * 1.24 / 1000, 2) for r, c in np.ndindex(2, 2)],
)
for r, c in np.ndindex(2, 2):
    print(
        "tile",
        r,
        c,
        "lugs (sx,sy,layer, underside above bed)",
        [(x, y, L, round((3 - L) * Q.layer, 2)) for x, y, L in lugs(r, c)],
    )
    t = build_tile(r, c, Q).translate([0, 0, 8.96])
    print("  bed contact mm2", round(t.slice(0.14).area(), 1))
    # downward facing area by height
    m = t.to_mesh()
    v = m.vert_properties[:, :3][m.tri_verts]
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    a = np.linalg.norm(n, axis=1) / 2
    down = n[:, 2] / (2 * a + 1e-12) < -0.99
    z = v[:, :, 2].mean(1)
    print(
        "  down faces",
        {
            round(float(h), 2): round(float(a[down & (abs(z - h) < 0.01)].sum()), 1)
            for h in np.unique(z[down].round(2))
            if h > 0.05
        },
    )
# pin access from back: a 4.6mm column below each head
for deg in range(0, 91, 10):
    T = {k: place_tile(build_tile(*k, Q), *k, deg, Q) for k in np.ndindex(4, 4)}
    bad = 0
    w = []
    for h in H:
        col = place_pin(cyl(0, 0, 4.6, -12, -0.02), h, deg, Q)
        o = sum((col ^ t).volume() for t in T.values())
        w.append(o)
    w = np.array(w)
    print(deg, "blocked pins", int((w > 0.05).sum()), "of", len(H), [h.layer for h, x in zip(H, w) if x > 0.05][:24])

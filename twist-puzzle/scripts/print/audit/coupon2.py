import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import sys

sys.dont_write_bytecode = True
from coupon import *
import zipfile, re
from core.tiles import cyl


def cone(d0, d1, z0, z1):
    return Manifold.cylinder(z1 - z0, d0 / 2, d1 / 2, 64).translate([0, 0, z0])


g, _ = coupon()
# countersunk recess: cylinder to .40, then a 45-degree cone up to the 3.68 hole; pins with the matching cone head
xy = ((-30, 12), (-8, 12), (14, 12), (36, 12))
C = []
for m, (x, y), L in zip(g, xy, (0, 1, 2, 3)):
    if L % 2:
        z0 = (3 - L) * 2.24
        roof = (
            Manifold.cylinder(1.96 - 0.02, 3.55, 3.55, 64)
            - cyl(0, 0, 3.68, -1, 3)
            - cyl(0, 0, 4.78, -1, 0.40)
            - cone(4.78, 3.68, 0.399, 0.95)
        )
        m = m + roof.translate([x, y, z0])
    C.append(m)


def pin(d):
    return (
        cyl(0, 0, 4.38, 0, 0.28)
        + cone(4.38, d, 0.28, 0.28 + (4.38 - d) / 2)
        + cyl(0, 0, d, 0, 3.52)
        + cone(d, d - 0.5, 3.52, 3.8)
    )


P = [pin(d).translate([-30 + k * 8, -10 - 8 * j, 0]) for j, d in enumerate((3.08, 3.18, 3.28, 3.38)) for k in range(3)]
block = Manifold.batch_boolean(
    [cyl(x, y, 4.7, 0.0, (3 - L) * 2.24 + 2.1) for (x, y), L in zip(xy, range(4)) if L % 2], OpType.Add
)
f = A / "coupon2.3mf"
project(f, [mesh_of(C + P), mesh_of([block])], config((165, 216), {"enable_prime_tower": "0"}))
zi = zipfile.ZipFile(f)
D = {n: zi.read(n) for n in zi.namelist()}
k = "Metadata/model_settings.config"
t = D[k].decode()
i = t.index('<part id="2"')
D[k] = (t[:i] + t[i:].replace("normal_part", "support_blocker", 1)).encode()
with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as zo:
    [zo.writestr(n, d) for n, d in D.items()]
rc, d = slice_(f, "coupon2")
print(rc)
h = (d / "plate_1.gcode").read_text(errors="ignore")[:2500]
print(re.findall(r"(?:total estimated time|filament weight|total layer).*", h))
from gcparse import load
import numpy as np

for n in ("coupon", "coupon2"):
    G, F = load(str(A / n / "plate_1.gcode"))
    sup = np.isin(G[:, 6], [F.get(a, -1) for a in ("Support", "Support interface")])
    q = G[~sup & (abs(G[:, 4] - 0.28) < 0.02)]
    off = q[:, :2].min(0) - np.array([-42 - 0 + 0.4, 0])
    # locate by pin at (-30,-10): coupon pin centre known (98,116)
    o = np.array([128, 126])
    print(n, {k: round(float(G[G[:, 6] == v][:, 8].sum() * 2.405 * 1.3e-3), 2) for k, v in F.items()})
    for (x, y), L in zip(xy, range(4)):
        c = o + np.array([x, y])
        z0 = (3 - L) * 2.24
        dd = np.linalg.norm(G[:, :2] - c, axis=1)
        s = G[sup & (dd < 1.9) & (G[:, 4] > z0 + 0.01) & (G[:, 4] < z0 + 1.97)]
        ohw = G[(G[:, 6] == F.get("Overhang wall", -1)) & (dd < 2.6) & (abs(G[:, 4] - z0 - 1.12) < 0.02)]
        print("  lug", L, "support lines inside hole/recess", len(s), "overhang wall lines in recess roof", len(ohw))

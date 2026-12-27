import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import sys

sys.dont_write_bytecode = True
import b7
from b7 import *
from core.tiles import build_tile, build_pin

A = Path(S) / "audit"
A.mkdir(exist_ok=True)
b7.W = A


def corner(r, c, i):
    from core.twist import lugs

    sx, sy, L = lugs(r, c)[i]
    h = Q.tile / 2
    t = build_tile(r, c, Q).translate([-sx * h, -sy * h, 8.96])
    lo = [-12 if sx > 0 else -4.2, -12 if sy > 0 else -4.2, -1]
    return t ^ Manifold.cube([16.2, 16.2, 14]).translate(lo)


def coupon():
    parts = [corner(0, 0, 0), corner(0, 1, 0), corner(1, 1, 0), corner(0, 1, 2)]
    g = [m.translate([x, y, 0]) for m, (x, y) in zip(parts, ((-30, 12), (-8, 12), (14, 12), (36, 12)))]
    p = []
    for j, d in enumerate((3.08, 3.18, 3.28, 3.38)):
        for k in range(3):
            p.append(build_pin(replace(Q, pin=d, head=4.38)).translate([-30 + k * 8, -10 - 8 * j, 0]))
    for j in range(2):
        p.append(build_pin(Q).translate([10 + j * 8, -10, 0]))
    return g, p


if __name__ == "__main__":
    g, p = coupon()
    print("solid g coupons", sum(m.volume() for m in g) * 1.3e-3, "pins", sum(m.volume() for m in p) * 1.3e-3)
    cfg = config((165, 216), {"enable_prime_tower": "0"})
    project(A / "coupon.3mf", [mesh_of(g + p)], cfg)
    rc, d = slice_(A / "coupon.3mf", "coupon")
    print(rc)
    import re

    h = (d / "plate_1.gcode").read_text(errors="ignore")[:2500]
    print(re.findall(r"(?:total estimated time|filament weight|total layer).*", h))

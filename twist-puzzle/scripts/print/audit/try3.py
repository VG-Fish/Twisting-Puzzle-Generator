import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import sys

sys.dont_write_bytecode = True
from coupon import *
import zipfile
from gcparse import load
from ridge import ras
from scipy import ndimage
import numpy as np
from core.tiles import cyl

g, p = coupon()
xy = ((-30, 12), (-8, 12), (14, 12), (36, 12))


def go(name, blk, proc):
    f = A / f"{name}.3mf"
    B = [mesh_of(g)] + ([mesh_of([blk])] if blk is not None else [])
    project(f, B, config((165, 216), {"enable_prime_tower": "0", **proc}))
    if blk is not None:
        zi = zipfile.ZipFile(f)
        D = {n: zi.read(n) for n in zi.namelist()}
        k = "Metadata/model_settings.config"
        t = D[k].decode()
        i = t.index('<part id="2"')
        D[k] = (t[:i] + t[i:].replace("normal_part", "support_blocker", 1)).encode()
        with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as zo:
            [zo.writestr(n, d) for n, d in D.items()]
    rc, d = slice_(f, name)
    G, F = load(str(d / "plate_1.gcode"))
    s = np.isin(G[:, 6], [F.get(a, -1) for a in ("Support", "Support interface")])
    G[:, 7] = s
    # object is recentred in y by the slicer: find it from the hole circle of lug 0
    q = G[(~s) & (abs(G[:, 4] - 0.28) < 0.02)]
    ymax = q[:, 1].max()
    yy, xx = np.mgrid[:250, :250]
    R = np.hypot(xx - 125, yy - 125) * 0.04
    print(name, rc, "support g", round(float(G[s][:, 8].sum() * 2.405 * 1.3e-3), 2))
    for (x, y), L in zip(xy, range(4)):
        cx, cy = 128 + x, OY(G, s, F) + y
        z0 = (3 - L) * 2.24
        n = 0
        mg = 9
        for k in range(7):
            w = G[(abs(G[:, 4] - z0 - 0.28 * (k + 1)) < 0.02) & (abs(G[:, 0] - cx) < 7) & (abs(G[:, 1] - cy) < 7)]
            a = ras(w, cx - 5, cy - 5, 250)
            z = (a == 2) & (R < 2.3)
            if z.any():
                n += 1
                mg = min(mg, (ndimage.distance_transform_edt(a != 1) * 0.04)[z].min())
        top = G[s & (np.hypot(G[:, 0] - cx, G[:, 1] - cy) < 4.1) & (G[:, 4] > 8.3)]
        print(
            "  lug",
            L,
            "layers with support in the hole",
            n,
            "closest to wall",
            round(float(mg), 2),
            "| plate corner supported by",
            round(float(np.hypot(top[:, 2] - top[:, 0], top[:, 3] - top[:, 1]).sum()), 1),
            "mm of line",
        )


def OY(G, s, F):
    # hole of lug 0 (coupon x=-30): inner wall loop near z=7.84
    w = G[(~s) & (abs(G[:, 4] - 7.84) < 0.02) & (abs(G[:, 0] - 98) < 1.95)]
    ys = np.sort(w[:, 1])
    best = min(
        np.arange(120, 144, 0.05),
        key=lambda c: abs(np.hypot(w[:, 0] - 98, w[:, 1] - c)[np.hypot(w[:, 0] - 98, w[:, 1] - c) < 2.6] - 1.87).mean()
        if (np.hypot(w[:, 0] - 98, w[:, 1] - c) < 2.6).sum() > 20
        else 9,
    )
    return best - 12


b = Manifold.batch_boolean(
    [cyl(x, y, 4.4, 8.3, 9.6) for (x, y), L in zip(xy, range(4)) if L % 2], OpType.Add
) + Manifold.batch_boolean(
    [cyl(x, y, 4.76, (3 - L) * 2.24 - 0.0 + 0.3, (3 - L) * 2.24 + 1.9) for (x, y), L in zip(xy, range(4)) if L % 2],
    OpType.Add,
)
go("t_plain", None, {})
go("t_block", b, {})
go("t_plateonly", None, {"support_on_build_plate_only": "1", "support_object_xy_distance": "0.5"})
go("t_normal", b, {"support_type": "normal(auto)", "support_style": "snug"})

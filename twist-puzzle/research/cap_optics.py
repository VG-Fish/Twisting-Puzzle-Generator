"""Estimate how much of each cap face is visible from the app's seat.
From twist-puzzle run python -m research.cap_optics. All dimensions in mm.
"""
import csv
import math
from itertools import product
from pathlib import Path

import numpy as np
from manifold3d import CrossSection, Manifold

from core.params import Puzzle
from core.ridges import AWAY, SEAT, build_ridges, shape
from core.twist import pose, sign

HERE = Path(__file__).resolve().parents[1] / "projects/default/research/tips"


def cap(p, width, cut, split):
    """A single even cap, in mm with valleys at z=0. Base excluded from counts."""
    count, pitch, high, under = shape(p)
    left = -count * pitch / 2
    if cut or not width:
        # Slice the existing model horizontally, exactly as in the local fabrication report.
        solid = build_ridges(0, 0, p).translate([0, 0, -p.plate])
        if width:
            high -= p.ridge_height * width
            solid = solid.trim_by_plane((0, 0, -1), -high)
    else:
        # Redraw the profile. Keep the wall lean and outer boundary, give every
        # ridge the same top width, keep the interior slopes at their original angle.
        high -= p.ridge_height * width
        under = high * math.tan(math.radians(p.ridge_lean))
        contour = [(left, -1), (-left, -1), (-left, 0)]
        for i in reversed(range(count)):
            x = left + i * pitch
            contour.extend([(x + width, high), (x, high)])
            if i:
                contour.append((x + under, 0))
        solid = Manifold.extrude(CrossSection([np.array(contour)]), -2 * left)
        solid = solid.rotate([90, 0, 0]).translate([0, -left, 0])
    assert len(solid.decompose()) == 1
    m = solid.trim_by_plane((0, 0, 1), 0).to_mesh()
    tris = m.vert_properties[m.tri_verts, :3].astype(float)
    tris = tris[tris[:, :, 2].max(1) > 1e-5]
    norm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    norm /= np.linalg.norm(norm, axis=1)[:, None]
    tips = norm[:, 2] > .99999
    widths = np.ptp(tris[tips, :, 0], axis=1) if width else np.zeros(count)
    if width:
        assert len(widths) == count * 2 and np.all(widths > 0)
        assert cut or np.allclose(widths, width)
    # 1 A (including ends), 2 B, 3 unassigned flat top.
    face = np.where(tips, 3, np.where(norm[:, 0] < -.5, 2, 1))
    if split is not None:
        # Two physical bands, the B band against the steep wall.
        assert not cut and width and 0 < split < 1
        triangles, labels = list(tris[~tips]), list(face[~tips])
        for i in range(count):
            x = left + i * pitch
            mid = x + width * (1 - split)
            for lo, hi, colour in [(x, mid, 2), (mid, x + width, 1)]:
                a, b, c, d = [(lo, left, high), (hi, left, high), (hi, -left, high), (lo, -left, high)]
                triangles.extend([(a,b,c), (a,c,d)])
                labels.extend([colour, colour])
        tris, face = np.array(triangles), np.array(labels)
    return tris, face, high, widths


def render(p, geometry, turned, size, down=SEAT, aside=0., roll=.35):
    """Perspective projection, reciprocal depth z-buffer, front faces only."""
    tris, labels, *_ = geometry
    el, az = np.radians([down, aside])
    back = np.array([np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)])
    right = np.array([np.cos(az), np.sin(az), 0.])
    up = np.cross(back, right)
    rot = np.array([[np.cos(roll), -np.sin(roll)], [np.sin(roll), np.cos(roll)]])
    frame = np.stack([right, up], axis=1) @ rot
    ids = np.zeros((size, size), np.uint8)
    zbuf = np.zeros_like(ids, float)
    for r in range(p.rows):
        for c in range(p.cols):
            s = sign(r, c)
            x, y, turn = pose(r, c, 90 if turned else 0, p)
            q = tris.copy()
            if turn:
                q[:, :, 0], q[:, :, 1] = -s * tris[:, :, 1], tris[:, :, 0]
            else:
                q[:, :, 0] *= s
            q += [x, y, 0]
            depth = 1 / (AWAY - q @ back)
            uv = (q @ frame) * depth[:, :, None] * (size * AWAY / 330) + size / 2
            for points, inv, kind in zip(uv, depth, labels, strict=True):
                (x0, y0), (x1, y1), (x2, y2) = points
                det = (x1-x0)*(y2-y0) - (y1-y0)*(x2-x0)
                if s * det <= 0:
                    continue
                i0, j0 = np.floor(points.min(0)).astype(int)
                i1, j1 = np.ceil(points.max(0)).astype(int)
                assert i0 >= 0 and j0 >= 0 and i1 <= size and j1 <= size
                u = np.arange(i0, i1) + .5 - x0
                v = np.arange(j0, j1)[:, None] + .5 - y0
                a = ((y2-y0)*u - (x2-x0)*v) / det
                b = ((x1-x0)*v - (y1-y0)*u) / det
                inz = inv[0] + a * (inv[1] - inv[0]) + b * (inv[2] - inv[0])
                z = zbuf[j0:j1, i0:i1]
                draw = (a >= 0) & (b >= 0) & (a+b <= 1) & (inz > z)
                z[draw] = inz[draw]
                ids[j0:j1, i0:i1][draw] = kind
    return ids


def measure(width, count=8, lean=8, ratio=1.5, cut=False, size=1024, down=SEAT, aside=0., gap=.8, roll=.35, split=None):
    p = Puzzle(face_gap=gap, ridge_width=(50-gap)/count, ridge_height=ratio, ridge_lean=lean)
    assert not p.problems(), p.problems()
    geo = cap(p, width, cut, split)
    parts = []
    for turned in [False, True]:
        ids = render(p, geo, turned, size, down, aside, roll)
        hits = np.bincount(ids.ravel(), minlength=4)[1:]
        parts.append(hits * 100 / hits.sum())
    (_, a, ta), (b, _, tb) = parts
    if split is not None:
        return dict(ridges=count, lean=lean, ratio=ratio, nominal=width, height=geo[2],
                    down=down, aside=aside, px=size, roll=roll, fraction_A=split,
                    wrong_before=a, wrong_after=b)
    # A fraction f of each top in A colours, the rest B, uniformly.
    f = np.clip((a+ta-b)/(ta+tb), 0, 1) if ta+tb else 0
    return dict(gap=gap, ridges=count, lean=lean, ratio=ratio, cut=int(cut), nominal=width,
                min_tip=geo[3].min(), max_tip=geo[3].max(), height=geo[2], down=down, aside=aside,
                px=size, roll=roll, wrong_before=a, top_before=ta, wrong_after=b, top_after=tb,
                half_before=a+ta/2, half_after=b+tb/2, fraction_A=f, best_worst=max(a+ta*(1-f), b+tb*f))


def save(name, cases):
    with (HERE / name).open('w', newline='') as fh:
        writer = None
        for case in cases:
            result = measure(**case)
            if name == "robust.csv":
                result["shift"] = (case["split"] - .5) * case["width"]
            row = {k: round(v, 5) for k, v in result.items()}
            if writer is None:
                writer = csv.DictWriter(fh, row.keys())
                writer.writeheader()
            writer.writerow(row)
            fh.flush()
            print(row, flush=True)


if __name__ == '__main__':
    HERE.mkdir(parents=True, exist_ok=True)
    save('tips.csv', [dict(width=0, gap=.4, size=2048)] +
         [dict(width=w, size=2048, cut=c) for w in [0, .5, .8, 1, 1.5] for c in ([False, True] if w else [False])])
    save('pitch.csv', [dict(width=w, count=n, lean=lean, ratio=ratio, size=1024)
         for n in [8, 6, 4, 3, 2] for lean, ratio in [(8, 1.5), (11, 1.7), (13, 1.8), (15, 1.9)]
         for w in [.5, .8, 1, 1.5]])
    save('check.csv', [dict(width=w, count=n, lean=13, ratio=1.8, size=size, down=down, aside=aside, roll=roll)
         for n, w in [(8, .5), (6, .5), (5, .8), (4, .8), (4, 1), (3, 1.5)]
         for down, aside, size, roll in [(45, 0, 2048, .35), (45, 0, 3072, -.19),
             (40, 0, 1536, .35), (50, 0, 1536, .35), (45, 5, 1536, .35), (45, -5, 1536, .35)]])

    save('bands.csv', [dict(width=w, count=n, lean=lean, ratio=ratio, size=1536,
                            down=down, aside=aside, split=f)
         for n, w in [(8, .5), (6, .5), (5, .8), (4, .8), (4, 1), (3, 1.5)]
         for lean, ratio in [(13, 1.8), (15, 2.1)] for f in ([.5, .48] if w == 1.5 else [.5])
         for down, aside in [(45, 0), (40, 0), (50, 0), (45, 5), (45, -5)]])


    # Simulate a systematic registration error on all tops, seen from the centre
    # and roughly 32 mm to either side. Positive shifts widen the A band.
    save("robust.csv", [dict(width=w, count=n, lean=lean, ratio=ratio,
                             split=.5 + shift / w, aside=aside, size=2048)
         for n, w, lean, ratio in [(8, .5, 13, 1.8), (5, .8, 13, 1.8), (5, .8, 15, 2.1),
                                  (4, .8, 13, 1.8), (4, .8, 15, 1.8), (4, .8, 15, 1.9), (4, 1, 15, 2.1)]
         for aside, shift in product([-4.7, 0, 4.7], [-.1, -.05, 0, .05, .1])])

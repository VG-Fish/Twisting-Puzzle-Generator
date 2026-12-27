import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import ROOT

import sys, math
from dataclasses import replace
from types import SimpleNamespace as NS
from pathlib import Path
import numpy as np, trimesh
from PIL import Image
from manifold3d import Manifold, Mesh
from server.release import USUAL
from core import filament as F
from core.ridges import vaxes, shape, top
from core.printer import PrintSettings
from export.bed import MARGIN, SPACING
from export.release_print import Palette, plates
from export.filament import ridge_parts, filament_changes

ROOT = Path(str(ROOT.parent) + "/print-files")
V4 = ROOT / "v4/twisting-squares-multicolor"
OUT = ROOT / "v5"
P = USUAL.puzzle
Q = replace(
    P, tile=30.85, ridge_width=30.85 / 5, plate=2.0, layer=2.2, lug_radius=3.6, pin=3.38, head=4.38, head_height=0.6
)
print("problems", Q.problems(), "heights", top(P), top(Q), shape(Q))
old = F.strips(P, 0.2, 0.2, on_printer=True)
new = F.strips(Q, 0.2, 0.2, on_printer=True)
print(old._replace(middle=0, reach=0), new._replace(middle=0, reach=0), sep="\n")
half = (P.tile - P.face_gap) / 2


def contains(e0, e1, x, y, cx, cy):
    keep = (
        (np.minimum(e0[:, 1], e1[:, 1]) < cy + 31)
        & (np.maximum(e0[:, 1], e1[:, 1]) > cy - 31)
        & (np.minimum(e0[:, 0], e1[:, 0]) > cx - 31)
        & (np.maximum(e0[:, 0], e1[:, 0]) < cx + 31)
    )
    a, b = e0[keep], e1[keep]
    X, Y = x.ravel(), y.ravel()
    o = np.zeros(len(X), int)
    for (x0, y0), (x1, y1) in zip(a, b):
        if y0 != y1:
            h = np.flatnonzero((Y >= min(y0, y1)) & (Y < max(y0, y1)))
            o[h] += X[h] < x0 + (Y[h] - y0) * (x1 - x0) / (y1 - y0)
    return (o % 2 == 1).reshape(x.shape)


# 1. read which strips are black in v4
along = (np.arange(math.ceil(2 * old.length / 0.2)) + 0.5) * 0.2 - old.length
tips = np.arange(-old.count, old.count + 1)
got = np.zeros((4, 4, len(tips), 2, old.layers, len(along)), np.uint8)
ok = np.zeros(got.shape, bool)
for n, (R, C) in {1: ((0, 1, 2), (0, 1, 2)), 2: ((0, 1, 2), (3,)), 3: ((3,), (0, 1, 2)), 4: ((3,), (3,))}.items():
    g = trimesh.load(V4 / f"tiles-{n}.3mf").geometry["Slot 2"]
    black = Manifold(Mesh(np.asarray(g.vertices, np.float32), np.asarray(g.faces, np.uint32)))
    assert black.status().name == "NoError", black.status()
    for L in range(old.layers):
        z = 4 * P.layer + P.plate + (old.middle[L])
        polys = black.slice(z).to_polygons()
        e0 = np.concatenate([q for q in polys]) if polys else np.zeros((0, 2))
        e1 = np.concatenate([np.roll(q, -1, 0) for q in polys]) if polys else e0
        for i, r in enumerate(R):
            for j, c in enumerate(C):
                cx = MARGIN + j * (60 + SPACING) + 30
                cy = MARGIN + (len(R) - i - 1) * (60 + SPACING) + 30
                cos, sin = vaxes(r, c)
                X = (tips[:, None] * old.width + np.array([-1, 1]) * max(old.reach[L] / 2, 0.03))[..., None]
                x, y = X * cos - along * sin, X * sin + along * cos
                got[r, c, :, :, L] = contains(e0, e1, x + cx, y + cy, cx, cy)
                ok[r, c, :, :, L] = (abs(x) < half) & (abs(y) < half)
from scipy import ndimage


def fill(a, k, laid):
    a = a.copy()
    for t, s in np.ndindex(a.shape[:2]):
        if k[t, s].any() and not k[t, s].all():
            _, (i, j) = ndimage.distance_transform_edt(~k[t, s], sampling=(1000 * 0.2, 0.2), return_indices=True)
            a[t, s] = a[t, s][i, j]
    return a


for r, c in np.ndindex(4, 4):
    got[r, c] = fill(got[r, c], ok[r, c], old)
# check: rebuilding v4 from what was read gives v4 again
vol = 0
mine = sum(ridge_parts(r, c, 1 * (got[r, c]), 2, P, old)[1][1].volume() for r, c in np.ndindex(4, 4))
real = sum(trimesh.load(V4 / f"tiles-{n}.3mf").geometry["Slot 2"].volume for n in range(1, 5))
print("black volume in v4", real, "rebuilt", mine)
# 2. the same pattern on the smaller ridges
k = Q.tile / P.tile
al2 = (np.arange(math.ceil(2 * new.length / 0.2)) + 0.5) * 0.2 - new.length
at = np.clip(np.floor((al2 / k + old.length) / 0.2).astype(int), 0, len(along) - 1)
lay = np.clip((new.middle / top(Q) * top(P) / 0.2).astype(int), 0, old.layers - 1)
shared = new.reach < 0.4
print("shared top layers old/new", (old.reach < 0.4).sum(), shared.sum())
assert new.count == old.count
out = np.zeros((4, 4, len(tips), 2, new.layers, len(al2)), np.uint8)
for r, c in np.ndindex(4, 4):
    inside, _ = F._seen(r, c, Q, new)
    m = got[r, c][:, :, lay][..., at]
    both = np.maximum(m[:, 0][:, shared], m[:, 1][:, shared])  # black wins at the tips, as in v4
    com = inside[:, 0, shared] | inside[:, 1, shared]
    both = F._clean_runs(both.reshape(-1, len(al2)), com.reshape(-1, len(al2)), 2).reshape(both.shape)
    m = F._clean_runs(m.reshape(-1, len(al2)), inside.reshape(-1, len(al2)), 2).reshape(m.shape)
    m[:, 0, shared] = m[:, 1, shared] = both
    out[r, c] = F._beyond(m, inside, new)
pal = np.array([[255, 255, 255], [0, 0, 0]], np.uint8)
a = NS(strips=got, laid=old, palette=pal)
b = NS(strips=out, laid=new, palette=pal)
va, vb = F.as_seen(a, P, (500, 500)), F.as_seen(b, Q, (500, 500))
sheet = Image.new("RGB", (1020, 1020), "#888")
for i in (0, 1):
    sheet.paste(Image.fromarray(va[i]), (i * 520, 0))
    sheet.paste(Image.fromarray(vb[i]), (i * 520, 520))
    print("view", i, "mean grey difference", abs(va[i].astype(float) - vb[i]).mean() / 255)
sheet.save(sys.argv[1] + "/compare.png")
print(
    "filament changes: v4",
    sum(
        filament_changes(got[np.ix_(R, C)].reshape(-1, *got.shape[2:]))
        for R in ((0, 1, 2), (3,))
        for C in ((0, 1, 2), (3,))
    ),
    "new",
    filament_changes(out.reshape(-1, *out.shape[2:])),
)
setup = PrintSettings(
    width=250, depth=250, height=250, confirmed=True, changer=True, capacity=2, owned=["#ffffff", "#000000"]
)
files = plates(replace(USUAL, puzzle=Q), 1, setup, Palette(("#ffffff", "#000000"), b))
OUT = Path(sys.argv[1]) / "v5new"
OUT.mkdir()
d = OUT / "twisting-squares-multicolor"
d.mkdir()
for name, data in files.items():
    (d / name).write_bytes(data)
print({n: len(x) for n, x in files.items()})
print(files["print-notes.txt"].decode())

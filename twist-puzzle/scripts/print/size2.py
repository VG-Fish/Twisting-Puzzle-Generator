import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys
import numpy as np, inspect
from server.release import USUAL
from core.twist import pose
from core.ridges import shape
from core import ridges
from export.filament import _ridged
from export.print3d import to_mesh
from export.jigsaw_clearance import adjusted_pieces
from export import glb

p = USUAL.puzzle


def size(mesh_at):
    for deg in (0, 45, 90):
        lo, hi = [], []
        for r in range(4):
            for c in range(4):
                v = mesh_at[r, c]
                x, y, a = pose(r, c, deg, p)
                t = np.deg2rad(a)
                xy = v[:, :2] @ np.array([[np.cos(t), np.sin(t)], [-np.sin(t), np.cos(t)]]) + [x, y]
                q = np.c_[xy, v[:, 2]]
                lo.append(q.min(0))
                hi.append(q.max(0))
        print(deg, (np.max(hi, 0) - np.min(lo, 0)).round(1), "z", np.min(lo, 0)[2].round(2), np.max(hi, 0)[2].round(2))


sq = {}
for r in range(4):
    for c in range(4):
        base, rid = _ridged(
            r % 2,
            c % 2,
            ridges.replace(p, rows=2, cols=2)
            if hasattr(ridges, "replace")
            else __import__("dataclasses").replace(p, rows=2, cols=2),
            0.2,
        )
        sq[r, c] = np.vstack([to_mesh(base).vertices, to_mesh(rid).vertices])
print("square")
size(sq)
print("jigsaw")
size({(r, c): to_mesh(s).vertices for r, c, _, s in adjusted_pieces(USUAL, 7)})

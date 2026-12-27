import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys, time, json, hashlib

sys.path.insert(0, sys.argv[1])
from core.params import Puzzle
from core.config import Config, Picture, Filament
from core import jigsaw
from export import jigsaw_clearance as jc
from manifold3d import CrossSection

p = Puzzle(ridge_width=10, ridge_tip=0.8)
t = time.time()
cuts, report = jigsaw.clearance_design(p, 1)
print("certify", round(time.time() - t, 1), report)
data = json.loads(json.dumps([[q.tolist() for q in c.to_polygons()] for c in cuts]))
back = [CrossSection(c) for c in data]
print(
    "same polygons:",
    all(
        len(x) == len(y) and all((a == b).all() for a, b in zip(x, y))
        for x, y in ((c.to_polygons(), d.to_polygons()) for c, d in zip(cuts, back))
    ),
    "points",
    sum(len(q) for c in data for q in c),
    "json KB",
    len(json.dumps(data)) // 1024,
)
a, b = (open(f"{sys.argv[1]}/examples/{n}.jpg", "rb").read() for n in ("summer", "winter"))
cfg = Config(p, Picture(own="vridges"), filament=Filament()) if "filament" in Config.__dataclass_fields__ else None
one = jc.clearance_model.__wrapped__(cfg, 1, a, b)[0]
jc.adjusted_pieces.cache_clear()
jc.clearance_design = lambda p, s: (back, report)
t = time.time()
two = jc.clearance_model.__wrapped__(cfg, 1, a, b)[0]
print("GLB identical:", one == two, len(one), "rebuild s", round(time.time() - t, 1))

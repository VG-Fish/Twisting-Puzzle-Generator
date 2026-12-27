"""Does any hidden infill (possibly purge colored) show from the seat or from above?"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from check import *

A = Puzzle()
B = Puzzle(skip=("Sparse infill",))
for name, deg, cam in (
    ("sol seat", 0, camera(SEAT, (0, 0, 0), 14, 1500, 1200)),
    ("ayeon seat", 90, camera(SEAT, (0, 0, 0), 14, 1500, 1200)),
    ("above", 0, camera((0, -0.5, 560), (0, 0, 0), 14, 1400, 1400)),
):
    a, b = [albedo(bare(P.shapes(deg, True)), cam, 16) for P in (A, B)]
    on = a.sum(-1) > 0.5
    d = np.abs(a - b).max(-1) > 0.4
    print(name, "pixels where infill shows", int((d & on).sum()), "of", int(on.sum()), flush=True)

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import ROOT

import sys, trimesh, numpy as np, glob, zipfile

d = str(ROOT.parent) + "/print-files/v4/twisting-squares-multicolor/"
for f in sorted(glob.glob(d + "*.3mf")):
    s = trimesh.load(f)
    print(f.split("/")[-1], s.extents.round(3), s.bounds.round(2).tolist())
    for n, g in s.geometry.items():
        print(
            "  ",
            n,
            g.is_volume,
            g.bounds.round(3).tolist(),
            len(g.faces),
            round(g.volume, 1),
            len(g.split(only_watertight=False)) if len(g.faces) < 3e5 else "",
        )

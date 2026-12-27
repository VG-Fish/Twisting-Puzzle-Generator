import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import WORK

import numpy as np, os

os.chdir(WORK + "/render")


def key(f):
    d = np.load(f)
    st = d["start"]
    F = list(d["FEAT"])
    n = np.diff(st)
    s = np.flatnonzero(np.isin(d["feat"], [F.index(x) for x in ("Outer wall", "Top surface", "Overhang wall")]))
    mid = np.stack([np.add.reduceat(d["pts"][:, i].astype(float), st[:-1]) / n for i in (0, 1)], 1)
    return {
        (int(d["tile"][i]), round(float(d["z"][i]), 2), int(d["tool"][i]), round(mid[i, 0] * 20), round(mid[i, 1] * 20))
        for i in s
    }


a, b = key("old.npz"), key("beads.npz")
print("outer beads", len(a), len(b), "in both", len(a & b))

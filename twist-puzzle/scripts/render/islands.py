"""Separate color patches per layer: how many are tiny dabs, and how thin is the face skin behind them."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import WORK

import os, numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = WORK + "/render"
os.makedirs(HERE, exist_ok=True)


def islands(px=0.05):
    d = np.load(HERE + "/beads.npz")
    st = d["start"]
    L = np.round((d["z"] + 8.96) / 0.28).astype(int)
    N = int(33 / px)
    res = {k: [] for k in (0, 1, 2)}
    alone = 0
    for t in range(16):
        ii = np.flatnonzero((d["tile"] == t) & (L > 39))
        for l in np.unique(L[ii]):
            jj = ii[L[ii] == l]
            for k in (0, 1, 2):
                kk = jj[d["tool"][jj] == k]
                if not len(kk):
                    continue
                im = Image.new("1", (N, N))
                dr = ImageDraw.Draw(im)
                for i in kk:
                    dr.line(
                        [tuple(a) for a in (d["pts"][st[i] : st[i + 1]] + 16.5) / px],
                        fill=1,
                        width=max(1, int(round(np.median(d["w"][st[i] : st[i + 1] - 1]) / px))),
                    )
                a, n = ndimage.label(np.asarray(im), np.ones((3, 3)))
                if n:
                    res[k] += (np.bincount(a.ravel())[1:] * px * px).tolist()
    for k, name in enumerate(("chocolate", "grey", "white")):
        s = np.array(res[k])
        print(
            name,
            "patches in the ridge layers",
            len(s),
            "smaller than 0.35 mm2 (a dab about 0.4 x 0.8 mm)",
            int((s < 0.35).sum()),
            "smaller than 0.7 mm2",
            int((s < 0.7).sum()),
        )


if __name__ == "__main__":
    islands()

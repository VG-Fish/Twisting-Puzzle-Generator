import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import WORK

import numpy as np, os

os.chdir(WORK + "/render")
from PIL import Image, ImageDraw

d = np.load("beads.npz")
st = d["start"]
n = np.diff(st)
L = np.round((d["z"] + 8.96) / 0.28).astype(int)
COL = [(90, 62, 51), (140, 143, 145), (227, 220, 203)]
FE = list(d["FEAT"])


def patch(t, l, x, y, r=3, S=110):
    im = Image.new("RGB", (2 * r * S // 1, 2 * r * S // 1), (255, 0, 255))
    D = ImageDraw.Draw(im)
    for i in np.flatnonzero((d["tile"] == t) & (L == l)):
        q = d["pts"][st[i] : st[i + 1]]
        if (np.abs(q - [x, y]) < r + 14).all(1).any():
            w = d["w"][st[i] : st[i + 1]]
            p = [((a - x + r) * S, (y + r - b) * S) for a, b in q]
            D.line(p, fill=COL[d["tool"][i]], width=max(1, int(np.median(w[:-1]) * S)))
    for i in np.flatnonzero((d["tile"] == t) & (L == l)):
        q = d["pts"][st[i] : st[i + 1]]
        p = [((a - x + r) * S, (y + r - b) * S) for a, b in q]
        if (np.abs(q - [x, y]) < r + 14).all(1).any():
            D.line(p, fill=(0, 200, 255) if FE[d["feat"][i]] == "Outer wall" else (255, 160, 0), width=3)
    return im.resize((420, 420))


rows = [(0, -5.34, -4.14, 60), (0, -12.12, 12.12, 54), (4, -3.9, 2.14, 54)]
o = Image.new("RGB", (4 * 430, 3 * 430), "white")
for a, (t, x, y, l) in enumerate(rows):
    for b in range(4):
        o.paste(patch(t, l - 2 + b, x, y), (b * 430, a * 430))
o.save("probe.png")

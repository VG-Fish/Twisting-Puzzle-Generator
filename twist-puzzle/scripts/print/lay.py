"""Draw chosen layers of a sliced file: python lay.py case x0 y0 size out z..."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import WORK

import sys, re
from PIL import Image, ImageDraw

n, x0, y0, sz, out = sys.argv[1], *map(float, sys.argv[2:5]), sys.argv[5]
Z = [float(a) for a in sys.argv[6:]]
S = WORK
px = 560
k = px / sz
C = [(90, 62, 51), (140, 143, 145), (240, 170, 40)]
SUP = (40, 160, 60)
cols = min(4, len(Z))
im = Image.new("RGB", (cols * px, -(-len(Z) // cols) * (px + 16)), "white")
d = ImageDraw.Draw(im)
z = 0
t = 0
f = ""
w = 0.45
X = Y = 0
for l in open(f"{S}/b7/{n}/plate_1.gcode", errors="ignore"):
    if l[0] == ";":
        if l.startswith("; Z_HEIGHT:"):
            z = float(l[11:])
        elif l.startswith("; FEATURE:"):
            f = l[11:].strip()
        elif l.startswith("; LINE_WIDTH:"):
            w = float(l[13:])
    elif re.match(r"T[012]\s*(;|$)", l):
        t = int(l[1])
    elif l[:3] in ("G1 ", "G0 ", "G2 ", "G3 "):
        m = {a: float(b) for a, b in re.findall(r" ([XYE])(-?[\d.]+)", l)}
        x, y = m.get("X", X), m.get("Y", Y)
        for i, q in enumerate(Z):
            if (
                abs(z - q) < 0.03
                and m.get("E", 0) > 0
                and (x, y) != (X, Y)
                and x0 - 1 < x < x0 + sz
                and y0 - 1 < y < y0 + sz
            ):
                ox, oy = i % cols * px, i // cols * (px + 16) + 16
                c = SUP if f.startswith("Supp") else C[t]
                if f == "Sparse infill":
                    c = tuple((a + 510) // 3 for a in c)
                if f == "Bridge":
                    c = (60, 90, 220)
                d.line(
                    [ox + (X - x0) * k, oy + px - (Y - y0) * k, ox + (x - x0) * k, oy + px - (y - y0) * k],
                    fill=c,
                    width=max(1, int(w * k * 0.85)),
                )
        X, Y = x, y
for i, q in enumerate(Z):
    d.text((i % cols * px + 4, i // cols * (px + 16) + 2), f"z={q}", fill="red")
im.save(out)

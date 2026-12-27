import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from b7 import *
import pickle
from PIL import ImageDraw

m = pickle.load(open(W / "body0.9.pkl", "rb"))
print([x.bounds.round(2).tolist() for x in m])
Z = (0.14, 1.3, 2.5, 3.5, 5.7, 7.9, 9.1, 10.2, 12.04, 17.4)
im = Image.new("RGB", (5 * 400, 2 * 420), "white")
d = ImageDraw.Draw(im)
for i, z in enumerate(Z):
    ox, oy = i % 5 * 400, i // 5 * 420 + 20
    for x, col in zip(m, ("#5a3e33", "#8c8f91", "orange")):
        s = x.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        if s is None:
            continue
        P, T = s.to_2D()
        for p in P.polygons_full:
            f = lambda q: [
                (
                    ox + (a * T[0, 0] + b * T[0, 1] + T[0, 3] + 86) * 4.3,
                    oy + (86 - (a * T[1, 0] + b * T[1, 1] + T[1, 3])) * 4.3,
                )
                for a, b in q
            ]
            e = f(p.exterior.coords)
            if min(q[0] for q in e) < ox + 395 and min(q[1] for q in e) < oy + 395:
                d.polygon(e, fill=col)
                [d.polygon(f(h.coords), fill="white") for h in p.interiors]
    d.rectangle([ox + 396, oy, ox + 2000, oy + 420], fill="white")
    d.text((ox + 5, oy - 15), f"z={z}", fill="red")
    a = sum(
        s.to_2D()[0].area for x in m if (s := x.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])) is not None
    )
    print(z, round(a))
im.save(S + "/sec.png")

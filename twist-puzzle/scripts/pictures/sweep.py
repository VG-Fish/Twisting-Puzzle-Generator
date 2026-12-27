import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import ROOT, WORK

import sys, json, time
from dataclasses import replace
from itertools import combinations
from multiprocessing import Pool
import numpy as np
from PIL import Image
from server.release import USUAL
from core import filament as F
from export.filament import filament_changes

S = WORK
Q = replace(
    USUAL.puzzle,
    tile=30.85,
    ridge_width=30.85 / 5,
    plate=2.0,
    layer=2.2,
    lug_radius=3.6,
    pin=3.38,
    head=4.38,
    head_height=0.6,
)
SPOOLS = [
    ("Overture green", "#1f9d4d"),
    ("Overture yolk yellow", "#f6b221"),
    ("PolyTerra forest green", "#4d6b47"),
    ("PolyTerra army red", "#7d3a37"),
    ("MatterHackers grey", "#8c8f91"),
    ("MatterHackers bone white", "#e3dccb"),
    ("Overture matte chocolate", "#5a3e33"),
    ("Bambu white", "#ffffff"),
    ("Prusa orange", "#f36b21"),
    ("MatterHackers blue", "#1f4e9e"),
    ("Black", "#161616"),
]
HEX = [h for _, h in SPOOLS]
SETS = [c for k in (2, 3, 4) for c in combinations(range(11), k)]
P = str(ROOT.parent) + "/illip-puzzle-results/pairs/pair-14-%s.png"


def load(n=512):
    return [Image.open(P % v).convert("RGB").resize((n, n), Image.Resampling.LANCZOS) for v in "ab"]


def reduce(ids):
    a, b = load()
    return F.reduce_ridged(a, b, Q, len(ids), [HEX[i] for i in ids], 0.4, 0.2, layer_height=0.2, on_printer=True)


def de2000(x, y):
    L1, a1, b1 = np.moveaxis(x, -1, 0)
    L2, a2, b2 = np.moveaxis(y, -1, 0)
    C = (np.hypot(a1, b1) + np.hypot(a2, b2)) / 2
    G = 0.5 * (1 - np.sqrt(C**7 / (C**7 + 25**7)))
    a1, a2 = a1 * (1 + G), a2 * (1 + G)
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    h1, h2 = np.degrees(np.arctan2(b1, a1)) % 360, np.degrees(np.arctan2(b2, a2)) % 360
    dh = (h2 - h1 + 180) % 360 - 180
    dh = np.where(C1 * C2 == 0, 0, dh)
    H = np.where(C1 * C2 == 0, h1 + h2, (h1 + dh / 2) % 360)
    dL, dC = L2 - L1, C2 - C1
    dH = 2 * np.sqrt(C1 * C2) * np.sin(np.radians(dh / 2))
    L, Cm = (L1 + L2) / 2, (C1 + C2) / 2
    T = (
        1
        - 0.17 * np.cos(np.radians(H - 30))
        + 0.24 * np.cos(np.radians(2 * H))
        + 0.32 * np.cos(np.radians(3 * H + 6))
        - 0.2 * np.cos(np.radians(4 * H - 63))
    )
    SL = 1 + 0.015 * (L - 50) ** 2 / np.sqrt(20 + (L - 50) ** 2)
    SC = 1 + 0.045 * Cm
    SH = 1 + 0.015 * Cm * T
    R = -2 * np.sqrt(Cm**7 / (Cm**7 + 25**7)) * np.sin(np.radians(60 * np.exp(-(((H - 275) / 25) ** 2))))
    return np.sqrt((dL / SL) ** 2 + (dC / SC) ** 2 + (dH / SH) ** 2 + R * dC / SC * dH / SH)


def ssim(x, y):
    from scipy.ndimage import gaussian_filter as g

    f = lambda z: g(z, 1.5)
    mx, my = f(x), f(y)
    vx, vy, c = f(x * x) - mx * mx, f(y * y) - my * my, f(x * y) - mx * my
    return float((((2 * mx * my + 1) * (2 * c + 9)) / ((mx * mx + my * my + 1) * (vx + vy + 9))).mean())  # L* range 100


def one(ids):
    d = reduce(ids)
    seen = F.as_seen(d, Q, (256, 256))
    T = [np.asarray(i.resize((256, 256), 1)) for i in load()]
    de, ss = [], []
    for s, t in zip(seen, T):
        ls, lt = F.lab(s / 255), F.lab(t / 255)
        de.append(float(de2000(ls, lt).mean()))
        ss.append(ssim(ls[..., 0], lt[..., 0]))
    inks = F.lab(F.from_hex([HEX[i] for i in ids]) / 255)
    gap = min(float(np.linalg.norm(inks[i] - inks[j])) for i, j in combinations(range(len(ids)), 2))
    return dict(
        ids=ids,
        err=[round(e, 3) for e in d.view_errors],
        worst=max(d.view_errors),
        mean=sum(d.view_errors) / 2,
        plain=d.plain,
        cleaned=d.cleaned,
        tops=d.tops,
        shares=[round(float(x), 4) for x in d.shares],
        de00=de,
        ssim=ss,
        gap=gap,
        changes=filament_changes(d.strips.reshape(-1, *d.strips.shape[2:])),
    )


def init():
    F.THREADS = 1


if __name__ == "__main__":
    assert not Q.problems()
    t = time.time()
    with Pool(10, init) as p:
        r = p.map(one, SETS, chunksize=5)
    r.sort(key=lambda x: (x["worst"], x["mean"]))
    json.dump(dict(spools=SPOOLS, results=r), open(S + "/sweep.json", "w"))
    print(len(r), round(time.time() - t, 1), "s")

    def show(x, n):
        print(
            n,
            "%.2f %.2f/%.2f de00 %.1f/%.1f ssim %.2f/%.2f ch%d"
            % (x["worst"], *x["err"], *x["de00"], *x["ssim"], x["changes"]),
            [(SPOOLS[i][0], round(100 * s)) for i, s in zip(x["ids"], x["shares"])],
        )

    for n, x in enumerate(r[:14], 1):
        show(x, n)
    for k in (2, 3, 4):
        for lab, q in (("any", lambda x: True), ("owned", lambda x: 10 not in x["ids"])):
            print("--", k, lab)
            for n, x in [(n, x) for n, x in enumerate(r, 1) if len(x["ids"]) == k and q(x)][:4]:
                show(x, n)

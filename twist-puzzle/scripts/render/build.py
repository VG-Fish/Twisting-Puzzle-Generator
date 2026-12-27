"""Everything from one G-code file: build.py plate.gcode [--fast]   -> page/img/*.webp and page/data.js"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import WORK

import sys, time, os, re, json

T0 = time.time()
src = sys.argv[1]
FAST = "--fast" in sys.argv
only = next((a[7:].split(",") for a in sys.argv if a.startswith("--only=")), None)
os.makedirs(WORK + "/render/page", exist_ok=True)
import beads

beads.main(src, os.path.join(WORK, "render", "beads.npz"))
from render import *
from check import rectify, risks, pictures, W0, H0, FOV

IMG = HERE + "/page/img"
RAW = HERE + "/raw"
os.makedirs(IMG, exist_ok=True)
os.makedirs(RAW, exist_ok=True)
q = 0.6 if FAST else 1
want = lambda n: only is None or n in only


def put(im, name, quality=84, size=None):
    if size:
        im = im.resize(size, Image.Resampling.LANCZOS)
    im.save(f"{IMG}/{name}.webp", quality=quality, method=6)


def compare(im, v):
    """The render straightened to the flat picture, and the plan, both without the 4% rim that lies past the tiles."""
    box = (40, 40, 960, 960)
    put(Image.fromarray(rectify(im, 1000).clip(0, 255).astype(np.uint8)).crop(box), "print-" + v, 86)
    put(Image.open(f"{HERE}/design-{v}.png").convert("RGB").crop(box), "design-" + v, 88)


if "--compare" in sys.argv:
    [compare(Image.open(f"{RAW}/hero-{v}.png"), v) for v in "ab"]
    sys.exit()
P = Puzzle()
EX = 1.22
dirn = np.array([0, -1, 1]) / 2**0.5
CLOSE = {
    "close-a": (0, (-10, 8, 8), 220, 14),
    "macro-a": (0, (-7, 10.5, 8), 130, 8),
    "close-b": (90, (12, 17, 8), 220, 14),
}
for v, deg in (("a", 0), ("b", 90)):
    if want("hero"):
        sc = scene(P.shapes(deg))
        im = shoot(sc, camera(SEAT, (0, 0, 0), FOV, W0, H0), 128 * q, f"{RAW}/hero-{v}.png", EX)
        put(im, "hero-" + v, 86, (1600, 1200))
        compare(im, v)
        k = W0 / (2 * 550 * np.tan(np.radians(FOV / 2)))
        put(
            im.crop((250, 200, 1750, 1380)), "real-" + v, 86, (1100, round(1100 * 1180 / 1500))
        )  # 1500 px across = 1500/k mm at the middle of the puzzle
        print("real-size crop is", round(1500 / k, 1), "mm wide")
    for n, (dg, at, dist, fov) in CLOSE.items():
        if dg == deg and want("close"):
            if only and "hero" not in only:
                sc = scene(P.shapes(deg))
            put(
                shoot(
                    sc, camera(tuple(np.array(at) + dirn * dist), at, fov, 1500, 1050), 128 * q, f"{RAW}/{n}.png", EX
                ),
                n,
                82,
            )
            print(n, "is", round(2 * dist * np.tan(np.radians(fov / 2)), 1), "mm wide")
if want("top"):
    put(
        shoot(scene(P.shapes(0)), camera((0, -0.5, 560), (0, 0, 0), 16.5, 1200, 1200), 128 * q, f"{RAW}/top.png", EX),
        "top",
        84,
    )
if want("twist"):
    for i in range(13):
        put(
            shoot(
                scene(P.shapes(i * 7.5)), camera(SEAT, (0, 2, 0), 25, 1000, 760), 64 * q, f"{RAW}/twist-{i:02}.png", EX
            ),
            f"twist-{i:02}",
            80,
        )
g = open(src, errors="ignore").read(4000)
m = re.search(r"total estimated time: (.*)", g)
w = re.search(r"total filament weight \[g\] : (.*)", g)
__import__("shutil").copyfile(Path(__file__).parent / "page/index.html", HERE + "/page/index.html")
open(HERE + "/page/data.js", "w").write(
    "window.PRINT="
    + json.dumps({"time": m[1].strip() if m else "", "grams": [float(x) for x in w[1].split(",")] if w else []})
    + "\n"
)
if only is None and "--nocheck" not in sys.argv:
    import islands

    risks()
    islands.islands()
    pictures(P)
print(
    "built in",
    round(time.time() - T0),
    "s, page",
    round(
        sum(
            os.path.getsize(f"{HERE}/page/{a}{b}")
            for a in ("", "img/")
            for b in os.listdir(f"{HERE}/page/{a}")
            if os.path.isfile(f"{HERE}/page/{a}{b}")
        )
        / 1e6,
        2,
    ),
    "MB",
)

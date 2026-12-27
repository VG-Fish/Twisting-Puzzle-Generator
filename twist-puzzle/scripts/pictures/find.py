import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys, glob, os
import numpy as np
from PIL import Image, ImageDraw

S = sys.argv[1]
cmp = np.asarray(Image.open(S + "/compare.png").convert("L")).astype(float) / 255
va, vb = cmp[:500, :500], cmp[:500, 520:1020]
small = lambda x: np.asarray(Image.fromarray((x * 255).astype("uint8")).resize((100, 100), 1)).astype(float) / 255
va, vb = small(va)[15:], small(vb)[15:]
fs = sorted(
    glob.glob("projects/default/inputs/*.png")
    + glob.glob(os.path.expanduser("~/Downloads/*.png"))
    + glob.glob(os.path.expanduser("~/Downloads/*.jp*g"))
    + glob.glob("../private-markdown/**/*.png", recursive=True)
    + glob.glob("../illip-puzzle-results/**/*.png", recursive=True)
)
print(len(fs))
r = []
for f in fs:
    try:
        im = Image.open(f).convert("L")
    except Exception:
        continue
    if abs(im.width - im.height) > 4:
        continue
    x = np.asarray(im.resize((100, 100), 1)).astype(float) / 255
    x = x[15:]
    for n, v in (("A", va), ("B", vb)):
        r.append((np.corrcoef(x.ravel(), v.ravel())[0, 1], n, f))
r.sort(reverse=True)
for x in r[:14]:
    print(round(x[0], 3), x[1], x[2])
pick = []
for x in r[:14]:
    if x[2] not in pick:
        pick.append(x[2])
s = Image.new("RGB", (4 * 260, ((len(pick) + 3) // 4) * 260))
for i, f in enumerate(pick):
    s.paste(Image.open(f).convert("RGB").resize((256, 256)), (i % 4 * 260, i // 4 * 260))
s.save(S + "/found.png")

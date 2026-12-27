import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import math, itertools, sys
from io import BytesIO
import numpy as np
from PIL import Image, ImageOps
from core import project, filament as f
from core.filament import COMMON
from server.release import USUAL

p = USUAL.puzzle
ex = [Image.open(BytesIO(x)).convert("RGB") for x in project.example()]
ph = ImageOps.fit(Image.open(sys.argv[1]).convert("RGB"), (1000, 1000))
rng = np.random.default_rng(1)
noise = [
    Image.fromarray(rng.integers(0, 255, (6, 6, 3), np.uint8)).resize((256, 256), Image.Resampling.BICUBIC)
    for _ in range(4)
]
pairs = [("example", *ex), ("photo", ph, ex[0]), ("noise1", *noise[:2]), ("noise2", *noise[2:])]
names = [c for _, c in COMMON]
same = tot = 0
worst = 0
for nm, a, b in pairs:
    v = [x.resize((256, 256), Image.Resampling.LANCZOS) for x in (a, b)]
    px = np.concatenate([np.asarray(x)[::4, ::4].reshape(-1, 3) for x in v])
    pts, w = f.gather(px, f.lab(px / 255))
    for n, c in ((6, 4), (6, 2), (7, 2), (5, 3), (6, 3)):
        for t in range(2):
            inv = [names[i] for i in sorted(rng.choice(len(names), n, replace=False))]
            d = np.linalg.norm(pts[:, None] - (f.lab(f.from_hex(inv) / 255))[None], axis=-1)
            allc = list(itertools.combinations(range(n), c))
            order = sorted(allc, key=lambda s: (w @ d[:, list(s)].min(1), s))
            res = {}
            for s in allc:
                e = f.reduce_ridged(
                    *v, p, c, tuple(inv[i] for i in s), 0.4, 0.2, layer_height=0.2, on_printer=True
                ).view_errors
                res[s] = (max(e), sum(e) / 2)
            best = min(allc, key=res.get)
            sh = min(order[:8], key=res.get)
            tot += 1
            same += best == sh
            gap = res[sh][0] - res[best][0]
            worst = max(worst, gap)
            if best != sh:
                print(nm, n, c, "rank of best", order.index(best), "gap %.2f of %.1f" % (gap, res[best][0]))
print(same, "/", tot, "worst gap", round(worst, 2))

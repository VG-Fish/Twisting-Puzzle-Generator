import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys

case = sys.argv[1]
sys.argv = ["x", case]
import chk7
from chk7 import *

T = paths()


def cov(L):
    im = Image.new("1", (SZ, SZ))
    d = ImageDraw.Draw(im)
    for a in T[L]:
        if a[5] != 2:
            d.line(
                [((a[0] - 38) / PX, (a[1] - 36) / PX), ((a[2] - 38) / PX, (a[3] - 36) / PX)],
                fill=1,
                width=max(1, round(a[6] / PX)),
            )
    return np.asarray(im)


print(case)
for L in range(37, 44):
    b = cov(L - 1)
    runs = []
    tot = 0
    cur = 0
    last = None
    for a in T[L]:
        if a[5]:
            cur = 0
            last = None
            continue
        n = max(1, int(math.hypot(a[2] - a[0], a[3] - a[1]) / 0.2))
        t = (np.arange(n) + 0.5) / n
        X = a[0] + (a[2] - a[0]) * t
        Y = a[1] + (a[3] - a[1]) * t
        h = b[np.clip(((Y - 36) / PX).astype(int), 0, SZ - 1), np.clip(((X - 38) / PX).astype(int), 0, SZ - 1)]
        s = math.hypot(a[2] - a[0], a[3] - a[1]) / n
        if last != a[:2]:
            runs.append(cur)
            cur = 0
        for q in h:
            tot += s
            if q:
                runs.append(cur)
                cur = 0
            else:
                cur += s
        last = a[2:4]
    r = np.array(runs + [cur])
    print(
        " z",
        round(L * 0.28, 2),
        "walls+solid in the air %.1f%%" % (100 * r.sum() / tot),
        "longest",
        round(r.max(), 1),
        "stretches >3 mm",
        int((r > 3).sum()),
        ">5 mm",
        int((r > 5).sum()),
    )

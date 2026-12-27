import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys
from solfin import *


def j(a):
    r = sgo(a)
    v = view(laysol(BEFORE if a is None else sparts(*a)), which=(0,))[0]
    return r, v


if __name__ == "__main__":
    t = time.time()
    J = [None, (4, 3, 0.45, "fig"), (4, 3, 0.45, "all"), (8, 6, 0.45, "fig")]
    with Pool(4, init) as p:
        R = p.map(j, J, chunksize=1)
    for r, v in R:
        line(*r)
    ov = np.asarray(SI).copy()
    ov[~FIG] //= 2
    ov[SR[6] > 0] = [[255, 0, 0], [0, 200, 0], [0, 0, 255]] @ np.eye(3, dtype=int) if 0 else 0
    for q, c in enumerate(([255, 0, 0], [0, 200, 0], [0, 60, 255])):
        ov[(SR[6] > 0) & (SREG == q)] = c
    im = Image.new("RGB", (1600, 1600))
    im.paste(Image.fromarray(ov), (0, 0))
    for i, k in ((1, 1), (2, 2), (3, 3)):
        im.paste(pic(R[k][1]), (i % 2 * 800, i // 2 * 800))
    im.save(S + "/q2.png")
    print(round(time.time() - t, 1))

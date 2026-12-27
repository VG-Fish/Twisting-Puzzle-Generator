import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys
from solfin import *

HLS = [(3, 2), (4, 2), (4, 3), (5, 3), (5, 4), (6, 4.5), (8, 6), (12, 9)]
if __name__ == "__main__":
    t = time.time()
    J = (
        [None]
        + [(h, l, w, a) for h, l in HLS for w in (0.3, 0.35, 0.4, 0.45, 0.5, 0.6, 0.8) for a in ("fig", "all")]
        + [(4, 3, 0.45, "fig", c) for c in (0, 2, 5)]
        + [(4, 3, 0.45, "fig", 3, s) for s in (1, 1.25, 2)]
        + [(4, 3, 0.45, "fig", 3, 1.5, m) for m in (1, 3, 5)]
    )
    with Pool(9, init) as p:
        R = p.map(sgo, J, chunksize=1)
    json.dump(R, open(S + "/sol1.json", "w"))
    print(len(J), round(time.time() - t, 1), "s; ref dots", [int((SR[6] > 0)[SREG == k].sum()) for k in range(3)])
    line(*R[0])
    f = lambda r: -min(r[1]["2/6"][0], r[1]["3/6"][0])
    print("-- best")
    [line(*r) for r in sorted(R[1:], key=f)[:12]]
    print("-- 4/3")
    [line(*r) for r in R[1:] if r[0][:2] == (4, 3)]
    print("-- by strength .45 fig")
    [line(*r) for r in R[1:] if len(r[0]) == 4 and r[0][2:] == (0.45, "fig")]
    ov = np.asarray(SI).copy()
    ov[~FIG] //= 3
    for q, c in enumerate(([255, 0, 0], [0, 200, 0], [0, 60, 255])):
        ov[(SR[6] > 0) & (SREG == q)] = c
    im = Image.new("RGB", (1600, 800))
    im.paste(Image.fromarray(ov), (0, 0))
    im.paste(pic(view(laysol(sparts(4, 3, 0.45, "fig")), which=(0,))[0]), (800, 0))
    im.save(S + "/q3.png")

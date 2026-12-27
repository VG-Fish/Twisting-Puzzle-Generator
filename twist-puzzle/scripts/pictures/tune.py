import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys
from sim import *
import time, itertools

KEYS = ("sig", "high", "low", "minlen", "space", "width", "clean")
NEAR = ndimage.distance_transform_edt(REF == 0) * MM <= 0.2


def grade(r, v):
    c = (v == 2) & SUBJ & ~ndimage.binary_dilation(D & (REF == 0), iterations=2)
    r["on"] = float((c & NEAR).sum() / max(1, c.sum()))
    k = r["kept"]
    r["all"] = 0.5 * k[0] + 0.3 * k[1] + 0.2 * k[2]
    r["F"] = 2 * r["all"] * r["on"] / (r["all"] + r["on"])
    return r


def go(a):
    r, _, v = run(ayeon(**dict(zip(KEYS, a))))
    return dict(zip(KEYS, a)), grade(r, v)


def say(x):
    p, r = x
    print(
        " ".join(f"{k}{p[k]:g}" for k in KEYS),
        "| F %.3f all %.3f on %.3f" % (r["F"], r["all"], r["on"]),
        "face %.2f hand %.2f rest %.2f" % tuple(r["kept"]),
        "false %.4f" % r["false"],
        r["pieces"],
        "sol %.2f" % r["sol"],
    )


HL = [(3, 1.5), (5, 1.5), (5, 3), (8, 2), (8, 4), (12, 3), (12, 6)]
if __name__ == "__main__":
    t = time.time()
    J = [
        (s, h, l, m, sp, w, c)
        for s in (1, 1.5, 2)
        for h, l in HL
        for m in (2, 4)
        for sp in (0, 0.9, 1.3, 1.8)
        for w in (0.4, 0.6, 0.8)
        for c in (0, 3)
    ]
    r0, _, v = run(now())
    say((dict.fromkeys(KEYS, 0), grade(r0, v)))
    with Pool(8, init) as p:
        R = p.map(go, J, chunksize=6)
    json.dump(R, open(S + "/tune1.json", "w"))
    R.sort(key=lambda x: -x[1]["F"])
    [say(x) for x in R[:14]]
    print("--- by one setting (best F, mean F)")
    for k in KEYS:
        for val in sorted({x[0][k] for x in R}):
            q = [x[1]["F"] for x in R if x[0][k] == val]
            print(k, val, "%.3f %.3f" % (max(q), np.mean(q)))
    print(len(J), round(time.time() - t, 1), "s")

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from tune import *

REFS = {d: lines(d) for d in (4, 6, 10)}


def F_(v, ref):
    r = score(v, ref)
    near = ndimage.distance_transform_edt(ref == 0) * MM <= 0.2
    c = (v == 2) & SUBJ & ~ndimage.binary_dilation(D & (ref == 0), iterations=2)
    on = float((c & near).sum() / max(1, c.sum()))
    k = r["kept"]
    al = 0.5 * k[0] + 0.3 * k[1] + 0.2 * k[2]
    return 2 * al * on / (al + on), al, on, k, r["false"]


def go2(a):
    b = ayeon(**dict(zip(KEYS, a)))
    o = {}
    for runs in (2, 3):
        v = view(lay2(SOLM(), b, runs=runs), which=(1,))[0]
        for d in (4, 6, 10) if runs == 2 else (6,):
            o[f"{runs}/{d}"] = F_(v, REFS[d])
    return a, o


HL2 = [(3, 1.5), (3, 2), (4, 2), (4, 3), (5, 2), (5, 3), (5, 4), (6, 3), (7, 3), (8, 3)]
if __name__ == "__main__":
    t = time.time()
    J = [
        (1.5, h, l, 2, sp, w, c)
        for h, l in HL2
        for sp in (0, 0.6, 0.9)
        for w in (0.3, 0.4, 0.5, 0.6, 0.7)
        for c in (0, 2, 3)
    ]
    with Pool(9, init) as p:
        R = p.map(go2, J, chunksize=5)
    json.dump(R, open(S + "/tune2.json", "w"))
    K = ["2/6", "3/6", "2/4", "2/10"]
    both = lambda r: min(r[1]["2/6"][0], r[1]["3/6"][0])
    for nm, f in (
        ("normal", lambda r: r[1]["2/6"][0]),
        ("worst of 0.4 and 0.6 mm rule", both),
        ("loose ref", lambda r: r[1]["2/4"][0]),
        ("strict ref", lambda r: r[1]["2/10"][0]),
    ):
        print("---", nm)
        for r in sorted(R, key=lambda r: -f(r))[:6]:
            print(
                r[0],
                " ".join(f"{k} {r[1][k][0]:.3f}" for k in K),
                "kept",
                [round(x, 2) for x in r[1]["2/6"][3]],
                "->",
                [round(x, 2) for x in r[1]["3/6"][3]],
                "on %.2f" % r[1]["2/6"][2],
            )
    for i, k in ((1, "high"), (2, "low"), (4, "space"), (5, "width"), (6, "clean")):
        for val in sorted({r[0][i] for r in R}):
            q = [r for r in R if r[0][i] == val]
            print(k, val, *("%s %.3f" % (n, max(r[1][n][0] for r in q)) for n in K))
    print(len(J), round(time.time() - t, 1), "s")

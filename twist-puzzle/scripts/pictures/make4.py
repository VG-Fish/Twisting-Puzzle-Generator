import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys
from solfin import *

O = S + "/page4/img/"


def ontile(st):
    laid, G = geo(H)
    s = st.reshape(16, *st.shape[2:])
    return sum(
        len(set().union(*(np.unique(m[:, :, L][g[0][:, :, L]]) for m, g in zip(s, G)))) - 1 for L in range(laid.layers)
    )


def job(k):
    ps = BEFORE if k == "off" else sparts(4, 3, 0.45, k)
    st = laysol(ps)
    a, b = view(st)
    h = view(laysol(ps, 3))
    pic(a).save(f"{O}sol-{k}.webp", lossless=True, quality=100, method=6)
    pic(b).save(f"{O}ayeon-{k}.webp", lossless=True, quality=100, method=6)
    x, y, z = SF(a, SR[6]), SF(h[0], SR[6]), F_(b, REFS[6])
    return k, dict(
        score=round(x[0], 3),
        harsh=round(y[0], 3),
        kept=[round(q, 3) for q in x[3]],
        pieces=npieces(st),
        sol=round(solerr(st), 2),
        ch=ontile(st),
        ayeon=round(z[0], 3),
        akept=[round(q, 3) for q in z[3]],
    )


if __name__ == "__main__":
    with Pool(3, init) as p:
        R = dict(p.map(job, ["off", "fig", "all"], chunksize=1))
    [print(k, v) for k, v in R.items()]
    SI.save(O + "original.webp", quality=90)
    W = [
        (r[0][2], round(r[1]["2/6"][0], 3), round(r[1]["3/6"][0], 3), r[1]["pieces"])
        for r in json.load(open(S + "/sol1.json"))[1:]
        if r[0][:2] == [4, 3] and r[0][3:] == ["fig"]
    ]
    json.dump(dict(R=R, W=W), open(S + "/page4.json", "w"))
    print(W)
    d = lambda k: np.asarray(Image.open(f"{O}ayeon-{k}.webp").convert("RGB")).astype(int)
    print("ayeon dots changed", [(abs(d("off") - d(k)).sum(-1) > 0).mean() for k in ("fig", "all")])
    print(
        "same as last page", (d("off") == np.asarray(Image.open(S + "/page3/img/b-4-0.45.webp").convert("RGB"))).all()
    )

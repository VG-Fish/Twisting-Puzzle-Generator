import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from tune2 import *
from layers import changes, A as ALL, B as NOB

UP = 2


def parts(high, low, width, clean=3, sig=1.5, minlen=2, space=0):
    """(picture, same without bone white) on a grid twice as fine, lines drawn `width` mm wide."""
    f = fill(clean)
    g = nobone(f, 1)
    m = thin_out(trace(sig, high, low, minlen), sig, space) if width else np.zeros((N, N), bool)
    up = lambda x: np.kron(x, np.ones((UP, UP), x.dtype))
    pt = np.ones((N * UP + 1,) * 2, bool)
    i, j = np.nonzero(m)
    pt[i * UP + 1, j * UP + 1] = 0  # a line's middle lies on the corner between fine dots
    yy = ndimage.distance_transform_edt(pt) * MM / UP
    d = (yy[:-1, :-1] + yy[1:, 1:] + yy[:-1, 1:] + yy[1:, :-1]) / 4
    on = d <= width / 2 if width else np.zeros(d.shape, bool)
    return tuple(np.where(on, CHOC, up(x)).astype(np.uint8) for x in (f, g)), on


import sim

_nb = sim.nobone
sim.nobone = lambda l, w: _ALT[0] if l.shape[0] == N * UP else _nb(l, w)
_ALT = [None]


def lay3(ps, h=H, runs=2):
    _ALT[0] = ps[1]
    return lay2(SOLM(), ps[0], h, runs)


def go3(a):
    ps, on = parts(*a)
    o = {}
    for runs in (2, 3):
        st = lay3(ps, runs=runs)
        v = view(st, which=(1,))[0]
        for d in (4, 6, 10) if runs == 2 else (6,):
            o[f"{runs}/{d}"] = F_(v, REFS[d])
        if runs == 2:
            o.update(pieces=npieces(st), sol=solerr(st), least=filament_changes(st.reshape(-1, *st.shape[2:])))
    return a, o


if __name__ == "__main__":
    t = time.time()
    J = [
        (h, l, w)
        for h, l in ((3, 2), (4, 2), (4, 3), (5, 3), (5, 4))
        for w in (0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.7, 0.8, 1.0)
    ]
    with Pool(9, init) as p:
        R = p.map(go3, J, chunksize=1)
    json.dump(R, open(S + "/fin.json", "w"))
    for a, o in sorted(R, key=lambda r: -min(r[1]["2/6"][0], r[1]["3/6"][0]))[:12] + [
        r for r in R if r[0][:2] == (4, 3)
    ]:
        print(
            a,
            " ".join(f"{k} {o[k][0]:.3f}" for k in ("2/6", "3/6", "2/4", "2/10")),
            "kept",
            [round(x, 2) for x in o["2/6"][3]],
            "on %.2f" % o["2/6"][2],
            o["pieces"],
            "sol %.2f" % o["sol"],
            "least",
            o["least"],
        )
    n = REF.shape
    laid, _ = geo(H)
    seq = [NOB if r < 0.4 else ALL for r in laid.reach]
    print("planned changes", changes(seq), laid.layers, round(time.time() - t, 1), "s")

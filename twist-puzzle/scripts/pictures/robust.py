import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys, json, time
from multiprocessing import Pool
import numpy as np
from sweep import *

N = 2500
rng = np.random.default_rng(1)


def samples():
    laid = F.strips(Q, 0.2, 0.2, on_printer=True)
    sh = laid.reach < 0.4
    pics = [F.lab(np.asarray(i) / 255) for i in load()]
    solo = [[], []]
    pair = []  # pair: (truth left, truth right, view left, view right, left inside, right inside)
    for r, c in np.ndindex(4, 4):
        inside, views = F._seen(r, c, Q, laid)
        T = np.zeros((*inside.shape, 3))
        V = np.zeros(inside.shape, int)
        for v, (w, uv) in enumerate(views):
            T[w] = pics[v][F._pixel(uv, pics[v].shape[:2])]
            V[w] = v
        for v in (0, 1):
            solo[v].append(T[:, :, ~sh][(inside & (V == v))[:, :, ~sh]])
        L, R = inside[:, 0][:, sh], inside[:, 1][:, sh]
        both = L & R
        a, b = T[:, 0][:, sh][both], T[:, 1][:, sh][both]
        va = V[:, 0][:, sh][both]
        a2 = np.where((va == 0)[:, None], a, b)
        b2 = np.where((va == 0)[:, None], b, a)
        pair.append(np.stack([a2, b2], 1))
    solo = [np.concatenate(s) for s in solo]
    pair = np.concatenate(pair)
    f = len(pair) / (len(pair) + len(solo[0]))
    pick = lambda x: x[rng.choice(len(x), N, False)]
    return pick(solo[0]), pick(solo[1]), pick(pair), f


def score(args):
    inks, (sa, sb, pr, f) = args
    out = np.zeros((len(SETS), 3))
    D = [np.linalg.norm(x[:, None] - inks[None], axis=-1) for x in (sa, sb, pr[:, 0], pr[:, 1])]
    for n, ids in enumerate(SETS):
        ids = np.array(ids)
        d = [x[:, ids] for x in D]
        k = [x.argmin(1) for x in d]
        row = np.arange(N)
        Ls = inks[ids, 0]
        t = np.where(Ls[k[2]] <= Ls[k[3]], k[2], k[3])
        ea = (1 - f) * d[0][row, k[0]].mean() + f * d[2][row, t].mean()
        eb = (1 - f) * d[1][row, k[1]].mean() + f * d[3][row, t].mean()
        cnt = (1 - f) * (
            np.bincount(k[0], minlength=len(ids)) + np.bincount(k[1], minlength=len(ids))
        ) / 2 + f * np.bincount(t, minlength=len(ids))
        out[n] = max(ea, eb), (ea + eb) / 2, cnt.min() / N
    return out


if __name__ == "__main__":
    t = time.time()
    X = samples()
    base = F.lab(F.from_hex(HEX) / 255)
    J = json.load(open(S + "/sweep.json"))["results"]
    full = {tuple(x["ids"]): x["worst"] for x in J}
    b = score((base, X))
    fu = np.array([full[s] for s in SETS])
    from scipy.stats import spearmanr

    print(
        "shared",
        X[3],
        "fast vs full: rank corr",
        spearmanr(b[:, 0], fu)[0],
        "max diff",
        abs(b[:, 0] - fu).max(),
        "mean",
        abs(b[:, 0] - fu).mean(),
    )
    res = {}
    for sd in (3, 6):
        draws = [
            (np.clip(base + rng.normal(0, sd, base.shape), [0, -128, -128], [100, 128, 128]), X) for _ in range(500)
        ]
        with Pool(10) as p:
            R = np.stack(p.map(score, draws, chunksize=5))
        own = np.array([10 not in s for s in SETS])
        used = R[:, :, 2] >= 0.01
        for lab, m in (("all", np.ones(550, bool)), ("own", own)):
            w = np.where(used & m, R[:, :, 0] + 1e-3 * R[:, :, 1], 1e9)
            rk = w.argsort(1).argsort(1)
            res[f"{lab}{sd}"] = {
                ",".join(map(str, s)): [float((rk[:, n] == 0).mean()), float((rk[:, n] < 10).mean())]
                for n, s in enumerate(SETS)
            }
            o = np.argsort(-(rk == 0).mean(0))[:6]
            print(sd, lab, [(SETS[i], round((rk[:, i] == 0).mean(), 2), round((rk[:, i] < 10).mean(), 2)) for i in o])
    json.dump(res, open(S + "/robust.json", "w"))
    print(round(time.time() - t, 1), "s")

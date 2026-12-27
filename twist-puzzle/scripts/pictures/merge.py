import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys, json, time, pickle
from types import SimpleNamespace as NS
from itertools import combinations
from scipy import ndimage
from sweep import *

IDS = (5, 4, 6)
NAMES = ["bone white", "grey", "chocolate"]
PAL = F.from_hex([HEX[i] for i in IDS])
INK = F.lab(PAL / 255)
DOT = 123.4 / 512
SUBS = [s for k in (3, 2, 1) for s in combinations(range(3), k)]
AREAS = [0, 0.5, 1, 2, 4, 6, 9, 12, 16, 25, 36, 50, 75, 100, 150, 250]
SOFTS = [0, 0.3, 0.5, 0.8]
PICS = [np.asarray(i) for i in load()]
LABS = [F.lab(p / 255).astype(np.float32) for p in PICS]
LAID = F.strips(Q, 0.2, 0.2, on_printer=True)


def patches(l):
    out = np.zeros(l.shape, int)
    n = 0
    for k in range(3):
        a, m = ndimage.label(l == k)
        out[a > 0] = a[a > 0] + n
        n += m
    return out - 1, n


def merge(l, area, soft):
    """Blur each color a little, then give every patch under `area` mm2 to the color it shares the longest edge with, smallest first."""
    if soft:
        l = (
            np.stack(
                [ndimage.gaussian_filter((l == k).astype(np.float32), soft / DOT, mode="nearest") for k in range(3)]
            )
            .argmax(0)
            .astype(np.uint8)
        )
    l = l.copy()
    a = 0
    for step in [x for x in AREAS if 0 < x < area] + [area]:
        for _ in range(30):
            p, n = patches(l)
            size = np.bincount(p.ravel(), minlength=n) * DOT**2
            small = size < step
            if not small.any():
                break
            edge = np.zeros((n, 3))
            for u, v, lu, lv in ((p[1:], p[:-1], l[1:], l[:-1]), (p[:, 1:], p[:, :-1], l[:, 1:], l[:, :-1])):
                d = u != v
                np.add.at(edge, (u[d], lv[d]), 1)
                np.add.at(edge, (v[d], lu[d]), 1)
            # smallest patches first; a patch waits if a smaller small one touches it
            order = np.argmax(edge, 1)
            near = np.full(n, np.inf)
            for u, v in ((p[1:], p[:-1]), (p[:, 1:], p[:, :-1])):
                d = u != v
                np.minimum.at(near, u[d], np.where(small[v[d]], size[v[d]] + v[d] * 1e-9, np.inf))
                np.minimum.at(near, v[d], np.where(small[u[d]], size[u[d]] + u[d] * 1e-9, np.inf))
            go = small & (size + np.arange(n) * 1e-9 < near)
            l = np.where(go[p], order[p], l).astype(np.uint8)
    return l


def without(l, seen, sub):
    """The picture using only the colors in `sub`: each other patch goes, whole, to the color in `sub` nearest to what is there."""
    if len(sub) == 3:
        return l
    p, n = patches(l)
    cnt = np.bincount(p.ravel(), minlength=n)
    cost = np.stack([np.bincount(p.ravel(), np.linalg.norm(seen - INK[k], axis=-1).ravel(), n) for k in sub])
    best = np.array(sub)[cost.argmin(0)]
    return np.where(np.isin(l, sub), l, best[p]).astype(np.uint8)


def lay(two):
    it = iter(two)
    old = F.without_specks
    F.without_specks = lambda *a: next(it)
    try:
        return F.reduce_ridged(
            *[Image.fromarray(p) for p in PICS],
            Q,
            3,
            [HEX[i] for i in IDS],
            0.4,
            0.2,
            layer_height=0.2,
            on_printer=True,
            smooth=True,
        )
    finally:
        F.without_specks = old


_T = None


def truth():
    global _T
    if _T is None:
        ins = []
        T = []
        V = []
        for r, c in np.ndindex(4, 4):
            i, views = F._seen(r, c, Q, LAID)
            t = np.zeros((*i.shape, 3), np.float32)
            v = np.zeros(i.shape, np.int8)
            for n, (w, uv) in enumerate(views):
                t[w] = LABS[n][F._pixel(uv, (512, 512))]
                v[w] = n
            ins.append(i)
            T.append(t)
            V.append(v)
        ins, T, V = (np.stack(x).reshape(4, 4, *x[0].shape) for x in (ins, T, V))
        _T = ins, np.linalg.norm(T[..., None, :] - INK.astype(np.float32), axis=-1), V
    return _T


def layer_cost(st):
    ins, E, V = truth()
    e = np.take_along_axis(E, st[..., None].astype(int), -1)[..., 0]
    return np.stack([np.moveaxis(e * (ins & (V == v)), 4, 0).reshape(LAID.layers, -1).sum(1) for v in (0, 1)], 1)


def pieces(st):
    link = np.zeros((3, 3), int)
    link[1] = 1
    link[:, 1] = 1
    tot = tiny = 0
    a = np.moveaxis(st, 4, 2).reshape(-1, 2, st.shape[-1])  # one ridge in one layer
    i = np.moveaxis(truth()[0], 4, 2).reshape(a.shape)
    st3 = np.zeros((3, 3, 3), int)
    st3[1] = link
    for k in range(3):
        lab, n = ndimage.label((a == k) & i, st3)
        tot += n
        tiny += int((np.bincount(lab.ravel())[1:] * 0.2 < 1).sum())
    return tot, tiny


def quality(st):
    seen = F.as_seen(NS(strips=st, laid=LAID, palette=PAL.astype(np.uint8)), Q, (256, 256))
    o = dict(ssim=[], soft_=[])
    for s, i in zip(seen, PICS):
        t = np.asarray(Image.fromarray(i).resize((256, 256), 1))
        a, b = F.lab(s / 255), F.lab(t / 255)
        o["ssim"].append(ssim(a[..., 0], b[..., 0]))
        g = lambda x: F.lab(
            np.stack(
                [
                    ndimage.gaussian_filter(F.to_light(x[..., c] / 255.0) if 0 else x[..., c].astype(float), 1.0)
                    for c in range(3)
                ],
                -1,
            )
            / 255
        )
        o["soft_"].append(float(np.linalg.norm(g(s) - g(t), axis=-1).mean()))
    return o


def plan(cost, start=2):
    """Least total cost for every number of filament changes. cost: subsets x layers."""
    nL = cost.shape[1]
    M = 2 * nL + 4
    best = np.full((M, 3), np.inf)
    best[0, start] = 0
    back = []
    for L in range(nL):
        new = np.full((M, 3), np.inf)
        how = {}
        for n, last in zip(*np.nonzero(np.isfinite(best))):
            for si, sub in enumerate(SUBS):
                for s in sub:
                    for e in sub:
                        if (len(sub) > 1) == (e == s):
                            continue
                        m = n + len(sub) - 1 + (s != last)
                        if m < M and best[n, last] + cost[si, L] < new[m, e]:
                            new[m, e] = best[n, last] + cost[si, L]
                            how[m, e] = (n, last, si)
        best = new
        back.append(how)
    out = {}
    for m in range(M):
        e = int(best[m].argmin())
        if np.isfinite(best[m, e]):
            path = []
            k = (m, e)
            for L in range(nL - 1, -1, -1):
                n, last, si = back[L][k]
                path.append(si)
                k = (n, last)
            out[m] = (float(best[m, e]), path[::-1])
    return out


def cfg(a):
    area, soft = a
    base = [merge(F.nearest(s, INK.astype(np.float32)), area, soft) for s in LABS]
    st = lay(base).strips
    ins, _, V = truth()
    N = [int((ins & (V == v)).sum()) for v in (0, 1)]
    c = layer_cost(st)
    t, tiny = pieces(st)
    q = quality(st)
    return dict(
        area=area,
        soft=soft,
        patches=[patches(b)[1] for b in base],
        err=[float(c[:, v].sum() / N[v]) for v in (0, 1)],
        moved=float(np.mean([(b != F.nearest(s, INK.astype(np.float32))).mean() for b, s in zip(base, LABS)])),
        pieces=t,
        tiny=tiny,
        changes=filament_changes(st.reshape(-1, *st.shape[2:])),
        shares=(np.bincount(st[ins], minlength=3) / ins.sum()).tolist(),
        by_layer=[
            [round(float((st[..., L, :][ins[..., L, :]] == k).mean()), 4) for k in range(3)] for L in range(LAID.layers)
        ],
        **q,
    )


if __name__ == "__main__":
    t = time.time()
    jobs = [(a, s) for a in AREAS for s in SOFTS][::-1]
    with Pool(10, init) as p:
        R = p.map(cfg, jobs, chunksize=1)
    json.dump(R, open(S + "/merge.json", "w"))
    print(round(time.time() - t, 1), "s")
    R.sort(key=lambda x: (x["soft"], x["area"]))
    for x in R:
        print(
            x["soft"],
            x["area"],
            "patches",
            x["patches"],
            "err %.2f %.2f soft %.2f %.2f ssim %.3f %.3f" % (*x["err"], *x["soft_"], *x["ssim"]),
            "pieces",
            x["pieces"],
            "tiny",
            x["tiny"],
            "ch",
            x["changes"],
            "moved %.3f" % x["moved"],
            [round(s, 3) for s in x["shares"]],
        )
    b = R[0]
    print("per layer")
    [print(L, round(float(LAID.reach[L]), 2), v) for L, v in enumerate(b["by_layer"])]

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import layers as Y, merge as M
from layers import *


def set_h(h):
    M.H = h
    M.LAID = F.strips(Q, 0.2, h, on_printer=True)
    M._T = None
    M.truth()
    return M.LAID


def lay_h(two, h):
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
            layer_height=h,
            on_printer=True,
            smooth=True,
        ).strips
    finally:
        F.without_specks = old


def smart(l, seen, T):
    """Merge patches whose size x visibility is under T mm2. Visibility: how much farther (CIELAB, 40 = full) the merged color is from the picture."""
    l = l.copy()
    D = np.linalg.norm(seen[..., None, :] - INK.astype(np.float32), axis=-1)
    for step in [
        x for x in (0.02, 0.05, 0.1, 0.2, 0.35, 0.5, 0.75, 1, 1.5, 2, 3, 4, 6, 9, 12, 16, 25, 36, 50) if x < T
    ] + [T]:
        for _ in range(40):
            p, n = patches(l)
            own = np.zeros(n, int)
            own[p.ravel()] = l.ravel()
            e = np.stack([np.bincount(p.ravel(), D[..., k].ravel(), n) for k in range(3)], 1)
            touch = np.zeros((n, 3), bool)
            E = []
            for u, v in ((p[1:], p[:-1]), (p[:, 1:], p[:, :-1])):
                d = u != v
                u, v = u[d], v[d]
                touch[u, own[v]] = 1
                touch[v, own[u]] = 1
                E.append((u, v))
            gain = np.where(touch, e - e[np.arange(n), own][:, None], np.inf)
            to = gain.argmin(1)
            worth = np.maximum(gain.min(1), 0) * DOT**2 / 40 + np.bincount(p.ravel(), minlength=n) * DOT**2 * 0.02
            key = worth + np.arange(n) * 1e-9
            small = worth < step
            if not small.any():
                break
            near = np.full(n, np.inf)
            for u, v in E:
                np.minimum.at(near, u, np.where(small[v], key[v], np.inf))
                np.minimum.at(near, v, np.where(small[u], key[u], np.inf))
            go = small & (key < near)
            l = np.where(go[p], to[p], l).astype(np.uint8)
    return l


def job(a):
    rule, T, h, nm = a
    set_h(h)
    base = [F.nearest(s, INK.astype(np.float32)) for s in LABS]
    if rule == "smart" and T:
        base = [smart(b, s, T) for b, s in zip(base, LABS)]
    if rule == "size":
        base = [merge(b, T, 0) for b in base]
    n = M.LAID.layers
    seq = {"all": [A] * n, "q": [C if i % 4 == 3 else A for i in range(n)], "h": [C if i % 2 else A for i in range(n)]}[
        nm
    ]
    thin = int((M.LAID.reach < 0.2).sum())
    seq = [B if i >= n - thin and nm != "all" or (nm == "all" and False) else s for i, s in enumerate(seq)]
    if nm == "all":
        seq = [A] * n
    sts = {s: lay_h([without(b, l, s) for b, l in zip(base, LABS)], h) for s in set(seq)}
    st = np.stack([sts[s][..., L, :] for L, s in enumerate(seq)], -2)
    c = M.layer_cost(st)
    ins, _, V = M.truth()
    t, tiny = M.pieces(st)
    seen = NS(strips=st, laid=M.LAID, palette=PAL.astype(np.uint8))
    Y.LAID = M.LAID
    q = M.quality(st)
    im = F.as_seen(seen, Q, (420, 420))
    return dict(
        rule=rule,
        T=T,
        h=h,
        pat=nm,
        layers=n,
        ch=changes(seq),
        err=[float(c[:, v].sum() / (ins & (V == v)).sum()) for v in (0, 1)],
        soft=q["soft_"],
        ssim=q["ssim"],
        pieces=t,
        tiny=tiny,
        patches=[patches(b)[1] for b in base],
        im=im,
    )


def line(r):
    print(
        r["rule"],
        r["T"],
        r["h"],
        r["pat"],
        "L",
        r["layers"],
        "ch",
        r["ch"],
        "err %.2f %.2f" % tuple(r["err"]),
        "soft %.2f %.2f" % tuple(r["soft"]),
        "ssim %.3f %.3f" % tuple(r["ssim"]),
        r["pieces"],
        r["tiny"],
        r["patches"],
    )


def sheet(rs, f, cols=5):
    s = Image.new("RGB", (cols * 424, -(-len(rs) // cols) * 850), "#888")
    for n, r in enumerate(rs):
        for v in (0, 1):
            s.paste(Image.fromarray(r["im"][v]), (n % cols * 424, n // cols * 850 + v * 422))
    s.save(S + "/" + f)


if __name__ == "__main__":
    t = time.time()
    Ts = (0.05, 0.1, 0.2, 0.35, 0.5, 0.75, 1, 1.5, 2, 3, 4, 6, 9)
    J = (
        [("none", 0, 0.2, "all")]
        + [("smart", T, 0.2, "all") for T in Ts]
        + [("size", T, 0.2, "all") for T in (0.25, 0.5, 1, 2, 4, 9)]
        + [("smart", 1, h, p) for h in (0.2, 0.24, 0.28) for p in ("all", "q", "h")]
    )
    with Pool(10, init) as p:
        R = p.map(job, J, chunksize=1)
    pickle.dump(R, open(S + "/smart.pkl", "wb"))
    for r in R:
        line(r)
    sheet([r for r in R if r["rule"] == "smart" and r["pat"] == "all" and r["h"] == 0.2][:10], "s1.png")
    sheet([r for r in R[-9:]], "s2.png")
    print(round(time.time() - t, 1), "s")

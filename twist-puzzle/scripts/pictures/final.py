import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import smart as Z, merge as M
from smart import *

OUT = S + "/page2/img"
BOX = {
    "mouth of picture 2": (1, 180, 223, 240, 250),
    "eyes of picture 1": (0, 138, 195, 212, 255),
    "eyes b": (0, 254, 218, 314, 277),
}
RAW = [F.nearest(s, INK.astype(np.float32)) for s in LABS]


def lines(base):
    o = []
    for v, x0, y0, x1, y1 in BOX.values():
        k = 512 / 420
        s = np.s_[int(y0 * k) : int(y1 * k), int(x0 * k) : int(x1 * k)]
        r = RAW[v][s]
        m = r != np.bincount(r.ravel()).argmax()
        b = base[v][s]
        g = np.bincount(r.ravel()).argmax()
        o.append((int((m & (b != g)).sum()), int(m.sum())))
    return round(o[0][0] / o[0][1], 3), round((o[1][0] + o[2][0]) / (o[1][1] + o[2][1]), 3)


def job(a):
    rule, T, h, nm = a
    laid = set_h(h)
    n = laid.layers
    base = (
        RAW
        if not T
        else [smart(b, s, T) for b, s in zip(RAW, LABS)]
        if rule == "smart"
        else [merge(b, T, 0) for b in RAW]
    )
    seq = {
        "all": [A] * n,
        "top": [A] * n,
        "q": [C if i % 4 == 3 else A for i in range(n)],
        "h": [C if i % 2 else A for i in range(n)],
    }[nm]
    if nm != "all":  # bone white barely shows where a ridge is too thin for two colors
        thin = laid.reach < 0.4
        seq = [B if t else s for s, t in zip(seq, thin)]
    sts = {s: lay_h([without(b, l, s) for b, l in zip(base, LABS)], h) for s in set(seq)}
    st = np.stack([sts[s][..., L, :] for L, s in enumerate(seq)], -2)
    ins, _, V = M.truth()
    c = M.layer_cost(st)
    t, tiny = M.pieces(st)
    on = ins.any((-1, -2))
    used = [set(np.unique(st[on][:, L])) for L in range(n)]
    for u, s in zip(used, seq):
        assert u <= set(s), (u, s)
    ch = changes(seq)
    fc = sum(len(u) - 1 for u in used)
    assert ch >= fc
    q = M.quality(st)
    name = f"{rule}-{T}-{h}-{nm}"
    for v, x in zip("ab", F.as_seen(NS(strips=st, laid=laid, palette=PAL.astype(np.uint8)), Q, (560, 560))):
        Image.fromarray(x).save(f"{OUT}/{name}-{v}.webp", quality=84, method=4)
    sh = (np.bincount(st[ins], minlength=3) / ins.sum()).round(4).tolist()
    return dict(
        name=name,
        rule=rule,
        T=T,
        h=h,
        pat=nm,
        layers=n,
        ch=ch,
        least=fc,
        err=[float(c[:, v].sum() / (ins & (V == v)).sum()) for v in (0, 1)],
        soft=q["soft_"],
        ssim=q["ssim"],
        pieces=t,
        tiny=tiny,
        patches=[patches(b)[1] for b in base],
        kept=lines(base),
        shares=sh,
    )


if __name__ == "__main__":
    os_ = __import__("os")
    os_.makedirs(OUT, exist_ok=True)
    t = time.time()
    J = [("smart", T, 0.2, "all") for T in (0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5, 0.75, 1, 2, 4, 9)] + [
        ("size", T, 0.2, "all") for T in (0.15, 0.25, 0.5, 1, 2, 4, 9, 25)
    ]
    J += [("smart", 0.35, h, p) for h in (0.2, 0.24, 0.28, 0.32) for p in ("all", "top", "q", "h")][1:] + [
        ("smart", 0.25, 0.28, p) for p in ("top", "h")
    ]
    with Pool(10, init) as p:
        R = p.map(job, J, chunksize=1)
    json.dump(R, open(S + "/final.json", "w"))
    for v, i in zip("ab", load(560)):
        i.save(f"{OUT}/original-{v}.webp", quality=85)
    for r in R:
        line(r)
        print("      kept mouth %.2f eyes %.2f" % tuple(r["kept"]), "least", r["least"], r["shares"])
    print(round(time.time() - t, 1), "s")

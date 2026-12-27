import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from merge import *

C, B, G, A = (0, 2), (1, 2), (0, 1), (0, 1, 2)  # C: bone+choc, B: grey+choc, G: bone+grey, A: all


def changes(seq, start=2):
    cost = {start: 0}
    for sub in seq:
        new = {}
        for last, n in cost.items():
            for s in sub:
                for e in sub:
                    if (len(sub) > 1) == (e == s):
                        continue
                    m = n + len(sub) - 1 + (s != last)
                    new[e] = min(new.get(e, 999), m)
        cost = new
    return min(cost.values())


def top2(seq):
    return [B if l >= 40 and len(s) == 3 else s for l, s in enumerate(seq)]


rep = lambda *p: [p[i % len(p)] for i in range(42)]
PATS = {"all": rep(A), "top2": top2(rep(A))}
for n in (6, 4, 3, 2):
    for nm, X in (("grey", C), ("bone", B)):
        PATS[f"no {nm} 1 in {n}"] = top2(rep(*[A] * (n - 1), X))
PATS.update(
    {
        "A,C,A,B": top2(rep(A, C, A, B)),
        "CCBB": rep(C, C, B, B),
        "CBG": rep(C, G, B),
        "never grey": rep(C),
        "never bone": rep(B),
        "CCB": rep(C, C, B),
        "CCCB": rep(C, C, C, B),
        "ACCA": top2(rep(A, C, C)),
        "ACBB": top2(rep(A, C, C, A, B, B)),
    }
)


def full(cf):
    area, soft = cf
    base = [merge(F.nearest(s, INK.astype(np.float32)), area, soft) for s in LABS]
    return {s: lay([without(b, l, s) for b, l in zip(base, LABS)]).strips for s in (A, B, C, G)}


def build(sts, seq):
    return np.stack([sts[s][..., L, :] for L, s in enumerate(seq)], -2)


def one(a):
    cf, nm = a
    st = build(full(cf), PATS[nm])
    c = layer_cost(st)
    ins, _, V = truth()
    q = quality(st)
    t, tiny = pieces(st)
    im = F.as_seen(NS(strips=st, laid=LAID, palette=PAL.astype(np.uint8)), Q, (420, 420))
    return cf, nm, changes(PATS[nm]), [float(c[:, v].sum() / (ins & (V == v)).sum()) for v in (0, 1)], q, t, tiny, im


if __name__ == "__main__":
    cfs = [(0, 0), (4, 0.3)]
    t = time.time()
    with Pool(10, init) as p:
        R = p.map(one, [(c, n) for c in cfs for n in PATS], chunksize=1)
        M = p.map(
            one,
            [
                ((a, s), "all")
                for a, s in (
                    (0, 0),
                    (1, 0),
                    (4, 0),
                    (9, 0),
                    (25, 0),
                    (4, 0.3),
                    (9, 0.3),
                    (4, 0.5),
                    (25, 0.5),
                    (25, 0.8),
                )
            ],
            chunksize=1,
        )
    for r in R:
        print(
            r[0],
            "%-16s" % r[1],
            "ch",
            r[2],
            "err %.2f %.2f" % tuple(r[3]),
            "soft %.2f %.2f" % tuple(r[4]["soft_"]),
            "ssim %.3f %.3f" % tuple(r[4]["ssim"]),
            r[5],
            r[6],
        )

    def sheet(rs, f, cols=5):
        rows = -(-len(rs) // cols)
        s = Image.new("RGB", (cols * 424, rows * 850), "#888")
        for n, r in enumerate(rs):
            for v in (0, 1):
                s.paste(Image.fromarray(r[7][v]), (n % cols * 424, n // cols * 850 + v * 422))
        s.save(S + "/" + f)

    sheet(M, "m.png")
    keep = [
        "all",
        "no grey 1 in 4",
        "no grey 1 in 2",
        "no bone 1 in 2",
        "A,C,A,B",
        "CCBB",
        "CBG",
        "ACBB",
        "CCB",
        "never grey",
    ]
    sheet([r for k in keep for r in R if r[0] == (4, 0.3) and r[1] == k], "l.png")
    print(time.time() - t)

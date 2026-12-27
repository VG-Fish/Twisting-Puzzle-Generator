import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from fin import *

O = S + "/page3/img/"
START = (12, 8, 6, 5, 4, 3, 2)
WID = (0.3, 0.45, 0.6, 0.8, 1.0)


def ontile(st):
    laid, G = geo(H)
    s = st.reshape(16, *st.shape[2:])
    return sum(
        len(set().union(*(np.unique(m[:, :, L][g[0][:, :, L]]) for m, g in zip(s, G)))) - 1 for L in range(laid.layers)
    )


def job(a):
    s, w = a
    ps = (now(), nobone(now(), 1)) if s == 0 else (fill(3), nobone(fill(3), 1)) if s < 0 else parts(s, 0.75 * s, w)[0]
    st = lay3(ps) if ps[0].shape[0] == N * UP else lay2(SOLM(), ps[0])
    st3 = lay3(ps, runs=3) if ps[0].shape[0] == N * UP else lay2(SOLM(), ps[0], runs=3)
    va, v = view(st)
    f = F_(v, REF)
    g = F_(view(st3, which=(1,))[0], REF)
    pic(v).save(f"{O}b-{s}-{w}.webp", lossless=True, quality=100, method=6)
    if a in ((4, 0.45), (0, 0)):
        pic(va).save(f"{O}a-{s}.webp", lossless=True, quality=100, method=6)
    return dict(
        s=s,
        w=w,
        score=round(f[0], 3),
        harsh=round(g[0], 3),
        kept=[round(x, 3) for x in f[3]],
        on=round(f[2], 3),
        pieces=npieces(st),
        sol=round(solerr(st), 2),
        ch=ontile(st),
    )


if __name__ == "__main__":
    t = time.time()
    with Pool(9, init) as p:
        R = p.map(job, [(0, 0), (-1, 0)] + [(s, w) for s in START for w in WID], chunksize=1)
    json.dump(R, open(S + "/page3.json", "w"))
    for r in R:
        print(r)
    for n in "ab":
        pass
    IMG.resize((800, 800)).save(O + "original.webp", quality=88)
    c = Image.new("RGB", (1500, 560))
    [
        c.paste(Image.open(O + f).convert("RGB").crop((280, 280, 580, 530)).resize((750, 560), 0), (i * 750, 0))
        for i, f in enumerate(("b-0-0.webp", "b-4-0.45.webp"))
    ]
    c.save(S + "/k4.png")
    print(round(time.time() - t, 1))
    import os

    print(sum(os.path.getsize(O + f) for f in os.listdir(O)) // 1024, "KB", len(os.listdir(O)))

"""Are the printed pictures the planned ones? And which beads look risky? Uses the beads alone (no light)."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from render import *
from scipy import ndimage

PAL = np.stack([lin(c) for c in CODES])
W0, H0 = 2000, 1500
FOV = 20


def rectify(im, size, ss=2, cam=(W0, H0, FOV)):
    """Photo from the seat -> the flat picture frame of core.ridges.seen_at (its plane lies half-way up the ridges)."""
    w, h, f = cam
    n = size * ss
    v, u = (np.mgrid[:n, :n] + 0.5) / n
    k = 61.7 / 0.4650907
    X = (u - 0.5) * k
    Y = ((1 - v) - 0.49405801) * k
    Z = 6.5275
    d = np.stack([X - SEAT[0], Y - SEAT[1], np.full_like(X, Z - SEAT[2])], -1)
    fw = -np.array(SEAT) / np.linalg.norm(SEAT)
    rt = np.array([1.0, 0, 0])
    up = np.cross(rt, fw)
    z = d @ fw
    s = w / 2 / np.tan(np.radians(f / 2))
    px = w / 2 + d @ rt / z * s
    py = h / 2 - d @ up / z * s
    a = np.asarray(im, float)
    a = a if a.ndim == 3 else a[..., None]
    o = np.stack([ndimage.map_coordinates(a[..., i], [py - 0.5, px - 0.5], order=1) for i in range(a.shape[2])], -1)
    return o.reshape(size, ss, size, ss, -1).mean((1, 3))


def pictures(P):
    out = {}
    for v, deg in (("a", 0), ("b", 90)):
        alb = albedo(bare(P.shapes(deg, True)), camera(SEAT, (0, 0, 0), FOV, W0, H0), 32)
        n = 1000
        r = rectify(alb, n)
        gap = r.sum(-1) < 0.5  # each filament is one channel; nothing there = 0
        lab = r.argmax(-1)
        des = (
            np.asarray(Image.open(f"{HERE}/design-{v}.png").convert("RGB").resize((n, n), Image.Resampling.BOX), float)
            / 255
        )
        P8 = np.array([[int(c[i : i + 2], 16) / 255 for i in (1, 3, 5)] for c in CODES])
        want = ((des[:, :, None] - P8) ** 2).sum(-1).argmin(-1)
        near = lambda l, k: ndimage.binary_dilation(l == k, iterations=4)
        same = lab == want
        tol = np.zeros_like(same)
        for k in range(3):
            tol |= (lab == k) & near(want, k)
        inn = np.zeros((n, n), bool)
        inn[45:-85, 45:-45] = 1
        print("  nothing printed there (gaps between tiles)", round(float(gap[inn].mean()), 4))
        inn &= ~gap
        alt = {
            q: float((g[inn] == want[inn]).mean())
            for q, g in dict(as_is=lab, mirrored=lab[:, ::-1], upside_down=lab[::-1, ::-1]).items()
        }
        rec = [round(float((lab == k)[inn][(want == k)[inn]].mean()), 3) for k in range(3)]
        print(
            "picture",
            v,
            "same color as planned",
            {k: round(x, 3) for k, x in alt.items()},
            "within 0.5 mm",
            round(float(tol[inn].mean()), 4),
            "kept choc/grey/white",
            rec,
            flush=True,
        )
        Image.fromarray((P8[lab] * 255).astype(np.uint8)).save(f"{HERE}/seen-{v}.png")
        bad = ~tol & inn
        Image.fromarray(np.where(bad[..., None], [255, 0, 0], P8[lab] * 160).astype(np.uint8)).save(
            f"{HERE}/bad-{v}.png"
        )


def risks(px=0.1):
    """Beads of the ridges with little under them, and very short beads."""
    from PIL import ImageDraw

    d = np.load(HERE + "/beads.npz")
    st = d["start"]
    n = np.diff(st)
    L = np.round((d["z"] + 8.96) / 0.28).astype(int)
    F = list(d["FEAT"])
    N = int(40 / px)
    rows = []
    seen = 0
    reach = np.load(HERE + "/reach.npy")
    mm = np.array([np.hypot(*np.diff(d["pts"][st[i] : st[i + 1]], axis=0).T).sum() for i in range(len(n))])
    tot = {}
    for t in range(16):
        prev = None
        ii = np.flatnonzero(d["tile"] == t)
        for l in np.unique(L[ii]):
            jj = ii[L[ii] == l]
            im = Image.new("1", (N, N))
            dr = ImageDraw.Draw(im)
            lone = []
            for i in jj:
                q = (d["pts"][st[i] : st[i + 1]] + 20) / px
                w = max(1, int(round(np.median(d["w"][st[i] : st[i + 1] - 1]) / px)))
                dr.line([tuple(a) for a in q], fill=1, width=w)
                if prev is not None and l > 39 and F[d["feat"][i]] != "Sparse infill":
                    k = max(2, int(mm[i] / px * 2))
                    u = (
                        np.interp(np.linspace(0, 1, k), np.linspace(0, 1, len(q)), q[:, 0]),
                        np.interp(np.linspace(0, 1, k), np.linspace(0, 1, len(q)), q[:, 1]),
                    )
                    s = prev[np.clip(u[1].astype(int), 0, N - 1), np.clip(u[0].astype(int), 0, N - 1)].mean()
                    sg = 1 if (t // 4 + t % 4) % 2 == 0 else -1
                    mp = q.mean(0) * px - 20
                    X = (mp[0] - sg * mp[1]) * 2**0.5 / 2
                    dX = abs(X - 6.17 * round(X / 6.17))
                    face = dX > reach[min(l - 39, 29)] - 0.7 or max(abs(mp)) > 14.5
                    if face:
                        seen += 1
                    if s < 0.5 and mm[i] > 0.3 and face:
                        rows.append((s, t, l, int(d["tool"][i]), F[d["feat"][i]], mm[i], *(q.mean(0) * px - 20)))
            prev = np.asarray(im)
    r = L > 39
    print(
        "ridge beads",
        int(r.sum()),
        "shorter than 0.5 mm",
        int((r & (mm < 0.5)).sum()),
        "0.5-1 mm",
        int((r & (mm >= 0.5) & (mm < 1)).sum()),
        "by filament under 1 mm",
        [int((r & (mm < 1) & (d["tool"] == k)).sum()) for k in range(3)],
    )
    print(
        "ridge beads on the visible faces with under half their length on the layer below",
        len(rows),
        "of",
        seen,
        "longer than 1.5 mm:",
        sum(q[5] > 1.5 for q in rows),
        "nothing at all below:",
        sum(q[0] < 0.1 for q in rows),
    )
    [print("  ", [round(float(x), 2) if not isinstance(x, str) else x for x in q]) for q in sorted(rows)[:14]]
    from collections import Counter

    print(Counter((q[4], q[3]) for q in rows).most_common(8))
    print("bead length by filament, m", [round(float(mm[d["tool"] == k].sum()) / 1000, 1) for k in range(3)])


if __name__ == "__main__":
    risks()
    pictures(Puzzle())

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from make6 import *
import re, sys, math
from PIL import ImageDraw

PX = 0.08
SZ = int(187 / PX)
CASE = sys.argv[1] if len(sys.argv) > 1 else "final-tiles"


def paths():
    """{layer number: [(x0,y0,x1,y1,filament,is infill,width)]}, measured from the plate centre."""
    out = {}
    x = y = 0.0
    z = 0
    t = 0
    f = ""
    w = 0.42
    fl = False
    for l in open(f"{S}/b7/{CASE}/plate_1.gcode", errors="ignore"):
        if l[0] == ";":
            if l.startswith("; Z_HEIGHT:"):
                z = float(l[11:])
            elif l.startswith("; FEATURE:"):
                f = l[11:].strip()
            elif l.startswith("; LINE_WIDTH:"):
                w = float(l[13:])
            elif l.startswith("; FLUSH_START"):
                fl = True
            elif l.startswith("; FLUSH_END"):
                fl = False
        elif re.match(r"T[012]\s*(;|$)", l):
            t = int(l[1])
        elif l[:3] in ("G0 ", "G1 ", "G2 ", "G3 "):
            m = {a: float(b) for a, b in re.findall(r" ([XYEIJ])(-?[\d.]+)", l)}
            nx, ny = m.get("X", x), m.get("Y", y)
            if m.get("E", 0) > 0 and (nx, ny) != (x, y) and not fl and f not in ("Prime tower", "Custom"):
                P = [(x, y), (nx, ny)]
                if l[1] in "23":
                    cx, cy = x + m.get("I", 0), y + m.get("J", 0)
                    r = math.hypot(x - cx, y - cy)
                    a0, a1 = math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
                    s = (a1 - a0) % (2 * math.pi) if l[1] == "3" else -((a0 - a1) % (2 * math.pi))
                    n = max(2, int(abs(s) * r / 0.3))
                    P = [(cx + r * math.cos(a0 + s * i / n), cy + r * math.sin(a0 + s * i / n)) for i in range(n + 1)]
                for (a, b), (c, d) in zip(P, P[1:]):
                    out.setdefault(round(z / 0.28), []).append(
                        (a, b, c, d, t, 2 if f.startswith("Supp") else int(f == "Sparse infill"), w)
                    )
            x, y = nx, ny
    return out


def layer(a):
    n, segs, OX, OY = a
    D = []
    for k in range(4):  # three filaments, then sparse infill of any color
        im = Image.new("1", (SZ, SZ))
        d = ImageDraw.Draw(im)
        for x0, y0, x1, y1, t, inf, w in segs:
            if (inf == 1) != (k == 3) or (k < 3 and t != k) or inf == 2:
                continue
            d.line(
                [((x0 - OX) / PX, (y0 - OY) / PX), ((x1 - OX) / PX, (y1 - OY) / PX)],
                fill=1,
                width=max(1, round(w / PX)),
            )
        m = np.asarray(im)
        D.append(ndimage.distance_transform_edt(~m) * PX if m.any() else np.full((SZ, SZ), 99.0, np.float32))
    D = np.stack(D)
    laid, G = geo(H)
    L = n - 39
    X0 = (
        np.arange(-laid.count, laid.count + 1)[:, None] * laid.width
        + np.array([-1, 1]) * max(laid.reach[L] - 0.2, 0.02)
    )[..., None]
    Y0 = (np.arange(G[0][0].shape[-1]) + 0.5) * 0.2 - laid.length
    st = 2 * (Q.tile / 2 + Q.lug_radius) + 5
    got = []
    far = []
    inf = []
    for r, c in np.ndindex(4, 4):
        cos, sin = F.vaxes(r, c)
        X = X0 * cos - Y0 * sin + (c - 1.5) * st + 90
        Y = X0 * sin + Y0 * cos + (1.5 - r) * st + 90
        i = np.clip((Y / PX).astype(int), 0, SZ - 1)
        j = np.clip((X / PX).astype(int), 0, SZ - 1)
        q = D[:, i, j]
        got.append(q[:3].argmin(0))
        far.append(q[:3].min(0))
        inf.append(q[3])
    return n, np.stack(got), np.stack(far), np.stack(inf)


if __name__ == "__main__":
    st, full, laid = make()
    assert (np.load(S + "/v6strips.npy") == 2 - full).all()
    T = paths()
    a = np.array([s for s in T[20] if s[5] != 2])
    lo, hi = a[:, [0, 1]].min(0), a[:, [0, 1]].max(0)
    cen = (lo + hi) / 2
    print("layers", min(T), max(T), "plate centre", cen.round(3), "size", (hi - lo).round(2))
    al = np.array([s[:4] for t in T.values() for s in t])
    print("everything printed spans", al.min(0).round(1), al.max(0).round(1))
    with Pool(5, init) as p:
        R = p.map(layer, [(n, T.get(n, []), cen[0] - 90, cen[1] - 90) for n in range(39, 69)], chunksize=1)
    pr, far, inf = [np.stack([q[i] for q in R], -2) for i in (1, 2, 3)]
    ins = np.stack([g[0] for g in geo(H)[1]])
    lab = (2 - pr).astype(np.uint8)
    want = full.reshape(lab.shape)
    ok = lab == want
    print(
        "ridge faces in the planned color",
        ok[ins].mean(),
        "by color bone/grey/choc",
        [round(float(ok[ins & (want == k)].mean()), 4) for k in range(3)],
        "no plastic within 0.4 mm",
        (far[ins] > 0.4).mean(),
        "infill reaches the face",
        (inf[ins] < 0.05).mean(),
        "infill is nearer than any wall",
        (inf < far)[ins].mean(),
    )
    v = view(lab.reshape(4, 4, *lab.shape[1:]))
    w = view(st)
    print(
        "from nozzle paths: sol",
        SF(v[0], SR[6])[0],
        SF(v[0], SR[6])[3],
        "ayeon",
        F_(v[1], REFS[6])[0],
        F_(v[1], REFS[6])[3],
        "| design: sol",
        SF(w[0], SR[6])[0],
        "ayeon",
        F_(w[1], REFS[6])[0],
    )
    print(
        "worst tiles",
        np.round(np.sort([ok[i][ins[i]].mean() for i in range(16)])[:4], 4),
        "worst layers",
        [
            (int(k) + 39, round(float(ok[..., k, :][ins[..., k, :]].mean()), 3))
            for k in np.argsort([ok[..., k, :][ins[..., k, :]].mean() for k in range(30)])[:4]
        ],
    )
    im = Image.new("RGB", (1610, 1610), "white")
    for i, q in enumerate((w[0], w[1], v[0], v[1])):
        im.paste(pic(q), (i % 2 * 810, i // 2 * 810))
    im.save(S + "/q7.png")
    # support inside pin holes
    from core.twist import lugs

    s = 2 * (Q.tile / 2 + Q.lug_radius) + 5
    bad = []
    near = []
    for r, c in np.ndindex(4, 4):
        for sx, sy, l in lugs(r, c):
            x, y = cen[0] + (c - 1.5) * s + sx * Q.tile / 2, cen[1] + (1.5 - r) * s + sy * Q.tile / 2
            hole = (Q.pin + Q.pin_slack if l % 2 else Q.pin - Q.pin_grip) / 2
            z0 = (3 - l) * 8
            for n in range(z0 + 1, z0 + 8):
                q = np.array([a for a in T[n] if math.hypot((a[0] + a[2]) / 2 - x, (a[1] + a[3]) / 2 - y) < hole + 0.1])
                if len(q) and (q[:, 5] == 2).any():
                    bad.append((r, c, l, n))
                if len(q) and (q[:, 5] != 2).any():
                    near.append(float(np.hypot((q[:, 0] + q[:, 2]) / 2 - x, (q[:, 1] + q[:, 3]) / 2 - y).min() - 0.21))
    print(
        "holes with support inside",
        len({b[:3] for b in bad}),
        bad[:6],
        "closest wall to hole axis",
        min(near) if near else "clear",
    )
    b = (inf < 0.05) & np.broadcast_to(ins, inf.shape) if ins.shape == inf.shape else (inf < 0.05)
    print(
        "infill at face by layer",
        {int(k) + 39: int(b[..., k, :].sum()) for k in range(30) if b[..., k, :].sum()},
        "by position along the ridge (distance from tile edge)",
        ins.shape,
        inf.shape,
    )
    e = np.argwhere(b)
    idx = np.arange(ins.shape[-1])
    edge = []
    for x in e[::7]:
        g = np.flatnonzero(ins[tuple(x[:-1])])
        edge.append(min(x[-1] - g[0], g[-1] - x[-1]) * 0.2)
    print("distance to the end of that ridge, mm: share within 1 mm", np.mean(np.array(edge) < 1) if edge else None)
    for w_ in (0.1, 0.2):
        print(
            "infill edge at face deeper than",
            w_,
            (inf[ins] <= 0).mean(),
            "and no wall there",
            ((inf <= 0.05) & (far > w_))[ins].mean(),
        )

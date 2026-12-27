import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from make6 import *
import re
from PIL import ImageDraw

PX = 0.08
SZ = int(187 / PX)


def paths(k):
    """Every extruded move of one part: {layer: [(x0,y0,x1,y1)]} in the 3MF's own millimetres."""
    out = {}
    x = y = e = 0.0
    L = -1
    add = (0, 38, 38)[k]
    for line in open(f"{S}/cura6/s{k + 1}.gcode"):
        if line.startswith(";LAYER:"):
            L = int(line[7:]) + add
        elif line[:2] in ("G0", "G1"):
            d = dict((t[0], float(t[1:])) for t in line.split(";")[0].split()[1:])
            nx, ny = d.get("X", x), d.get("Y", y)
            if "E" in d:
                if d["E"] > e and (nx, ny) != (x, y):
                    out.setdefault(L, []).append((x - 125, y - 125, nx - 125, ny - 125))
                e = d["E"]
            x, y = nx, ny
        elif line.startswith("G92") and "E" in line:
            e = float(re.search(r"E(\S+)", line)[1])
    return out


def layer(a):
    n, segs = a
    D = []
    for s in segs:
        im = Image.new("1", (SZ, SZ))
        d = ImageDraw.Draw(im)
        for x0, y0, x1, y1 in s:
            d.line([(x0 / PX, y0 / PX), (x1 / PX, y1 / PX)], fill=1, width=max(1, round(0.42 / PX)))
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
    got = []
    far = []
    for r, c in np.ndindex(4, 4):
        cos, sin = F.vaxes(r, c)
        X = X0 * cos - Y0 * sin + 5 + c * 46.05 + 19.025
        Y = X0 * sin + Y0 * cos + 5 + (3 - r) * 46.05 + 19.025
        i = np.clip((Y / PX).astype(int), 0, SZ - 1)
        j = np.clip((X / PX).astype(int), 0, SZ - 1)
        q = D[:, i, j]
        got.append(q.argmin(0))
        far.append(q.min(0))
    return n, np.stack(got), np.stack(far)


if __name__ == "__main__":
    st, full, laid = make()
    assert (np.load(S + "/v6strips.npy") == 2 - full).all()
    with Pool(3) as p:
        T = p.map(paths, range(3))
    print(
        "extruded x/y range per part",
        [
            np.round([min(s[0] for q in t.values() for s in q), max(s[0] for q in t.values() for s in q)], 2).tolist()
            for t in T
        ],
        [(min(t), max(t)) for t in T],
    )
    with Pool(7, init) as p:
        R = p.map(layer, [(n, [t.get(n, []) for t in T]) for n in range(39, 69)], chunksize=1)
    pr = np.stack([g for _, g, _ in R], -2)
    far = np.stack([f for *_, f in R], -2)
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
    )
    v = view(lab.reshape(4, 4, *lab.shape[1:]))
    print(
        "from nozzle paths: sol",
        SF(v[0], SR[6])[0],
        SF(v[0], SR[6])[3],
        "ayeon",
        F_(v[1], REFS[6])[0],
        F_(v[1], REFS[6])[3],
    )
    w = view(st)
    im = Image.new("RGB", (1610, 1610), "white")
    for i, q in enumerate((w[0], w[1], v[0], v[1])):
        im.paste(pic(q), (i % 2 * 810, i // 2 * 810))
    im.save(S + "/q6.png")

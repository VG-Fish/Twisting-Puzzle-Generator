"""Bambu Studio G-code -> the extruded beads of every tile, as swept tubes in the tile's own frame (mm, z=0 is the back of the face plate).
Usage: beads.py plate.gcode out.npz [--gap 5]   Each bead's width comes from the extruded volume, its height from the layer."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys, re, math, time, numpy as np

TILE, LUG, BACK = 30.85, 3.6, 4 * 2.24  # tile pitch, lug radius, depth of the hinges under the face plate (make6.Q)
AREA = math.pi * (1.75 / 2) ** 2
SKIP = ("Support", "Support interface", "Support transition", "Prime tower", "Custom", "Brim", "Skirt")
FEAT = [
    "Outer wall",
    "Overhang wall",
    "Inner wall",
    "Top surface",
    "Bottom surface",
    "Bridge",
    "Gap infill",
    "Internal solid infill",
    "Floating vertical shell",
    "Sparse infill",
    "Internal Bridge",
]


def read(path):
    """Paths: list of (feature, tool, z, h, points [n,2], volume per segment [n-1])."""
    x = y = 0.0
    z = 0.0
    h = 0.28
    tool = 0
    feat = "Custom"
    flush = False
    out = []
    P = []
    V = []
    tok = re.compile(r"([XYZEIJ])(-?\d*\.?\d+)")

    def end():
        nonlocal P, V
        if V and feat not in SKIP:
            out.append((feat, tool, layer, h, P, V))
        P, V = [], []

    layer = 0.0
    for l in open(path, errors="ignore"):
        c = l[0]
        if c == ";":
            if l.startswith("; FEATURE:"):
                end()
                feat = l[10:].strip()
            elif l.startswith("; Z_HEIGHT:"):
                end()
                layer = float(l[11:])
            elif l.startswith("; LAYER_HEIGHT:"):
                n = float(l[15:])
                if abs(n - h) > 1e-4:
                    end()
                    h = n
            elif l.startswith("; FLUSH_START"):
                end()
                flush = True
            elif l.startswith("; FLUSH_END"):
                end()
                flush = False
        elif c == "T":
            m = re.match(r"T(\d+)", l)
            if m and int(m[1]) < 16:
                end()
                tool = int(m[1])
        elif c == "G" and l[1] in "0123" and not l[2].isdigit():
            d = {a: float(b) for a, b in tok.findall(l.split(";")[0][2:])}
            nx, ny = d.get("X", x), d.get("Y", y)
            e = d.get("E", 0.0)
            z = d.get("Z", z)
            if e > 0 and (nx, ny) != (x, y) and not flush:
                if not P:
                    P = [(x, y)]
                if l[1] in "01":
                    P.append((nx, ny))
                    V.append((e * AREA, math.hypot(nx - x, ny - y)))
                else:
                    cx, cy = x + d.get("I", 0.0), y + d.get("J", 0.0)
                    r = math.hypot(x - cx, y - cy)
                    a0 = math.atan2(y - cy, x - cx)
                    a1 = math.atan2(ny - cy, nx - cx)
                    w = a1 - a0
                    if l[1] == "3":
                        w = w % (2 * math.pi) or 2 * math.pi
                    else:
                        w = -((-w) % (2 * math.pi) or 2 * math.pi)
                    n = max(2, min(64, math.ceil(abs(w) / 0.35)))
                    L = abs(w) * r
                    for i in range(1, n + 1):
                        a = a0 + w * i / n
                        P.append((cx + r * math.cos(a), cy + r * math.sin(a)) if i < n else (nx, ny))
                        V.append((e * AREA / n, L / n))
            else:
                end()
            x, y = nx, ny
    end()
    return out


def main(src, dst, gap=None):
    t = time.time()
    paths = read(src)
    print(len(paths), "paths", sum(len(p[5]) for p in paths), "segments", round(time.time() - t, 1), "s")
    ow = np.concatenate(
        [np.array(p[4]) for p in paths if p[0] == "Outer wall" and BACK + 0.3 < p[2] < BACK + 1.7]
    )  # the square face plates
    lo, hi = ow.min(0), ow.max(0)
    mid = (lo + hi) / 2
    side = hi - lo
    half = (TILE - 0.4) / 2
    pitch = (2 * (TILE / 2 + LUG) + gap) if gap else round(float((side.mean() + 0.42 - 2 * half) / 3), 2)
    print("tile pitch on the plate", round(pitch, 3), "middle", mid.round(3), "extent", side.round(3))
    npts = np.array([len(p[4]) for p in paths])
    pts = np.concatenate([np.array(p[4], float) for p in paths])
    st = np.concatenate([[0], np.cumsum(npts)])
    z = np.array([p[2] for p in paths])
    h = np.array([p[3] for p in paths])
    tool = np.array([p[1] for p in paths])
    feat = np.array([FEAT.index(p[0]) if p[0] in FEAT else 99 for p in paths])
    first = pts[st[:-1]]
    ctr = np.stack([np.add.reduceat(pts[:, i], st[:-1]) / npts for i in (0, 1)], 1)
    col = np.round((ctr[:, 0] - mid[0]) / pitch + 1.5).astype(int)
    row = np.round(1.5 - (ctr[:, 1] - mid[1]) / pitch).astype(int)
    ok = (col >= 0) & (col < 4) & (row >= 0) & (row < 4)
    org = np.stack([mid[0] + (col - 1.5) * pitch, mid[1] + (1.5 - row) * pitch], 1)
    ok &= (np.abs(ctr - org) < TILE / 2 + LUG + 0.5).all(1)
    print("paths off the tiles (dropped):", int((~ok).sum()))
    vol = np.zeros((len(pts), 2))  # per segment, stored at its first point
    segs = np.concatenate([np.array(p[5]) for p in paths])
    isseg = np.ones(len(pts), bool)
    isseg[st[1:] - 1] = False
    vol[isseg] = segs
    pid = np.repeat(np.arange(len(paths)), npts)
    H = h[pid]
    wseg = np.where(vol[:, 1] > 0, vol[:, 0] / np.maximum(vol[:, 1], 1e-6) / H + H * (1 - math.pi / 4), 0)
    loc = pts - org[pid]
    np.savez(
        dst,
        pts=loc.astype(np.float32),
        start=st,
        w=wseg.clip(0, 1.6).astype(np.float32),
        z=(z - BACK).astype(np.float32),
        h=h.astype(np.float32),
        tool=tool.astype(np.uint8),
        feat=feat.astype(np.uint8),
        tile=np.where(ok, row * 4 + col, -1),
        FEAT=np.array(FEAT),
        src=src,
    )
    for f in np.unique(feat):
        m = feat == f
        print(
            FEAT[f] if f < 99 else "other",
            int(m.sum()),
            "paths",
            int((npts - 1)[m].sum()),
            "segments",
            "median width",
            round(float(np.median(wseg[isseg & m[pid]])), 3),
        )
    print("saved", dst, round(time.time() - t, 1), "s")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[4]) if len(sys.argv) > 4 else None)

"""Parse G-code to segments: array of x0,y0,x1,y1,z,w,feature id,tool,e,layer"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from workdir import WORK

import re, numpy as np, sys


def load(path):
    x = y = 0
    z = 0
    w = 0.42
    f = "?"
    tool = 0
    F = {}
    S = []
    fl = False
    h = 0.28
    layer = -1
    rel = True
    speed = 0
    T = []
    for l in open(path, errors="ignore"):
        if l[0] == ";":
            if l.startswith("; FEATURE:"):
                f = l[11:].strip()
            elif l.startswith("; LINE_WIDTH:"):
                w = float(l[13:])
            elif l.startswith("; LAYER_HEIGHT:"):
                h = float(l[15:])
            elif l.startswith("; Z_HEIGHT:"):
                layer += 1
                pz = float(l[11:])
            elif l.startswith("; FLUSH_START"):
                fl = True
            elif l.startswith("; FLUSH_END"):
                fl = False
            continue
        if l[:3] in ("G1 ", "G2 ", "G3 "):
            g = l[:2]
            d = {}
            for t in l.split(";")[0].split()[1:]:
                if t[0] in "XYZEFIJ":
                    try:
                        d[t[0]] = float(t[1:])
                    except ValueError:
                        pass
            nx, ny = d.get("X", x), d.get("Y", y)
            z = d.get("Z", z)
            speed = d.get("F", speed)
            e = d.get("E", 0)
            if e > 0 and (nx != x or ny != y or "I" in d) and not fl and layer >= 0:
                k = F.setdefault(f, len(F))
                if g == "G1":
                    S.append((x, y, nx, ny, pz, w, k, tool, e, h, speed))
                else:
                    cx, cy = x + d.get("I", 0), y + d.get("J", 0)
                    r = np.hypot(x - cx, y - cy)
                    a0 = np.arctan2(y - cy, x - cx)
                    a1 = np.arctan2(ny - cy, nx - cx)
                    if g == "G2":
                        while a1 >= a0 - 1e-9:
                            a1 -= 2 * np.pi
                    else:
                        while a1 <= a0 + 1e-9:
                            a1 += 2 * np.pi
                    n = max(2, int(abs(a1 - a0) * r / 0.15))
                    A = np.linspace(a0, a1, n + 1)
                    X = cx + r * np.cos(A)
                    Y = cy + r * np.sin(A)
                    for i in range(n):
                        S.append((X[i], Y[i], X[i + 1], Y[i + 1], pz, w, k, tool, e / n, h, speed))
            x, y = nx, ny
        elif re.match(r"T\d+\s*(;.*)?$", l):
            t = int(re.match(r"T(\d+)", l)[1])
            tool = t if t < 3 else tool
    return np.array(S, np.float64), F


if __name__ == "__main__":
    import pickle

    Path(WORK, "audit").mkdir(exist_ok=True)
    for c in sys.argv[1:]:
        S, F = load(f"{WORK}/b7/{c}/plate_1.gcode")
        np.save(f"{WORK}/audit/{c}.npy", S.astype(np.float32))
        pickle.dump(F, open(f"{WORK}/audit/{c}.pkl", "wb"))
        print(c, len(S), F)

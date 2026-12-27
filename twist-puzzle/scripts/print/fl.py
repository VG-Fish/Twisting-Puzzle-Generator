import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import WORK

import re, sys, numpy as np

A = np.pi * 0.875**2
for n in sys.argv[1:]:
    z = 0
    t = 0
    fl = False
    feat = ""
    R = {}
    P = {}
    SI = {}
    seq = {}
    for l in open(f"{WORK}/b7/{n}/plate_1.gcode", errors="ignore"):
        if l.startswith("; Z_HEIGHT:"):
            z = float(l[11:])
        elif l.startswith("; FEATURE:"):
            feat = l[11:].strip()
        elif l.startswith("; FLUSH_START"):
            fl = True
        elif l.startswith("; FLUSH_END"):
            fl = False
        elif re.match(r"T[012]\s*(;|$)", l):
            k = int(l[1])
            if k != t:
                seq.setdefault(round(z, 2), []).append(f"{t}{k}")
            t = k
        elif l[:2] in ("G1", "G2", "G3"):
            m = re.search(r" E(-?[\d.]+)", l)
            if m:
                e = float(m[1]) * A
                q = round(z, 2)
                if fl:
                    R.setdefault(q, {})
                    R[q][seq.get(q, ["--"])[-1]] = R[q].get(seq.get(q, ["--"])[-1], 0) + e
                elif feat == "Prime tower":
                    P[q] = P.get(q, 0) + e
                elif feat == "Sparse infill":
                    SI.setdefault(q, [0, 0, 0])[t] += e
    print(n)
    for q in sorted(set(R) | set(P)):
        print(
            q,
            "flush",
            {a: round(b) for a, b in R.get(q, {}).items()},
            "tower",
            round(P.get(q, 0)),
            "sparse",
            [round(x) for x in SI.get(q, [0, 0, 0])],
        )

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from workdir import WORK

import re, sys, numpy as np

S = WORK + "/"
M = [[0, 363, 505], [167, 0, 365], [167, 167, 0]]
A = np.pi * (1.75 / 2) ** 2


def run(path):
    t = None
    z = 0
    feat = "?"
    fl = False
    ev = []
    cur = None
    pend = None
    w = 0.42
    abs_e = False
    for n, l in enumerate(open(path, errors="ignore")):
        if l[0] == ";":
            if l.startswith("; FEATURE:"):
                feat = l[11:].strip()
            elif l.startswith("; Z_HEIGHT:"):
                z = float(l[11:])
            elif l.startswith("; FLUSH_START"):
                fl = True
            elif l.startswith("; FLUSH_END"):
                fl = False
            continue
        m = re.match(r"T(\d+)\s*(;.*)?$", l)
        if m:
            k = int(m[1])
            if k < 3 and k != t:
                if t is not None:
                    cur = dict(line=n, z=z, a=t, b=k, seq=[])
                    ev.append(cur)
                t = k
            continue
        if l[:3] in ("G1 ", "G2 ", "G3 ") and cur is not None:
            e = re.search(r" E(-?[\d.]+)", l)
            if not e:
                continue
            e = float(e[1]) * A
            k = "chute" if fl else (feat if (" X" in l or " Y" in l) else "retract")
            s = cur["seq"]
            if s and s[-1][0] == k:
                s[-1][1] += e
            else:
                s.append([k, e, n])
    return ev


if __name__ == "__main__":
    ev = run(S + "b7/" + sys.argv[1] + "/plate_1.gcode")
    print("changes", len(ev))
    N = "cgw"
    VIS = {
        "Outer wall",
        "Overhang wall",
        "Top surface",
        "Gap infill",
        "Inner wall",
        "Bridge",
        "Internal solid infill",
        "Floating vertical shell",
        "Bottom surface",
    }
    tot = 0
    bad = 0
    inlay = []
    for e in ev:
        acc = {"chute": 0, "Prime tower": 0, "Sparse infill": 0, "other": 0}
        first = None
        before = 0
        firstin = None
        for k, v, n in e["seq"]:
            if k == "retract":
                before += v
                continue
            if k == "Outer wall" or k == "Overhang wall" or k == "Top surface":
                first = (k, round(before))
                break
            if k == "Inner wall" and firstin is None:
                firstin = round(before)
            acc[k if k in acc else "other"] += v
            before += v
        need = M[e["a"]][e["b"]]
        short = need - (first[1] if first else 0)
        if acc["Sparse infill"] > 1:
            inlay.append(e["z"])
        tot += acc["Sparse infill"]
        bad += short > 0
        print(
            "z%6.2f %s>%s need %d | chute %4d tower %3d infill %3d other %3d | before first visible %s first inner wall at %s %s"
            % (
                e["z"],
                N[e["a"]],
                N[e["b"]],
                need,
                acc["chute"],
                acc["Prime tower"],
                acc["Sparse infill"],
                acc["other"],
                first,
                firstin,
                "SHORT %d" % short if short > 0 else "",
            )
        )
    print("short", bad, "purge infill mm3", round(tot), "layers with infill purge", sorted(set(inlay)))

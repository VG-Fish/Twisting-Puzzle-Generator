import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import make7, sys
from make7 import *
import pickle

C2 = {**CORE, "top_shell_layers": sys.argv[2], "top_shell_thickness": "0"}
if len(sys.argv) > 3:
    C2["ensure_vertical_shell_thickness"] = sys.argv[3]
b = pickle.load(open(W / f"body{GRAY}-{WHITE}.pkl", "rb"))
f = W / f"{sys.argv[1]}.3mf"
project(f, b, config(TOWER, PROC), [(10.64, 11.2, C2), (11.2, 20, CORE)], block=blockers())
rc, d = slice_(f, sys.argv[1])
U, ch = usage(d)
print(
    sys.argv[1:],
    rc,
    ch,
    round(sum(map(sum, U.values())), 1),
    "flush",
    round(sum(U["flush"]), 2),
    re.search(r"total estimated time: (.*)", (d / "plate_1.gcode").read_text(errors="ignore")[:2500])[1],
)

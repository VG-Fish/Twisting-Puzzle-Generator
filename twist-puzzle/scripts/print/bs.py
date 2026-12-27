import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys
from make7 import *
import pickle

n = sys.argv[1]
C2 = RANGE[-2][2]
V = {
    "d15": [(8.4, 10.64, {"sparse_infill_density": "15%", "sparse_infill_pattern": "grid"})],
    "d20": [(9.24, 10.64, {"sparse_infill_density": "20%", "sparse_infill_pattern": "grid"})],
    "none": [],
    "d25": [(9.52, 10.64, {"sparse_infill_density": "25%", "sparse_infill_pattern": "gyroid"})],
}[n]
sys.argv[1] = "b-" + n
b = pickle.load(open(W / f"body{GRAY}-{WHITE}.pkl", "rb"))
f = W / f"{sys.argv[1]}.3mf"
project(f, b, config(TOWER, PROC), V + [(10.64, 11.2, C2), (11.2, 20, CORE)], block=blockers())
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

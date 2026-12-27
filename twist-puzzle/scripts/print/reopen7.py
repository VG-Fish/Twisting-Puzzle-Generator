import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from b7 import *

n, f = sys.argv[1:3]
rc, d = slice_(f, "re-" + n)
U, ch = usage(d)
h = (d / "plate_1.gcode").read_text(errors="ignore")[:2500]
print(
    "reopened",
    n,
    rc,
    re.search(r"total estimated time: (.*)", h)[1],
    re.search(r"weight \[g\] : (.*)", h)[1],
    "changes",
    ch,
    {
        k: round(sum(U.get(k, [0])), 2)
        for k in ("flush", "Prime tower", "Support", "Support interface", "Support transition")
    },
    [l for l in (d / "log").read_text().split("\n") if "[error]" in l][:3],
)

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys, time, threading
from core.params import Puzzle
from core.jigsaw import clearance_design

p = Puzzle(ridge_width=10, ridge_tip=0.8)
threading.Thread(target=clearance_design, args=(p, 1), daemon=True).start()
gaps = []
t = time.perf_counter()
end = t + 20
while t < end:
    time.sleep(0.005)
    n = time.perf_counter()
    gaps.append(n - t)
    t = n
gaps.sort()
print(
    "ticks",
    len(gaps),
    "median ms",
    round(gaps[len(gaps) // 2] * 1e3, 1),
    "p99",
    round(gaps[int(len(gaps) * 0.99)] * 1e3, 1),
    "max",
    round(gaps[-1] * 1e3, 1),
)

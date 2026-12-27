import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import time, itertools
from io import BytesIO
from PIL import Image
import numpy as np
from core import project, filament as f
from core.filament import COMMON
from server.release import USUAL

p = USUAL.puzzle
A, B = [Image.open(BytesIO(x)).convert("RGB").resize((256, 256), Image.Resampling.LANCZOS) for x in project.example()]
codes = [c for _, c in COMMON[:6]]
acc = {}


def wrap(n):
    g = getattr(f, n)

    def h(*a, **k):
        t = time.perf_counter()
        try:
            return g(*a, **k)
        finally:
            acc[n] = acc.get(n, 0) + time.perf_counter() - t

    setattr(f, n, h)


for n in ("_seen", "_clean_runs", "_beyond", "vaxes", "lab", "nearest", "strips", "_pixel"):
    wrap(n)
import concurrent.futures as cf


class One:
    def __init__(s, n):
        pass

    def __enter__(s):
        return s

    def __exit__(s, *a):
        pass

    map = staticmethod(map)


print("threads", f.THREADS)
t = time.time()
d = f.reduce_ridged(A, B, p, 4, codes[:4], 0.4, 0.2, layer_height=0.2, on_printer=True)
print("threaded", time.time() - t)
acc.clear()
f.ThreadPoolExecutor = One
t = time.time()
d = f.reduce_ridged(A, B, p, 4, codes[:4], 0.4, 0.2, layer_height=0.2, on_printer=True)
print("one thread", time.time() - t)
print({k: round(v, 3) for k, v in acc.items()}, d.strips.shape)

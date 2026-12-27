import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys

sys.dont_write_bytecode = True
import numpy as np
from dataclasses import replace
from itertools import combinations
from multiprocessing import Pool
from server.release import USUAL
from core.tiles import build_tile, build_pin, hinges, place_tile, place_pin

Q5 = replace(
    USUAL.puzzle,
    tile=30.85,
    ridge_width=30.85 / 5,
    plate=2.0,
    layer=2.2,
    lug_radius=3.6,
    pin=3.38,
    head=4.38,
    head_height=0.6,
)
Q6 = replace(Q5, plate=1.96, layer=2.24, layer_gap=0.28, head_height=0.56)


def one(a):
    n, deg = a
    p = (Q5, Q6)[n]
    T = {k: place_tile(build_tile(*k, p, "v"), *k, deg, p) for k in np.ndindex(4, 4)}
    pin = build_pin(p)
    near = [(i, j) for i, j in combinations(T, 2) if max(abs(i[0] - j[0]), abs(i[1] - j[1])) <= 1]
    side = [(i, j) for i, j in near if abs(i[0] - j[0]) + abs(i[1] - j[1]) == 1]
    return (
        n,
        deg,
        max((T[i] ^ T[j]).volume() for i, j in near),
        max((place_pin(pin, h, deg, p) ^ T[h.loose]).volume() for h in hinges(p)),
        min(T[i].min_gap(T[j], 2) for i, j in side),
    )


if __name__ == "__main__":
    with Pool(6) as pool:
        R = pool.map(one, [(n, d) for n in (0, 1) for d in range(0, 91, 5)], chunksize=1)
    for n in (0, 1):
        q = [r for r in R if r[0] == n]
        print(
            ("v5", "v6")[n],
            "tiles overlap",
            max(r[2] for r in q),
            "pin in loose lug",
            max(r[3] for r in q),
            "smallest gap",
            round(min(r[4] for r in q), 3),
        )

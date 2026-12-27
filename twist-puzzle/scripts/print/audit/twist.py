"""Collision during the twist with every tile's lugs/pins grown. Grow = min_gap between neighbours minus 2*g; check min gap directly."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import sys

sys.dont_write_bytecode = True
import numpy as np
from dataclasses import replace
from itertools import combinations
from multiprocessing import Pool
from server.release import USUAL
from core.tiles import *

Q = replace(
    USUAL.puzzle,
    tile=30.85,
    ridge_width=30.85 / 5,
    plate=1.96,
    layer=2.24,
    lug_radius=3.6,
    pin=3.38,
    head=4.38,
    layer_gap=0.28,
    head_height=0.56,
)


def one(deg):
    ZC = 2.24
    out = {}
    T = {k: place_tile(build_tile(*k, Q, "v"), *k, deg, Q) for k in np.ndindex(4, 4)}
    ks = [(i, j) for i, j in combinations(T, 2) if max(abs(i[0] - j[0]), abs(i[1] - j[1])) <= 1]
    allg = min(T[i].min_gap(T[j], 2) for i, j in ks)
    # ridge zone only, and lateral gaps only: thin slices so that axial gaps don't count
    r = {k: t.split_by_plane([0, 0, 1], 0.02)[0] for k, t in T.items()}
    rg = min(r[i].min_gap(r[j], 3) for i, j in ks)
    lat = 9
    for z in np.arange(-8.96 + 0.56, 0, 0.56):
        z += 0.0
        s = {k: Manifold.extrude(t.slice(float(z)), 1) for k, t in T.items()}
        lat = min(
            lat, min((s[i].min_gap(s[j], 3) for i, j in ks if not s[i].is_empty() and not s[j].is_empty()), default=9)
        )
    return deg, allg, rg, lat


if __name__ == "__main__":
    with Pool(2) as p:
        for x in p.imap(one, [0, 0.5, 1, 2, 4, 7, 10, 15, 20, 30, 45, 60, 75, 83, 88, 89, 89.5, 90]):
            print("deg %g  gap any %.3f  ridge/plate zone %.3f  hinge zone sideways %.3f" % x, flush=True)

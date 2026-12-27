"""Beads -> triangle meshes: every bead a tube with a flattened, round-sided section; one mesh per tile and filament."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import numpy as np
from beads import TILE

# half section (across in units of half width beyond the round side, up in units of h): a flat top and bottom with round sides
ANG = np.deg2rad([90, 50, 15, -15, -50, -90])
RING = np.concatenate(
    [np.stack([np.ones(6), np.cos(ANG), np.sin(ANG)], 1), np.stack([-np.ones(6), -np.cos(ANG), -np.sin(ANG)], 1)[::-1]]
)  # sign, cos, sin


def sweep(d, sel, seed=0, seam=0.10, wob=0.03, zwob=0.012):
    """Vertices, faces, and per-vertex (path, feature) for the chosen paths."""
    rng = np.random.default_rng(seed)
    st = d["start"]
    n = np.diff(st)
    ids = np.flatnonzero(sel)
    n = n[ids]
    idx = np.concatenate([np.arange(st[i], st[i + 1]) for i in ids])
    P = d["pts"][idx].astype(float)
    W = d["w"][idx].astype(float)
    s0 = np.concatenate([[0], np.cumsum(n)])
    path = np.repeat(np.arange(len(n)), n)
    N = len(P)
    first = np.zeros(N, bool)
    first[s0[:-1]] = 1
    last = np.zeros(N, bool)
    last[s0[1:] - 1] = 1
    D = np.zeros((N, 2))
    D[:-1] = P[1:] - P[:-1]
    D[last] = 0
    L = np.hypot(*D.T)
    T = D / np.maximum(L, 1e-9)[:, None]
    prev = np.roll(T, 1, 0)
    wprev = np.roll(W, 1)
    closed = np.hypot(*(P[s0[:-1]] - P[s0[1:] - 1]).T) < 0.35
    a = np.where(first[:, None], T, prev)
    b = np.where(last[:, None], prev, T)
    wa = np.where(first, W, wprev)
    wb = np.where(last, wprev, W)
    t = a + b
    m = np.hypot(*t.T)
    t = np.where(m[:, None] > 0.15, t / np.maximum(m, 1e-9)[:, None], b)
    nrm = np.stack([-t[:, 1], t[:, 0]], 1)
    mit = 1 / np.clip((t * b).sum(1), 0.62, 1)
    w = (wa + wb) / 2
    run = np.concatenate([[0], np.cumsum(L)[:-1]])
    ph = rng.uniform(0, 7, len(n))[path]
    w = w * (
        1 + wob * (0.6 * np.sin(run * 2.1 + ph) + 0.4 * np.sin(run * 5.7 + 2 * ph))
    )  # assumed: slight flow variation
    outer = np.isin(d["feat"][ids], (0, 1))
    bulge = (first | last) & (closed & outer)[path]
    w = w * np.where(bulge, 1 + seam, 1)  # assumed size; the place is the real loop start
    h = d["h"][ids][path]
    z = d["z"][ids][path] - h / 2 + rng.normal(0, zwob, len(n))[path] * 0.5
    # rounded ends: one more, narrower ring beyond each end
    o = np.argsort(np.concatenate([np.arange(N) * 3 + 1, s0[:-1] * 3, (s0[1:] - 1) * 3 + 2]), kind="stable")
    src = np.concatenate([np.arange(N), s0[:-1], s0[1:] - 1])[o]
    kind = np.concatenate([np.zeros(N), -np.ones(len(n)), np.ones(len(n))])[o]
    w = w[src]
    h = h[src]
    z = z[src]
    q = P[src] + t[src] * (kind * w * 0.32)[:, None]
    sc = np.where(kind != 0, 0.55, 1)
    hw = w / 2 * sc * mit[src]
    rr = (
        np.minimum(h * 0.33, w / 2 * 0.98) * sc
    )  # assumed: sides squash flatter than a half circle, so grooves are shallower
    M = len(src)
    K = len(RING)
    off = RING[:, 0] * (np.maximum(hw - rr, 0)[:, None]) + RING[:, 1] * rr[:, None]
    up = RING[:, 2] * (h / 2 * np.where(kind != 0, 0.8, 1))[:, None]
    V = np.concatenate([q[:, None] + nrm[src][:, None] * off[..., None], (z[:, None] + up)[..., None]], 2).reshape(
        -1, 3
    )
    path2 = path[src]
    same = np.flatnonzero(path2[1:] == path2[:-1])
    k = np.arange(K)
    k2 = (k + 1) % K
    A = same[:, None] * K
    B = A + K
    F = np.concatenate(
        [np.stack([A + k, A + k2, B + k2], -1).reshape(-1, 3), np.stack([A + k, B + k2, B + k], -1).reshape(-1, 3)]
    )
    e0 = np.flatnonzero(np.r_[True, path2[1:] != path2[:-1]])
    e1 = np.flatnonzero(np.r_[path2[1:] != path2[:-1], True])
    fan = np.stack([np.zeros(K - 2, int), np.arange(2, K), np.arange(1, K - 1)], 1)
    F = np.concatenate(
        [
            F,
            (e0[:, None, None] * K + fan[None]).reshape(-1, 3),
            (e1[:, None, None] * K + fan[None][..., ::-1]).reshape(-1, 3),
        ]
    )
    return V.astype(np.float32), F.astype(np.uint32), np.repeat(ids[path2], K)


def place(V, r, c, deg):
    """core.twist.pose for the 4x4 puzzle."""
    a = np.deg2rad(deg)
    g = TILE * (np.cos(a) + np.sin(a))
    s = 1 if (r + c) % 2 == 0 else -1
    th = s * a
    R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]], np.float32)
    o = V.copy()
    o[:, :2] = V[:, :2] @ R.T + np.array([(c - 1.5) * g, (1.5 - r) * g], np.float32)
    return o

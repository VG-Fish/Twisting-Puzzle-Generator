import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import importlib, traceback, numpy as np, numba
from numba import njit, prange

print("numba", numba.__version__, "numpy", np.__version__)


@njit
def total(a):
    s = 0.0
    for x in a:
        s += x * x
    return s


@njit(parallel=True)
def ptotal(a):
    s = 0.0
    for i in prange(a.size):
        s += a[i] * a[i]
    return s


a = np.random.default_rng(0).random(1_000_000)
assert np.isclose(total(a), (a * a).sum()) and np.isclose(ptotal(a), (a * a).sum())
A = np.random.default_rng(1).random((20, 20))
assert np.allclose(njit(lambda m: np.linalg.inv(m))(A), np.linalg.inv(A))
print("jit, parallel, linalg OK")
bad = 0
for m in "pandas pandas_ta scipy.optimize scipy.spatial scipy.stats sklearn.ensemble matplotlib.pyplot PIL.Image torch torchvision onnxruntime fastembed qdrant_client trimesh manifold3d networkx".split():
    try:
        importlib.import_module(m)
        print("ok  ", m)
    except Exception as e:
        bad += 1
        print("FAIL", m, type(e).__name__, e)
import pandas as pd, pandas_ta as ta, torch
from scipy.spatial import cKDTree
from sklearn.ensemble import RandomForestClassifier

print("pandas_ta rsi", round(float(ta.rsi(pd.Series(a[:500]).cumsum()).iloc[-1]), 3))
print(
    "torch",
    torch.from_numpy(a[:3]).numpy().shape,
    "kdtree",
    cKDTree(A).query(A[0])[1],
    "sklearn",
    RandomForestClassifier(5).fit(A, A[:, 0] > 0.5).score(A, A[:, 0] > 0.5),
)
print("failures", bad)

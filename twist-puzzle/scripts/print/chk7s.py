import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from b7 import *
import pickle
from core.tiles import build_tile

B = pickle.load(open(W / "body1.3-1.75.pkl", "rb"))
O = pickle.load(open(W / "body99.pkl", "rb"))
M = [
    [
        Manifold(__import__("manifold3d").Mesh(np.asarray(x.vertices, np.float32), np.asarray(x.faces, np.uint32)))
        for x in b
    ]
    for b in (B, O)
]
print(
    "closed",
    [(m.is_watertight, m.is_volume) for m in B],
    "overlaps",
    [round((M[0][i] ^ M[0][j]).volume(), 4) for i, j in ((0, 1), (0, 2), (1, 2))],
)
new, old = [Manifold.batch_boolean(m, OpType.Add) for m in M]
print(
    "volume",
    new.volume(),
    old.volume(),
    "design",
    sum(build_tile(r, c, Q, "v").volume() for r, c in np.ndindex(4, 4)),
    "outside differs from v6 by mm3",
    (new - old).volume(),
    (old - new).volume(),
    "size",
    new.bounding_box(),
)

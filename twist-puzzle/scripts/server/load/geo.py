import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import sys
from prof2 import *
from export import release_models as rm
from collections import Counter
import trimesh, numpy as np

for kind in ("loose", "preview", "bases"):
    s = trimesh.load_scene(
        BytesIO(rm.model(kind, config, seed, rm.jpeg(a), rm.jpeg(b))), file_type="glb", process=False
    )
    v, f = Counter(), Counter()
    u = Counter()
    for n, m in s.geometry.items():
        k = n.split("_", 3)[-1]
        v[k] += len(m.vertices)
        f[k] += len(m.faces)
        u[k] += len(np.unique(m.vertices.round(5), axis=0))
    print(kind, {k: (v[k], u[k], f[k]) for k in v})

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import ROOT

import trimesh, numpy as np

for f in (
    "v4/twisting-squares-multicolor/tiles-3.3mf",
    "v4/twisting-squares-multicolor/tiles-1.3mf",
    "v5/twisting-squares-multicolor/tiles-1.3mf",
):
    for proc in (False, True):
        for n, g in trimesh.load(str(ROOT.parent) + "/print-files/" + f, process=proc).geometry.items():
            if proc:
                g.merge_vertices()
            e = np.sort(g.edges, 1)
            u, c = np.unique(e, axis=0, return_counts=True)
            bad = c != 2
            print(
                f[:2],
                f[-11:],
                "merged" if proc else "as saved",
                n,
                g.is_watertight,
                dict(zip(*np.unique(c, return_counts=True))),
                "where",
                g.vertices[u[bad][:4]].round(4).tolist() if bad.any() else "",
                "lengths",
                np.linalg.norm(np.diff(g.vertices[u[bad]], axis=1), axis=2).ravel()[:8].round(5),
            )

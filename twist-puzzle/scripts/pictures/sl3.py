import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys
from solfin import *


def j(a):
    return view(laysol(BEFORE if a is None else sparts(*a)), which=(0,))[0]


if __name__ == "__main__":
    J = [None, (4, 3, 0.45, "fig"), (4, 3, 0.45, "all"), (4, 3, 0.45, "fig", 3, 2)]
    with Pool(4, init) as p:
        V = p.map(j, J, chunksize=1)
    im = Image.new("RGB", (1840, 1840), "#f0f")
    for i, v in enumerate(V):
        im.paste(pic(v).crop((70, 330, 660, 800)).resize((915, 729), 0), (i % 2 * 925, i // 2 * 739))
    im.crop((0, 0, 1840, 1470)).save(S + "/q4.png")

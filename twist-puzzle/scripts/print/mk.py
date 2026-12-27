import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import b7, pickle, sys
from b7 import *

g, w = map(float, sys.argv[1:3])
_s = b7.skin_strips
b7.skin_strips = lambda st, laid, L, k, skin: _s(st, laid, L, k, skin[k])
st, full, laid = make()
B = plate_solids((2 - full).astype(np.uint8), laid, {1: g, 2: w})
pickle.dump(B, open(W / f"body{g}-{w}.pkl", "wb"))
print(g, w, [m.is_watertight for m in B], [round(m.volume * d / 1000, 1) for m, d in zip(B, (1.22, 1.24, 1.24))])

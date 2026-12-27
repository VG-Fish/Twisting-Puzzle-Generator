import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys
from ink import *
import time

t = time.time()
b, mid, _ = ridge(1.5)
print("ridge percentiles", np.percentile(b[mid], [10, 25, 50, 75, 90, 97]))
for s in (1, 1.5, 2):
    b, m, _ = ridge(s)
    print(s, [int((m & (b > k)).sum()) for k in (1, 2, 3, 5, 8, 12, 16)])
c = [
    ("now .4", fill(0)),
    ("fill3", fill(3)),
    ("8/3", ayeon()),
    ("12/4", ayeon(high=12, low=4)),
    ("8/3 sp1.2", ayeon(space=1.2)),
    ("5/2 sp1.2", ayeon(high=5, low=2, space=1.2)),
]
o = Image.new("RGB", (2400, 1600))
for i, (n, x) in enumerate(c):
    o.paste(pic(x), (i % 3 * 800, i // 3 * 800))
o.save(S + "/k1.png")
print(time.time() - t)

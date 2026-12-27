import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys
from solfin import *

v = np.asarray(Image.open(S + "/page4/img/sol-fig.webp").convert("RGB"))
v = np.abs(v.astype(int) - PAL[2]).sum(-1) < 20
near = ndimage.distance_transform_edt(~v) * MM <= 0.35
busy = ndimage.uniform_filter(v.astype(np.float32), int(2.4 / MM) | 1) >= 0.6
m = (SR[6] > 0) & (SREG == 0)
lost = m & ~(near & ~busy)
print(
    "lost",
    lost.sum() / m.sum(),
    "because of solid dark next to it",
    (lost & busy).sum() / lost.sum(),
    "no brown",
    (lost & ~near).sum() / lost.sum(),
)
R = json.load(open(S + "/sol1.json"))
print(max(r[1]["2/6"][0] for r in R), len(R) - 1)

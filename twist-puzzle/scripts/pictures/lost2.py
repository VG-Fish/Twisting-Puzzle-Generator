import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys
from solfin import *

near, busy = {}, {}
for k in ("off", "fig", "all"):
    v = np.asarray(Image.open(f"{S}/page4/img/sol-{k}.webp").convert("RGB")).astype(int)
    v = np.abs(v - PAL[2]).sum(-1) < 20
    near[k] = ndimage.distance_transform_edt(~v) * MM <= 0.35
    busy[k] = ndimage.uniform_filter(v.astype(np.float32), int(2.4 / MM) | 1) >= 0.6
free = ~(busy["off"] | busy["fig"] | busy["all"])
m = (SR[6] > 0) & free
d = json.load(open(S + "/page4.json"))
print("share of face lines away from hair", (m & (SREG == 0)).sum() / ((SR[6] > 0) & (SREG == 0)).sum())
for k in near:
    d["R"][k]["free"] = [float(near[k][m & (SREG == q)].mean()) for q in range(3)]
    print(k, d["R"][k]["free"])
json.dump(d, open(S + "/page4.json", "w"))

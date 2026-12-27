import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys
from sim import *
import time

o = Image.new("RGB", (2400, 1600))
r = PAL.astype(np.uint8)[np.where(REF > 0, 2, 0)]
r[(REF > 0) & (REG == 0)] = (220, 40, 40)
r[(REF > 0) & (REG == 1)] = (40, 90, 220)
o.paste(Image.fromarray(r), (0, 0))
print("ref parts", len(np.unique(REF)) - 1)
t = time.time()
n = now()
r0, st, v = run(n)
print(r0, time.time() - t)
o.paste(pic(v), (800, 0))
seq = json.load(open(S + "/final2.json"))
print([(x["name"], x["pieces"], x["err"]) for x in seq if x["name"] == "smart-0.4-0.28-top"])
for i, kw in enumerate(
    [dict(), dict(width=0.8, space=1.2), dict(width=0.4, space=1.2), dict(high=5, low=2, space=1.6, width=0.8)]
):
    t = time.time()
    r, st, v = run(ayeon(**kw))
    print(kw, r, round(time.time() - t, 2))
    o.paste(pic(v), ((i + 2) % 3 * 800, (i + 2) // 3 * 800))
o.save(S + "/k2.png")

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import WORK

import json, os, re

S = WORK + "/"
R = [
    r
    for r in json.load(open(S + "final.json"))
    if not (r["T"] in (0.35, 0.25) and (r["h"] != 0.2 or r["pat"] != "all"))
] + json.load(open(S + "final2.json"))
R.sort(key=lambda r: (r["rule"] != "smart", r["h"], ["all", "top", "q", "h"].index(r["pat"]), r["T"]))
for r in R:
    for k in ("err", "kept", "ssim"):
        r[k] = [round(x, 4) for x in r[k]]
    del r["shares"], r["soft"], r["tiny"], r["least"], r["ssim"]
open(S + "page2/index.html", "w").write(
    open(Path(__file__).with_name("page2.html")).read().replace("/*DATA*/", json.dumps(R, separators=(",", ":")))
)
use = [r["name"] for r in R if (r["h"] == 0.2 and r["pat"] == "all" and r["rule"] == "smart")] + [
    "size-1-0.2-all",
    "smart-0.4-0.28-top",
    "smart-0.4-0.28-h",
]
want = {f"{n}-{v}.webp" for n in use for v in "ab"}
d = S + "page2/img/"
print("missing", [w for w in want if not os.path.exists(d + w)])
os.makedirs(S + "page2/unused", exist_ok=True)
for f in os.listdir(d):
    if f not in want:
        os.rename(d + f, S + "page2/unused/" + f)
print(len(want), len(R), sum(os.path.getsize(d + f) for f in os.listdir(d)) // 1024, "KB")
json.dump(sorted(want), open(S + "files2.json", "w"))

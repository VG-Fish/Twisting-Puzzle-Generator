import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import WORK

import json, sys

from core import filament as F

J = json.load(open(WORK + "/sweep.json"))
V = json.load(open(WORK + "/vol.json"))
R = json.load(open(WORK + "/robust.json"))
out = []
for x in J["results"]:
    if min(x["shares"]) < 0.01:
        continue
    k = "-".join(map(str, x["ids"]))
    v = V["vol"].get(k)
    c = k.replace("-", ",")
    s = dict(
        ids=x["ids"],
        w=round(x["worst"], 2),
        a=round(x["err"][0], 2),
        b=round(x["err"][1], 2),
        d=round(sum(x["ssim"]) / 2, 3),
        c=x["changes"],
        gap=round(x["gap"], 1),
        sh=x["shares"],
        ra=R["all6"][c][1],
        ro=R["own6"][c][1],
    )
    if v:
        s["g"] = [
            round(1.24 * (r + (v["body"] + V["pins"] if i == v["first"] else 0))) for i, r in enumerate(v["ridges"])
        ]
    out.append(s)
light = [round(float(l), 1) for l in F.lab(F.from_hex([h for _, h in J["spools"]]) / 255)[:, 0]]
D = dict(
    spools=J["spools"],
    short=[
        "green",
        "yellow",
        "forest green",
        "army red",
        "grey",
        "bone white",
        "chocolate",
        "Bambu white",
        "orange",
        "blue",
        "black",
    ],
    light=light,
    sets=out,
)
open(WORK + "/page/index.html", "w").write(
    open(Path(__file__).with_name("page.html")).read().replace("/*DATA*/", json.dumps(D, separators=(",", ":")))
)
for s in out[:10] + [s for s in out if 10 not in s["ids"]][:10]:
    assert "g" in s
    print(s["ids"], s["g"], sum(s["g"]))

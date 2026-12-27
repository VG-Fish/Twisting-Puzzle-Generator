import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from fin import *

if __name__ == "__main__":
    J = (
        [(4, 3, 0.45, c, 1.5, 2) for c in (0, 2, 3, 4, 5, 6, 8)]
        + [(4, 3, 0.45, 3, 1.5, m) for m in (1, 3, 4, 6, 10)]
        + [(4, 3, 0.45, 3, s, 2) for s in (1, 1.25, 1.75, 2, 2.5)]
    )
    with Pool(9, init) as p:
        R = p.map(go3, J, chunksize=1)
    json.dump(R, open(S + "/edge.json", "w"))
    for a, o in R:
        print(
            a,
            " ".join(f"{k} {o[k][0]:.3f}" for k in ("2/6", "3/6", "2/4", "2/10")),
            "kept",
            [round(x, 2) for x in o["2/6"][3]],
            o["pieces"],
        )
    v = [view(lay2(SOLM(), now()), which=(1,))[0]] + [
        view(lay3(parts(4, 3, 0.45, c)[0]), which=(1,))[0] for c in (3, 5)
    ]
    im = Image.new("RGB", (2400, 800))
    [im.paste(pic(x), (i * 800, 0)) for i, x in enumerate(v)]
    im.save(S + "/k3.png")

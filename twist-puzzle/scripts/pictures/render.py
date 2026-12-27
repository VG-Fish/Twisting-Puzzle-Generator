import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys, json, time
import os
from sweep import *
from export.filament import ridge_parts, to_mesh, build_pin

OUT = S + "/page"
os.makedirs(OUT + "/img", exist_ok=True)


def go(ids):
    d = reduce(ids)
    n = len(ids)
    first = int(np.argmax(d.shares))
    vol = np.zeros(n)
    body = 0
    for r, c in np.ndindex(4, 4):
        base, parts = ridge_parts(r, c, d.strips[r, c], n, Q, d.laid)
        body += base.volume()
        for k, s in enumerate(parts):
            if s is not None:
                vol[k] += s.volume()
    name = "-".join(map(str, ids))
    im = F.as_seen(d, Q, (560, 560))
    for v, x in zip("ab", im):
        Image.fromarray(x).save(f"{OUT}/img/{name}-{v}.webp", quality=82, method=6)
    return name, dict(ridges=[float(v) / 1000 for v in vol], body=float(body) / 1000, first=first)


if __name__ == "__main__":
    t = time.time()
    J = json.load(open(S + "/sweep.json"))["results"]
    good = [x for x in J if min(x["shares"]) >= 0.01]
    print("sets using every color", len(good), "by size", [sum(len(x["ids"]) == k for x in good) for k in (2, 3, 4)])
    own = [x for x in good if 10 not in x["ids"]]
    want = {tuple(x["ids"]) for x in good[:10] + own[:10]}
    for L in (good, own):
        for k in (2, 3, 4):
            want.add(tuple(next(x for x in L if len(x["ids"]) == k)["ids"]))
    want.add((7, 10))
    with Pool(8, init) as p:
        V = dict(p.imap_unordered(go, sorted(want)))
    pin = to_mesh(build_pin(Q)).volume * 26 / 1000
    json.dump(dict(vol=V, pins=pin), open(S + "/vol.json", "w"))
    for v, i in zip("ab", load(560)):
        i.save(f"{OUT}/img/original-{v}.webp", quality=85)
    for lab, L in (("all", good), ("own", own)):
        for n, x in enumerate(L[:10], 1):
            print(
                lab,
                n,
                "%.2f" % x["worst"],
                [SPOOLS[i][0] for i in x["ids"]],
                x["shares"],
                V["-".join(map(str, x["ids"]))]["first"],
            )
        s = Image.new("RGB", (5 * 2 * 200 + 40, 2 * 410), "#888")
        for n, x in enumerate(L[:10]):
            for j, v in enumerate("ab"):
                s.paste(
                    Image.open(f"{OUT}/img/{'-'.join(map(str, x['ids']))}-{v}.webp").resize((200, 200)),
                    (n % 5 * 408 + j * 200, n // 5 * 410),
                )
        s.save(S + f"/sheet-{lab}.png")
    print("pins cm3", pin, V["5-6"], V["7-10"], round(time.time() - t, 1), "s")

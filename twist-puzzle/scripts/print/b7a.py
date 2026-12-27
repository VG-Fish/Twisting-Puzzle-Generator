import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from b7 import *

if __name__ == "__main__":
    import pickle

    strips = np.load(S + "/v6strips.npy")
    _, _, laid = make()
    print(
        "reach",
        np.round(laid.reach, 2)[:3],
        np.round(laid.reach, 2)[-3:],
        "width",
        laid.width,
        "layers",
        laid.layers,
        laid.offset,
    )
    for s in (99, 0.9, 1.1):
        b = plate_solids(strips, laid, s)
        pickle.dump(b, open(W / f"body{s}.pkl", "wb"))
        print(
            s,
            [(m.is_watertight, m.is_volume, round(m.volume * 1.24 / 1000, 1)) for m in b],
            np.ptp(b[0].bounds, 0).round(1),
        )
    print("flush", [[flushvol(a, c) if a != c else 0 for c in CODES] for a in CODES])
    b = pickle.load(open(W / "body99.pkl", "rb"))
    project(W / "base.3mf", b, config((165, 216), {}))
    rc, d = slice_(W / "base.3mf", "base")
    print(rc, os.listdir(d))
    print((d / "log").read_text()[-1500:])

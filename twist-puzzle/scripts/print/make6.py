"""The final print files: 12.3 cm, Sol and Ayeon both redrawn, chocolate + grey + bone white, 0.28 mm layers."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys

sys.dont_write_bytecode = True
import sweep
from dataclasses import replace

sweep.Q = replace(sweep.Q, plate=1.96, layer=2.24, layer_gap=0.28, head_height=0.56)  # whole 0.28 mm layers
from solfin import *
from types import SimpleNamespace as NS
from pathlib import Path
from core.printer import PrintSettings
from export.release_print import Palette, plates
from export.filament import filament_changes
import export.release_print as RP

_rp = RP.ridge_parts


def joined(*a):
    base, parts = _rp(*a)
    return None, [base if parts[0] is None else base + parts[0], *parts[1:]]  # base and chocolate as one solid


RP.ridge_parts = joined
OUT = Path(S + "/v6new/twisting-squares-multicolor")
CODES = ("#5a3e33", "#8c8f91", "#e3dccb")


def make():
    st = laysol(sparts(4, 3, 0.45, "fig"))
    laid, G = geo(H)
    full = np.stack([F._beyond(m, g[0], laid) for m, g in zip(st.reshape(16, *st.shape[2:]), G)]).reshape(st.shape)
    for m, g in zip(full.reshape(16, *full.shape[2:]), G):
        m[~g[0].any((2, 3))] = 2  # ridge sides that never reach the tile: chocolate
    return st, full, laid


if __name__ == "__main__":
    from make4 import ontile

    assert Q.plate == 1.96 and not Q.problems()
    st, full, laid = make()
    a, b = view(st)
    print(
        "sol",
        SF(a, SR[6])[0],
        SF(a, SR[6])[3],
        "ayeon",
        F_(b, REFS[6])[0],
        F_(b, REFS[6])[3],
        "pieces",
        npieces(st),
        "color error",
        solerr(st),
        "changes",
        ontile(st),
        filament_changes(full.reshape(-1, *full.shape[2:])),
        laid.layers,
        laid.offset,
    )
    old = [np.asarray(Image.open(f"{S}/page4/img/{n}-fig.webp").convert("RGB")) for n in ("sol", "ayeon")]
    print("differs from the page", [float((np.asarray(pic(x)) != o).any(-1).mean()) for x, o in zip((a, b), old)])
    strips = (2 - full).astype(np.uint8)  # chocolate first: it is also the base and the pins
    pal = np.array([[int(c[i : i + 2], 16) for i in (1, 3, 5)] for c in CODES], np.uint8)
    done = NS(strips=strips, laid=laid, palette=pal)
    va = F.as_seen(done, Q, (900, 900))
    im = Image.new("RGB", (1840, 900), "white")
    [im.paste(Image.fromarray(v), (i * 940, 0)) for i, v in enumerate(va)]
    setup = PrintSettings(
        width=190, depth=190, height=250, layer=0.28, confirmed=True, changer=True, capacity=3, owned=list(CODES)
    )
    files = plates(replace(USUAL, puzzle=Q), 1, setup, Palette(CODES, done))
    OUT.mkdir(parents=True, exist_ok=True)
    for n, d in files.items():
        (OUT / n).write_bytes(d)
    im.save(OUT / "preview.png")
    np.save(S + "/v6strips.npy", strips)
    print({n: len(d) for n, d in files.items()})
    print(files["print-notes.txt"].decode())

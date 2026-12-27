import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys, numpy as np, time
from io import BytesIO
from PIL import Image
from scipy import ndimage
from core import filament, project
from server.release import USUAL
from core.printer import SAMPLE

p = USUAL.puzzle
print("tile", p.tile, "sheet px mm", p.tile / 64)


def smooth(labels, count, sigma, least):
    out = labels
    if sigma:
        out = (
            np.stack(
                [ndimage.gaussian_filter((labels == k).astype(np.float32), sigma, mode="nearest") for k in range(count)]
            )
            .argmax(0)
            .astype(labels.dtype)
        )
    small = np.zeros(out.shape, bool)
    for k in range(count):
        part, n = ndimage.label(out == k)
        if n:
            small |= (np.bincount(part.ravel()) < least)[part] & (part > 0)
    if small.any() and not small.all():
        i, j = ndimage.distance_transform_edt(small, return_distances=False, return_indices=True)
        out = out[i, j]
    return out


orig = filament.nearest
A, B = (
    [Image.open(x).convert("RGB") for x in project.example()]
    if not isinstance(project.example()[0], bytes)
    else [Image.open(BytesIO(x)).convert("RGB") for x in project.example()]
)
from PIL import ImageOps

ph = ImageOps.fit(Image.open(sys.argv[1]).convert("RGB"), (1000, 1000))
sets = {"example": (A, B), "photo": (ph, A)}
pals = {
    "sample4": SAMPLE,
    "six": ["#ffffff", "#000000", "#9d432c", "#e4bd68", "#3f8e43", "#0a2989"],
    "bw": ["#000000", "#ffffff"],
}


def stats(d, k):
    s = d.strips  # r,c,tips,side,layer,along
    runs = 0
    layers = 0
    pairs = 0
    for r in range(p.rows):
        for c in range(p.cols):
            ins = filament._seen(r, c, p, d.laid)[0]
            m = np.where(ins, s[r, c], 255)
            ch = (m[..., 1:] != m[..., :-1]) & ins[..., 1:]
            runs += int(ch.sum()) + int(ins[..., 0].sum())
            for l in range(d.laid.layers):
                layers += len(np.unique(s[r, c][:, :, l][ins[:, :, l]]))
    plate = sum(
        len(
            np.unique(
                s[:2, :2, :, :, l][
                    np.stack(
                        [np.stack([filament._seen(r, c, p, d.laid)[0][:, :, l] for c in range(2)]) for r in range(2)]
                    )
                ]
            )
        )
        for l in range(d.laid.layers)
    )
    return runs, layers, plate


for sn, (a, b) in sets.items():
    a, b = [x.resize((p.cols * 64, p.rows * 64), Image.Resampling.LANCZOS) for x in (a, b)]
    for pn, pal in pals.items():
        for sig, mm2 in ((0, 0), (0, 9), (0, 25), (1, 9), (1, 25), (1.5, 25), (2, 36)):
            least = mm2 / (p.tile / 64) ** 2
            filament.nearest = (
                (lambda s, i, sig=sig, least=least: smooth(orig(s, i), len(i), sig, least)) if (sig or mm2) else orig
            )
            t = time.time()
            d = filament.reduce_ridged(
                a, b, p, len(pal), tuple(pal), 0.4, max(0.2, p.tile / 300), layer_height=0.2, on_printer=True
            )
            t = time.time() - t
            print(
                sn,
                pn,
                sig,
                mm2,
                "err %.1f/%.1f" % d.view_errors,
                "runs,colour-layers/tile,plate2x2",
                stats(d, len(pal)),
                "layers",
                d.laid.layers,
                "%.2fs" % t,
            )
            if pn == "sample4":
                ims = filament.as_seen(d, p, (480, 480))
                Image.fromarray(np.hstack(ims)).save(f"{sys.argv[2]}/blob-{sn}-{sig}-{mm2}.png")

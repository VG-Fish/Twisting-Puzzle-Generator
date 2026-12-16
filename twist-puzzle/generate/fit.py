"""Two pictures in, one shared sheet out: scale, place and tone them so their tiles agree.

Every tile shows one image and only turns, so a tile of A and the same tile of B (turned back) have to
pass for each other. This tries every zoom and position of both pictures and keeps the pair that agrees
best without cutting the subjects off, then evens out their colours. It needs no image model.

It can also join the two as they are: each patch of the sheet shows one of the pictures, untouched, and
they are placed so that the important parts of one fall where the other has little to show.
"""
from functools import lru_cache
from typing import NamedTuple

import numpy as np
from PIL import Image, ImageFilter

from core.twist import twist

THUMB = 256       # longest side of the pictures while searching
MARGIN = 0.5      # how far past the picture's edges a crop may reach, as a share of its size
ZOOMS = np.geomspace(0.8, 2.2, 10)  # 1 is the largest crop that fits inside the picture
PLACES = np.linspace(-0.45, 0.45, 13)
PLAIN = (235, 230, 220)  # what goes behind a see-through picture when nothing better is known


class Crop(NamedTuple):
    """A window on a picture, as shares of its width and height. It can reach past the edges."""
    left: float
    top: float
    right: float
    bottom: float


class Fit(NamedTuple):
    a: Image.Image       # both pictures, cropped and toned, the size of the sheet
    b: Image.Image
    agreement: float     # how alike A and the turned-back B are: 1 is the same picture, 0 unrelated
    crops: tuple


# Brightness, red against green, yellow against blue. Plain sums, so it can be undone exactly.
TO_TONE = np.array([[1 / 3, 1 / 3, 1 / 3], [1, -1, 0], [0.5, 0.5, -1]], np.float32)
FROM_TONE = np.linalg.inv(TO_TONE).astype(np.float32)


def pixels(image):
    return np.asarray(image.convert("RGB"), np.float32) / 255


def flatten(image, background=PLAIN):
    """No see-through parts: they take the given colour."""
    if image.mode != "RGBA":
        return image.convert("RGB")
    return Image.alpha_composite(Image.new("RGBA", image.size, (*background, 255)), image).convert("RGB")


def edge_colour(image):
    """The usual colour around the outside of a picture."""
    p = np.asarray(image.convert("RGB").resize((64, 64)))
    rim = np.concatenate([p[:3].reshape(-1, 3), p[:, :3].reshape(-1, 3), p[:, -3:].reshape(-1, 3)])
    return tuple(int(v) for v in np.median(rim, axis=0))


def extended(image):
    """The picture with a soft continuation of its edges all round, so a crop can reach past them."""
    p = np.asarray(image)
    up, across = round(image.height * MARGIN), round(image.width * MARGIN)
    wide = Image.fromarray(np.pad(p, ((up, up), (across, across), (0, 0)), mode="edge"))
    soft = wide.filter(ImageFilter.GaussianBlur(max(image.size) / 24))
    soft.paste(image, (across, up))
    return soft


def subject(image):
    """How much each pixel stands out from the background, from 0 to 1. Finds the subject.

    Background colours are those found along at least two of the top, left and right edges, so a
    subject that runs off one edge still counts as the subject."""
    few = image.convert("RGB").filter(ImageFilter.GaussianBlur(2)).quantize(24, kmeans=2)
    index = np.asarray(few)
    colours = np.array(few.getpalette()[:72], np.float32).reshape(-1, 3) / 255
    alike = np.exp(-(np.linalg.norm(colours[:, None] - colours[None], axis=2) / 0.12) ** 2)
    rims = [index[:6].ravel(), index[:, :6].ravel(), index[:, -6:].ravel()]
    shares = np.array([alike @ np.bincount(rim, minlength=len(colours)) / rim.size for rim in rims])
    background = np.clip(np.sort(shares, axis=0)[1] / 0.12, 0, 1)  # the second edge has it too
    found = Image.fromarray(((1 - background)[index] * 255).astype(np.uint8))
    return np.asarray(found.filter(ImageFilter.GaussianBlur(max(image.size) / 40)), np.float32) / 255


@lru_cache(maxsize=32)
def _spread(n, sigma):
    """What each of n pixels in a row takes from the others when blurred."""
    reach = int(4 * sigma) + 1
    steps = np.arange(-reach, reach + 1)
    share = np.exp(-(steps**2) / (2 * sigma**2))
    out = np.zeros((n, n), np.float32)
    for step, part in zip(steps, share / share.sum()):
        np.add.at(out, (np.arange(n), np.clip(np.arange(n) + step, 0, n - 1)), part)
    return out


def blur(p, sigma):
    """A soft copy. Pillow only blurs whole-number colours, which would leave steps in the result."""
    h, w, c = p.shape
    p = (_spread(h, sigma) @ p.reshape(h, w * c)).reshape(h, w, c)
    return np.einsum("ij,hjc->hic", _spread(w, sigma), p, optimize=True)


def importance(image):
    """How much is lost if a pixel goes: fine detail, counting most on the subject."""
    p = pixels(image)
    fine = np.sqrt(((p - blur(p, max(image.size) / 64)) ** 2).sum(2))
    return fine * (0.15 + subject(image))


def crop(image, window, size):
    """What a window shows, at this size."""
    wide, w, h = extended(image), image.width, image.height
    box = [(window.left + MARGIN) * w, (window.top + MARGIN) * h, (window.right + MARGIN) * w, (window.bottom + MARGIN) * h]
    limit = [wide.width, wide.height] * 2
    return wide.resize(size, Image.Resampling.LANCZOS, [min(max(0, v), top) for v, top in zip(box, limit)])


def windows(image, rows, cols):
    """Every crop worth trying."""
    shape = (cols / rows) / (image.width / image.height)  # the sheet's shape, seen from the picture's
    wide, tall = (1, 1 / shape) if shape > 1 else (shape, 1)
    for zoom in ZOOMS:
        w, h = wide / zoom, tall / zoom
        for x in PLACES:
            for y in PLACES:
                found = Crop(0.5 + x - w / 2, 0.5 + y - h / 2, 0.5 + x + w / 2, 0.5 + y + h / 2)
                if min(found.left, found.top) >= -MARGIN and max(found.right, found.bottom) <= 1 + MARGIN:
                    yield found


def cell(rows, cols):
    """Pixels a tile while searching. Fewer on big grids, which have plenty of tiles to compare anyway."""
    return max(3, min(6, round((2000 / (rows * cols)) ** 0.5)))


def look(image, rows, cols, back):
    """For every window: its picture as one normalised row of numbers, how good a crop it is, and where its
    important parts are."""
    image = image.copy()
    image.thumbnail((THUMB, THUMB))
    stands_out = subject(image)
    total = stands_out.sum() + 1e-6
    wide = extended(image)
    mask = Image.fromarray(np.pad(stands_out, [(round(n * MARGIN),) * 2 for n in stands_out.shape]))
    size, w, h = (cols * cell(rows, cols), rows * cell(rows, cols)), image.width, image.height
    matters = Image.fromarray(np.pad(importance(image), [(round(n * MARGIN),) * 2 for n in stands_out.shape]).astype(np.float32))
    crops, views, worth, parts = list(windows(image, rows, cols)), [], [], []
    order = np.arange(size[0] * size[1]).reshape(size[1], size[0], 1)
    order = (twist(order, rows, cols, back=True) if back else order).ravel()  # where each turned-back pixel comes from
    for c in crops:
        box = [(c.left + MARGIN) * w, (c.top + MARGIN) * h, (c.right + MARGIN) * w, (c.bottom + MARGIN) * h]
        box = [min(max(0, v), top) for v, top in zip(box, (wide.width, wide.height) * 2)]
        view = (pixels(wide.resize(size, Image.Resampling.BOX, box)) @ TO_TONE.T).reshape(-1, 3)[order]
        view = (view - view.mean(0)).ravel()
        views.append(view / (np.linalg.norm(view) + 1e-3))
        part = np.asarray(matters.resize(size, Image.Resampling.BOX, box)).ravel()[order]
        parts.append(np.sqrt(part / (part.sum() + 1e-6)))
        seen = np.asarray(mask.resize(size, Image.Resampling.BOX, box))
        area = (box[2] - box[0]) * (box[3] - box[1])
        kept = seen.mean() * area / total                        # share of the subject inside the crop
        inside = max(0, min(1, c.right) - max(0, c.left)) * max(0, min(1, c.bottom) - max(0, c.top))
        empty = 1 - inside / ((c.right - c.left) * (c.bottom - c.top))  # share of the crop past the edges
        weight = seen.sum() + 1e-3
        across = abs((seen.sum(0) @ np.linspace(-1, 1, size[0])) / weight)  # 0 is centred, 1 is at the edge
        down = abs((seen.sum(1) @ np.linspace(-1, 1, size[1])) / weight)
        worth.append(0.9 * min(kept, 1) + 0.8 * min(seen.mean(), 0.5) - 2.0 * empty - 0.5 * across - 0.25 * down)
    return crops, np.array(views, np.float32), np.array(worth, np.float32), np.array(parts, np.float32)


def best_crops(a, b, rows, cols, choice=0, apart=0.0):
    """The pair of crops that agree best. A higher choice gives the next best that is clearly different.
    The higher apart is, the more it counts against a pair that their important parts share places."""
    crops_a, views_a, worth_a, parts_a = look(a, rows, cols, back=False)
    crops_b, views_b, worth_b, parts_b = look(b, rows, cols, back=True)
    score = views_a @ views_b.T + worth_a[:, None] + worth_b[None] - apart * (parts_a @ parts_b.T)
    for _ in range(choice):
        i, j = np.unravel_index(score.argmax(), score.shape)
        close = lambda crops, n: np.abs(np.array(crops) - np.array(crops[n])).max(1) < 0.08
        score[np.ix_(close(crops_a, i), close(crops_b, j))] = -np.inf
    i, j = np.unravel_index(score.argmax(), score.shape)
    return crops_a[i], crops_b[j]


def even_out(a, b, rows, cols, amount):
    """Bring the colours together: the whole pictures first, then tile by tile. 0 changes nothing."""
    a, b = a @ TO_TONE.T, twist(b, rows, cols, back=True) @ TO_TONE.T
    mean = (a.mean((0, 1)) + b.mean((0, 1))) / 2
    spread = np.sqrt((a.var((0, 1)) + b.var((0, 1))) / 2)
    whole = [x + amount * ((x - x.mean((0, 1))) * np.clip(spread / (x.std((0, 1)) + 1e-3), 0.6, 1.6) + mean - x) for x in (a, b)]
    s = a.shape[0] // rows
    tiles = [x.reshape(rows, s, cols, s, 3).mean((1, 3)) for x in whole]
    middle = (tiles[0] + tiles[1]) / 2
    out = []
    for x, own in zip(whole, tiles):
        nudge = np.repeat(np.repeat(middle - own, s, 0), s, 1) * amount * 0.5
        out.append(np.clip((x + nudge) @ FROM_TONE.T, 0, 1))
    return out[0], twist(out[1], rows, cols)


def agreement(a, b, rows, cols):
    a, b = (x - x.mean((0, 1)) for x in (a, twist(b, rows, cols, back=True)))
    return float((a * b).sum() / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-6))


def to_image(p):
    return Image.fromarray((np.clip(p, 0, 1) * 255).round().astype(np.uint8))


def fit(a, b, rows, cols, px, evenness=0.7, choice=0, apart=0.0):
    """Scale, place and tone two pictures for a sheet of rows x cols tiles, px pixels each."""
    size = (cols * px, rows * px)
    crops = best_crops(a, b, rows, cols, choice, apart)
    one, two = (pixels(crop(image, window, size)) for image, window in zip((a, b), crops))
    one, two = even_out(one, two, rows, cols, evenness)
    return Fit(to_image(one), to_image(two), agreement(one, two, rows, cols), crops)


def fit_one(image, rows, cols, px):
    """The best crop of a single picture."""
    crops, _, worth, _ = look(image, rows, cols, back=False)
    return crop(image, crops[int(worth.argmax())], (cols * px, rows * px))


def blend(a, b, rows, cols, balance=0.5):
    """The plain average of two fitted pictures, as view A: the sheet with no generator."""
    return to_image(balance * pixels(a) + (1 - balance) * twist(pixels(b), rows, cols, back=True))


def share_out(a, b, rows, cols, balance=0.5):
    """Who owns each pixel of the sheet, from 0 (B) to 1 (A), in patches about a tenth of a tile across. Each
    patch goes to the picture that would lose more without it. Also how much of its important detail each keeps."""
    reach = a.shape[0] / rows / 10
    one, two = (blur(importance(to_image(p))[..., None], reach) for p in (a, b))
    one, two = (x / (x.mean() + 1e-6) + 1e-4 for x in (one, twist(two, rows, cols, back=True)))
    low, high = -8.0, 8.0  # how far the choice leans towards A, moved until both keep their share
    for _ in range(40):
        lean = (low + high) / 2
        owner = 1 / (1 + np.exp(-np.clip(6 * (np.log(one / two) + lean), -50, 50)))
        kept = float((one * owner).sum() / one.sum()), float((two * (1 - owner)).sum() / two.sum())
        low, high = (lean, high) if kept[0] * (1 - balance) < kept[1] * balance else (low, lean)
    return owner.astype(np.float32), kept


def join(a, b, owner, rows, cols):
    """One sheet, as view A, with each patch from its owner. Fine detail changes over sharply and broad
    tones gradually, so there are no hard outlines and nothing shows through."""
    softer, out = (1, 2, 4, 8, 16), 0
    for n, sigma in enumerate((*softer, None)):
        one, two = (p if sigma is None else p - blur(p, sigma) for p in (a, b))  # this level of detail
        mine = blur(owner, softer[min(n, len(softer) - 1)]) if n else owner
        out = out + mine * one + (1 - mine) * twist(two, rows, cols, back=True)
        a, b = a - one, b - two
    return np.clip(out, 0, 1).astype(np.float32)


def lift(sheet, amount=1.0):
    """Bring back the contrast that averaging two pictures takes away.

    Every pixel gets the same treatment wherever it is, so both views still match tile for tile."""
    bright = sheet.mean(2, keepdims=True)
    low, high = np.percentile(bright, (1, 99))
    stretch = 1 + amount * (min(2.2, max(1, 0.9 / max(high - low, 1e-3))) - 1)
    half = stretch * (high - low) / 2
    middle = np.clip((low + high) / 2, half + 0.05, 0.95 - half) if half < 0.45 else 0.5
    middle = (low + high) / 2 + amount * (middle - (low + high) / 2)
    return np.clip((bright - (low + high) / 2) * stretch + middle + (sheet - bright) * min(stretch, 1.6), 0, 1)

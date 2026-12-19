"""Two pictures in, one shared sheet out: scale, place and tone them so their tiles agree.

Every tile shows one image and only turns, so a tile of A and the same tile of B (turned back) have to
pass for each other. This tries every zoom and position of both pictures and keeps the pair that agrees
best without cutting the subjects off, then evens out their colours. It needs no image model.

It can also join the two as they are: each patch of the sheet shows one of the pictures, untouched, and
they are placed so that the important parts of one fall where the other has little to show.

Or one picture fills the sheet and the other is small, on a few tiles the big one can spare. Every piece of a
picture shows in both views, so the smaller one of them is, the less of it is left over in the other's view.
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
RIM = 0.01        # how much of a picture's edge can be unlike its background, as a share of its size
BAND = 0.04       # how much just inside that is looked at to carry the background on
CLEAR = 0.75      # a small picture is cut out of its background if its subject has this share of the detail
DIM = 0.6         # how bright the pattern on the frame is, next to the picture it is made from
CUT = 2.0         # how much it counts against a crop to cut through the top of the subject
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


def solid(image):
    """Where a picture isn't see-through, from 0 to 1."""
    return np.asarray(image.getchannel("A"), np.float32)[..., None] / 255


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


def extended(image, past=(False,) * 4):
    """The picture with a soft continuation of its edges all round, so a crop can reach past them.

    The very edge is often darker than the background, as with a painting's frame. So what is carried on is the
    usual colour of a band just inside it. past says which sides (left, top, right, bottom) show the join: there
    the outermost sliver fades into the continuation."""
    p = np.asarray(image)
    up, across = round(image.height * MARGIN), round(image.width * MARGIN)
    for pad in (across, up):  # left and right, then turned on its side for the top and bottom
        n = p.shape[1]
        skip, band = round(n * RIM), max(1, round(n * BAND))
        ends = [np.median(side, 1, keepdims=True).astype(np.uint8) for side in (p[:, skip:skip + band], p[:, ::-1][:, skip:skip + band])]
        p = np.concatenate([np.repeat(ends[0], pad, 1), p, np.repeat(ends[1], pad, 1)], 1).swapaxes(0, 1)
    soft = Image.fromarray(np.ascontiguousarray(p)).filter(ImageFilter.GaussianBlur(max(image.size) / 24))
    fade = [np.ones(n, np.float32) for n in image.size]
    for side, shows in enumerate(past):
        if shows:
            line = fade[side % 2][::-1 if side > 1 else 1]  # a view, so this changes fade
            reach = max(1, round(len(line) * 2 * RIM))
            line[:reach] = np.minimum(line[:reach], np.linspace(0, 1, reach, endpoint=False))
    soft.paste(image, (across, up), Image.fromarray((np.outer(fade[1], fade[0]) * 255).astype(np.uint8)))
    return soft


def subject(image):
    """How much each pixel stands out from the background, from 0 to 1. Finds the subject.

    Background colours are those found along at least two of the top, left and right edges, so a
    subject that runs off one edge still counts as the subject."""
    size, image = image.size, image.convert("RGB")
    image.thumbnail((640, 640))  # enough to find it, and much quicker
    few = image.filter(ImageFilter.GaussianBlur(2)).quantize(24, kmeans=2)
    index = np.asarray(few)
    colours = np.array(few.getpalette()[:72], np.float32).reshape(-1, 3) / 255
    alike = np.exp(-(np.linalg.norm(colours[:, None] - colours[None], axis=2) / 0.12) ** 2)
    rims = [index[:6].ravel(), index[:, :6].ravel(), index[:, -6:].ravel()]
    shares = np.array([alike @ np.bincount(rim, minlength=len(colours)) / rim.size for rim in rims])
    background = np.clip(np.sort(shares, axis=0)[1] / 0.12, 0, 1)  # the second edge has it too
    found = Image.fromarray(((1 - background)[index] * 255).astype(np.uint8))
    found = found.filter(ImageFilter.GaussianBlur(max(image.size) / 40))
    return np.asarray(found if found.size == size else found.resize(size, Image.Resampling.BILINEAR), np.float32) / 255


@lru_cache(maxsize=32)
def _spread(n, sigma):
    """What each of n pixels in a row takes from the others when blurred."""
    reach = int(4 * sigma) + 1
    steps = np.arange(-reach, reach + 1)
    share = np.exp(-(steps**2) / (2 * sigma**2))
    out = np.zeros((n, n), np.float32)
    for step, part in zip(steps, share / share.sum(), strict=True):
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


def _crop_box(window: Crop, size: tuple[int, int], bounds: tuple[int, int]) -> tuple[float, float, float, float]:
    """Map the window to pixels within the padded image."""
    w, h = size
    limit_w, limit_h = bounds
    return (
        min(max(0, (window.left + MARGIN) * w), limit_w),
        min(max(0, (window.top + MARGIN) * h), limit_h),
        min(max(0, (window.right + MARGIN) * w), limit_w),
        min(max(0, (window.bottom + MARGIN) * h), limit_h),
    )


def crop(image, window, size):
    """What a window shows, at this size."""
    past = (window.left < -0.001, window.top < -0.001, window.right > 1.001, window.bottom > 1.001)
    wide = extended(image, past)
    return wide.resize(size, Image.Resampling.LANCZOS, _crop_box(window, image.size, wide.size))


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
    size = (cols * cell(rows, cols), rows * cell(rows, cols))
    matters = Image.fromarray(np.pad(importance(image), [(round(n * MARGIN),) * 2 for n in stands_out.shape]).astype(np.float32))
    crops, views, worth, parts = list(windows(image, rows, cols)), [], [], []
    order = np.arange(size[0] * size[1]).reshape(size[1], size[0], 1)
    order = (twist(order, rows, cols, back=True) if back else order).ravel()  # where each turned-back pixel comes from
    for c in crops:
        box = _crop_box(c, image.size, wide.size)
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

    def close(crops, n):
        return np.abs(np.array(crops) - np.array(crops[n])).max(1) < 0.08

    for _ in range(choice):
        i, j = np.unravel_index(score.argmax(), score.shape)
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
    for x, own in zip(whole, tiles, strict=True):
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
    one, two = (pixels(crop(image, window, size)) for image, window in zip((a, b), crops, strict=True))
    one, two = even_out(one, two, rows, cols, evenness)
    return Fit(to_image(one), to_image(two), agreement(one, two, rows, cols), crops)


def best_one(image, rows, cols):
    crops, _, worth, _ = look(image, rows, cols, back=False)
    return crops[int(worth.argmax())]


def fullest(image, rows, cols, choice=0):
    """The crop that shows the most of what matters and never reaches past the picture's edges, for when nothing
    has to make room for another picture. Cutting through the top of the subject, often a head, counts against a
    crop. A higher choice gives the next best that is a little different."""
    crops, _, worth, _ = look(image, rows, cols, back=False)
    edges, small = np.array(crops), image.copy()
    small.thumbnail((THUMB, THUMB))
    sums = np.pad(needed(small), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    along = np.pad(subject(small), ((0, 1), (1, 0))).cumsum(1)  # how much of the subject each row has so far
    x, y = (np.clip((edges[:, side::2] * n).round().astype(int), 0, n) for side, n in enumerate(small.size))
    shown = sums[y[:, 1], x[:, 1]] - sums[y[:, 0], x[:, 1]] - sums[y[:, 1], x[:, 0]] + sums[y[:, 0], x[:, 0]]
    inside = (edges[:, :2].min(1) >= -0.001) & (edges[:, 2:].max(1) <= 1.001)
    above = np.maximum(0, y[:, 0] - 1)
    cut = np.where(y[:, 0] > 0, along[above, x[:, 1]] - along[above, x[:, 0]], 0) / np.maximum(1, x[:, 1] - x[:, 0])
    score = np.where(inside, worth + 3 * shown - CUT * cut, -np.inf)
    for _ in range(choice):
        rest = np.where(np.abs(edges - edges[int(score.argmax())]).max(1) < 0.05, -np.inf, score)
        if not np.isfinite(rest).any():
            break
        score = rest
    return crops[int(score.argmax())]


def fit_one(image, rows, cols, px):
    """The best crop of a single picture."""
    return crop(image, best_one(image, rows, cols), (cols * px, rows * px))


class Inset(NamedTuple):
    big: Image.Image    # the size of the sheet
    small: Image.Image  # the same size, in its own view. See-through where the big picture's pieces show
    place: tuple[int, int, int]  # the first row and column of the small picture, and how many tiles it is across
    kept: float         # share of the big picture's subject and detail that still shows


def needed(image):
    """What a large picture can't spare, adding up to 1: half for its fine detail and half for the area of its
    subject. By detail alone, a smooth nose or a flat drawing would count as empty."""
    return sum(p / (p.sum() + 1e-6) for p in (importance(image), subject(image))) / 2


def spot(big, rows, cols, across, centred=0.3, choice=0):
    """Where to put the two: a window on the big picture, and the row and column of a square of tiles that takes
    little from it. The higher centred is, the more it counts to have the square in the middle of the sheet. A
    higher choice gives the next best square that is clearly somewhere else."""
    image = big.copy()
    image.thumbnail((THUMB, THUMB))
    w, h, n = image.width, image.height, cell(rows, cols)
    edge = [(round(m * MARGIN),) * 2 for m in (h, w)]
    matters = Image.fromarray(np.pad(needed(image), edge).astype(np.float32))
    smear = np.pad(subject(image), edge, mode="edge")  # past the picture's edges, what stands out there is only drawn out
    smear[edge[0][0]:edge[0][0] + h, edge[1][0]:edge[1][0] + w] = 0
    smear, total = Image.fromarray(smear), np.asarray(matters).sum() + 1e-6
    down, along = rows - across + 1, cols - across + 1
    row_offsets, col_offsets = (np.abs(np.linspace(-1, 1, m)) if m > 1 else np.zeros(1) for m in (down, along))
    off = np.maximum(row_offsets[:, None], col_offsets[None, :])
    found, scores = [], []  # covering the big picture costs a little more than leaving the same part out of the frame
    for c in windows(image, rows, cols):
        box = _crop_box(c, image.size, matters.size)
        inside = max(0, min(1, c.right) - max(0, c.left)) * max(0, min(1, c.bottom) - max(0, c.top))
        empty = 1 - inside / ((c.right - c.left) * (c.bottom - c.top))
        if empty > 0.2:
            continue
        drawn_out = np.asarray(smear.resize((cols, rows), Image.Resampling.BOX, box)).mean()
        seen = np.asarray(matters.resize((cols * n, rows * n), Image.Resampling.BOX, box))
        tiles = seen.reshape(rows, n, cols, n).mean((1, 3)) * (box[2] - box[0]) * (box[3] - box[1]) / (rows * cols * total)
        sums = np.pad(tiles, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
        lost = sums[across:, across:] - sums[:-across, across:] - sums[across:, :-across] + sums[:-across, :-across]
        found.append(c)
        scores.append(4 * tiles.sum() - 6 * lost - 5 * empty - 15 * drawn_out - centred * off)
    score = np.array(scores)
    at, row, col = np.unravel_index(score.argmax(), score.shape)
    for _ in range(choice):
        near = max(1, across / 2)
        rest = score.copy()
        rest[:, (np.abs(np.arange(down)[:, None] - row) < near) & (np.abs(np.arange(along)[None] - col) < near)] = -np.inf
        if not np.isfinite(rest).any():
            break
        score = rest
        at, row, col = np.unravel_index(score.argmax(), score.shape)
    return found[at], int(row), int(col)


def ramp(p, low, high):
    return np.clip((p - low) / (high - low), 0, 1)


def backdrop(p, stands_out):
    """The background of a picture, carried on softly behind its subject."""
    far = p.shape[0] / 6
    behind = (1 - np.clip(1.5 * stands_out, 0, 1) + 1e-4).astype(np.float32)
    return blur(p * behind, far) / blur(behind, far)


def inset(big, small, rows, cols, px, share=0.4, centred=0.3, choice=0, back=False):
    """One picture over the whole sheet, untouched, and the other cut into a square of tiles about share of the
    sheet across. The small one's background takes the big one's colour, so that only its subject is left over in
    the big one's view. back is True when the twist goes from the small picture's view to the big one's."""
    across = min(rows, cols, max(1, round(share * min(rows, cols))))
    window, row, col = spot(big, rows, cols, across, centred, choice)
    size, box = (cols * px, rows * px), np.s_[row * px:(row + across) * px, col * px:(col + across) * px]

    def mask(image):
        return Image.fromarray((subject(image) * 255).astype(np.uint8)).convert("RGB")

    whole = crop(big, window, size)
    ground, mine = pixels(whole)[box], pixels(crop(mask(big), window, size))[..., :1]
    under = twist(mine, rows, cols, back)[box]  # where the big one's subject lands in the small one's view

    piece = crop(small, best_one(small, 1, 1), (max(THUMB, across * px),) * 2)
    stands_out = np.asarray(mask(piece).resize((across * px,) * 2, Image.Resampling.LANCZOS), np.float32)[..., :1] / 255
    p = pixels(piece.resize((across * px,) * 2, Image.Resampling.LANCZOS))
    own = ramp(stands_out, 0.03, 0.3)
    detail = ((p - blur(p, across * px / 64)) ** 2).sum(2, keepdims=True)
    if (detail * own).sum() < CLEAR * detail.sum() or own.mean() > 0.95:
        own = np.ones_like(own)  # no plain background to cut the subject out of, so it stays a whole square
    else:
        plain = mine[box][..., 0] < 0.3
        if plain.mean() > 0.05:
            p = p + (1 - ramp(stands_out, 0.15, 0.7)) * (np.median(ground[plain], 0) - backdrop(p, stands_out))
        own = np.maximum(own, ramp(under, 0.05, 0.3))

    sheet = np.zeros((size[1], size[0], 4), np.float32)
    sheet[box] = np.concatenate([np.clip(p, 0, 1), own], 2)
    matters = twist(needed(whole)[..., None], rows, cols, back)
    kept = 1 - float((matters * sheet[..., 3:]).sum() / (matters.sum() + 1e-6))
    return Inset(whole, Image.fromarray((sheet * 255).round().astype(np.uint8), "RGBA"), (row, col, across), kept)


def under_lid(big, small, rows, cols, px, place, choice=0, back=False):
    """As `inset`, for a puzzle with a lid. The lid hides every piece left over, so the small picture goes exactly
    where it is told and both keep their own colours. A higher choice gives another crop of the big one."""
    side = place.across * px
    box = np.s_[place.row * px:place.row * px + side, place.col * px:place.col * px + side]
    whole = crop(big, fullest(big, rows, cols, choice), (cols * px, rows * px))
    piece = crop(small, fullest(small, 1, 1), (max(THUMB, side),) * 2).resize((side, side), Image.Resampling.LANCZOS)
    sheet = np.zeros((rows * px, cols * px, 4), np.uint8)
    sheet[box] = np.dstack([np.asarray(piece), np.full((side, side), 255, np.uint8)])
    matters = twist(needed(whole)[..., None], rows, cols, back)
    kept = 1 - float(matters[box].sum() / (matters.sum() + 1e-6))
    return Inset(whole, Image.fromarray(sheet, "RGBA"), (place.row, place.col, place.across), kept)


def lid_art(big, small, rows, cols, place):
    """What goes on the plug and on the frame, each the size of the sheet and see-through elsewhere. The plug is the
    middle of the big picture. The frame is a pattern of small copies of the small one, dimmed so it stands back."""
    px = big.width // cols
    box = np.s_[place.row * px:(place.row + place.across) * px, place.col * px:(place.col + place.across) * px]
    inside = np.zeros((rows * px, cols * px, 1), np.float32)
    inside[box] = 1
    each = max(1, round(4 / place.across))  # copies along a tile, to make them about a quarter of the size
    piece = Image.fromarray((pixels(small)[box] * 255).round().astype(np.uint8))
    copy_side = max(1, px // each)
    copy = pixels(piece.resize((copy_side, copy_side), Image.Resampling.LANCZOS))
    tile = pixels(Image.fromarray((np.tile(copy, (each, each, 1)) * 255).round().astype(np.uint8)).resize((px, px)))
    grey = tile.mean(2, keepdims=True)
    pattern = np.tile(DIM * (grey + tile) / 2, (rows, cols, 1))
    plug, frame = (Image.fromarray((np.dstack([p * a, a]) * 255).round().astype(np.uint8), "RGBA")
                   for p, a in ((pixels(big), inside), (pattern, 1 - inside)))
    return plug, frame


def owner_of(solid, rows, cols, smaller):
    """Who owns each pixel of the sheet, from 0 (B) to 1 (A), from where the small picture is solid."""
    return solid if smaller == "a" else 1 - twist(solid, rows, cols, back=True)


def lay(a, b, owner, rows, cols):
    """One sheet, as view A, with each pixel from its owner."""
    return owner * a + (1 - owner) * twist(b, rows, cols, back=True)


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

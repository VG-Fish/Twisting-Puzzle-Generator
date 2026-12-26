"""Filament colours: the picture in a few colours of plastic, for a printer that changes filament (an AMS or an MMU).

The colours are chosen once for the whole sheet: picked from the picture, or from the owner's own filaments. Then every
tile face is worked out on its own, because each tile is printed on its own. A patch of one colour too narrow for the
nozzle would print badly or not at all, so it goes to the colour beside it. Patches never cross the gap between tiles,
and view B is always view A with every face turned, exactly as in core/twist.py.

Colours are compared in CIELAB, where equal distances look about equally different. There is no dithering: a filament
printer can't place dots finely enough for the eye to mix them.
"""
import math
import os
import re
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from typing import NamedTuple

import numpy as np
from PIL import Image
from scipy import ndimage

from core.inks import to_light, to_screen
from core.ridges import seen_at, shape, top, vaxes, vhalf, vheight
from core.twist import pose, sign, twist

FEWEST, MOST = 2, 8   # colours
MOST_GIVEN = 12       # filaments to choose from
SPECK = 25.0          # mm2: when small specks are smoothed away, patches smaller than this go too (5 x 5 mm)
SOFTEN = 0.8          # mm: how far each colour is blurred first, which rounds ragged edges and drops thin lines
JUST_SEEN = 2.3       # a difference in CIELAB that can just be seen, side by side
HEX = re.compile(r"#?([0-9a-fA-F]{6}|[0-9a-fA-F]{3})")
TO_XYZ = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]])
WHITE = TO_XYZ.sum(axis=1)  # daylight (D65), the white of a screen
MOST_DOTS = 4096      # across the sheet, so the viewer can still draw it
FLAT_ONLY = {         # why filament colours can't be used, and what to do instead
    "ridges": "Filament colours only work on flat tiles and V-ridges so far. Set the filament colours to 0 for saw-blade tiles.",
    "inks": "Two-ink tiles need printed inks, not filament. Set the filament colours to 0 for them.",
    "lid": "The lid has no print files yet, so filament colours only work without one. Choose No lid, or set the filament colours to 0.",
}
LAYER = 0.2           # mm: ridged tiles print standing up, in layers this high
THREADS = min(8, os.cpu_count() or 1)  # SciPy lets go of Python while it measures distances, so faces can share the work
TRY_ALL = 5000        # sets of filaments to try one by one; with more, the best set is built up and then improved
COMMON = (            # filament colours sold by most makers, as their usual hex codes. Spools vary: type your own for exact ones
    ("White", "#ffffff"), ("Black", "#000000"), ("Light grey", "#d1d3d5"), ("Grey", "#8e9089"), ("Dark grey", "#545454"),
    ("Silver", "#a6a9aa"), ("Beige", "#f7e6de"), ("Brown", "#9d432c"), ("Dark brown", "#6f5034"), ("Red", "#c12e1f"),
    ("Maroon", "#9d2235"), ("Orange", "#ff6a13"), ("Yellow", "#f4ee2a"), ("Gold", "#e4bd68"), ("Green", "#00ae42"),
    ("Dark green", "#3f8e43"), ("Cyan", "#0086d6"), ("Blue", "#0a2989"), ("Purple", "#5e43b7"), ("Pink", "#f55a74"),
    ("Magenta", "#ec008c"),
)
BLACK_AND_WHITE = ("#000000", "#ffffff")  # the two-filament setting, darkest first: Black and White from the list above


def read_colours(text):
    """Hex codes such as "#1a2b3c, #fff", as "#rrggbb". Spaces, commas or semicolons can go between them."""
    out = []
    for word in re.split(r"[\s,;]+", text.strip()):
        if not word:
            continue
        found = HEX.fullmatch(word)
        if not found:
            raise ValueError(f"{word!r} isn't a colour. Write each filament colour as a hex code, such as #1a2b3c.")
        code = found.group(1).lower()
        out.append("#" + (code if len(code) == 6 else "".join(2 * letter for letter in code)))
    return out


def lab(rgb):
    """Screen colours (sRGB, 0 to 1) in CIELAB."""
    xyz = to_light(np.asarray(rgb, float)) @ TO_XYZ.T / WHITE
    f = np.where(xyz > (6 / 29) ** 3, np.cbrt(xyz), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


def from_lab(colours):
    """CIELAB back to screen colours (0 to 1). Colours a screen can't show are brought inside its range."""
    colours = np.asarray(colours, float)
    fy = (colours[..., 0] + 16) / 116
    f = np.stack([fy + colours[..., 1] / 500, fy, fy - colours[..., 2] / 200], axis=-1)
    xyz = np.where(f > 6 / 29, f ** 3, 3 * (6 / 29) ** 2 * (f - 4 / 29)) * WHITE
    return to_screen(xyz @ np.linalg.inv(TO_XYZ).T)


def to_hex(rgb):
    return "#" + "".join(f"{int(v):02x}" for v in rgb)


def from_hex(codes):
    return np.array([[int(code[i:i + 2], 16) for i in (1, 3, 5)] for code in codes], float).reshape(-1, 3)


def dots(p, dot):
    """Dots across one face at about this many mm a dot, and dots of gap on each side of it."""
    return max(1, round((p.tile - p.face_gap) / dot)), max(0, round(p.face_gap / 2 / dot))


def radius(narrowest, dot):
    """The disc that must fit inside every patch, in dots. It is as wide as the smallest patch allowed, or one dot wider,
    so nothing printed is narrower than asked. 0 means every dot can stay."""
    reach = int(np.ceil((round(narrowest / dot, 6) - 1) / 2))
    return reach + 0.5 if reach >= 1 else 0.0


class Reduced(NamedTuple):
    """A sheet in filament colours, and how faithful it is to the picture."""
    faces: np.ndarray     # rows x cols x n x n: the colour of every dot of every face, as seen before the twist
    palette: np.ndarray   # colours x 3, from 0 to 255
    dot: float            # mm a dot. The face is divided exactly into n x n dots
    gap: int              # dots of gap on each side of a face, in pictures of the whole sheet
    error: float          # mean difference from the picture, in CIELAB
    plain: float          # the same, before patches too narrow to print were taken out
    cleaned: float        # share of the faces that changed colour so that every patch can be printed
    shares: np.ndarray    # share of the faces in each colour

    def picture(self, view="a"):
        """The whole sheet, as the viewer shows it. B is A with every face turned."""
        sheet = _sheet(self.faces, self.palette, self.gap)
        rows, cols = self.faces.shape[:2]
        return Image.fromarray(twist(sheet, rows, cols) if view == "b" else sheet)

    def turned(self):
        """The faces as seen after the twist, each still in its own place."""
        return np.array([[np.rot90(face, sign(r, c)) for c, face in enumerate(row)] for r, row in enumerate(self.faces)])

    def report(self):
        return _report(self)


class OnRidges(NamedTuple):
    """V-ridged tiles in filament colours, as a printer that changes filament could make them, and how faithful they
    are to the two pictures as the seat sees them."""
    faces: np.ndarray     # rows x cols x n x n: the colour of the ridges above every dot of every tile, seen from straight above
    palette: np.ndarray   # colours x 3, from 0 to 255
    dot: float            # mm a dot
    gap: int              # dots of gap on each side of a tile, in pictures of the whole sheet
    error: float          # mean difference from the pictures, over the ridges' faces, in CIELAB
    plain: float          # the same, before the ridges' tops were given one colour and too-short patches taken out
    cleaned: float        # share of the faces that changed colour so that the ridges can be printed
    shares: np.ndarray    # share of the faces in each colour
    tops: float           # share of the faces where both sides of a ridge are one colour, because it is too thin for two
    strips: np.ndarray    # rows x cols x tips x 2 sides x layers x along: the colour of each strip, as printed
    laid: "Strips"        # where the strips are
    view_errors: tuple[float, float] = (0., 0.)

    def picture(self):
        """The tiles' tops from straight above, in the colours they are printed in. The viewer puts this on the ridges
        where they stand, so each view shows what the seat would see on the printed puzzle."""
        return Image.fromarray(_sheet(self.faces, self.palette, self.gap))

    def report(self):
        return {**_report(self), "ridged": True, "tops": round(self.tops, 4)}


class Strips(NamedTuple):
    """Where the strips of V-ridged tiles in filament lie, in a tile's ridge frame (core.ridges.vaxes): X across the
    ridges, Y along them, and z above the face plate. Strip [tip, side, layer, at] is the side of ridge `tip` (from -count
    to count, at X = tip x width) to the left (side 0) or right (side 1) of its tip line, in layer `layer` (z from
    layer x LAYER to one layer higher), and dot `at` along it (Y from at x dot - length to one dot further)."""
    width: float          # mm from one tip to the next
    count: int            # tips either side of the middle one, enough to reach the tile's corners
    layers: int
    length: float         # mm from the middle of the tile to the end of the dots along each ridge
    dot: float            # mm a dot along the ridge
    middle: np.ndarray    # mm above the plate where each layer is measured: its middle, or the tip in the top one
    reach: np.ndarray     # mm from the tip line to each side's face in the middle of each layer
    layer_height: float = LAYER
    offset: float = 0.0


def strips(p, dot, layer_height=LAYER, *, on_printer=False):
    """How the strips of V-ridged tiles are laid out with these settings."""
    width, peak = shape(p)[1], top(p)
    half = (p.tile - p.face_gap) / 2
    base = 4 * p.layer + p.plate
    offset = base - math.floor(base / layer_height + 1e-9) * layer_height if on_printer else 0.
    offset = max(0., offset)
    layers = max(1, math.ceil((peak + offset) / layer_height - 1e-9))
    middle = np.clip((np.arange(layers) + 0.5) * layer_height - offset, 0, peak)
    return Strips(width, math.ceil(half * math.sqrt(2) / width) + 1, layers, half * math.sqrt(2), dot,
                  middle, vhalf(p, middle), layer_height, offset)


def _report(done):
    """For the viewer: the colours, their shares and how far the picture moved."""
    return {"colours": [to_hex(rgb) for rgb in done.palette], "shares": [round(float(s), 4) for s in done.shares],
            "error": round(done.error, 2), "plain": round(done.plain, 2), "cleaned": round(done.cleaned, 4),
            "dot": round(done.dot, 4), "seen": JUST_SEEN}


def _sheet(faces, palette, gap):
    """Every face in its place on the sheet. The gaps take the colour at the edge of each face, so no other colour
    shows when the picture is drawn smaller."""
    rows, cols, n, _ = faces.shape
    cells = np.pad(palette[faces], ((0, 0), (0, 0), (gap, gap), (gap, gap), (0, 0)), mode="edge")
    return cells.transpose(0, 2, 1, 3, 4).reshape(rows * (n + 2 * gap), cols * (n + 2 * gap), 3).astype(np.uint8)


def reduce(sheet, p, colours, filaments=(), narrowest=0.8, dot=0.1):
    """The sheet (view A) in `colours` filament colours, with every patch at least `narrowest` mm wide.

    `filaments` are the owner's own colours as hex codes. With more than `colours` of them, the ones that suit the picture
    best are used. Without them, the colours are picked from the picture."""
    if sheet.width * p.rows != sheet.height * p.cols:
        raise ValueError(f"This picture doesn't divide into {p.rows} x {p.cols} square tiles.")
    n, gap = dots(p, dot)
    faces = cut_faces(sheet, p, n)
    seen = lab(faces / 255).astype(np.float32)
    palette = choose(faces.reshape(-1, 3), seen.reshape(-1, 3), colours, from_hex(filaments) if filaments else None)
    inks = lab(palette / 255).astype(np.float32)
    reach = radius(narrowest, (p.tile - p.face_gap) / n)

    def one(face):
        first = nearest(face, inks)
        return first, clean(first, len(palette), reach)

    with ThreadPoolExecutor(THREADS) as pool:
        done = list(pool.map(one, seen.reshape(-1, n, n, 3)))
    first, labels = (np.stack([pair[k] for pair in done]).reshape(p.rows, p.cols, n, n) for k in (0, 1))

    def differ(chosen):
        return float(np.mean([np.linalg.norm(seen[r] - inks[chosen[r]], axis=-1).mean() for r in range(p.rows)]))

    shares = np.bincount(labels.ravel(), minlength=len(palette)) / labels.size
    return Reduced(labels, palette.astype(np.uint8), (p.tile - p.face_gap) / n, gap, differ(labels), differ(first),
                   float((labels != first).mean()), shares)


def reduce_ridged(a, b, p, colours, filaments=(), narrowest=0.8, dot=0.1, *, layer_height=LAYER, on_printer=False,
                  smooth=False):
    """Pictures A and B on V-ridged tiles (core/ridges.py) in `colours` filament colours, as a printer that changes
    filament could make them. `filaments` are as for `reduce`; without them the colours are picked from both pictures.

    Ridged tiles print standing up, so each layer cuts across every ridge. In each layer, each side of a ridge has one
    colour at each place along it: the colour its picture has there, as the seat sees it. Near the tip the ridge is too
    thin in a layer for its two sides to be two patches at least `narrowest` mm wide. There both sides take one colour,
    the darker of the two, and both views see it: that is where some of the wrong picture shows. Along each ridge, in
    each layer, a run of one colour shorter than `narrowest` takes the colour of the nearer run that is long enough.

    With `smooth`, small specks are first taken out of both pictures (see `without_specks`)."""
    for one in (a, b):
        if one.width * p.rows != one.height * p.cols:
            raise ValueError(f"This picture doesn't divide into {p.rows} x {p.cols} square tiles.")
    rgb = [np.asarray(one.convert("RGB"), np.float32) for one in (a, b)]
    seen = [lab(one / 255).astype(np.float32) for one in rgb]
    if filaments and len(filaments) == colours:
        palette = from_hex(filaments)
    else:
        palette = choose(np.concatenate([one.reshape(-1, 3) for one in rgb]), np.concatenate([one.reshape(-1, 3) for one in seen]),
                         colours, from_hex(filaments) if filaments else None)
    inks = lab(palette / 255).astype(np.float32)
    labels = [nearest(one, inks) for one in seen]
    if smooth:
        labels = [without_specks(one, len(palette), p.cols * p.tile / one.shape[1]) for one in labels]
    darker = np.argsort(np.argsort(inks[:, 0], kind="stable"))  # each colour's place from darkest to lightest

    n, gap = dots(p, dot)
    half = (p.tile - p.face_gap) / 2
    laid = strips(p, dot, layer_height, on_printer=on_printer)
    width, count, layers, length, reach = laid.width, laid.count, laid.layers, laid.length, laid.reach
    along = (np.arange(math.ceil(2 * length / dot)) + 0.5) * dot - length
    shared = reach < narrowest  # layers where a ridge is too thin for two colours
    shortest = max(1, math.ceil(round(narrowest / dot, 6)))
    plan = (np.arange(n) + 0.5) * (2 * half / n) - half

    def tile(k):
        r, c = divmod(k, p.cols)
        cos, sin = vaxes(r, c)
        inside, views = _seen(r, c, p, laid)
        made = np.zeros(inside.shape, np.uint8)
        truth = np.zeros((*inside.shape, 3), np.float32)
        for view, (which, uv) in enumerate(views):
            i, j = _pixel(uv, labels[view].shape)
            made[which], truth[which] = labels[view][i, j], seen[view][i, j]
        first = made.copy()
        low, high = made[:, 0][:, shared], made[:, 1][:, shared]  # the two sides where the ridge is too thin for both
        both = np.where(darker[low] <= darker[high], low, high)
        made[:, 0][:, shared] = both
        made[:, 1][:, shared] = both
        if on_printer:
            # Clean a shared ridge tip as one run across the union of its two sides.
            common = inside[:, 0, shared] | inside[:, 1, shared]
            both = _clean_runs(both.reshape(-1, len(along)), common.reshape(-1, len(along)), shortest).reshape(both.shape)
        made = _clean_runs(made.reshape(-1, len(along)), inside.reshape(-1, len(along)), shortest).reshape(made.shape)
        if on_printer:
            made[:, 0, shared] = made[:, 1, shared] = both
        # The tile's top from above: each dot shows the strip of the layer its ridge face is in, at its place along it
        px_, py_ = np.meshgrid(plan, plan[::-1])
        PX, PY = px_ * cos + py_ * sin, -px_ * sin + py_ * cos
        tip = np.round(PX / width)
        off = PX - tip * width
        layer = np.clip(np.floor((vheight(p, off) + laid.offset) / layer_height + 1e-9).astype(int), 0, layers - 1)
        at = np.clip(np.floor((PY + length) / dot).astype(int), 0, len(along) - 1)
        face = made[(tip + count).astype(int), (off > 0).astype(int), layer, at]
        tops = np.broadcast_to(shared[None, None, :, None], inside.shape)
        errors = np.linalg.norm(truth - inks[made], axis=-1)
        return (face, errors[inside], np.linalg.norm(truth - inks[first], axis=-1)[inside],
                (made != first)[inside], made[inside], tops[inside], _beyond(made, inside, laid),
                [(float(errors[which].sum()), int(which.sum())) for which, _ in views])

    with ThreadPoolExecutor(THREADS) as pool:
        done = list(pool.map(tile, range(p.rows * p.cols)))
    faces = np.stack([d[0] for d in done]).reshape(p.rows, p.cols, n, n)
    error, plain, changed, made, tops = (np.concatenate([d[k] for d in done]) for k in range(1, 6))
    totals = np.sum([d[7] for d in done], axis=0)
    view_a, view_b = (float(total / max(1, count)) for total, count in totals)
    return OnRidges(faces, palette.astype(np.uint8), 2 * half / n, gap, float(error.mean()), float(plain.mean()),
                    float(changed.mean()), np.bincount(made.astype(np.intp), minlength=len(palette)) / len(made), float(tops.mean()),
                    np.stack([d[6] for d in done]).reshape(p.rows, p.cols, *done[0][6].shape), laid, (view_a, view_b))


def _seen(r, c, p, laid):
    """Where the seat sees the face of every strip of tile (r, c): which strips' faces are on the tile, and for view A and
    then view B, which strips that view sees (a mask) and where on its picture (as seen_at gives it). Each side of a
    ridge only ever shows to one view."""
    half, sides = (p.tile - p.face_gap) / 2, np.array([-1, 1])
    X = (np.arange(-laid.count, laid.count + 1)[:, None, None] * laid.width + sides[None, :, None] * laid.reach[None, None, :])[..., None]
    Y = (np.arange(math.ceil(2 * laid.length / laid.dot)) + 0.5) * laid.dot - laid.length
    cos, sin = vaxes(r, c)
    x, y = X * cos - Y * sin, X * sin + Y * cos  # tips x sides x layers x along, in the tile's frame
    inside = (np.abs(x) <= half) & (np.abs(y) <= half)
    z = np.broadcast_to(p.plate + laid.middle[None, None, :, None], x.shape)
    for_a = np.broadcast_to((sides * sign(r, c) > 0)[None, :, None, None], x.shape)
    views = []
    for degrees, which in ((0, for_a & inside), (90, ~for_a & inside)):
        px, py, turn = pose(r, c, degrees, p)
        t = math.radians(turn)
        spots = np.column_stack([x[which] * math.cos(t) - y[which] * math.sin(t) + px,
                                 x[which] * math.sin(t) + y[which] * math.cos(t) + py, z[which]])
        views.append((which, seen_at(spots, p)))
    return inside, views


def _pixel(uv, size):
    """The row and column of a picture (height, width) at each place seen_at gives."""
    h, w = size
    return np.clip(((1 - uv[:, 1]) * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * w).astype(int), 0, w - 1)


def as_seen(done, p, size):
    """Pictures A and B as the seat would see the printed tiles, before and after the twist, as (height, width, 3) arrays
    of `size` (width, height). Each strip's face puts its colour where the seat sees it, and each pixel is the mean of the
    faces seen there. The few pixels no face lands on take the nearest one's colour."""
    w, h = size
    total, seen = np.zeros((2, h, w, 3)), np.zeros((2, h, w))
    for r, c in np.ndindex(p.rows, p.cols):
        for view, (which, uv) in enumerate(_seen(r, c, p, done.laid)[1]):
            i, j = _pixel(uv, (h, w))
            np.add.at(total[view], (i, j), done.palette[done.strips[r, c][which]].astype(float))
            np.add.at(seen[view], (i, j), 1)
    out = []
    for view in (0, 1):
        mean = total[view] / np.maximum(seen[view], 1)[..., None]
        _, (i, j) = ndimage.distance_transform_edt(seen[view] == 0, return_indices=True)
        out.append(mean[i, j].round().astype(np.uint8))
    return out


def _beyond(made, inside, laid):
    """The strips, with those whose faces lie beyond the tile's edge given the colour of the nearest one that doesn't:
    in the same layer if it has one. The tile's edge cuts across the ridges, so a strip's face can end there while the
    ridge behind it carries on into the tile, and the end of the ridge shows that colour."""
    out = made.copy()
    for tip, side in np.ndindex(made.shape[:2]):
        seen = inside[tip, side]
        if seen.any() and not seen.all():
            _, (i, j) = ndimage.distance_transform_edt(~seen, sampling=(1000 * laid.layer_height, laid.dot), return_indices=True)
            out[tip, side] = made[tip, side][i, j]
    return out


def _clean_runs(labels, inside, shortest):
    """Along each row, every run of one colour shorter than `shortest` dots takes the colour of the nearer run that is
    long enough. Dots outside the tile are left as they are and end the runs beside them."""
    labels = labels.copy()
    cols = np.arange(labels.shape[1])
    rows = np.arange(labels.shape[0])[:, None]
    far = labels.shape[1] * 2
    for _ in range(4):
        v = np.where(inside, labels.astype(np.int16), -1)
        change = np.ones(v.shape, bool)
        change[:, 1:] = v[:, 1:] != v[:, :-1]
        run = np.cumsum(change.ravel()).reshape(v.shape) - 1
        short = (np.bincount(run.ravel())[run] < shortest) & inside
        if not short.any():
            break
        known = inside & ~short
        left = np.maximum.accumulate(np.where(known, cols, -1), axis=1)
        right = np.minimum.accumulate(np.where(known, cols, far)[:, ::-1], axis=1)[:, ::-1]
        use_left = (left >= 0) & ((right >= far) | (cols - left <= right - cols)) & short
        use_right = (right < far) & ~use_left & short
        new = labels.copy()
        new[use_left] = labels[rows, np.maximum(left, 0)][use_left]
        new[use_right] = labels[rows, np.minimum(right, labels.shape[1] - 1)][use_right]
        if (new == labels).all():
            break
        labels = new
    return labels


def cut_faces(sheet, p, n):
    """rows x cols x n x n x 3, from 0 to 255: each face on its own, resized from its own tile only, without the gap."""
    rgb = sheet.convert("RGB")
    px = rgb.width / p.cols  # dots of the picture along one tile
    edge = p.face_gap / 2 / p.tile * px
    out = np.zeros((p.rows, p.cols, n, n, 3), np.float32)
    for r in range(p.rows):
        for c in range(p.cols):
            tile = rgb.crop((round(c * px), round(r * px), round((c + 1) * px), round((r + 1) * px)))
            size = tile.width
            out[r, c] = np.asarray(tile.resize((n, n), Image.Resampling.LANCZOS, box=(edge, edge, size - edge, size - edge)))
    return out


def choose(rgb, seen, count, given=None):
    """The palette, as colours x 3 from 0 to 255: darkest first, or the owner's own in their order.

    Colours that look alike are counted together. So this takes the same time for any size of picture, and doesn't depend
    on where anything is on the sheet."""
    points, weight = gather(rgb, seen)
    if given is not None:
        return given if len(given) <= count else given[pick(points, weight, lab(given / 255), count)]
    palette = (from_lab(kmeans(points, weight, min(count, len(points)))) * 255).round()
    palette = np.unique(palette, axis=0)  # two colours may round to the same one
    return palette[np.argsort(lab(palette / 255)[:, 0], kind="stable")]


def gather(rgb, seen):
    """Colours that look alike, counted together: their mean in CIELAB, and how many dots each stands for."""
    codes = (rgb.astype(int) >> 3) @ [1024, 32, 1]  # 32 levels of each of red, green and blue
    weight = np.bincount(codes, minlength=32 ** 3)
    used = np.flatnonzero(weight)
    points = np.stack([np.bincount(codes, seen[:, k], minlength=32 ** 3)[used] / weight[used] for k in range(3)], axis=1)
    return points, weight[used].astype(float)


def pick(points, weight, options, count):
    """Which `count` of the options (in CIELAB) leave the picture closest to itself, as their places in the list, in order.

    Every set is tried if there are few enough. Otherwise the best colour is added one at a time, and then each is swapped
    for one left out for as long as that helps. In well under a second, that found the best set in 53 of 54 tries, and the
    other was 0.4% further from the picture."""
    far = np.linalg.norm(points[:, None] - options[None], axis=-1)

    def cost(some):
        return weight @ far[:, list(some)].min(axis=1)

    if math.comb(len(options), count) <= TRY_ALL:
        return list(min(combinations(range(len(options)), count), key=cost))
    some = []
    while len(some) < count:
        some.append(min((k for k in range(len(options)) if k not in some), key=lambda k: cost([*some, k])))
    spent, better = cost(some), True
    while better:
        better = False
        for at in range(count):
            for k in range(len(options)):
                tried = some[:at] + [k] + some[at + 1:]
                if k not in some and cost(tried) < spent - 1e-9:
                    some, spent, better = tried, cost(tried), True
    return sorted(some)


def best_common(sheet, p, count, dot=0.1, options=COMMON, walls=None):
    """The `count` common filaments (name, hex code) that show the sheet best, in the order of the list. Filament isn't
    sold in every colour the picture has, so these are the ones to load into the printer. On V-ridges, `walls` is
    picture B, and the filaments suit both pictures."""
    if not FEWEST <= count <= MOST:
        raise ValueError(f"Choose {FEWEST} to {MOST} filament colours.")
    for one in (sheet, walls or sheet):
        if one.width * p.rows != one.height * p.cols:
            raise ValueError(f"This picture doesn't divide into {p.rows} x {p.cols} square tiles.")
    if walls is None:
        faces = cut_faces(sheet, p, dots(p, dot)[0]).reshape(-1, 3)
    else:
        faces = np.concatenate([np.asarray(one.convert("RGB"), np.float32).reshape(-1, 3) for one in (sheet, walls)])
    points, weight = gather(faces, lab(faces / 255).astype(np.float32))
    return [options[k] for k in pick(points, weight, lab(from_hex([code for _, code in options]) / 255), count)]


def kmeans(points, weight, count, tries=8, steps=100):
    """Weighted k-means, started the k-means++ way from a fixed seed, so the same picture always gets the same colours."""
    rng = np.random.default_rng(0)
    best, cost = points[:count], np.inf
    for _ in range(tries):
        centres = points[[rng.choice(len(points), p=weight / weight.sum())]]
        while len(centres) < count:
            far = weight * ((points[:, None] - centres[None]) ** 2).sum(-1).min(axis=1)
            if far.sum() <= 0:
                break
            centres = np.vstack([centres, points[rng.choice(len(points), p=far / far.sum())]])
        for _ in range(steps):
            near = ((points[:, None] - centres[None]) ** 2).sum(-1).argmin(axis=1)
            moved = np.array([np.average(points[near == k], axis=0, weights=weight[near == k]) if (near == k).any() else centres[k]
                              for k in range(len(centres))])
            settled = np.allclose(moved, centres, atol=1e-3)
            centres = moved
            if settled:
                break
        spent = weight @ ((points[:, None] - centres[None]) ** 2).sum(-1).min(axis=1)
        if spent < cost:
            best, cost = centres, spent
    return best


def nearest(seen, inks):
    """The palette colour closest to every dot. A tie goes to the first."""
    return (-2 * seen @ inks.T + (inks ** 2).sum(axis=1)).argmin(axis=-1).astype(np.uint8)


def without_specks(labels, count, dot):
    """A picture in filament colours with fewer, larger patches, so there is less to print. `dot` is mm a dot.

    Each colour is blurred a little and every dot takes the strongest one. Then every patch that is still smaller than
    SPECK takes the colours around it. A picture made only of specks is left as it was."""
    parts = np.stack([ndimage.gaussian_filter((labels == k).astype(np.float32), SOFTEN / dot, mode="nearest") for k in range(count)])
    out = parts.argmax(axis=0).astype(labels.dtype)
    speck = np.zeros(out.shape, bool)
    for k in range(count):
        patch, _ = ndimage.label(out == k)
        speck |= (np.bincount(patch.ravel())[patch] * dot ** 2 < SPECK) & (patch > 0)
    if speck.all():
        return labels
    i, j = ndimage.distance_transform_edt(speck, return_distances=False, return_indices=True)
    return out[i, j]


def clean(labels, count, reach, steps=12):
    """Give every dot in a patch too narrow to print the colour of the nearest patch that is wide enough.

    A patch is wide enough where a disc of radius `reach` fits inside it. Discs can't reach right into a square corner, so
    dots a little beyond them count too: as far as the corner of a square of discs, and one dot more. Taking out a speck
    or sliver can leave another, so this repeats until nothing changes. A few dots can stay where three colours, or two
    and a corner of the face, meet in points: none of the colours is wide enough there to take them.

    Nothing depends on which way up the face is: turning it and then cleaning it gives the same as cleaning it and then
    turning it."""
    labels = labels.copy()
    if reach <= 0:
        return labels
    for _ in range(steps):
        far = _far(labels, count, reach)
        if np.isinf(far).all():  # nothing on this face is wide enough: all of it takes its most common colour
            labels[:] = np.bincount(labels.ravel(), minlength=count).argmax()
            break
        narrow = _own(far, labels) > _slack(reach)
        best = far[:, narrow].argmin(axis=0)
        if (best == labels[narrow]).all():
            break
        labels[narrow] = best
    return labels


def narrow(labels, count, reach):
    """Dots in a patch too narrow to print. Hardly any should be left after `clean`."""
    if reach <= 0:
        return np.zeros(labels.shape, bool)
    return _own(_far(labels, count, reach), labels) > _slack(reach)


def _slack(reach):
    return reach * np.sqrt(2) + 1


def _own(far, labels):
    return np.take_along_axis(far, labels[None].astype(np.intp), axis=0)[0]


def _far(labels, count, reach):
    """colours x n x n: how far every dot is from the middle of the nearest disc of each colour that fits inside its own
    colour. Infinite for a colour with no room for a disc.

    The edge of the face isn't the edge of a patch, so a disc may hang over it a little: just enough to reach into a
    square corner of the face. A strip along the edge must still be nearly as wide as anywhere else."""
    over = int(reach) - int(reach / np.sqrt(2))
    cut = np.s_[over + 1:-over - 1, over + 1:-over - 1]
    out = np.full((count, *labels.shape), np.inf)
    for k in np.unique(labels):
        padded = np.pad(np.pad(labels == k, over, constant_values=True), 1, constant_values=False)
        fits = ndimage.distance_transform_edt(padded) > reach
        if fits.any():
            out[k] = ndimage.distance_transform_edt(~fits)[cut]
    return out

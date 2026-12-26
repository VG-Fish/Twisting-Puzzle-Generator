"""The owner's own pictures: checking them in, and fitting them to the sheet. Needs no image model."""
import hashlib
import io
import re
import subprocess
import tempfile
import warnings
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from core import inks
from core.lid import Lid, middle
from generate import fit
from generate.files import write

BIGGEST = 60 * 2**20   # bytes in one file
SIDE = 1536            # pixels kept along the longest side; the generator works at about 512
SMALLEST = 64
NAME = re.compile(r"[0-9a-f]{16}\.png")


def read(data):
    """A picture from the bytes of a file, the right way up. Raises ValueError with a plain reason."""
    if len(data) > BIGGEST:
        raise ValueError(f"That file is too big. Use one under {BIGGEST // 2**20} MB.")
    try:
        image = _open(data)
    except Image.DecompressionBombError:
        raise ValueError("That picture has too many pixels. Make it smaller first.") from None
    except (OSError, SyntaxError, ValueError):
        image = _open_as_mac(data)
    if min(image.size) < SMALLEST:
        raise ValueError(f"That picture is too small. Use one at least {SMALLEST} pixels across.")
    if max(image.size) > 8 * min(image.size):
        raise ValueError("That picture is too long and thin to make a character from.")
    image.thumbnail((SIDE, SIDE), Image.Resampling.LANCZOS)
    return image


def _open(data):
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        try:
            image = Image.open(io.BytesIO(data))
            image.draft("RGB", (SIDE * 2, SIDE * 2))  # lets a huge JPEG load at a smaller size
            image = ImageOps.exif_transpose(image)    # phones store a turned photo plus a note saying so
        except Image.DecompressionBombWarning:
            raise Image.DecompressionBombError from None
    if image.mode[0] in "IF":  # deeper than 8 bits a pixel, which Pillow would otherwise cut off at white
        levels = np.asarray(image, np.float64)
        top = 65535 if image.mode.startswith("I;16") else max(levels.max(), 1)
        image = Image.fromarray((np.clip(np.nan_to_num(levels) / top, 0, 1) * 255).round().astype(np.uint8))
    see_through = "A" in image.getbands() or "transparency" in image.info
    return image.convert("RGBA" if see_through else "RGB")


def _open_as_mac(data):
    """macOS can read kinds Pillow can't, such as the HEIC photos iPhones take."""
    with tempfile.TemporaryDirectory() as folder:
        source, made = Path(folder) / "picture", Path(folder) / "picture.png"
        source.write_bytes(data)
        try:
            subprocess.run(["sips", "-s", "format", "png", str(source), "--out", str(made)], capture_output=True, timeout=60, check=True)
            return _open(made.read_bytes())
        except (OSError, SyntaxError, ValueError, subprocess.SubprocessError, Image.DecompressionBombError):
            raise ValueError("That file isn't a picture this app can read. Try a PNG or JPEG.") from None


def add(project, data):
    """Keep a picture in the project. It is named after its contents, so it can never change later."""
    made = io.BytesIO()
    read(data).save(made, "PNG")
    name = hashlib.sha256(made.getvalue()).hexdigest()[:16] + ".png"
    folder = Path(project) / "inputs"
    folder.mkdir(parents=True, exist_ok=True)
    if not (folder / name).exists():
        write(folder / name, lambda f: f.write_bytes(made.getvalue()))
    return name


def get(project, name):
    if not NAME.fullmatch(name) or not (Path(project) / "inputs" / name).is_file():
        raise ValueError(f"The picture {name!r} isn't in this project's inputs folder. Add it again.")
    with Image.open(Path(project) / "inputs" / name) as file:
        file.load()
        return file.copy()


def fitted(config, project, choice=0):
    """The given pictures, scaled, placed and toned for the sheet: {"a": ..., "b": ...}, and how well that went.
    Empty if the project uses words alone."""
    p, puzzle = config.picture, config.puzzle
    given = {v: get(project, name) for v, name in (("a", p.image_a), ("b", p.image_b)) if name}
    if not given:
        return {}, {}
    # A see-through background takes the other picture's background, so the two start out alike.
    solid = [i for i in given.values() if i.mode == "RGB"]
    behind = fit.edge_colour(solid[0]) if solid else fit.PLAIN
    given = {v: fit.flatten(i, behind) for v, i in given.items()}
    px = p.tile_px(puzzle)
    if len(given) == 1:
        (view, image), = given.items()
        return {view: fit.fit_one(image, puzzle.rows, puzzle.cols, px)}, {}
    if p.ridged or p.inked:  # neither has to make room for the other
        return {v: fit.crop(i, fit.fullest(i, puzzle.rows, puzzle.cols, choice), (puzzle.cols * px, puzzle.rows * px)) for v, i in given.items()}, {}
    if p.insets:
        small, big = p.smaller, "a" if p.smaller == "b" else "b"
        if p.lidded:
            place = middle(puzzle.rows, puzzle.cols, p.inset_size)
            found = fit.under_lid(given[big], given[small], puzzle.rows, puzzle.cols, px, place, choice, back=small == "a")
            return {big: found.big, small: found.small}, {"kept": found.kept, "across": place.across}
        found = fit.inset(given[big], given[small], puzzle.rows, puzzle.cols, px, p.inset_size, p.centred, choice, back=small == "a")
        return {big: found.big, small: found.small}, {"kept": found.kept, "across": found.place[2]}
    found = fit.fit(given["a"], given["b"], puzzle.rows, puzzle.cols, px, p.evenness, choice, p.apart if p.keeps else 0)
    return {"a": found.a, "b": found.b}, {"agreement": found.agreement}


def lid(config, given):
    """The plug and the frame that go with these fitted pictures, or None if the puzzle has no lid."""
    p, puzzle = config.picture, config.puzzle
    if not p.lidded:
        return None
    small, big = p.smaller, "a" if p.smaller == "b" else "b"
    place = middle(puzzle.rows, puzzle.cols, p.inset_size)
    plug, frame = fit.lid_art(given[big], given[small], puzzle.rows, puzzle.cols, place)
    return Lid(place, big, {big: plug, small: frame})


def walls(config, given):
    """The picture for the steep walls of saw-blade tiles, or None if the tiles are flat."""
    return given["b"] if config.picture.ridged else None


def two_inks(config, given):
    """The sheet with a picture in each ink, as it looks in daylight."""
    a, b = (fit.pixels(given[v]) for v in "ab")
    return fit.to_image(inks.sheet(a, b, config.puzzle.rows, config.puzzle.cols, config.picture.yellow))


def mixed(config, project, ready=None):
    """The two given pictures made into one sheet, as view A, with no generator. A quick look at how well they
    go together. Returns the sheet, and how well: their agreement, the share of detail kept (by both, or by the large
    one), and how many tiles across the small one is. ready is what `fitted` gave for them, if that is known already."""
    p, puzzle = config.picture, config.puzzle
    if not (p.image_a and p.image_b):
        raise ValueError("Add a picture of each character first.")
    given, found = ready or fitted(config, project)
    found = {"agreement": None, "kept": None, "across": None} | found
    if p.ridged:  # nothing to join: view B has a picture of its own, see `walls`
        return given["a"], found
    if p.inked:
        return two_inks(config, given), found
    if p.insets:
        owner = fit.owner_of(fit.solid(given[p.smaller]), puzzle.rows, puzzle.cols, p.smaller)
        a, b = fit.pixels(given["a"]), fit.pixels(given["b"])
        return fit.to_image(fit.lay(a, b, owner, puzzle.rows, puzzle.cols)), found
    if p.keeps:
        a, b = fit.pixels(given["a"]), fit.pixels(given["b"])
        owner, kept = fit.share_out(a, b, puzzle.rows, puzzle.cols, p.balance)
        return fit.to_image(fit.join(a, b, owner, puzzle.rows, puzzle.cols)), found | {"kept": min(kept)}
    sheet = fit.blend(given["a"], given["b"], puzzle.rows, puzzle.cols, p.balance)
    return fit.to_image(fit.lift(fit.pixels(sheet), p.contrast)), found

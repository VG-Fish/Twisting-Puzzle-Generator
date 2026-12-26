"""Create and reopen self-contained two-picture puzzle revisions."""

import argparse
import hashlib
import json
import os
import re
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from PIL import Image

from core.config import Config, Picture, load, read, save
from core.params import Puzzle
from core.printer import PrintSettings
from generate import inputs

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
ART = ("summer.jpg", "winter.jpg")
VIEWS = ("a.png", "b.png")
LIMIT = 24 * 2**20


def current(project: Path) -> Path | None:
    try:
        name = (project / "current").read_text(encoding="ascii")
    except FileNotFoundError:
        return None
    return project / name if re.fullmatch(r"[a-f0-9]{32}", name) and (project / name).is_dir() else None


def publish(project: Path, config: Config, pictures: tuple[bytes, bytes], seed: int = 1,
            print_settings: dict | None = None) -> Path:
    project.mkdir(parents=True, exist_ok=True)
    revision = project / uuid4().hex
    with TemporaryDirectory(dir=project) as folder:
        stage = Path(folder) / "revision"
        stage.mkdir()
        save(config, stage / "config.json")
        for name, data in zip(VIEWS, pictures, strict=True):
            (stage / name).write_bytes(data)
        (stage / "seed").write_text(str(seed), encoding="ascii")
        if print_settings is not None:
            (stage / "print.json").write_text(json.dumps(print_settings), encoding="utf-8")
        stage.rename(revision)
        pointer = Path(folder) / "current"
        pointer.write_text(revision.name, encoding="ascii")
        os.replace(pointer, project / "current")
    return revision


def png(image: Image.Image) -> bytes:
    output = BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


def _square(data: bytes, crop: tuple[float, float, float]) -> bytes:
    """The cropped picture a puzzle keeps."""
    x, y, zoom = crop
    image = inputs.read(data)
    width, height = image.size
    side = min(width, height) / zoom
    left, upper = (width - side) * x, (height - side) * y
    if image.mode == "RGBA":
        background = Image.new("RGB", image.size, "white")
        background.paste(image, mask=image.getchannel("A"))
        image = background
    return png(image.resize((1024, 1024), Image.Resampling.LANCZOS, (left, upper, left + side, upper + side)))


# Most visitors to the hosted app start with the example. Only its pictures are remembered, never a visitor's own.
_example_square = lru_cache(maxsize=8)(_square)


@lru_cache(maxsize=1)
def _example_art() -> tuple[bytes, ...]:
    return tuple((EXAMPLES / name).read_bytes() for name in ART)


def example() -> tuple[bytes, ...]:
    """The example's two pictures as a puzzle keeps them, uncropped."""
    return tuple(_example_square(data, (0.5, 0.5, 1.0)) for data in _example_art())


def create(project: Path, pictures: tuple[bytes, bytes],
           crops: tuple[tuple[float, float, float], tuple[float, float, float]]) -> Path:
    first, second = ((_example_square if data in _example_art() else _square)(data, crop)
                     for data, crop in zip(pictures, crops, strict=True))
    names = [hashlib.sha256(data).hexdigest()[:16] + ".png" for data in (first, second)]
    config = Config(Puzzle(ridge_width=10, ridge_tip=0.8), Picture(own="vridges", image_a=names[0], image_b=names[1]))
    return publish(project, config, (first, second))


def validate_import(config: Config, pictures: tuple[bytes, bytes]) -> tuple[bytes, bytes]:
    p = config.puzzle
    if p.rows != p.cols or not 2 <= p.rows <= 8 or not 20 <= p.tile <= 65 or p.rows * p.tile > 400:
        raise ValueError("Open a square V-ridge puzzle with 2-8 rows and tiles from 20 to 65 mm, up to 400 mm across.")
    if config.picture.ridges != "v" or p.problems():
        raise ValueError("The project needs valid diagonal V-ridge geometry.")
    out = []
    for data in pictures:
        image = inputs.read(data)
        if image.width != image.height:
            raise ValueError("Both project pictures must be square.")
        out.append(png(image.convert("RGB")))
    return out[0], out[1]


def export_project(revision: Path) -> bytes:
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for name in ("config.json", *VIEWS, "seed", "print.json"):
            if (revision / name).is_file():
                archive.writestr(name, (revision / name).read_bytes())
    return output.getvalue()


def reopen(project: Path, data: bytes) -> Path:
    if len(data) > LIMIT:
        raise ValueError("The project archive is too large.")
    allowed = ("config.json", *VIEWS, "seed", "print.json")
    try:
        with ZipFile(BytesIO(data)) as archive:
            entries = [entry for entry in archive.infolist() if entry.filename in allowed]
            if len({entry.filename for entry in entries}) != len(entries) or sum(e.file_size for e in entries) > LIMIT:
                raise ValueError("The project archive is too large or has duplicate files.")
            files = {entry.filename: archive.read(entry) for entry in entries}
        config = read(json.loads(files["config.json"]))
        pictures = validate_import(config, (files["a.png"], files["b.png"]))
        raw_seed = files.get("seed", b"1").decode("ascii")
        if not re.fullmatch(r"[0-9]{1,18}", raw_seed):
            raise ValueError("The project number is invalid.")
        settings = json.loads(files.get("print.json", b"null"))
        if settings is not None:
            settings = validate_print(settings)
    except (BadZipFile, KeyError, OSError, RuntimeError, UnicodeError) as error:
        raise ValueError("Choose a complete Twisting Squares project archive.") from error
    return publish(project, config, pictures, int(raw_seed), settings)


def validate_print(snapshot: dict) -> dict:
    if not isinstance(snapshot, dict):
        raise ValueError("The saved print settings are invalid.")
    setup = PrintSettings.model_validate(snapshot.get("settings", snapshot))
    slots = snapshot.get("slots", [])
    if (not isinstance(slots, list) or len(slots) > setup.slots
            or any(not isinstance(code, str) or code not in setup.inventory for code in slots)
            or len(set(slots)) != len(slots)):
        raise ValueError("The saved print slots are invalid.")
    return {"settings": setup.model_dump(), "slots": slots}


def print_snapshot(revision: Path) -> dict | None:
    try:
        return validate_print(json.loads((revision / "print.json").read_text(encoding="utf-8")))
    except FileNotFoundError:
        return None


def known_slots(revision: Path, setup: PrintSettings) -> list[str]:
    """The spools chosen the last time, if only the confirmation of the bed has changed since."""
    saved = print_snapshot(revision)
    same = saved and saved["settings"] == {**setup.model_dump(), "confirmed": saved["settings"]["confirmed"]}
    return saved["slots"] if saved and same else []


def save_print(revision: Path, setup: PrintSettings, slots: list[str] | None) -> None:
    settings = setup.model_dump()
    previous = print_snapshot(revision)
    if slots is None and previous and previous["settings"] == settings:
        slots = previous["slots"]
    with TemporaryDirectory(dir=revision) as work:
        temporary = Path(work) / "print.json"
        temporary.write_text(json.dumps({"settings": settings, "slots": slots or []}), encoding="utf-8")
        os.replace(temporary, revision / "print.json")


def copy_prototype(project: Path, source: Path) -> Path:
    seed = json.loads((source / "chosen.json").read_text(encoding="utf-8"))["candidate"]
    if type(seed) is not int or not 0 <= seed < 10**18:
        raise ValueError("Select a finished V-ridge candidate in the prototype first.")
    folder = source / "candidates" / str(seed)
    config = load(folder / "config.json")
    pictures = validate_import(config, ((folder / "a.png").read_bytes(), (folder / "b.png").read_bytes()))
    return publish(project, config, pictures, seed)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--pictures", nargs=2, type=Path, metavar=("A", "B"))
    source.add_argument("--example", action="store_true")
    source.add_argument("--prototype", type=Path)
    source.add_argument("--open", type=Path)
    args = parser.parse_args()
    try:
        if args.prototype:
            result = copy_prototype(args.project, args.prototype)
        elif args.open:
            result = reopen(args.project, args.open.read_bytes())
        else:
            a, b = args.pictures or [EXAMPLES / name for name in ART]
            result = create(args.project, (a.read_bytes(), b.read_bytes()), ((.5, .5, 1), (.5, .5, 1)))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")
    print(result)


if __name__ == "__main__":
    main()

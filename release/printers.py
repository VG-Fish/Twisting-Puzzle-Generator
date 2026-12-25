"""Rebuild the bundled printer list from OrcaSlicer's machine profiles.

Check out a release of https://github.com/OrcaSlicer/OrcaSlicer, then run this from twist-puzzle:
uv run python ../release/printers.py CHECKOUT TAG
"""
import json
import re
import sys
from pathlib import Path

REPO = "https://github.com/OrcaSlicer/OrcaSlicer"
OUT = Path(__file__).resolve().parents[1] / "twist-puzzle" / "core" / "printer_catalog.py"
SKIP = {"Custom", "OrcaArena", "OrcaFilamentLibrary"}  # generic, duplicate or filament-only groups
MAKERS = {"BBL": "Bambu Lab"}  # folders that shorten the maker's name
# Belt printers tilt the layers, and these two modes print the same part twice.
UNUSUAL = re.compile(r"belt|(copy|mirror) mode", re.IGNORECASE)


def resolve(name: str, profiles: dict[str, dict]) -> dict:
    """A profile with the settings it inherits filled in."""
    own = profiles[name]
    parent = own.get("inherits")
    return {**(resolve(parent, profiles) if parent in profiles else {}), **own}


def rectangle(points: list[str]) -> tuple[float, float] | None:
    """Width and depth, if these corners are an upright rectangle."""
    try:
        corners = {(float(x), float(y)) for x, y in (point.split("x") for point in points)}
    except ValueError:
        return None
    xs, ys = sorted({x for x, _ in corners}), sorted({y for _, y in corners})
    if len(points) != 4 or len(corners) != 4 or len(xs) != 2 or len(ys) != 2:
        return None
    return xs[1] - xs[0], ys[1] - ys[0]


def blocked(profile: dict) -> bool:
    """Whether part of the bed is out of reach. The plate layout uses the whole rectangle."""
    area = profile.get("bed_exclude_area") or []
    return len(set([area] if isinstance(area, str) else area) - {""}) > 1 or bool(profile.get("extruder_printable_area"))


def printers(root: Path):
    for index in sorted(root.glob("*.json")):
        folder = root / index.stem
        if index.stem in SKIP or not (folder / "machine").is_dir():
            continue
        files = {}
        for file in sorted((folder / "machine").rglob("*.json")):
            profile = json.loads(file.read_text(encoding="utf-8-sig"))
            if profile.get("type") == "machine":
                files[profile["name"]] = profile, file
        profiles = {name: profile for name, (profile, _) in files.items()}
        for name, (own, file) in files.items():
            profile = resolve(name, profiles)
            nozzle = profile.get("nozzle_diameter") or []
            size = rectangle(profile.get("printable_area") or [])
            model = re.sub(r"\s+", " ", profile.get("printer_model") or "").strip()
            if (own.get("instantiation") != "true" or not model or UNUSUAL.search(model) or size is None or blocked(profile)
                    or {float(one) for one in ([nozzle] if isinstance(nozzle, str) else nozzle)} != {.4}):
                continue
            maker = MAKERS.get(index.stem, index.stem)
            if maker.lower() not in model.lower():
                model = f"{maker} {model}"
            yield model, *size, float(profile["printable_height"]), file.relative_to(root).as_posix()


def main() -> None:
    checkout, tag = Path(sys.argv[1]), sys.argv[2]
    found = {}
    for model, width, depth, height, path in printers(checkout / "resources" / "profiles"):
        if 10 < width <= 1500 and 10 < depth <= 1500 and 0 < height <= 1500:
            found.setdefault(model, (width, depth, height, path))
    rows = "".join(f"    ({name!r}, {w:g}, {d:g}, {h:g}, {path!r}),\n"
                   for name, (w, d, h, path) in sorted(found.items(), key=lambda row: row[0].lower()))
    OUT.write_text(
        '"""Printers with a plain rectangular bed, written by release/printers.py. Do not edit by hand."""\n'
        f'SOURCE = "{REPO}/blob/{tag}/resources/profiles/"\nREVISION = "OrcaSlicer {tag} machine profile"\n'
        f"# name, width, depth, height in mm, profile\nMACHINES = [\n{rows}]\n", encoding="utf-8")
    print(f"Wrote {len(found)} printers to {OUT.name}.")


if __name__ == "__main__":
    main()

"""The release app's 3D models, built once per puzzle shape and then given each visitor's pictures.

The shapes don't depend on the pictures, and take most of the time. So each model is made once with two blank
pictures, and those are swapped for JPEGs, which are far smaller to send to a phone than PNGs.
"""
import json
import struct
from dataclasses import replace
from functools import lru_cache
from io import BytesIO

from PIL import Image

from core.config import Config, Filament
from core.project import png
from export.glb import puzzle_glb
from export.jigsaw import matching_bases_glb, model_glb
from export.jigsaw_clearance import clearance_model

QUALITY = 90
KINDS = ("preview", "loose", "clearance", "bases")


def jpeg(data: bytes, side: int | None = None) -> bytes:
    """A picture for showing on a screen, made `side` pixels wide and high if asked. Full-resolution colour keeps the edges of the ridges clean."""
    out = BytesIO()
    with Image.open(BytesIO(data)) as image:
        picture = image.convert("RGB")
        if side:
            picture = picture.resize((side, side), Image.Resampling.LANCZOS)
        picture.save(out, "JPEG", quality=QUALITY, subsampling=0, optimize=True)
    return out.getvalue()


def model(kind: str, config: Config, seed: int, a: bytes, b: bytes) -> bytes:
    """One of KINDS as the bytes of a .glb file, with JPEGs `a` and `b` as its pictures."""
    # Every pair of pictures shares one shape, so leave their names out of what it is remembered by.
    plain = replace(config, picture=replace(config.picture, image_a="a.png", image_b="b.png"), filament=Filament())
    blank = _blank(kind, plain, seed)
    return blank if kind == "bases" else _with_pictures(blank, a, b)


@lru_cache(maxsize=8)
def _blank(kind, config, seed):
    if kind == "bases":
        return matching_bases_glb(config, seed)
    side = config.puzzle.rows * config.puzzle.cols
    first, second = (Image.new("RGB", (side, side), colour) for colour in ("black", "white"))
    if kind == "preview":
        return puzzle_glb(config.puzzle, first, walls=second, ridges="v")
    a, b = png(first), png(second)
    if kind == "loose":
        return model_glb(config, seed, a, b, full_color=True)
    return clearance_model(config, seed, a, b)[0]


def _with_pictures(glb, a, b):
    """Put two JPEGs in place of the pictures in a .glb file: A is always the first one written."""
    size = struct.unpack_from("<I", glb, 12)[0]
    tree, data = json.loads(glb[20:20 + size]), glb[28 + size:]
    pictures = {image["bufferView"]: new for image, new in zip(tree["images"], (a, b), strict=True)}
    for image in tree["images"]:
        image["mimeType"] = "image/jpeg"
    packed = bytearray()
    for i, view in enumerate(tree["bufferViews"]):
        start = view.get("byteOffset", 0)
        part = pictures.get(i) or data[start:start + view["byteLength"]]
        view.update(byteOffset=len(packed), byteLength=len(part))
        packed += part + bytes(-len(part) % 4)
    tree["buffers"][0]["byteLength"] = len(packed)
    text = json.dumps(tree, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    return b"".join([struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(packed)), struct.pack("<I4s", len(text), b"JSON"), text,
                     struct.pack("<I4s", len(packed), b"BIN\0"), packed])

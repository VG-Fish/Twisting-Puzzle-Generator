"""Build the matched ridge caps and pinned carriers from the clearance outlines."""

import json
import math
from dataclasses import asdict, replace
from functools import lru_cache
from hashlib import sha256
from io import BytesIO

import numpy as np
import trimesh
from PIL import Image
from trimesh.exchange.gltf import export_glb
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

from core import filament
from core.jigsaw import _local_footprints, clearance_design, matching_bases
from core.ridges import AWAY, SEAT, build_vridges, on_b, seen_at, shape, top
from core.tiles import hinges
from core.twist import pose
from export.glb import BODY, _finer, _in_place, _pick, _pin, _shift, _tile_settings
from export.print3d import to_mesh


def _model_key(config, seed, a, b):
    # Change the revision when the construction or clearance check changes.
    fields = (2, seed, asdict(config.puzzle), asdict(config.filament), sha256(a).hexdigest(), sha256(b).hexdigest())
    return sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()


def saved_model(folder, config, seed, a, b):
    """Reuse the CLI export if it was generated from these exact inputs."""
    try:
        report = json.loads((folder / "clearance.json").read_text())
        if report["model_key"] == _model_key(config, seed, a, b) and report["clearance"]["continuous"] is True:
            data = (folder / "clearance.glb").read_bytes()
            if sha256(data).hexdigest() == report["glb_sha256"]:
                return data
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def adjusted_pieces(config, seed):
    """The certified outlines and the complete ridged solids in tile coordinates."""
    if config.picture.ridges != "v":
        raise ValueError("Choose a finished diagonal V-ridge candidate in the editor.")
    return _adjusted_geometry(config.puzzle, seed)


@lru_cache(maxsize=2)
def _adjusted_geometry(p, seed):
    cuts, clearance = clearance_design(p, seed)
    carriers = list(matching_bases(p, seed, cuts=cuts))
    local = list(_local_footprints(p, cuts))
    width = shape(p).width
    extent = max(abs(v) for _, _, cut in local for v in cut.bounds())
    # A tab can extend beyond the old square. Extend the field without changing its pitch or height.
    field = replace(p, tile=math.ceil(2 * extent / width) * width + p.face_gap, ridge_width=width)
    ridges = [build_vridges(0, c, field) for c in (0, 1)]
    pieces = []
    for (r, c, cut), (_, _, carrier) in zip(local, carriers, strict=True):
        prism = cut.extrude(p.plate + top(p) + 1)
        pieces.append((r, c, cut, carrier + (ridges[(r + c) % 2] ^ prism)))
    return pieces, clearance


@lru_cache(maxsize=1)
def clearance_model(config, seed, a, b):
    """Return the GLB assembly and the exact polygons and clearance data used to build it."""
    p = config.puzzle
    pieces, clearance = adjusted_pieces(config, seed)
    paint = _materials(config.filament, a, b)

    scene = trimesh.Scene()
    seat = p.plate - min(config.filament.depth, p.plate / 2)
    scene.metadata.update(puzzle=asdict(p), clearance=clearance, cap_seat=seat,
                          ridges={"seat": SEAT, "away": AWAY, "top": top(p)})
    report = {"candidate": seed, "units": "mm", "puzzle": asdict(p), "clearance": clearance, "pieces": []}

    for r, c, cut, solid in pieces:
        name = f"tile_{r}_{c}"
        x, y, _ = pose(r, c, 0, p)
        report["pieces"].append({"row": r, "column": c, "center_at_0": [x, y],
                                 "contours": [points.tolist() for points in cut.to_polygons()]})
        scene.graph.update(frame_to=name, matrix=_shift(x, y, 0))
        cap, base = solid.split_by_plane([0, 0, 1], seat)
        for part in (cap, base):
            if len(part.decompose()) != 1:
                raise ValueError(f"The adjusted piece at row {r + 1}, column {c + 1} does not form one solid per layer.")
        _part(scene, f"{name}_matching_base", name, to_mesh(base), BODY)

        cap_name = f"{name}_cap"
        scene.graph.update(frame_to=cap_name, frame_from=name, matrix=_shift(0, 0, seat))
        mesh = to_mesh(cap)
        upper = mesh.face_normals[:, 2] > 1e-6
        roof = _finer(_pick(mesh, upper))
        b_side = on_b(roof.face_normals, r, c, "v")
        body = _pick(mesh, ~upper)
        body.apply_translation([0, 0, -seat])
        _part(scene, f"{cap_name}_body", cap_name, body, BODY)
        for label, angle, faces, material in zip(("a", "b"), (0, 90), (~b_side, b_side), paint, strict=True):
            slope = _pick(roof, faces)
            uv = seen_at(_in_place(slope, r, c, angle, p), p)
            slope.apply_translation([0, 0, -seat])
            _part(scene, f"{cap_name}_face_{label}", cap_name, slope, material, uv)

    scene.geometry["pin"] = _pin(_tile_settings(p))
    for n, hinge in enumerate(hinges(p), 1):
        sx, sy = hinge.corner
        scene.graph.update(frame_to=f"pin_{n}", frame_from="tile_{}_{}".format(*hinge.grip), geometry="pin",
                           matrix=_shift(sx * p.tile / 2, sy * p.tile / 2, -(hinge.layer + 1) * p.layer))
    data = export_glb(scene, include_normals=False)
    report.update(model_key=_model_key(config, seed, a, b), glb_sha256=sha256(data).hexdigest())
    return data, report


def _materials(settings, a, b):
    images = []
    for data in (a, b):
        with Image.open(BytesIO(data)) as image:
            images.append(image.convert("RGB"))
    if settings.on:
        pixels = [np.asarray(image) for image in images]
        seen = [filament.lab(rgb / 255) for rgb in pixels]
        given = filament.read_colours(settings.filaments)
        palette = filament.choose(np.concatenate([rgb.reshape(-1, 3) for rgb in pixels]),
                                  np.concatenate([colours.reshape(-1, 3) for colours in seen]),
                                  settings.colours, filament.from_hex(given) if given else None)
        inks = filament.lab(palette / 255)
        images = [Image.fromarray(palette[filament.nearest(colours, inks)].astype(np.uint8)) for colours in seen]
    return [PBRMaterial(name=f"Picture {label}", baseColorTexture=image, roughnessFactor=1.0, metallicFactor=0.0)
            for label, image in zip(("A", "B"), images, strict=True)]


def _part(scene, name, parent, mesh, material, uv=None):
    mesh.visual = TextureVisuals(uv=uv, material=material)
    scene.add_geometry(mesh, node_name=name, geom_name=name, parent_node_name=parent)

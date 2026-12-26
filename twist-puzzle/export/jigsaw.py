"""Cut a two-picture V-ridge sheet into jigsaw pieces and export it in millimetres.

    uv run python -m export.jigsaw
"""

import argparse
import json
from dataclasses import asdict, replace
from functools import lru_cache, partial
from io import BytesIO
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import CrossSection
from PIL import Image
from trimesh.exchange.gltf import export_glb
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

from core import filament
from core.config import load
from core.jigsaw import footprints, matching_bases, twist_contacts
from core.ridges import AWAY, SEAT, build_vridges, on_b, seen_at, shape, top
from core.twist import pose
from export.filament import EDGE, SPACING, mesh_of, ridge_colours, write_3mf
from export.glb import BODY, _finer, _in_place, _pick, _shift
from export.jigsaw_cura import DEFAULT_BED, cura_files
from export.print3d import to_mesh
from generate.files import write


def _layout(config):
    p = config.puzzle
    if p.rows != p.cols or p.rows < 2 or p.tile <= 0 or not 0 < p.face_gap < p.tile / 8:
        raise ValueError("The jigsaw needs a square grid with a gap smaller than an eighth of the tile width.")
    if config.picture.ridges != "v":
        raise ValueError("Choose a finished diagonal V-ridge candidate in the editor.")
    # One even tile maps the B faces for a quarter-turn around the centre of the whole jigsaw.
    return replace(p, rows=1, cols=1, tile=p.tile * p.cols, ridge_width=shape(p).width)


def _sheet(config, a, b):
    layout, f = _layout(config), config.filament
    palette = filament.read_colours(f.filaments) if f.on else filament.BLACK_AND_WHITE
    colours = f.colours if f.on else len(palette)
    with Image.open(BytesIO(a)) as first, Image.open(BytesIO(b)) as second:
        done = filament.reduce_ridged(first, second, layout, colours, palette, f.narrowest, f.dot)
    return layout, done


def _piece_cuts(layout, cuts):
    height = layout.plate + top(layout) + 1
    return (cut.extrude(height) for cut in cuts)


def _ridged_sheet(layout):
    ridges = build_vridges(0, 0, layout)
    edge = layout.tile - layout.face_gap
    base = CrossSection.square([edge, edge], center=True).extrude(layout.plate)
    return base + ridges


@lru_cache(maxsize=2)
def model_glb(config, seed, a, b, *, full_color=False):
    if full_color:
        layout = _layout(config)
        paints = []
        for data in (a, b):
            with Image.open(BytesIO(data)) as image:
                paints.append(PBRMaterial(baseColorTexture=image.convert("RGB"), metallicFactor=0.0, roughnessFactor=1.0))
        return _glb(config.puzzle, layout, seed, paints, _ridged_sheet(layout), full_color=True)
    layout, done = _sheet(config, a, b)
    return _glb(config.puzzle, layout, seed, done, _ridged_sheet(layout))


@lru_cache(maxsize=2)
def matching_bases_glb(config, seed):
    _layout(config)
    scene = trimesh.Scene()
    # Origin of each mesh aligns with the corresponding carrier and its pins in puzzle_glb.
    for r, c, solid in matching_bases(config.puzzle, seed):
        name = f"tile_{r}_{c}_matching_base"
        scene.add_geometry(to_mesh(solid), geom_name=name, node_name=name)
    return export_glb(scene, include_normals=False)


def _glb(p, layout, seed, done, sheet, *, full_color=False):
    scene = trimesh.Scene()
    cuts = footprints(p, seed)
    scene.metadata.update(puzzle=asdict(p), ridges={"seat": SEAT, "away": AWAY, "top": top(layout)}, outlines=[],
                          twist_contacts=twist_contacts(p, cuts))
    paint = None if full_color else PBRMaterial(name="ridged picture", baseColorTexture=done.picture(),
                                               metallicFactor=0.0, roughnessFactor=1.0)
    for (r, c), cut, section in zip(np.ndindex(p.rows, p.cols), _piece_cuts(layout, cuts), cuts, strict=True):
        name = f"tile_{r}_{c}"
        x, y, _ = pose(r, c, 0, p)
        mesh = to_mesh(sheet ^ cut)
        upper = mesh.face_normals[:, 2] > 1e-6
        scene.graph.update(frame_to=name, matrix=_shift(x, y, 0))
        outline = section.to_polygons()[0]
        scene.metadata["outlines"].append((outline - [x, y]).round(4).tolist())
        b_side = on_b(mesh.face_normals, 0, 0, "v") if full_color else np.zeros(len(upper), dtype=bool)
        for label, faces in (("body", ~upper), ("face", upper & ~b_side), ("b_face", upper & b_side)):
            if not faces.any():
                continue
            part = _pick(mesh, faces)
            material, uv = BODY, None
            if full_color and label != "body":
                second = label == "b_face"
                part = _finer(part)
                uv = seen_at(_in_place(part, 0, 0, 90 if second else 0, layout), layout)
                material = done[int(second)]
            elif label == "face":
                uv = part.vertices[:, :2] / layout.tile + 0.5
                material = paint
            part.visual = TextureVisuals(uv=uv, material=material)
            part.apply_translation([-x, -y, 0])
            node = f"{name}_{label}"
            scene.add_geometry(part, node_name=node, geom_name=node, parent_node_name=name)
    return export_glb(scene, include_normals=False)


def _print_parts(p, layout, seed, done, sheet):
    count = len(done.palette)
    ridges, base = sheet.split_by_plane([0, 0, 1], p.plate - filament.LAYER)
    materials = ridge_colours(ridges, done.strips[0, 0], count, layout, done.laid, -45)
    light = int(np.argmax(filament.lab(done.palette / 255)[:, 0]))
    materials[light] = base if materials[light] is None else base + materials[light]
    for cut in _piece_cuts(layout, footprints(p, seed)):
        parts = [None if solid is None else solid ^ cut for solid in materials]
        low_x, low_y, _, high_x, high_y, _ = cut.bounding_box()
        yield [None if part is None or part.is_empty() else part.translate([-low_x, -low_y, 0]) for part in parts], high_x - low_x, high_y - low_y


def _plates(pieces, count, bed):
    """Separate loose pieces on the print bed with at least SPACING between their bounding boxes."""
    plate = [[] for _ in range(count)]
    x = y = EDGE
    depth = 0.0
    for parts, width, height in sorted(pieces, key=lambda piece: -piece[2]):
        if max(width, height) > bed - 2 * EDGE:
            raise ValueError("A jigsaw piece is wider than the print bed.")
        if x + width + EDGE > bed:
            x, y, depth = EDGE, y + depth + SPACING, 0.0
        if y + height + EDGE > bed:
            yield plate
            plate = [[] for _ in range(count)]
            x = y = EDGE
        for k, part in enumerate(parts):
            if part is not None:
                plate[k].append(part.translate([x, y, 0]))
        x += width + SPACING
        depth = max(depth, height)
    yield plate


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export the chosen V-ridge pictures as a jigsaw.")
    parser.add_argument("--project", type=Path, default=Path("projects/default"))
    parser.add_argument("--candidate", type=int)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--clearance", action="store_true", help="Export adjusted outlines and the pinned assembly.")
    modes.add_argument("--cura", action="store_true", help="Export solid 3MF print plates for the adjusted jigsaw.")
    parser.add_argument("--bed", type=float, default=DEFAULT_BED, help="Square bed size in mm for --cura.")
    parser.add_argument("--out", type=Path, help="Folder for the exported files.")
    args = parser.parse_args(argv)
    seed = args.candidate if args.candidate is not None else json.loads((args.project / "chosen.json").read_text())["candidate"]
    candidate = args.project / "candidates" / str(seed)
    config = load(candidate / "config.json")
    folder = args.out or args.project / "exports" / f"jigsaw-{seed}"
    if args.cura:
        plates = cura_files(config, seed, args.bed)
        folder = folder if args.out else folder / "cura"
        folder.mkdir(parents=True, exist_ok=True)
        for name, data in plates:
            path = folder / name
            write(path, lambda part, data=data: part.write_bytes(data))
            print(path, flush=True)
        return

    a, b = ((candidate / f"{view}.png").read_bytes() for view in ("a", "b"))
    if args.clearance:
        from export.jigsaw_clearance import clearance_model

        model, report = clearance_model(config, seed, a, b)
        folder.mkdir(parents=True, exist_ok=True)
        for name, data in (("clearance.glb", model), ("clearance.json", (json.dumps(report, indent=2) + "\n").encode())):
            path = folder / name
            write(path, lambda part, data=data: part.write_bytes(data))
            print(path, flush=True)
        return

    layout, done = _sheet(config, a, b)
    sheet = _ridged_sheet(layout)
    folder.mkdir(parents=True, exist_ok=True)
    glb = folder / "jigsaw.glb"
    write(glb, lambda part: part.write_bytes(_glb(config.puzzle, layout, seed, done, sheet)))
    print(glb, flush=True)
    pieces = _print_parts(config.puzzle, layout, seed, done, sheet)
    codes = [filament.to_hex(rgb) for rgb in done.palette]
    for i, plate in enumerate(_plates(pieces, len(codes), config.filament.bed), 1):
        path = folder / f"pieces-{i}.3mf"
        bodies = [(code, code, mesh_of(solids)) for code, solids in zip(codes, plate, strict=True) if solids]
        write(path, partial(write_3mf, bodies=bodies, title=f"Jigsaw {seed}, plate {i}"))
        print(path, flush=True)


if __name__ == "__main__":
    main()

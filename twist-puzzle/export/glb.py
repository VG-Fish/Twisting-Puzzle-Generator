"""The 3D model for the viewer: the real print solids in millimetres, with the picture on their faces.

    uv run python -m export.glb     # rewrite the positions the viewer's tests check against
"""
import json
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path
from typing import cast

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont
from trimesh.exchange.gltf import export_glb
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

from core import inks
from core.lid import build_plug, frame_parts, outside
from core.params import Puzzle
from core.ridges import AWAY, SEAT, on_b, seen_at, shape, top
from core.tiles import build_pin, build_tile, hinges
from core.twist import pose
from export.print3d import to_mesh

BODY = PBRMaterial(name="tile", baseColorFactor=[226, 222, 212, 255], metallicFactor=0.0, roughnessFactor=0.85)
LID = PBRMaterial(name="lid", baseColorFactor=[12, 13, 15, 255], metallicFactor=0.0, roughnessFactor=0.8)
PIN = PBRMaterial(name="pin", baseColorFactor=[196, 146, 58, 255], metallicFactor=0.0, roughnessFactor=0.6)
EDGE = 6.0  # mm; the longest edge of a ridge's triangles. The picture is placed at their corners only, and bends with the perspective between them


def puzzle_glb(p, picture, layers=False, lid=None, walls=None, ridges="saw", lamp=False, filament=None, printed=None):
    """The closed sheet showing character A, as the bytes of a .glb file.

    Each tile is a group called tile_<row>_<column>, placed by `pose`. Its pins are inside the
    group, so they turn with it. With layers=True the solids are cut between the hinge layers.
    The two parts of a core.lid.Lid are groups called lid_a and lid_b, after the view they are for.
    Given a picture for the walls, the tiles have ridged tops in the shape `ridges` ("saw" or "v"), with `picture` on
    the faces for view A and `walls` on those for view B. Both are placed so that they look right from the seat in
    core/ridges.py. With lamp=True the picture is in the two inks of
    core/inks.py, and the viewer is told what the blue lamp makes of it. Given the report of a picture in filament
    colours (core/filament.py), the viewer is told which colours it has and how faithful it is. Given `printed`, the
    ridged tiles' tops seen from straight above in the colours they are printed in (core.filament.OnRidges.picture),
    every ridge face shows it where it stands, in place of the pictures seen from the seat.
    """
    if p.problems():
        raise ValueError(" ".join(p.problems()))
    for one in (picture, walls or picture):
        if one.width * p.rows != one.height * p.cols:
            raise ValueError(f"This picture doesn't divide into {p.rows} x {p.cols} square tiles.")
    if printed is not None and printed.width * p.rows != printed.height * p.cols:
        raise ValueError(f"The printed tops don't divide into {p.rows} x {p.cols} square tiles.")
    paint, other = (PBRMaterial(name=name, baseColorTexture=one.convert("RGB"), metallicFactor=0.0, roughnessFactor=1.0)
                    for name, one in (("picture", picture), ("picture on the walls", walls or picture)))
    tops = None if printed is None else PBRMaterial(name="printed tops", baseColorTexture=printed.convert("RGB"), metallicFactor=0.0,
                                                    roughnessFactor=1.0)
    scene = trimesh.Scene()
    scene.metadata["puzzle"] = asdict(p)
    if walls:
        scene.metadata["ridges"] = {"seat": SEAT, "away": AWAY, "height": shape(p).height, "shape": ridges,
                                    "top": top(p) if ridges == "v" else shape(p).height}  # height places the pictures; top is how high they reach
    if lamp:
        scene.metadata["lamp"] = {"bands": inks.BANDS.tolist(), "tint": inks.TINT.tolist()}
    if filament:
        scene.metadata["filament"] = filament
    solids = {kind: _tile_parts(_tile_settings(p), *kind, layers, ridges if walls else None) for kind in ((0, 0), (0, 1), (1, 0), (1, 1))}
    for kind, (parts, *_) in solids.items():
        for name, mesh in parts.items():
            scene.geometry[f"{name}_{kind[0]}{kind[1]}"] = mesh
    scene.geometry["pin"] = _pin(_tile_settings(p))

    for r in range(p.rows):
        for c in range(p.cols):
            tile, kind = f"tile_{r}_{c}", (r % 2, c % 2)
            parts, face, steep = solids[kind]
            x, y, _ = pose(r, c, 0, p)
            scene.graph.update(frame_to=tile, matrix=_shift(x, y, 0))
            for name in parts:
                scene.graph.update(frame_to=f"{tile}_{name}", frame_from=tile, matrix=np.eye(4),
                                   geometry=f"{name}_{kind[0]}{kind[1]}")
            def above(mesh, r=r, c=c):  # where each corner is on a picture of the tiles seen from straight above
                x, y = mesh.vertices[:, 0] / p.tile + 0.5, mesh.vertices[:, 1] / p.tile + 0.5
                return np.column_stack([(c + x) / p.cols, (p.rows - 1 - r + y) / p.rows])
            painted = {"face": (face, above(face), paint)}
            if walls and tops is not None:
                painted = {"face": (face, above(face), tops), "steep_face": (steep, above(steep), tops)}
            elif walls:
                painted = {"face": (face, seen_at(_in_place(face, r, c, 0, p), p), paint),
                           "steep_face": (steep, seen_at(_in_place(steep, r, c, 90, p), p), other)}
            for name, (mesh, uv, material) in painted.items():
                scene.geometry[f"{tile}_{name}"] = trimesh.Trimesh(
                    mesh.vertices, mesh.faces, process=False, visual=TextureVisuals(uv=uv, material=material))
                scene.graph.update(frame_to=f"{tile}_{name}", frame_from=tile, matrix=np.eye(4), geometry=f"{tile}_{name}")
    for n, hinge in enumerate(hinges(p)):
        sx, sy = hinge.corner
        scene.graph.update(frame_to=f"pin_{n + 1}", frame_from="tile_{}_{}".format(*hinge.grip), geometry="pin",
                           matrix=_shift(sx * p.tile / 2, sy * p.tile / 2, -(hinge.layer + 1) * p.layer))
    if lid:
        scene.metadata["lid"] = {"outside": outside(p), "plug": lid.plug, **lid.place._asdict()}
        for view, art in lid.art.items():
            scene.graph.update(frame_to=f"lid_{view}", matrix=np.eye(4))
            solids = [build_plug(p, lid.place)] if view == lid.plug else frame_parts(p, lid.place)
            for name, mesh in _lid_parts(p, solids, art).items():
                scene.geometry[f"lid_{view}_{name}"] = mesh
                scene.graph.update(frame_to=f"lid_{view}_{name}", frame_from=f"lid_{view}", matrix=np.eye(4), geometry=f"lid_{view}_{name}")
    return export_glb(scene, include_normals=False)  # so edges are drawn sharp


def _lid_parts(p, solids, art):
    """One part of the lid, with its picture on the top of the first solid."""
    flat, *rest = (to_mesh(solid) for solid in solids)
    top = np.all(np.isclose(flat.triangles[:, :, 2], p.plate + p.lid_plate, atol=1e-4), axis=1)
    face = _pick(flat, top)
    body = cast(trimesh.Trimesh, trimesh.util.concatenate([_pick(flat, ~top), *rest]))
    uv = face.vertices[:, :2] / (p.cols * p.tile, p.rows * p.tile) + 0.5
    paint = PBRMaterial(name="lid picture", baseColorTexture=art.convert("RGB"), metallicFactor=0.0, roughnessFactor=1.0)
    body.visual = TextureVisuals(material=LID)
    return {"body": body, "face": trimesh.Trimesh(face.vertices, face.faces, process=False, visual=TextureVisuals(uv=uv, material=paint))}


def _in_place(mesh, r, c, degrees, p):
    """The corners of part of a tile, where they are at this twist angle."""
    x, y, turn = pose(r, c, degrees, p)
    return mesh.vertices @ trimesh.transformations.rotation_matrix(np.radians(turn), [0, 0, 1])[:3, :3].T + [x, y, 0]


def _shift(x, y, z):
    return trimesh.transformations.translation_matrix([x, y, z])


def _tile_settings(p):
    """The grid doesn't change the solids, so leave it out of what they are remembered by."""
    return Puzzle(**{**asdict(p), "rows": 2, "cols": 2})


@lru_cache(maxsize=64)
def _tile_parts(p, r, c, layers, ridges):
    """The named parts of one tile, and its printed face on its own. On a ridged tile the face is its ridges, in two
    parts: the faces for view A, then those for view B (the steep walls of a saw-blade)."""
    solid, parts = build_tile(r, c, p, ridges), {}
    whole = to_mesh(solid)
    if ridges:  # below its face it is the same as a flat tile
        tops = _plain(solid.split_by_plane([0, 0, 1], p.plate)[0])
        tops = _finer(_pick(tops, ~np.all(np.isclose(tops.triangles[:, :, 2], p.plate, atol=1e-4), axis=1)))  # leave out the cut itself
        b = on_b(tops.face_normals, r, c, ridges)
        return _tile_parts(p, r, c, layers, None)[0], _pick(tops, ~b), _pick(tops, b)
    top = np.all(np.isclose(whole.triangles[:, :, 2], p.plate, atol=1e-4), axis=1)
    if layers:
        plate, below = solid.split_by_plane([0, 0, 1], 0)
        mesh = _plain(plate)
        parts["plate"] = _pick(mesh, ~np.all(np.isclose(mesh.triangles[:, :, 2], p.plate, atol=1e-4), axis=1))
        for n in range(4):
            if n < 3:
                piece, below = below.split_by_plane([0, 0, 1], -(n + 1) * p.layer)
            else:
                piece = below
            parts[f"layer_{n}"] = _plain(piece)
    else:
        parts["body"] = _pick(whole, ~top)
    for mesh in parts.values():
        mesh.visual = TextureVisuals(material=BODY)
    return parts, _pick(whole, top), None


@lru_cache(maxsize=64)
def _pin(p):
    mesh = to_mesh(build_pin(p))
    mesh.visual = TextureVisuals(material=PIN)
    return mesh


def _plain(solid):
    """A layer can be in several pieces, which is fine here: it is only for looking at."""
    m = solid.to_mesh()
    return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=True)


def _finer(mesh):
    """The same surface in triangles no longer than EDGE along any side."""
    vertices, faces = trimesh.remesh.subdivide_to_size(mesh.vertices, mesh.faces, EDGE)
    return trimesh.Trimesh(vertices, faces, process=True)


def _pick(mesh, triangles):
    return mesh.submesh([np.flatnonzero(triangles)], append=True, repair=False)


def numbered_picture(p, px=None):
    """A stand-in picture for testing. Every tile has its number, an arrow pointing up and its own colour."""
    px = px or max(32, min(192, 2048 // max(p.rows, p.cols)))
    sheet = Image.new("RGB", (p.cols * px, p.rows * px))
    draw = ImageDraw.Draw(sheet)
    for r in range(p.rows):
        for c in range(p.cols):
            x, y, across, down = c * px, r * px, c / max(1, p.cols - 1), r / max(1, p.rows - 1)
            fill = (round(40 + 150 * across), round(70 + 60 * (1 - down)), round(90 + 120 * down))
            draw.rectangle([x, y, x + px - 1, y + px - 1], fill=fill)
            draw.polygon([(x + px * .5, y + px * .08), (x + px * .62, y + px * .24), (x + px * .38, y + px * .24)], fill="white")
            number = str(r * p.cols + c + 1)
            draw.text((x + px / 2, y + px * .58), number, fill="white", anchor="mm",
                      font=ImageFont.load_default(px * (.5 if len(number) < 3 else .36)))
    return sheet


def expected_poses():
    """Where every tile should be, at four angles on four grids, from core/twist.py."""
    cases = []
    for p in (Puzzle(), Puzzle(rows=3, cols=5, tile=42.0), Puzzle(rows=2, cols=2, tile=20.0), Puzzle(rows=6, cols=3)):
        angles = {str(deg): {f"tile_{r}_{c}": [float(v) for v in pose(r, c, deg, p)]
                             for r in range(p.rows) for c in range(p.cols)} for deg in (0, 30, 45, 90)}
        cases.append({"rows": p.rows, "cols": p.cols, "tile": p.tile, "angles": angles})
    return cases


if __name__ == "__main__":
    path = Path("web/tests/poses.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(expected_poses(), indent=1) + "\n")
    print(path)

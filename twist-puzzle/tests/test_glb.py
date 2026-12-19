import io
import itertools
import json
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pytest
import trimesh
from PIL import Image

from core.params import Puzzle
from core.tiles import build_pin, build_tile, hinges, place_pin, place_tile
from core.twist import pose
from export.glb import expected_poses, numbered_picture, puzzle_glb

GRIDS = [Puzzle(), Puzzle(rows=3, cols=5, tile=42.0), Puzzle(rows=2, cols=2, layer=3.5)]


def read(data):
    scene = trimesh.load_scene(io.BytesIO(data), file_type="glb")
    return scene, set(scene.graph.nodes)


def part(scene, name):
    """A part of the file, where the file puts it."""
    move, geometry = scene.graph[name]
    mesh = scene.geometry[geometry].copy()
    mesh.apply_transform(move)
    return mesh


@pytest.mark.parametrize("p", GRIDS)
def test_every_tile_and_pin_is_there_by_name(p):
    scene, names = read(puzzle_glb(p, numbered_picture(p)))
    tiles = {f"tile_{r}_{c}" for r, c in itertools.product(range(p.rows), range(p.cols))}
    assert tiles <= names
    assert len([n for n in names if n.startswith("pin_")]) == len(hinges(p))


@pytest.mark.parametrize("p", GRIDS)
def test_the_parts_are_the_printed_solids_in_their_places(p):
    scene, _ = read(puzzle_glb(p, numbered_picture(p)))
    for r, c in itertools.product(range(p.rows), range(p.cols)):
        body, face = part(scene, f"tile_{r}_{c}_body"), part(scene, f"tile_{r}_{c}_face")
        whole = trimesh.Trimesh(body.vertices, body.faces) + trimesh.Trimesh(face.vertices, face.faces)
        whole.merge_vertices()
        want = place_tile(build_tile(r, c, p), r, c, 0, p)
        assert whole.is_watertight
        assert np.isclose(whole.volume, want.volume(), rtol=1e-4)
        assert np.allclose(whole.bounds.ravel(), want.bounding_box(), atol=1e-3)
        assert np.allclose(face.vertices[:, 2], p.plate, atol=1e-4)
    for n, hinge in enumerate(hinges(p)):
        want = place_pin(build_pin(p), hinge, 0, p)
        assert np.allclose(part(scene, f"pin_{n + 1}").bounds.ravel(), want.bounding_box(), atol=1e-3)


def test_pins_turn_with_the_tile_that_grips_them():
    p = Puzzle()
    scene, _ = read(puzzle_glb(p, numbered_picture(p)))
    for n, hinge in enumerate(hinges(p)):
        assert scene.graph.transforms.parents[f"pin_{n + 1}"] == "tile_{}_{}".format(*hinge.grip)


@pytest.mark.parametrize("p", GRIDS)
def test_each_face_shows_its_own_part_of_the_picture(p):
    """Read the colour under each face's corners and compare with the tile it should come from."""
    px, picture = 32, np.zeros((p.rows * 32, p.cols * 32, 3), np.uint8)
    for r, c in itertools.product(range(p.rows), range(p.cols)):
        picture[r * px:(r + 1) * px, c * px:(c + 1) * px] = [40 * r, 40 * c, 9]
        picture[r * px:r * px + px // 2, c * px:c * px + px // 2, 2] = 200  # marks the top left
    scene, _ = read(puzzle_glb(p, Image.fromarray(picture)))
    for r, c in itertools.product(range(p.rows), range(p.cols)):
        face = scene.geometry[scene.graph[f"tile_{r}_{c}_face"][1]]
        image = np.asarray(face.visual.material.baseColorTexture.convert("RGB"))
        for (x, y, _), (u, v) in zip(face.vertices, face.visual.uv, strict=True):
            row, col = (1 - v) * image.shape[0], u * image.shape[1]  # trimesh measures v from the bottom
            inward = image[int(row + np.sign(y) * 2), int(col - np.sign(x) * 2)]
            assert tuple(inward) == (40 * r, 40 * c, 200 if x < 0 < y else 9)


def test_the_file_carries_the_settings_it_was_built_from():
    p = Puzzle(rows=3, cols=5, tile=42.0)
    data = puzzle_glb(p, numbered_picture(p))
    tree = json.loads(data[20:20 + int.from_bytes(data[12:16], "little")])
    assert tree["scenes"][0]["extras"]["puzzle"] == asdict(p)
    assert len(tree["images"]) == 1  # one picture shared by all the tiles, not a copy for each


def test_layers_are_the_same_solids_cut_between_the_hinges():
    p = Puzzle()
    scene, names = read(puzzle_glb(p, numbered_picture(p), layers=True))
    for r, c in itertools.product(range(2), range(2)):
        pieces = [part(scene, f"tile_{r}_{c}_{n}") for n in ("layer_0", "layer_1", "layer_2", "layer_3")]
        for n, piece in enumerate(pieces):
            assert piece.is_watertight
            assert np.allclose(piece.bounds[:, 2], [-(n + 1) * p.layer, -n * p.layer], atol=1e-3)
        plate = (p.tile - p.face_gap) ** 2 * p.plate
        assert np.isclose(sum(m.volume for m in pieces) + plate, build_tile(r, c, p).volume(), rtol=1e-3)
    assert "pin_24" in names


def test_a_picture_of_the_wrong_shape_is_refused():
    with pytest.raises(ValueError, match="3 x 5"):
        puzzle_glb(Puzzle(rows=3, cols=5), Image.new("RGB", (64, 64)))


def test_settings_that_cannot_be_built_are_refused():
    with pytest.raises(ValueError, match="too small for its hinges"):
        puzzle_glb(replace(Puzzle(), tile=15.0), Image.new("RGB", (64, 64)))


@pytest.mark.parametrize("rows, cols", [(4, 4), (2, 9), (12, 11)])
def test_numbered_tiles_all_look_different(rows, cols):
    p = Puzzle(rows=rows, cols=cols)
    picture = np.asarray(numbered_picture(p))
    px = picture.shape[0] // rows
    assert picture.shape[:2] == (rows * px, cols * px)
    tiles = {picture[r * px:(r + 1) * px, c * px:(c + 1) * px].tobytes() for r in range(rows) for c in range(cols)}
    assert len(tiles) == rows * cols


def test_the_viewer_is_tested_against_current_positions():
    """If this fails, run: uv run python -m export.glb"""
    saved = json.loads(Path("web/tests/poses.json").read_text())
    assert saved == expected_poses()
    case = next(c for c in saved if c["rows"] == 3 and c["cols"] == 5)
    p = Puzzle(rows=3, cols=5, tile=case["tile"])
    for deg, tiles in case["angles"].items():
        assert set(case["angles"]) == {"0", "30", "45", "90"}
        for name, place in tiles.items():
            _, r, c = name.split("_")
            assert np.allclose(place, pose(int(r), int(c), float(deg), p))

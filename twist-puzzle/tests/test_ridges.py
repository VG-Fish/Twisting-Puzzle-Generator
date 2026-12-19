"""Ridged tile tops, saw-blades and V-ridges: the solids, the pictures on them, candidates and the server. None of this
needs the image model."""
import itertools
import json
from dataclasses import replace

import numpy as np
import pytest
from PIL import Image

from core.config import Config, Picture, changed, load, save
from core.params import Puzzle
from core.ridges import AWAY, SEAT, build_ridges, build_vridges, on_b, seen_at, shape, top
from core.tiles import build_tile, place_tile
from core.twist import pose, sign
from export.glb import EDGE, numbered_picture, puzzle_glb
from export.print3d import to_mesh
from export.proof import main as proof_main
from generate import fit, inputs, run
from generate.model import NoModel
from tests.test_fit import saved
from tests.test_glb import part, read
from tests.test_inset import large, little
from tests.test_motion import collisions, random_puzzles, smallest_gap
from tests.test_server import model, project, settings, web  # noqa: F401

SOLIDS = [Puzzle(), Puzzle(rows=8, cols=8, tile=25.0), Puzzle(rows=3, cols=5, tile=42.0), Puzzle(rows=2, cols=3, plate=0.8, ridge_width=2.0),
          Puzzle(rows=2, cols=2, tile=22.0, ridge_width=25.0, ridge_height=2.5, ridge_lean=15.0), Puzzle(rows=2, cols=2, ridge_lean=0.0),
          Puzzle(ridge_tip=0.8), Puzzle(rows=2, cols=2, ridge_width=12.5, ridge_tip=3.0)]
KINDS = list(itertools.product(range(2), range(2)))
SHAPES = ["saw", "v"]


def highest(p, ridges):
    """How high the ridges reach above the plate. Only V-ridges have rounded tips."""
    return top(p) if ridges == "v" else shape(p).height
TWO = Picture(image_a="0123456789abcdef.png", image_b="fedcba9876543210.png")


# ---- The solids

def test_a_whole_number_of_ridges_fits_on_every_tile():
    assert shape(Puzzle())[:2] == (8, pytest.approx(6.2)) and shape(Puzzle(tile=25.0)).count == 4
    for p in SOLIDS:
        count, width, height, under = shape(p)
        assert count * width == pytest.approx(p.tile - p.face_gap) and height == pytest.approx(width * p.ridge_height) and 0 <= under < width


@pytest.mark.parametrize("p", [*SOLIDS, *random_puzzles(10, seed=3)], ids=lambda p: f"{p.tile:.0f}mm-{p.plate:.1f}")
@pytest.mark.parametrize("r, c", KINDS)
@pytest.mark.parametrize("ridges", SHAPES)
def test_a_ridged_tile_is_one_watertight_piece_with_the_same_hinges(p, r, c, ridges):
    flat, tile = build_tile(r, c, p), build_tile(r, c, p, ridges)
    assert to_mesh(tile).volume > flat.volume()  # to_mesh refuses loose pieces and holes
    assert (flat - tile).volume() < 1e-3  # nothing is taken away
    extra = tile - flat
    assert extra.bounding_box()[2] >= p.plate - 1e-3  # and nothing is added below the face
    half = (p.tile - p.face_gap) / 2
    assert np.allclose(extra.bounding_box(), [-half, -half, p.plate, half, half, p.plate + highest(p, ridges)], atol=1e-3)
    if p.ridge_tip:  # rounding only takes away, so the tips can't reach anything the sharp ones didn't
        assert (tile - build_tile(r, c, replace(p, ridge_tip=0.0), ridges)).volume() < 1e-3


@pytest.mark.parametrize("r, c", KINDS)
def test_every_wall_faces_the_seat_after_the_twist(r, c):
    p = Puzzle()
    for degrees, wanted in ((0, (-sign(r, c), 0)), (90, (0, -1))):
        mesh = to_mesh(place_tile(build_ridges(r, c, p), r, c, degrees, p))
        sideways = mesh.face_normals[(np.abs(mesh.face_normals[:, 2]) < np.sin(np.radians(p.ridge_lean)) + 1e-3)
                                     & (np.abs(mesh.face_normals @ [*wanted, 0]) > 0.5) & (mesh.triangles_center[:, 2] > p.plate)]
        assert len(sideways) >= 2 * shape(p).count and (sideways @ [*wanted, 0] > 0.9).all()


@pytest.mark.parametrize("r, c", KINDS)
@pytest.mark.parametrize("tip", [0.0, 0.8])
def test_each_face_of_a_v_ridge_faces_the_seat_in_one_view_only(r, c, tip):
    """The seat is to the south. Before the twist the faces for A lean towards it and those for B away from it, and after
    the twist the other way round. The two kinds of face are the same size. A rounded tip is split along its top, half
    to each view, and none of it lies level."""
    p = Puzzle(ridge_tip=tip)
    mesh = to_mesh(build_vridges(r, c, p))
    normals, areas = mesh.face_normals[mesh.triangles_center[:, 2] > p.plate], mesh.area_faces[mesh.triangles_center[:, 2] > p.plate]
    b, steep = on_b(normals, r, c, "v"), np.cos(np.arctan(2 * p.ridge_height))
    slopes, crest = np.isclose(normals[:, 2], steep, atol=1e-6), normals[:, 2] > steep + 1e-6
    assert areas[slopes].sum() > areas.sum() / 2 and (slopes | crest | (np.abs(normals[:, 2]) < 1e-6)).all()  # faces, tips, and ends
    assert crest.any() == (tip > 0) and (normals[crest, 2] < 1 - 1e-6).all()
    assert areas[crest & b].sum() == pytest.approx(areas[crest & ~b].sum(), rel=1e-6)
    for degrees, shown in ((0, ~b), (90, b)):
        turn = np.radians(pose(r, c, degrees, p)[2])
        towards = -(normals[:, :2] @ [np.sin(turn), np.cos(turn)])  # how much each face leans to the south, once turned
        assert (towards[shown] > -1e-6).all() and (towards[~shown] < 1e-6).all()
        assert (towards[shown & slopes] > 0.6).all() and (towards[~shown & slopes] < -0.6).all()
    assert areas[b].sum() == pytest.approx(areas[~b].sum(), rel=1e-6)


@pytest.mark.parametrize("p", [Puzzle(), Puzzle(rows=3, cols=5), Puzzle(rows=3, cols=3, tile=25.0), *random_puzzles(5, seed=4)],
                         ids=lambda p: f"{p.rows}x{p.cols}-{p.tile:.0f}mm")
@pytest.mark.parametrize("ridges", SHAPES)
def test_ridged_tiles_never_collide_or_rub(p, ridges):
    assert collisions(p, range(91), ridges) == []
    assert smallest_gap(p, range(0, 91, 15), ridges) >= min(p.face_gap, p.layer_gap, p.lug_clearance) - 0.02


@pytest.mark.parametrize("change, said", [
    (dict(ridge_width=1.0), "2 to 25 mm wide"), (dict(ridge_width=30.0), "2 to 25 mm wide"), (dict(ridge_height=3.0), "2.5 times"),
    (dict(ridge_lean=20.0), "0 to 15 degrees"), (dict(ridge_height=1.0), "too low"), (dict(ridge_height=1.2, ridge_lean=15.0), "too low"),
    (dict(ridge_tip=2.0), "a quarter as wide")])
def test_ridges_that_cannot_work_are_explained(change, said):
    (message, names), = replace(Puzzle(), **change).checks()
    assert said in message and set(change) <= set(names)


# ---- Where the pictures go

def seat_view(p, points):
    """Points as a person at the table sees them: left to right and up, in shares of the distance."""
    turn = np.radians(SEAT)
    back, up = np.array([0, -np.cos(turn), np.sin(turn)]), np.array([0, np.sin(turn), np.cos(turn)])
    away = points - (back * AWAY + [0, 0, p.plate])
    return np.column_stack([away[:, 0], away @ up]) / -(away @ back)[:, None]


@pytest.mark.parametrize("p", SOLIDS[:3])
def test_every_point_lines_up_with_a_flat_picture_halfway_up_the_ridges(p):
    points = np.random.default_rng(1).uniform([-90, -90, p.plate], [90, 90, p.plate + shape(p).height], (200, 3))
    share, level = seen_at(points, p), p.plate + shape(p).height / 2
    corner, start = seen_at(np.array([[100, 100, level]]), p)[0], seen_at(np.array([[0, 0, level]]), p)[0]
    size = 100 / (corner - start)  # of the picture, in mm
    assert size[0] / size[1] == pytest.approx(p.cols / p.rows)  # its shape is kept
    assert 0 < size[1] - p.rows * p.tile < 1.1 * shape(p).height  # it is larger than the sheet by the ridges' height, no more
    flat = np.column_stack([(share - start) * size, np.full(200, level)])
    assert np.allclose(seat_view(p, points), seat_view(p, flat), atol=1e-9)


@pytest.mark.parametrize("p", [*SOLIDS[:4], SOLIDS[6]])
@pytest.mark.parametrize("layers", [False, True])
@pytest.mark.parametrize("ridges", SHAPES)
def test_the_model_has_picture_a_on_the_faces_for_a_and_b_on_those_for_b(p, layers, ridges):
    """On saw-blades, A is on the slopes and B on the steep walls."""
    a, b = (Image.new("RGB", (p.cols * 16, p.rows * 16), colour) for colour in ("red", "blue"))
    data = puzzle_glb(p, a, layers, walls=b, ridges=ridges)
    scene, names = read(data)
    tree = json.loads(data[20:20 + int.from_bytes(data[12:16], "little")])
    assert tree["scenes"][0]["extras"]["ridges"] == {"seat": SEAT, "away": AWAY, "height": pytest.approx(shape(p).height), "shape": ridges,
                                                         "top": pytest.approx(highest(p, ridges))}
    assert len(tree["images"]) == 2
    flat_scene, flat_names = read(puzzle_glb(p, a, layers))
    assert names - flat_names == {f"tile_{r}_{c}_steep_face" for r, c in itertools.product(range(p.rows), range(p.cols))}
    below = "plate" if layers else "body"
    for r, c in itertools.product(range(p.rows), range(p.cols)):
        assert np.allclose(part(scene, f"tile_{r}_{c}_{below}").bounds, part(flat_scene, f"tile_{r}_{c}_{below}").bounds)
        above = build_tile(r, c, p, ridges).split_by_plane([0, 0, 1], p.plate)[0]
        area = 0
        for name, degrees, colour in (("face", 0, (255, 0, 0)), ("steep_face", 90, (0, 0, 255))):
            mesh = part(scene, f"tile_{r}_{c}_{name}")
            assert mesh.visual.material.baseColorTexture.convert("RGB").getpixel((3, 3)) == colour
            assert (on_b(mesh.face_normals, r, c, ridges) == (name == "steep_face")).all()
            if ridges == "saw":
                facing = mesh.face_normals[:, 0] * sign(r, c)
                assert (facing < -0.9).all() if name == "steep_face" else (facing > -0.1).all()
            sides = np.linalg.norm(mesh.triangles - np.roll(mesh.triangles, 1, axis=1), axis=2)
            assert sides.max() <= EDGE + 1e-6  # small enough for the picture to follow the perspective
            area += mesh.area
            # every corner has the colour of the picture behind it, once its own view is closed
            local = scene.geometry[f"tile_{r}_{c}_{name}"]
            x, y, turn = pose(r, c, degrees, p)
            angle = np.radians(turn)
            spots = local.vertices @ np.array([[np.cos(angle), np.sin(angle), 0], [-np.sin(angle), np.cos(angle), 0], [0, 0, 1]]) + [x, y, 0]
            assert np.allclose(local.visual.uv, seen_at(spots, p), atol=1e-4)
            assert local.visual.uv.min() > -1e-4 and local.visual.uv.max() < 1 + 1e-4  # nothing reaches past the picture
        assert area == pytest.approx(above.surface_area() - (p.tile - p.face_gap) ** 2, rel=1e-3)  # all but the cut


def test_a_picture_for_the_walls_has_to_fit_the_grid_too():
    with pytest.raises(ValueError, match="4 x 4"):
        puzzle_glb(Puzzle(), Image.new("RGB", (64, 64)), walls=Image.new("RGB", (64, 60)))


# ---- The settings

@pytest.mark.parametrize("own, ridges", [("ridges", "saw"), ("vridges", "v")])
def test_ridged_tiles_need_two_pictures_of_your_own(own, ridges):
    ridged = replace(TWO, own=own)
    assert ridged.ridged and ridged.ridges == ridges and not TWO.ridged and TWO.ridges is None
    assert not Picture(own=own).ridged and Picture(own=own).ridges is None
    assert not ridged.paints and Picture().own == "inset" and ridged.keeps
    (message, names), = Config(picture=replace(ridged, touch_up=0.2)).checks()
    assert "touch-up to 0" in message and "picture.own" in names
    one, two = Config(picture=TWO), Config(picture=ridged)
    assert changed(one, two) == ["picture.own"]
    assert changed(two, replace(two, puzzle=Puzzle(ridge_width=5.0))) == []  # the pictures are put on afterwards


# ---- Candidates and the server

@pytest.fixture
def pair(tmp_path):
    return dict(image_a=inputs.add(tmp_path, saved(large())), image_b=inputs.add(tmp_path, saved(little())))


def made(folder, pair, seed=4, rows=4, cols=4, own="ridges", **change):
    config = Config(Puzzle(rows=rows, cols=cols), Picture(**pair, own=own, **change))
    return run.work(run.start(config, seed, folder / "candidates"), NoModel(), log=lambda *_: None)


@pytest.mark.parametrize("grid", [(4, 4), (3, 5)])
@pytest.mark.parametrize("own", ["ridges", "vridges"])
def test_both_pictures_are_whole_and_untouched(tmp_path, pair, grid: tuple[int, int], own):
    folders = [made(tmp_path, pair, seed, *grid, own=own) for seed in (4, 5)]
    for choice, folder in enumerate(folders):
        for view, source in (("a", large()), ("b", little())):
            seen = np.asarray(Image.open(folder / f"{view}.png").convert("RGB")).astype(int)
            want = fit.crop(source, fit.fullest(source, *grid, choice), seen.shape[1::-1])
            assert seen.shape[0] * grid[1] == seen.shape[1] * grid[0] and np.abs(seen - np.asarray(want)).max() <= 1
    first, second = (np.asarray(Image.open(folder / "a.png")) for folder in folders)
    assert not np.array_equal(first, second)
    assert run.estimate(load(folders[0] / "config.json"), NoModel()) == {"rough-in": 0, "clean-up": 0}


def test_each_view_is_scored_against_its_own_picture(tmp_path, pair):
    from generate import score
    folder, seen = made(tmp_path, pair), []

    class Judge:
        def picture(self, image):
            seen.append(np.asarray(image).astype(int))
            return np.array([1.0, 0.0])
    assert score.score(folder, Judge())["against"] == "pictures"
    given_a, given_b, view_a, view_b = seen
    assert np.abs(given_a - view_a).max() <= 1 and np.abs(given_b - view_b).max() <= 1


def extras(answer):
    assert answer.status_code == 200, answer.text
    return json.loads(answer.content[20:20 + int.from_bytes(answer.content[12:16], "little")])["scenes"][0]["extras"]


def colours(answer, name):
    scene, _ = read(answer.content)
    return np.asarray(scene.geometry[f"tile_0_0_{name}"].visual.material.baseColorTexture.convert("RGB")).astype(int)


@pytest.mark.parametrize("own, ridges", [("ridges", "saw"), ("vridges", "v")])
def test_the_combined_pictures_show_on_ridged_tiles(web, project, pair, own, ridges):  # noqa: F811
    ridged = settings(**pair, own=own)
    answer = model(web, ridged, candidate="mine")
    assert extras(answer)["ridges"]["seat"] == SEAT and extras(answer)["ridges"]["shape"] == ridges
    given, _ = inputs.fitted(Config(picture=Picture(**pair, own=own)), project)
    for view, name in (("a", "face"), ("b", "steep_face")):
        assert np.abs(colours(answer, name) - np.asarray(given[view]).astype(int)).max() <= 1
    assert "ridges" not in extras(model(web, ridged))  # the test picture is for flat tiles
    assert "ridges" not in extras(model(web, settings(**pair), candidate="mine"))
    assert set(web.post("/api/fit", json={"config": ridged}).json().values()) == {None}
    assert model(web, settings(**pair, own=own, touch_up=0.2), candidate="mine").status_code == 422
    assert model(web, settings(image_a=pair["image_a"], own=own), candidate="mine").status_code == 409
    assert model(web, settings(**pair, own=own, ridge_height=0.5), candidate="mine").status_code == 422


def test_a_candidate_keeps_its_kind_of_tiles_whatever_the_settings_are_now(web, project, pair):  # noqa: F811
    made(project, pair, 4)
    made(project, pair, 6, own="vridges")
    run.work(run.start(Config(picture=Picture(**pair)), 9, project / "candidates"), NoModel(), log=lambda *_: None)
    found = web.get("/api/project").json()
    assert [(c["seed"], c["ridged"], c["ridges"]) for c in found["candidates"]] == [(4, True, "saw"), (6, True, "v"), (9, False, None)]
    assert sorted(run["kind"] for run in found["runs"]) == ["inset", "ridges", "vridges"]
    for config in (settings(), settings(**pair, own="ridges"), settings(**pair, own="vridges")):
        assert extras(model(web, config, candidate=4))["ridges"]["shape"] == "saw" and "ridges" not in extras(model(web, config, candidate=9))
        assert extras(model(web, config, candidate=6))["ridges"]["shape"] == "v"
    wide = extras(model(web, settings(ridge_width=12.5), candidate=4))["ridges"]["height"]
    assert wide == pytest.approx(2 * shape(Puzzle()).height)
    (project / "candidates" / "4" / "b.png").write_bytes(b"not a picture")
    assert model(web, candidate=4).status_code == 409


def test_there_is_no_paper_proof_of_ridged_tiles(web, project, pair):  # noqa: F811
    made(project, pair, 4)
    made(project, pair, 6, own="vridges")
    for body in (dict(config=settings(), candidate=4), dict(config=settings(), candidate=6),
                 dict(config=settings(**pair, own="ridges"), candidate="mine"), dict(config=settings(**pair, own="vridges"), candidate="mine")):
        answer = web.post("/api/proof", json=body)
        assert answer.status_code == 422 and "saw-blade" in answer.json()["detail"]
    assert web.post("/api/proof", json=dict(config=settings(**pair, own="ridges"))).status_code == 200  # the test picture is flat
    with pytest.raises(SystemExit, match="saw-blade"):
        proof_main(["--project", str(project), "--candidate", "4"])

"""The lid: a plug that completes the large picture, and a frame round the small one. None of this needs the image model."""
import itertools
import json
from dataclasses import replace

import numpy as np
import pytest
from PIL import Image

from core.config import Config, Picture, changed, load, save
from core.lid import Place, build_frame, build_plug, frame_parts, middle, outside
from core.params import Puzzle
from core.tiles import build_pin, build_tile, hinges, place_pin, place_tile
from core.twist import twist
from export.glb import numbered_picture, puzzle_glb
from generate import fit, inputs, run
from generate.model import NoModel
from tests.test_fit import blob, saved
from tests.test_glb import part, read
from tests.test_inset import large, little, noise
from tests.test_server import model, project, settings, web  # noqa: F401

SOLIDS = [Puzzle(), Puzzle(rows=3, cols=5, tile=42.0), Puzzle(rows=6, cols=5, tile=25.0), Puzzle(rows=3, cols=3, lid_plate=2.0, lid_play=0.5, plate=0.8)]
TWO = Picture(image_a="0123456789abcdef.png", image_b="fedcba9876543210.png")


# ---- Where it goes

@pytest.mark.parametrize("rows, cols, share, want", [
    (8, 8, 0.4, (2, 2, 4)), (8, 8, 0.1, (3, 3, 2)), (8, 8, 0.7, (1, 1, 6)), (4, 4, 0.4, (1, 1, 2)), (4, 4, 0.7, (1, 1, 2)),
    (3, 5, 0.4, (1, 2, 1)), (5, 5, 0.7, (1, 1, 3)), (6, 4, 0.5, (2, 1, 2)), (4, 5, 0.5, (1, 1, 2)), (20, 20, 0.4, (6, 6, 8))])
def test_the_small_picture_goes_exactly_in_the_middle(rows, cols, share, want):
    assert middle(rows, cols, share) == want


def test_every_grid_leaves_room_for_a_frame_on_all_sides():
    for rows, cols, share in itertools.product(range(3, 13), range(3, 13), (0.1, 0.4, 0.7)):
        row, col, across = middle(rows, cols, share)
        assert across >= 1 and min(row, col, rows - row - across, cols - col - across) >= 1
        assert (rows - across) % 2 == 0 or (cols - across) % 2 == 0
    for rows, cols in ((2, 2), (2, 8), (8, 2)):
        with pytest.raises(ValueError, match="at least 3 rows"):
            middle(rows, cols, 0.4)


# ---- The solids

def whole_puzzle(p, degrees):
    tiles = [place_tile(build_tile(r, c, p), r, c, degrees, p) for r in range(p.rows) for c in range(p.cols)]
    return tiles + [place_pin(build_pin(p), hinge, degrees, p) for hinge in hinges(p)]


@pytest.mark.parametrize("p", SOLIDS)
@pytest.mark.parametrize("degrees", [0, 90])
def test_both_parts_lie_on_the_closed_puzzle_without_cutting_into_it(p, degrees):
    place = middle(p.rows, p.cols, 0.4)
    for lid in (build_plug(p, place), build_frame(p, place)):
        for solid in whole_puzzle(p, degrees):
            assert (lid ^ solid).volume() < 1e-3
    _, rim = frame_parts(p, place)  # the only part beside the tiles instead of on top of them
    nearest = min(rim.min_gap(solid, 5) for solid in whole_puzzle(p, degrees))
    assert nearest >= min(p.lid_play, p.layer_gap) - 1e-3


@pytest.mark.parametrize("p", SOLIDS)
def test_the_frame_stops_the_puzzle_turning_so_it_has_to_come_off(p):
    frame = build_frame(p, middle(p.rows, p.cols, 0.4))
    assert sum((frame ^ solid).volume() for solid in whole_puzzle(p, 20)) > 1


@pytest.mark.parametrize("p", SOLIDS)
def test_each_part_is_one_solid_of_the_right_size(p):
    place = middle(p.rows, p.cols, 0.4)
    plug, frame = build_plug(p, place), build_frame(p, place)
    for solid in (plug, frame):
        assert len(solid.decompose()) == 1 and solid.volume() > 0
        assert solid.bounding_box()[5] == pytest.approx(p.plate + p.lid_plate)
    side = place.across * p.tile
    assert np.allclose(np.subtract(plug.bounding_box()[3:], plug.bounding_box()[:3]), [side - p.lid_play, side - p.lid_play, p.lid_plate])
    assert np.allclose(np.subtract(frame.bounding_box()[3:5], frame.bounding_box()[:2]), outside(p))
    assert (plug ^ frame).volume() < 1e-6  # the plug fits in the frame's window, to keep the two together
    edge = max(max(abs(v) for v in solid.bounding_box()[axis::3]) - half for solid in whole_puzzle(p, 0)
               for axis, half in ((0, outside(p)[0] / 2), (1, outside(p)[1] / 2)))
    assert edge < 0  # from the front, the frame hides the lugs at the edges


@pytest.mark.parametrize("change, said", [(dict(lid_plate=0.5), "0.8 mm thick"), (dict(lid_play=0.0), "0.1 to 2"), (dict(lid_play=3.0), "0.1 to 2")])
def test_a_lid_that_cannot_be_made_is_explained(change, said):
    assert any(said in problem for problem in replace(Puzzle(), **change).problems())


# ---- The pictures

@pytest.fixture
def pair(tmp_path):
    return dict(image_a=inputs.add(tmp_path, saved(large())), image_b=inputs.add(tmp_path, saved(little())))


def lid_on(sheet, lid, rows, cols):
    """Both views as you see them, with the right part of the lid on each."""
    out = {}
    for view, under in (("a", np.asarray(sheet)), ("b", twist(np.asarray(sheet), rows, cols))):
        seen = Image.fromarray(under)
        seen.paste(lid.art[view], mask=lid.art[view].getchannel("A"))
        out[view] = np.asarray(seen).astype(int)
    return out


@pytest.mark.parametrize("smaller", ["a", "b"])
@pytest.mark.parametrize("grid", [(4, 4), (8, 8), (3, 5)])
def test_with_the_lid_on_both_pictures_are_whole_and_untouched(tmp_path, pair, grid: tuple[int, int], smaller):
    config = Config(Puzzle(rows=grid[0], cols=grid[1]), Picture(**pair, smaller=smaller, lid="frame"))
    given, found = inputs.fitted(config, tmp_path)
    sheet, said = inputs.mixed(config, tmp_path)
    lid, other = inputs.lid(config, given), "b" if smaller == "a" else "a"
    place, px = middle(*grid, 0.4), config.picture.tile_px(config.puzzle)
    assert lid.place == place and lid.plug == other and said["across"] == found["across"] == place.across and 0 < found["kept"] < 1
    seen = lid_on(sheet, lid, *grid)
    assert np.abs(seen[other] - np.asarray(given[other])).max() <= 1
    box = np.s_[place.row * px:(place.row + place.across) * px, place.col * px:(place.col + place.across) * px]
    side = place.across * px
    source = little() if smaller == "b" else large()
    want = fit.crop(source, fit.fullest(source, 1, 1), (max(fit.THUMB, side),) * 2).resize((side, side), Image.Resampling.LANCZOS)
    assert np.abs(seen[smaller][box] - np.asarray(want)).max() <= 1
    frame = np.asarray(lid.art[smaller].getchannel("A"))
    assert frame[box].max() == 0 and (frame == 255).sum() == frame.size - side * side


def test_the_frame_is_a_pattern_of_dimmer_copies(tmp_path, pair):
    for grid, each in (((8, 8), 1), ((4, 4), 2), ((3, 3), 4)):
        config = Config(Puzzle(rows=grid[0], cols=grid[1]), Picture(**pair, lid="frame"))
        given, _ = inputs.fitted(config, tmp_path)
        lid, px = inputs.lid(config, given), config.picture.tile_px(config.puzzle)
        frame = fit.pixels(lid.art["b"])
        assert np.array_equal(frame[:px, :px], frame[:px, px:2 * px]) and np.array_equal(frame[:px, :px], frame[px:2 * px, :px])
        step = px // each
        if each > 1 and px % each == 0:
            assert np.abs(frame[:step, :step] - frame[:step, step:2 * step]).max() < 0.02
        box = fit.pixels(given["b"])[lid.place.row * px:][:lid.place.across * px, lid.place.col * px:][:, :lid.place.across * px]
        assert frame[:px, :px].mean() == pytest.approx(fit.DIM * box.mean(), rel=0.05)


def rim(size=(300, 400), thick=3):
    """A pale subject on a blue background, with a black line round the edge as in a photo of a painting."""
    image = blob(size, (150, 200), 90, "ivory", "royalblue")
    for box in ((0, 0, size[0], thick), (0, size[1] - thick, *size), (0, 0, thick, size[1]), (size[0] - thick, 0, *size)):
        image.paste("black", box)
    return image


def test_a_dark_edge_is_not_carried_on_past_the_picture():
    blue = np.array([65, 105, 225]) / 255
    for window in (fit.Crop(-0.3, 0.1, 0.9, 1.0), fit.Crop(0.1, 0.1, 1.3, 1.0), fit.Crop(0.0, -0.3, 1.0, 0.45), fit.Crop(0.0, 0.55, 1.0, 1.3)):
        p = fit.pixels(fit.crop(rim(), window, (400, 400)))
        left, top, right, bottom = window
        x, y = np.linspace(left, right, 400), np.linspace(top, bottom, 400)
        past = (x[None] < -0.02) | (x[None] > 1.02) | (y[:, None] < -0.02) | (y[:, None] > 1.02)
        inner = past & (np.minimum(x, 1 - x)[None] > 0.05) | past & (np.minimum(y, 1 - y)[:, None] > 0.05)  # leave out the corners
        assert inner.mean() > 0.1 and np.abs(p[inner] - blue).max() < 0.25


def test_a_crop_inside_the_picture_is_exactly_that():
    image = rim()
    assert np.array_equal(np.asarray(fit.crop(image, fit.Crop(0, 0, 1, 1), image.size)), np.asarray(image))


@pytest.mark.parametrize("image", [large(), little(), rim(), noise((512, 64)), noise((64, 512)), Image.new("RGB", (200, 200))])
@pytest.mark.parametrize("grid", [(1, 1), (8, 8), (3, 5)])
def test_with_a_lid_nothing_is_made_up_past_the_edges(image, grid: tuple[int, int]):
    found = [fit.fullest(image, *grid, choice) for choice in range(4)]
    assert len(set(found)) == 4
    for window in found + [fit.fullest(image, *grid, 500)]:
        assert min(window) >= -0.001 and max(window) <= 1.001


@pytest.mark.parametrize("top", [30, 50, 70])
def test_a_head_is_not_cut_off_to_fit_in_more_of_the_body(top):
    person = Image.new("RGB", (300, 400), "navy")
    person.paste("ivory", (20, top + 130, 280, 400))
    person.paste(noise((90, 130)), (105, top))
    assert fit.fullest(person, 8, 8)[1] < top / 400 + 0.01


# ---- The settings

def test_a_lid_only_comes_with_one_large_and_one_small_picture():
    assert not TWO.lidded and replace(TWO, lid="frame").lidded
    assert not any(p.lidded for p in (Picture(lid="frame"), replace(TWO, own="keep", lid="frame"),
                                     replace(TWO, own="redraw", lid="frame")))


@pytest.mark.parametrize("puzzle, picture, said", [
    ({}, dict(lid="box"), '"none" or "frame"'), ({}, dict(lid="frame", touch_up=0.2), "touch-up to 0"), (dict(rows=2), dict(lid="frame"), "at least 3 rows")])
def test_what_a_lid_needs_is_explained_beside_it(puzzle, picture, said):
    (message, names), = Config(Puzzle(**puzzle), replace(TWO, **picture)).checks()
    assert said in message and "picture.lid" in names and not any(name.startswith("puzzle.") for name in names)
    if picture["lid"] == "frame":  # with nothing for a lid to go on, the same settings are fine
        assert Config(Puzzle(**puzzle), Picture(**picture)).problems() == []


def test_changing_the_lid_makes_a_picture_outdated():
    one, two = (Config(picture=replace(TWO, lid=lid)) for lid in ("none", "frame"))
    assert changed(one, two) == ["picture.lid"] and changed(Config(), Config(picture=Picture(lid="frame"))) == []


# ---- Candidates, the model and the server

def made(project, pair, seed=4, **change):
    config = Config(picture=Picture(**pair, lid="frame", **change))
    return run.work(run.start(config, seed, project / "candidates"), NoModel(), log=lambda *_: None)


def test_a_candidate_keeps_the_pictures_for_its_lid(tmp_path, pair):
    folders = [made(tmp_path, pair, seed) for seed in (4, 5)]
    for folder in folders:
        assert {"a.png", "b.png", "lid-a.png", "lid-b.png"} <= {f.name for f in folder.iterdir()}
        sizes = {Image.open(folder / f"{name}.png").size for name in ("a", "b", "lid-a", "lid-b")}
        assert len(sizes) == 1
    one, two = (np.asarray(Image.open(folder / "a.png")) for folder in folders)
    assert not np.array_equal(one, two)  # another crop of the large one
    plain = run.start(Config(picture=Picture(**pair)), 6, tmp_path / "candidates")
    assert not list(plain.glob("lid-*.png"))


def test_a_lid_is_scored_as_it_looks(tmp_path, pair):
    from generate import score
    folder, seen = made(tmp_path, pair), []

    class Judge:
        def picture(self, image):
            seen.append(np.asarray(image).astype(int))
            return np.array([1.0, 0.0])
    score.score(folder, Judge())
    given_a, given_b, view_a, view_b = seen
    assert np.abs(given_a - view_a).max() <= 1 and np.abs(given_b - view_b).max() <= 1


@pytest.mark.parametrize("p", SOLIDS[:3])
@pytest.mark.parametrize("plug", ["a", "b"])
def test_the_model_has_both_parts_with_their_pictures_in_place(p, plug):
    from core.lid import Lid
    place, size = middle(p.rows, p.cols, 0.4), (p.cols * 32, p.rows * 32)
    spots = np.zeros((size[1], size[0], 3), np.uint8)
    for r, c in itertools.product(range(p.rows), range(p.cols)):
        spots[r * 32:(r + 1) * 32, c * 32:(c + 1) * 32] = [30 * r, 30 * c, 99]
    art = Image.fromarray(spots).convert("RGBA")
    scene, names = read(puzzle_glb(p, numbered_picture(p), lid=Lid(place, plug, {"a": art, "b": art})))
    frame = "b" if plug == "a" else "a"
    for view, solid in ((plug, build_plug(p, place)), (frame, build_frame(p, place))):
        assert {f"lid_{view}", f"lid_{view}_body", f"lid_{view}_face"} <= names
        body, face = part(scene, f"lid_{view}_body"), part(scene, f"lid_{view}_face")
        assert np.allclose(np.vstack([body.bounds, face.bounds]).min(0), solid.bounding_box()[:3], atol=1e-3)
        assert np.allclose(np.vstack([body.bounds, face.bounds]).max(0), solid.bounding_box()[3:], atol=1e-3)
        side, cover = place.across * p.tile, p.rows * p.cols * p.tile**2
        assert face.area == pytest.approx((side - p.lid_play) ** 2 if view == plug else cover - side**2, rel=1e-4)
        for (x, y, _), (u, v) in zip(face.vertices, scene.geometry[f"lid_{view}_face"].visual.uv):
            assert (u, v) == pytest.approx((x / (p.cols * p.tile) + 0.5, y / (p.rows * p.tile) + 0.5), abs=1e-4)
    _, plain = read(puzzle_glb(p, numbered_picture(p)))
    assert not any(name.startswith("lid") for name in plain)


@pytest.fixture
def kept(web, project):  # noqa: F811
    return dict(image_a=inputs.add(project, saved(large())), image_b=inputs.add(project, saved(little())))


def lid_of(answer):
    assert answer.status_code == 200, answer.text
    tree = json.loads(answer.content[20:20 + int.from_bytes(answer.content[12:16], "little")])
    return tree["scenes"][0]["extras"].get("lid")


def test_the_lid_shows_with_the_combined_pictures(web, kept):  # noqa: F811
    assert lid_of(model(web, settings(**kept), candidate="mine")) is None
    found = lid_of(model(web, settings(**kept, lid="frame"), candidate="mine"))
    assert (found["row"], found["col"], found["across"], found["plug"]) == (1, 1, 2, "a") and found["outside"] == [211, 211]
    assert lid_of(model(web, settings(**kept, lid="frame", smaller="a"), candidate="mine"))["plug"] == "b"
    assert lid_of(model(web, settings(**kept, lid="frame"))) is None  # the test picture has none
    assert web.post("/api/fit", json={"config": settings(**kept, lid="frame")}).json()["across"] == 2
    for wrong in (dict(lid="box"), dict(lid="frame", rows=2), dict(lid="frame", touch_up=0.2)):
        assert model(web, settings(**kept, **wrong), candidate="mine").status_code == 422
    assert model(web, settings(lid="frame", rows=2)).status_code == 200


def test_the_pictures_are_fitted_once_for_both_the_tiles_and_the_lid(web, kept, monkeypatch):  # noqa: F811
    real, calls = inputs.fitted, []
    monkeypatch.setattr(inputs, "fitted", lambda *given: calls.append(1) or real(*given))
    assert lid_of(model(web, settings(**kept, lid="frame"), candidate="mine")) and len(calls) == 1
    answer = model(web, settings(image_a=kept["image_a"]), candidate="mine")
    assert answer.status_code == 409 and "each character" in answer.json()["detail"]


def test_a_candidate_keeps_its_own_lid_whatever_the_settings_are_now(web, project, kept):  # noqa: F811
    made(project, kept, 4)
    run.work(run.start(Config(picture=Picture(**kept)), 9, project / "candidates"), NoModel(), log=lambda *_: None)
    found = web.get("/api/project").json()["candidates"]
    assert [(c["seed"], c["lid"]) for c in found] == [(4, True), (9, False)]
    for config in (settings(), settings(**kept), settings(**kept, lid="frame", smaller="a", inset_size=0.7)):
        assert lid_of(model(web, config, candidate=4))["plug"] == "a"
        assert lid_of(model(web, config, candidate=9)) is None
    for view in ("lid-a", "lid-b"):
        assert web.get(f"/api/candidates/4/{view}.png").headers["content-type"] == "image/png"
        assert web.get(f"/api/candidates/9/{view}.png").status_code == 404
    (project / "candidates" / "4" / "lid-a.png").write_bytes(b"not a picture")
    answer = model(web, candidate=4)
    assert answer.status_code == 409 and "lid are damaged" in answer.json()["detail"]

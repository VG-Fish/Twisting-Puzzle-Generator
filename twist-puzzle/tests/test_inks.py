"""Two-ink tiles: a picture in each ink, and a blue lamp for the second."""
import json
from dataclasses import replace

import numpy as np
import pytest
from PIL import Image

from core import inks
from core.config import Config, Picture, changed, load
from core.params import Puzzle
from core.twist import twist
from export.glb import puzzle_glb
from export.proof import main as proof_main
from generate import fit, inputs, run
from generate.model import NoModel
from tests.test_fit import saved
from tests.test_inset import large, little
from tests.test_ridges import TWO, colours, extras
from tests.test_server import model, project, settings, web  # noqa: F401


def two(rows=4, cols=4, px=24, seed=3):
    """Two pictures with nothing in common."""
    rng = np.random.default_rng(seed)
    return [np.asarray(Image.fromarray(rng.integers(0, 255, (9, 9, 3), np.uint8)).resize((cols * px, rows * px))) / 255 for _ in "ab"]


def brightness(picture, weights):
    return inks.to_light(picture) @ weights


def alike(one, two):
    return np.corrcoef(one.ravel(), two.ravel())[0, 1]


# ---- The inks

@pytest.mark.parametrize("strength", [0.2, 0.75, 1.0])
def test_daylight_is_as_bright_as_a_and_the_blue_light_is_b(strength):
    a, b = two()
    printed = inks.sheet(a, b, 4, 4, strength)
    assert printed.min() >= 0 and printed.max() <= 1
    for seen, wanted in ((brightness(printed, inks.EYE), a), (inks.to_light(twist(printed, 4, 4))[..., 2], b)):
        tones, screen = inks._tones(wanted), inks.to_screen(seen)
        assert np.abs(screen - np.polyval(np.polyfit(tones.ravel(), screen.ravel(), 1), tones)).max() < 1e-4  # nothing of the other
        assert np.ptp(screen) > 0.15


def test_no_more_ink_than_a_solid_patch_is_needed():
    a, b = two()
    blocked = -np.log10(inks.to_light(inks.sheet(a, b, 4, 4, 1.0)))
    cyan, yellow = np.linalg.lstsq(np.stack([inks.CYAN, inks.YELLOW], 1), blocked.reshape(-1, 3).T, rcond=None)[0]
    for ink in (cyan, yellow):
        assert ink.min() > -1e-6 and ink.max() < 1 + 1e-6
    assert np.allclose(np.outer(cyan, inks.CYAN) + np.outer(yellow, inks.YELLOW), blocked.reshape(-1, 3), atol=1e-6)  # and no other ink


def test_the_lamp_shows_b_only_once_the_tiles_have_turned():
    a, b = two()
    printed = inks.sheet(a, b, 4, 4, 0.75)
    seen = {twisted: inks.under_lamp(twist(printed, 4, 4) if twisted else printed) @ np.ones(3) for twisted in (False, True)}
    assert alike(seen[True], inks._tones(b)) > 0.98 and abs(alike(seen[False], inks._tones(b))) < 0.5


def test_stronger_yellow_makes_b_clearer_under_the_lamp_and_a_paler():
    a, b = two()
    weak, strong = (inks.sheet(a, b, 4, 4, strength) for strength in (0.4, 1.0))
    assert np.ptp(inks.under_lamp(strong)[..., 2]) > 1.3 * np.ptp(inks.under_lamp(weak)[..., 2])
    assert np.ptp(brightness(strong, inks.EYE)) < np.ptp(brightness(weak, inks.EYE))


def test_a_picture_of_one_plain_colour_is_no_trouble():
    plain = np.full((64, 64, 3), 0.5)
    assert np.isfinite(inks.sheet(plain, plain, 4, 4, 0.75)).all()


def test_light_and_screen_values_undo_each_other():
    values = np.linspace(0, 1, 256)
    assert np.allclose(inks.to_screen(inks.to_light(values)), values, atol=1e-6)


# ---- The settings

def test_two_inks_need_two_pictures_of_your_own():
    inked = replace(TWO, own="inks")
    assert inked.inked and not TWO.inked and not Picture(own="inks").inked
    assert not inked.paints and not inked.ridged
    (message, names), = Config(picture=replace(inked, touch_up=0.2)).checks()
    assert "touch-up to 0" in message and "picture.own" in names
    for strength in (0.1, 1.1):
        (message, names), = Config(picture=replace(inked, yellow=strength)).checks()
        assert "from 0.2 to 1" in message and names == ("picture.yellow",)
    config = Config(picture=inked)
    assert changed(config, replace(config, picture=replace(config.picture, yellow=0.5))) == ["picture.yellow"]
    assert changed(Config(), Config(picture=Picture(yellow=0.5))) == []  # it counts only with own pictures


# ---- Candidates and the server

@pytest.fixture
def pair(tmp_path):
    return dict(image_a=inputs.add(tmp_path, saved(large())), image_b=inputs.add(tmp_path, saved(little())))


def made(folder, pair, seed=4, rows=4, cols=4, **change):
    config = Config(Puzzle(rows=rows, cols=cols), Picture(**pair, own="inks", **change))
    return run.work(run.start(config, seed, folder / "candidates"), NoModel(), log=lambda *_: None)


@pytest.mark.parametrize("grid", [(4, 4), (3, 5)])
def test_a_candidate_is_one_flat_sheet_and_what_the_lamp_makes_of_it(tmp_path, pair, grid: tuple[int, int]):
    folders = [made(tmp_path, pair, seed, *grid) for seed in (4, 5)]
    for choice, folder in enumerate(folders):
        a, b = (np.asarray(Image.open(folder / f"{view}.png")).astype(int) for view in "ab")
        assert a.shape[0] * grid[1] == a.shape[1] * grid[0]
        lit = inks.under_lamp(twist(a, *grid) / 255)
        assert np.abs(b - lit * 255).max() <= 2
        for view, seen in (("a", brightness(a / 255, inks.EYE)), ("b", lit[..., 2])):
            source = large() if view == "a" else little()
            want = fit.crop(source, fit.fullest(source, *grid, choice), a.shape[1::-1])
            assert alike(inks.to_screen(seen), inks._tones(fit.pixels(want))) > 0.98
    first, second = (np.asarray(Image.open(folder / "a.png")) for folder in folders)
    assert not np.array_equal(first, second)
    assert run.estimate(load(folders[0] / "config.json"), NoModel()) == {"rough-in": 0, "clean-up": 0}


def test_the_model_says_what_the_lamp_does():
    told = lambda **more: json.loads((data := puzzle_glb(Puzzle(), Image.new("RGB", (64, 64)), **more))[20:20 + int.from_bytes(data[12:16], "little")])["scenes"][0]["extras"]
    assert told(lamp=True)["lamp"] == {"bands": pytest.approx(inks.BANDS.tolist()), "tint": inks.TINT.tolist()}
    assert "lamp" not in told() and sum(inks.BANDS) == pytest.approx(1)


def test_the_combined_pictures_show_in_two_inks(web, project, pair):  # noqa: F811
    config = settings(**pair, own="inks")
    answer = model(web, config, candidate="mine")
    assert "lamp" in extras(answer) and "ridges" not in extras(answer)
    sheet = np.asarray(inputs.mixed(Config(picture=Picture(**pair, own="inks")), project)[0]).astype(int)
    assert np.abs(colours(answer, "face") - sheet).max() <= 1
    paler = colours(model(web, settings(**pair, own="inks", yellow=0.4), candidate="mine"), "face")
    assert np.abs(paler - sheet).max() > 20
    assert "lamp" not in extras(model(web, config)) and "lamp" not in extras(model(web, settings(**pair), candidate="mine"))
    assert set(web.post("/api/fit", json={"config": config}).json().values()) == {None}
    assert model(web, settings(**pair, own="inks", touch_up=0.2), candidate="mine").status_code == 422
    assert model(web, settings(**pair, own="inks", yellow=2), candidate="mine").status_code == 422


def test_a_candidate_keeps_its_inks_whatever_the_settings_are_now(web, project, pair):  # noqa: F811
    folder = made(project, pair, 4)
    run.work(run.start(Config(picture=Picture(**pair)), 9, project / "candidates"), NoModel(), log=lambda *_: None)
    assert [(c["seed"], c["inked"], c["ridged"]) for c in web.get("/api/project").json()["candidates"]] == [(4, True, False), (9, False, False)]
    for config in (settings(), settings(**pair, own="inks")):
        answer = model(web, config, candidate=4)
        assert "lamp" in extras(answer) and "lamp" not in extras(model(web, config, candidate=9))
        assert np.array_equal(colours(answer, "face"), np.asarray(Image.open(folder / "a.png")).astype(int))


def test_the_tiles_are_flat_so_there_is_a_paper_proof(web, project, pair):  # noqa: F811
    made(project, pair, 4)
    assert web.post("/api/proof", json=dict(config=settings(), candidate=4)).status_code == 200
    proof_main(["--project", str(project), "--candidate", "4"])
    assert (project / "exports" / "paper-proof-4.pdf").stat().st_size > 1000

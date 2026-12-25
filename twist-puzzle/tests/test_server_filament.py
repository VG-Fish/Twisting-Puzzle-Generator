"""Filament colours in the app: the 3D view, the paper proof and the print files."""
import json
from typing import Any

import numpy as np
import pytest
from PIL import Image

from core import filament
from core.config import Config, Picture
from core.params import Puzzle
from core.twist import twist
from tests.test_ridges import colours, extras
from tests.test_server import add_candidate, model, settings

TWO: dict[str, Any] = dict(image_a="0123456789abcdef.png", image_b="fedcba9876543210.png")


def busy(rows=4, cols=4, px=96, seed=7):
    small = np.random.default_rng(seed).integers(0, 255, (rows * 3, cols * 3, 3), np.uint8)
    return Image.fromarray(small).resize((cols * px, rows * px), Image.Resampling.BICUBIC)


def with_filament(config=None, **change):
    config = config or settings()
    return {**config, "filament": {**config["filament"], **change}}


@pytest.fixture
def painting(project):
    folder = add_candidate(project, 7)
    busy().save(folder / "a.png")
    Image.fromarray(twist(np.asarray(busy()), 4, 4)).save(folder / "b.png")
    return folder


def test_the_model_shows_the_picture_in_filament_colours(web, painting):
    answer = model(web, with_filament(colours=3, dot=0.2), candidate=7)
    told = extras(answer)["filament"]
    assert len(told["colours"]) == 3 and told["error"] > 0 and 0 <= told["cleaned"] < 0.1
    want = filament.reduce(busy(), Puzzle(), 3, dot=0.2)
    assert told["colours"] == [filament.to_hex(rgb) for rgb in want.palette]
    seen = colours(answer, "face")
    assert np.array_equal(seen, np.asarray(want.picture()).astype(int))
    assert {tuple(rgb) for rgb in seen.reshape(-1, 3).tolist()} == {tuple(rgb) for rgb in want.palette.tolist()}


def test_without_filament_colours_nothing_changes(web, painting):
    answer = model(web, settings(), candidate=7)
    assert "filament" not in extras(answer)
    assert np.array_equal(colours(answer, "face"), np.asarray(busy()).astype(int))
    assert "filament" not in extras(model(web, with_filament(colours=0, filaments="not a colour"), candidate=7))


def test_your_own_filaments_and_the_test_picture(web):
    told = extras(model(web, with_filament(colours=2, filaments="#ffffff #000000 #ff0000", dot=0.2)))["filament"]
    assert set(told["colours"]) <= {"#ffffff", "#000000", "#ff0000"} and len(told["colours"]) == 2


@pytest.mark.parametrize("change, said", [
    (dict(colours=1), "or 2 to 8"), (dict(colours=2, filaments="#zzz"), "isn't a colour"), (dict(colours=3, filaments="#fff #000"), "at least 3")])
def test_bad_filament_settings_are_refused_with_a_reason(web, change, said):
    answer = model(web, with_filament(**change))
    assert answer.status_code == 422 and said in answer.json()["detail"]
    found = web.post("/api/check", json={"config": with_filament(**change)}).json()["problems"]
    assert any(said in one["message"] and any(name.startswith("filament.") for name in one["settings"]) for one in found)


@pytest.mark.parametrize("picture, said", [(dict(own="ridges"), "saw-blade"), (dict(own="inks"), "two inks"), (dict(lid="frame"), "has a lid")])
def test_candidates_that_are_not_flat_tiles_or_v_ridges_without_a_lid_are_refused(web, project, picture, said):
    folder = add_candidate(project, 8, Config(picture=Picture(**TWO, **picture)), size=(256, 256))
    for view in "ab":
        Image.new("RGBA", (256, 256), "red").save(folder / f"lid-{view}.png")
    answer = model(web, with_filament(colours=2), candidate=8)
    assert answer.status_code == 422 and said in answer.json()["detail"] and "filament colours to 0" in answer.json()["detail"]
    assert model(web, settings(), candidate=8).status_code == 200


def test_saw_blade_settings_and_filament_colours_do_not_go_together(web):
    config = with_filament(settings(**TWO, own="ridges"), colours=2)
    found = web.post("/api/check", json={"config": config}).json()["problems"]
    assert [one["settings"] for one in found if "flat tiles" in one["message"]] == [["filament.colours", "picture.own"]]


@pytest.fixture
def ridged(project):
    """A V-ridged candidate with a busy picture for each view."""
    folder = add_candidate(project, 8, Config(picture=Picture(**TWO, own="vridges")))
    busy().save(folder / "a.png")
    busy(seed=11).save(folder / "b.png")
    return folder


def test_v_ridges_show_both_pictures_as_they_would_print(web, ridged):
    config = with_filament(settings(**TWO, own="vridges"), colours=2, filaments="#000000 #ffffff", dot=0.2)
    assert not [one for one in web.post("/api/check", json={"config": config}).json()["problems"] if "flat tiles" in one["message"]]
    answer = model(web, config, candidate=8)
    told = extras(answer)
    assert told["ridges"]["shape"] == "v" and told["filament"]["ridged"] is True
    assert told["filament"]["colours"] == ["#000000", "#ffffff"] and 0 < told["filament"]["tops"] < 0.5
    want = filament.reduce_ridged(busy(), busy(seed=11), Puzzle(), 2, ["#000000", "#ffffff"], dot=0.2)
    assert told["filament"] == {**want.report()}
    for name in ("face", "steep_face"):  # both kinds of face show the printed tops, where they stand
        assert np.array_equal(colours(answer, name), np.asarray(want.picture()).astype(int))
    tree = json.loads(answer.content[20:20 + int.from_bytes(answer.content[12:16], "little")])
    assert len(tree["images"]) == 1


def test_v_ridges_get_print_files_and_their_best_filaments_suit_both_pictures(web, ridged):
    config = with_filament(settings(**TWO, own="vridges"), colours=2, filaments="#000000 #ffffff", dot=0.2)
    answer = web.post("/api/print", json={"config": config, "candidate": 8})
    assert answer.status_code == 200, answer.text
    made = answer.json()
    assert made["name"] == "filament-8-2" and {"tiles-1.3mf", "pins.3mf", "preview.png", "print-notes.txt"} <= set(made["files"])
    notes = web.get("/api/print/filament-8-2/print-notes.txt").text
    assert notes.startswith("V-RIDGED PUZZLE IN 2 FILAMENT COLOURS") and "on their backs" in notes
    assert web.get("/api/print/filament-8-2/tiles-1.3mf").status_code == 200
    best = web.post("/api/filaments/best", json={"config": config, "candidate": 8, "count": 3})
    assert best.status_code == 200, best.text
    want = filament.best_common(busy(), Puzzle(), 3, 0.2, walls=busy(seed=11))
    assert [(one["name"], one["code"]) for one in best.json()["filaments"]] == want


def test_the_paper_proof_is_in_filament_colours_too(web, painting):
    assert web.post("/api/proof", json={"config": with_filament(colours=2, dot=0.2), "candidate": 7}).status_code == 200
    answer = web.post("/api/proof", json={"config": with_filament(colours=1), "candidate": 7})
    assert answer.status_code == 422


def test_print_files_are_written_and_can_be_fetched(web, project, painting):
    config = with_filament(colours=2, dot=0.25)
    answer = web.post("/api/print", json={"config": config, "candidate": 7})
    assert answer.status_code == 200, answer.text
    made = answer.json()
    assert made["name"] == "filament-7-2" and "tiles-1.3mf" in made["files"] and "print-notes.txt" in made["files"]
    folder = project / "exports" / "filament-7-2"
    assert sorted(made["files"]) == sorted(path.name for path in folder.iterdir())
    got = web.get("/api/print/filament-7-2/tiles-1.3mf")
    assert got.status_code == 200 and got.content == (folder / "tiles-1.3mf").read_bytes()
    assert "attachment" in got.headers["content-disposition"]
    assert "FILAMENTS" in web.get("/api/print/filament-7-2/print-notes.txt").text


def test_print_files_need_filament_colours(web, painting):
    answer = web.post("/api/print", json={"config": settings(), "candidate": 7})
    assert answer.status_code == 422 and "filament colours" in answer.json()["detail"]


@pytest.mark.parametrize("path", ["filament-7-2/../../config.json", "filament-7-2/secret.txt", "other/tiles-1.3mf", "filament-7-2/tiles-1.3mf"])
def test_nothing_else_can_be_fetched_as_a_print_file(web, path):
    assert web.get(f"/api/print/{path}").status_code == 404


def test_older_plates_are_cleared_when_the_files_are_made_again(web, project, painting):
    folder = project / "exports" / "filament-7-2"
    folder.mkdir(parents=True)
    (folder / "tiles-9.3mf").write_bytes(b"old")
    (folder / "notes of mine.txt").write_text("keep")
    made = web.post("/api/print", json={"config": with_filament(colours=2, dot=0.25), "candidate": 7}).json()
    assert "tiles-9.3mf" not in made["files"] and not (folder / "tiles-9.3mf").exists()
    assert (folder / "notes of mine.txt").read_text() == "keep"


def test_the_common_filaments_are_listed_for_the_page(web):
    listed = web.get("/api/filaments").json()
    assert [(one["name"], one["code"]) for one in listed["common"]] == list(filament.COMMON)
    assert listed["black_and_white"] == list(filament.BLACK_AND_WHITE)


def test_the_best_common_filaments_are_found_for_the_picture_on_show(web, painting):
    config = with_filament(colours=0, filaments="#zz is replaced anyway", dot=0.2)
    answer = web.post("/api/filaments/best", json={"config": config, "candidate": 7, "count": 3})
    assert answer.status_code == 200, answer.text
    want = filament.best_common(busy(), Puzzle(), 3, dot=0.2)
    assert [(one["name"], one["code"]) for one in answer.json()["filaments"]] == want
    test_picture = web.post("/api/filaments/best", json={"config": settings(), "candidate": None, "count": 2}).json()["filaments"]
    assert len(test_picture) == 2


@pytest.mark.parametrize("count", [1, 9, "4", True, None])
def test_the_best_common_filaments_need_2_to_8(web, count):
    answer = web.post("/api/filaments/best", json={"config": settings(), "count": count})
    assert answer.status_code == 422 and "2 to 8" in answer.json()["detail"]


def test_the_best_common_filaments_are_only_for_flat_tiles_without_a_lid(web, project):
    add_candidate(project, 8, Config(picture=Picture(**TWO, own="ridges")), size=(256, 256))
    answer = web.post("/api/filaments/best", json={"config": settings(), "candidate": 8, "count": 4})
    assert answer.status_code == 422 and "saw-blade" in answer.json()["detail"]
    ridged = web.post("/api/filaments/best", json={"config": settings(**TWO, own="ridges"), "count": 4})
    assert ridged.status_code == 422 and "flat tiles" in ridged.json()["detail"]

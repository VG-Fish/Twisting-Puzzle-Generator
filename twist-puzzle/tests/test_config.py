import json

import pytest

from core.config import Config, Making, Picture, changed, load, save
from core.params import Puzzle


def test_saving_and_loading_gives_the_same_settings(tmp_path):
    config = Config(Puzzle(rows=3, cols=5, tile=40), Picture(prompt_a="a fox", rounds=2))
    save(config, tmp_path / "config.json")
    assert load(tmp_path / "config.json") == config


def test_a_hand_edited_file_only_needs_the_values_that_change(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"picture": {"prompt_b": "an owl"}}))
    assert load(path) == Config(Puzzle(), Picture(prompt_b="an owl"))


@pytest.mark.parametrize("text, hint", [
    ('{"picture": {"promt_a": "a fox"}}', "promt_a"),
    ('{"pictures": {}}', "pictures"),
    ('{"picture": {"rounds": "eight"}}', "rounds"),
    ('{"picture": {"prompt_a": 4}}', "prompt_a"),
    ('{"puzzle": ', "config.json"),
    ("[]", "group"), ("5", "group"), ("null", "group"), ('""', "group"),
    ('{"puzzle": 5}', "puzzle"), ('{"puzzle": null}', "puzzle"), ('{"picture": []}', "picture"),
    ('{"puzzle": {"rows": 4.5}}', "rows needs a whole number"),
    ('{"puzzle": {"tile": 1' + "0" * 400 + "}}", "tile"),
])
def test_mistakes_in_the_file_are_named(tmp_path, text, hint):
    path = tmp_path / "config.json"
    path.write_text(text)
    with pytest.raises(ValueError, match=hint):
        load(path)


@pytest.mark.parametrize("change", [
    dict(prompt_a=" "), dict(prompt_b=""), dict(balance=0.0), dict(balance=1.0), dict(rough_steps=-1),
    dict(rounds=-1), dict(rough_steps=0, rounds=0), dict(round_steps=0), dict(strength_start=1.2),
    dict(strength_end=0.0), dict(guidance=0), dict(clean_guidance=0), dict(clean_steps=0), dict(size=100), dict(clean_up="magic"),
    dict(model=" "), dict(guidance=float("inf")), dict(clean_guidance=float("nan")),
])
def test_each_bad_value_is_explained(change):
    assert Picture().problems() == []
    assert len(Picture(**change).problems()) == 1


@pytest.mark.parametrize("rows, cols", [(2, 2), (4, 4), (3, 5), (6, 6), (2, 7)])
def test_every_tile_gets_the_same_whole_number_of_pixels(rows, cols):
    px = Picture().tile_px(Puzzle(rows=rows, cols=cols))
    assert px % 8 == 0
    assert 0.7 < (px * px * rows * cols) / 512**2 < 1.4


def test_the_default_grid_works_at_512_pixels():
    assert Picture().tile_px(Puzzle()) * 4 == 512


def test_a_whole_number_is_fine_where_a_decimal_is_allowed(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"puzzle": {"tile": 40}}')
    assert repr(load(path).puzzle.tile) == "40.0"


def test_each_problem_names_its_group_and_settings():
    config = Config(Puzzle(tile=15), Picture(prompt_a=""))
    assert any("puzzle.tile" in names for _, names in config.checks())
    assert [names for message, names in config.checks() if "character A" in message] == [("picture.prompt_a",)]


def test_only_settings_that_affect_the_picture_make_it_outdated():
    then = Config()
    assert changed(then, Config(Puzzle(tile=80, pin_slack=0.5))) == []
    assert changed(then, Config(Puzzle(rows=3), Picture(prompt_b="a fox"))) == ["puzzle.rows", "picture.prompt_b"]


def test_a_failed_save_leaves_the_old_file_alone(tmp_path):
    path = tmp_path / "config.json"
    save(Config(), path)
    with pytest.raises(ValueError):
        save(Config(picture=Picture(prompt_a="\ud800")), path)
    assert load(path) == Config()
    assert [f.name for f in tmp_path.iterdir()] == ["config.json"]


@pytest.mark.parametrize("text", ['{"puzzle": {"tile": NaN}}', '{"puzzle": {"tile": 1e999}}', '{"picture": {"prompt_a": "\\ud800"}}'])
def test_values_that_cannot_be_saved_again_are_refused(tmp_path, text):
    (tmp_path / "config.json").write_text(text)
    with pytest.raises(ValueError, match="tile|prompt_a"):
        load(tmp_path / "config.json")


def test_settings_for_own_pictures_only_count_when_there_are_some():
    then = Config()
    for change in ({"evenness": 0.2}, {"contrast": 0.5}, {"strength_own": 0.9}, {"own": "redraw"}, {"apart": 1.0}, {"touch_up": 0.5}):
        assert changed(then, Config(picture=Picture(**change))) == []
        one, two = Picture(image_a="0123456789abcdef.png"), Picture(image_a="0123456789abcdef.png", **change)
        assert changed(Config(picture=one), Config(picture=two)) == [f"picture.{name}" for name in change]
    assert changed(then, Config(picture=Picture(image_b="0123456789abcdef.png"))) == ["picture.image_b"]
    assert changed(then, Config(making=Making(batch=3, paper="a4"))) == []


@pytest.mark.parametrize("change, said", [
    (dict(evenness=1.1), "from 0 to 1"), (dict(contrast=-0.1), "from 0 to 1"), (dict(strength_own=0.0), "above 0"),
    (dict(own="copy"), '"keep" or "redraw"'), (dict(apart=-1.0), "from 0 to 10"), (dict(apart=11.0), "from 0 to 10"),
    (dict(touch_up=0.01), "0.05 to 1"), (dict(touch_up=1.5), "0.05 to 1"), (dict(image_a="cat.png"), "in the app"), (dict(image_b="../../secret"), "in the app")])
def test_bad_picture_settings_are_explained(change, said):
    assert any(said in problem for problem in Config(picture=Picture(**change)).problems())


def test_pictures_are_only_kept_when_there_are_two():
    one, two = "0123456789abcdef.png", "fedcba9876543210.png"
    assert Picture(image_a=one, image_b=two).keeps
    assert not any(p.keeps for p in (Picture(), Picture(image_a=one), Picture(image_a=one, image_b=two, own="redraw")))


@pytest.mark.parametrize("change", [dict(batch=0), dict(batch=101), dict(paper="a5")])
def test_bad_making_settings_are_explained(change):
    assert len(Config(making=Making(**change)).problems()) == 1


def test_an_older_settings_file_without_the_new_settings_still_opens(tmp_path):
    (tmp_path / "config.json").write_text('{"puzzle": {"rows": 4}, "picture": {"prompt_a": "a fox"}}')
    assert load(tmp_path / "config.json") == Config(picture=Picture(prompt_a="a fox"))

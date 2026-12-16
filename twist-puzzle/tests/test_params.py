from dataclasses import fields, replace

import pytest

from core.params import Puzzle


def test_defaults_can_be_built():
    assert Puzzle().problems() == []


@pytest.mark.parametrize(
    "change,expect",
    [
        ({"rows": 1}, "at least 2 rows"),
        ({"cols": 1}, "at least 2 rows"),
        ({"face_gap": 0.05}, "Gaps and clearances"),
        ({"layer_gap": 0.05}, "Gaps and clearances"),
        ({"lug_clearance": 0.05}, "Gaps and clearances"),
        ({"plate": 0.5}, "face plate"),
        ({"pin_grip": 0.4}, "Pin fit"),
        ({"pin_slack": 0.05}, "Pin fit"),
        ({"head_clearance": 0.05}, "Pin fit"),
        ({"head": 5.5}, "pin head must be"),
        ({"lug_radius": 4.0}, "lug is too small"),
        ({"pin": 6.0, "pin_slack": 1.0, "head_clearance": 0.1, "head": 7.0, "pin_grip": 0.05, "lug_radius": 6.0,
          "min_wall": 0.5}, None),
        ({"pin": 6.0, "pin_slack": 1.0, "head_clearance": 0.0, "head": 7.0}, "wider than the head recess"),
        ({"layer": 2.0}, "layer is too thin"),
        ({"tile": 19.0}, "tile is too small"),
        ({"pin": 0.0}, "pin must be at least 1 mm"),
        ({"pin": -5.0}, "between 0 and 1000 mm"),
        ({"head_height": 0.0}, "pin head must be at least 0.2 mm"),
        ({"head_height": -1.0}, "between 0 and 1000 mm"),
        ({"tile": 1e300}, "between 0 and 1000 mm"),
        ({"layer": float("inf")}, "between 0 and 1000 mm"),
        ({"plate": float("nan")}, "between 0 and 1000 mm"),
    ],
)
def test_each_limit_explains_itself(change, expect):
    found = replace(Puzzle(), **change).problems()
    if expect is None:
        assert found == []
    else:
        assert any(expect in msg for msg in found), found


def test_smallest_documented_tile_is_allowed():
    assert Puzzle(tile=20.0).problems() == []


def test_each_problem_names_the_settings_to_look_at():
    names = {f.name for f in fields(Puzzle)}
    for change in ({"rows": 1}, {"tile": 19.0}, {"head": 5.5}, {"plate": float("nan")}, {"layer": 2.0}):
        for message, settings in replace(Puzzle(), **change).checks():
            assert settings and set(settings) <= names, message
            assert set(change) <= set(settings), message

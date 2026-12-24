"""Filament colours in the viewer, in a real browser. Needs Node, Google Chrome and a built page (npm run build in web/)."""
import numpy as np
import pytest

from core import filament
from core.config import Config, Picture, save
from core.params import Puzzle
from core.twist import twist
from tests.test_viewer import add_candidate, busy_picture, compare, pytestmark, use_page  # noqa: F401


@pytest.fixture(scope="module")
def shown(tmp_path_factory):
    project, out = tmp_path_factory.mktemp("filament"), tmp_path_factory.mktemp("filament-pictures")
    save(Config(), project / "config.json")
    add_candidate(project, 7)
    two = Picture(image_a="0123456789abcdef.png", image_b="fedcba9876543210.png", own="vridges")
    add_candidate(project, 8, config=Config(picture=two))  # V-ridges, with a busy picture for each view
    return use_page("filament.browser.js", project, OUT=str(out)), out


def test_using_filament_colours(shown):
    assert shown[0].returncode == 0, shown[0].stdout[-6000:]


@pytest.mark.parametrize("degrees", [0, 90])
def test_the_puzzle_shows_the_filament_colours_in_both_views(shown, degrees):
    sheet = np.asarray(filament.reduce(busy_picture(), Puzzle(), 3).picture())
    compare(shown[1], "three", (4, 4), degrees, twist(sheet, 4, 4) if degrees else sheet)

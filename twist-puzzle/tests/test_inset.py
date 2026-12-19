"""One large picture with the other small on a few of its tiles. None of this needs the image model."""
from functools import cache

import numpy as np
import pytest
from PIL import Image

from core.config import Config, Picture
from core.params import Puzzle
from core.twist import twist
from generate import fit, inputs
from tests.test_fit import blob, busy, saved

GRIDS = [(4, 4), (6, 6), (3, 5)]
PX = 32
MAROON, LIGHTBLUE = (np.array(c) / 255 for c in ((128, 0, 0), (173, 216, 230)))


def large():
    return busy(1, (600, 400), (220, 210), 130)


def little():
    return blob((300, 360), (150, 190), 100, "maroon", "lightblue")


@cache
def made(grid: tuple[int, int], smaller="b", **change):
    """The layout, both views of the sheet, and which pixels belong to the small picture's tiles."""
    found = fit.inset(large(), little(), *grid, PX, back=smaller == "a", **change)
    return found, views(found, grid, smaller), square(found, grid)


def views(found, grid: tuple[int, int], smaller="b"):
    big, small = fit.pixels(found.big), fit.pixels(found.small)
    a, b = (small, big) if smaller == "a" else (big, small)
    sheet = fit.lay(a, b, fit.owner_of(fit.solid(found.small), *grid, smaller), *grid)
    return {"a": sheet, "b": twist(sheet, *grid)}


def square(found, grid):
    row, col, across = found.place
    inside = np.zeros((grid[0] * PX, grid[1] * PX), bool)
    inside[row * PX:(row + across) * PX, col * PX:(col + across) * PX] = True
    return inside


def near(p, colour, off=0.08):
    return np.abs(p - colour).max(-1) < off


@pytest.mark.parametrize("smaller", ["a", "b"])
@pytest.mark.parametrize("grid", GRIDS)
def test_the_large_picture_is_untouched_outside_the_small_ones_tiles(grid: tuple[int, int], smaller):
    found, seen, inside = made(grid, smaller)
    view, whole = seen["b" if smaller == "a" else "a"], fit.pixels(found.big)
    assert np.array_equal(view[~inside], whole[~inside])
    assert not np.array_equal(view[inside], whole[inside])
    window, *place = fit.spot(large(), *grid, found.place[2])
    assert tuple(place) == found.place[:2]
    assert np.array_equal(np.asarray(found.big), np.asarray(fit.crop(large(), window, (grid[1] * PX, grid[0] * PX))))


@pytest.mark.parametrize("smaller", ["a", "b"])
@pytest.mark.parametrize("grid", GRIDS)
def test_the_small_picture_shows_whole_in_its_own_view(grid, smaller):
    found, seen, inside = made(grid, smaller)
    red = near(seen[smaller], MAROON)
    rows, cols = np.flatnonzero((red & inside).any(1)), np.flatnonzero((red & inside).any(0))
    side = found.place[2] * PX
    assert 0.35 * side < len(rows) <= side and 0.8 < len(rows) / len(cols) < 1.25  # still round, not in pieces
    assert rows[-1] - rows[0] + 1 == len(rows) and cols[-1] - cols[0] + 1 == len(cols)
    assert red[inside].mean() == pytest.approx(np.pi / 4 * len(rows) * len(cols) / side**2, rel=0.1)
    solid = fit.solid(found.small)[..., 0]
    assert solid[~inside].max() == 0
    assert np.allclose(seen[smaller][solid == 1], fit.pixels(found.small)[solid == 1], atol=1e-6)


@pytest.mark.parametrize("smaller", ["a", "b"])
def test_the_small_ones_background_is_not_left_over_in_the_large_view(smaller):
    """Only its subject is cut in, so the square itself doesn't show."""
    found, seen, inside = made((6, 6), smaller)
    assert near(fit.pixels(little()), LIGHTBLUE).mean() > 0.5
    for view in seen.values():
        assert near(view, LIGHTBLUE).mean() < 0.002
    assert fit.solid(found.small)[inside].mean() < 0.95


@pytest.mark.parametrize("smaller", ["a", "b"])
@pytest.mark.parametrize("centred", [0.3, 5])
def test_nothing_of_the_large_subject_pokes_into_the_small_picture(smaller, centred):
    """Its square holds the small one's subject on one plain colour, even over the middle of the large one's."""
    _, seen, inside = made((6, 6), smaller, centred=centred)
    p = seen[smaller][inside]
    plain = np.median(p[~near(p, MAROON, 0.25)], 0)
    assert (near(p, MAROON, 0.25) | near(p, plain, 0.25)).mean() > 0.93


@pytest.mark.parametrize("grid", [*GRIDS, (2, 2), (2, 7), (8, 8)])
@pytest.mark.parametrize("share", [0.1, 0.4, 0.7])
def test_the_small_picture_sits_on_whole_tiles_about_the_size_asked_for(grid: tuple[int, int], share):
    row, col, across = fit.inset(blob((300, 300), (150, 150), 80), little(), *grid, 8, share).place
    assert 0 <= row <= grid[0] - across and 0 <= col <= grid[1] - across
    assert across >= 1 and (abs(across - share * min(grid)) <= 0.5 or across == 1)


@pytest.mark.parametrize("smaller", ["a", "b"])
@pytest.mark.parametrize("grid, share, place", [((4, 4), 0.4, (1, 1, 2)), ((6, 6), 0.4, (2, 2, 2)), ((3, 5), 0.4, (1, 2, 1)),
                                                ((5, 3), 0.4, (2, 1, 1)), ((4, 6), 0.5, (1, 2, 2))])
def test_a_strong_pull_puts_the_small_picture_in_the_middle(grid: tuple[int, int], share, place, smaller):
    for _ in range(1 if grid == (5, 3) else 2):
        found = fit.inset(large(), little(), *grid, 8, share, centred=5, back=smaller == "a")
        assert found.place == place


def test_a_weaker_pull_or_a_smaller_picture_covers_less_of_the_large_one():
    middle, free = (made((6, 6), centred=c)[0].kept for c in (5, 0))
    assert free > 0.9 and free > middle + 0.05
    sizes = [made((6, 6), centred=5, share=s)[0].kept for s in (0.35, 0.67)]
    assert 0 <= sizes[1] < sizes[0] <= 1


@pytest.mark.parametrize("grid", GRIDS)
def test_the_four_choices_are_in_clearly_different_places(grid: tuple[int, int]):
    found = [made(grid, choice=n)[0].place for n in range(4)]
    near = max(1, found[0][2] / 2)
    for n, one in enumerate(found):
        assert all(max(abs(one[0] - two[0]), abs(one[1] - two[1])) >= near for two in found[:n])
    assert fit.inset(large(), little(), *grid, PX, choice=2).place == found[2]


@pytest.mark.parametrize("grid, share", [((2, 2), 1.0), ((2, 2), 0.4), ((3, 5), 1.0), ((3, 3), 0.7)])
def test_running_out_of_places_still_gives_one(grid: tuple[int, int], share):
    row, col, across = fit.inset(large(), little(), *grid, 8, share, choice=50).place
    assert 0 <= row <= grid[0] - across and 0 <= col <= grid[1] - across


def noise(size=(300, 300)):
    return Image.fromarray(np.random.default_rng(5).integers(0, 255, (size[1], size[0], 3), np.uint8))


@pytest.mark.filterwarnings("error")  # numpy only warns about numbers that aren't numbers
@pytest.mark.parametrize("grid", [(4, 4), (3, 5)])
@pytest.mark.parametrize("big, small", [
    (Image.new("RGB", (200, 200), "black"), little()), (large(), Image.new("RGB", (200, 200), "white")),
    (Image.new("RGB", (200, 200), "black"), Image.new("RGB", (200, 200), "black")), (noise(), noise()),
    (noise((512, 64)), little()), (large(), noise((64, 512))), (blob((64, 512), (32, 300), 30), blob((512, 64), (200, 32), 30)),
], ids=["blank large", "blank small", "both blank", "both busy", "wide large", "tall small", "both thin"])
def test_awkward_pictures_do_not_break_anything(big, small, grid: tuple[int, int]):
    for back in (False, True):
        found = fit.inset(big, small, *grid, PX, back=back)
        assert found.big.size == found.small.size == (grid[1] * PX, grid[0] * PX) and found.small.mode == "RGBA"
        assert 0 <= found.kept <= 1
        assert all(np.isfinite(view).all() for view in views(found, grid, "a" if back else "b").values())


def test_a_small_picture_with_no_plain_background_stays_a_whole_square():
    for grid in GRIDS:
        found = fit.inset(large(), noise(), *grid, PX)
        solid = fit.solid(found.small)[..., 0]
        assert np.array_equal(solid == 1, square(found, grid))


# ---- From the project's own settings

@pytest.fixture
def pair(tmp_path):
    return dict(image_a=inputs.add(tmp_path, saved(large())), image_b=inputs.add(tmp_path, saved(little())))


@pytest.mark.parametrize("smaller", ["a", "b"])
def test_the_settings_decide_which_one_is_small_and_how(tmp_path, pair, smaller):
    config = Config(Puzzle(rows=3, cols=5), Picture(**pair, smaller=smaller, inset_size=0.7, centred=5.0))
    given, found = inputs.fitted(config, tmp_path)
    other = "b" if smaller == "a" else "a"
    assert (given[smaller].mode, given[other].mode) == ("RGBA", "RGB") and found["across"] == 2 and 0 < found["kept"] <= 1
    sheet, said = inputs.mixed(config, tmp_path)
    assert said == found | {"agreement": None}
    px, sheet = config.picture.tile_px(config.puzzle), np.asarray(sheet)
    assert sheet.shape == (3 * px, 5 * px, 3)
    view = {"a": sheet, "b": twist(sheet, 3, 5)}[other]
    alone = twist(np.asarray(given[smaller].getchannel("A"))[..., None], 3, 5, back=smaller == "b")[..., 0] == 0  # as the other view shows it
    assert alone.mean() > 0.5 and np.abs(view[alone].astype(int) - np.asarray(given[other])[alone]).max() <= 1


@pytest.mark.parametrize("clear", ["a", "b", "ab"])
def test_see_through_pictures_can_be_the_large_or_the_small_one(tmp_path, clear):
    shapes = {v: blob((300, 300), (150, 150), 90, colour, (0, 0, 0, 0) if v in clear else "orange", "RGBA" if v in clear else "RGB")
              for v, colour in (("a", "navy"), ("b", "maroon"))}
    names = {v: inputs.add(tmp_path, saved(i)) for v, i in shapes.items()}
    sheet, found = inputs.mixed(Config(picture=Picture(image_a=names["a"], image_b=names["b"])), tmp_path)
    sheet, kept = fit.pixels(sheet), found["kept"]
    assert kept is not None and 0 < kept <= 1 and not near(sheet, 0, 0.02).any()  # see-through parts don't turn black
    assert near(sheet, np.array([0, 0, 128]) / 255).mean() > 0.05 and near(sheet, MAROON).mean() > 0.01


def flat(left):
    """A subject with no fine detail at all."""
    out = Image.new("RGB", (300, 260), "ivory")
    out.paste("navy", (left, 70, left + 110, 200))
    return out


@pytest.mark.parametrize("left", [20, 60, 170])
@pytest.mark.parametrize("n", [4, 6, 8])
def test_a_smooth_subject_is_not_taken_for_empty_space(n, left):
    found = fit.inset(flat(left), little(), n, n, PX)
    navy = near(fit.pixels(found.big), np.array([0, 0, 128]) / 255)
    covered = fit.solid(found.small)[..., 0]
    covered = twist(covered[..., None], n, n, back=True)[..., 0]  # in the large picture's view
    assert (navy & (covered > 0.5)).sum() < 0.15 * navy.sum()


@pytest.mark.parametrize("big", [large(), flat(60), flat(20)])
def test_a_strong_pull_does_not_push_the_large_subject_out_of_the_frame(big):
    window, row, col = fit.spot(big, 8, 8, 4, centred=5)
    assert (row, col) == (2, 2)
    left, top, right, bottom = (max(0, round(v * side)) for v, side in zip(window, big.size * 2, strict=True))
    assert fit.needed(big)[top:bottom, left:right].sum() > 0.7


def test_the_share_kept_falls_when_a_smooth_subject_is_covered():
    free, middle = (fit.inset(flat(60), little(), 8, 8, PX, 0.5, pull).kept for pull in (0, 5))
    assert free > 0.95 and middle < 0.9

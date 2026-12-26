"""Filament colours: few colours, patches wide enough to print, each face on its own, and the twist kept."""
from dataclasses import replace
from itertools import combinations

import numpy as np
import pytest
from PIL import Image
from scipy import ndimage

from core import filament, ridges
from core.params import Puzzle
from core.twist import pose, sign, twist
from export.print3d import to_mesh

SMALL = Puzzle(rows=2, cols=3, tile=20.0)


def blocks(p, px=64, seed=3, colours=((20, 40, 90), (220, 190, 120), (170, 40, 40), (240, 240, 235))):
    """A sheet of large patches in a few colours, with no symmetry."""
    rng = np.random.default_rng(seed)
    small = rng.integers(0, len(colours), (p.rows * 4, p.cols * 4))
    sheet = np.array(colours, np.uint8)[small]
    return Image.fromarray(sheet).resize((p.cols * px, p.rows * px), Image.Resampling.NEAREST)


def busy(p, px=96, seed=7):
    """Smooth, many-coloured and different everywhere, like a painting."""
    small = np.random.default_rng(seed).integers(0, 255, (p.rows * 3, p.cols * 3, 3), np.uint8)
    return Image.fromarray(small).resize((p.cols * px, p.rows * px), Image.Resampling.BICUBIC)


def test_hex_codes_are_read_in_any_usual_form():
    assert filament.read_colours(" #FFF, 1a2B3c;#000000  ") == ["#ffffff", "#1a2b3c", "#000000"]
    assert filament.read_colours("") == []
    with pytest.raises(ValueError, match="'#12345'"):
        filament.read_colours("#ffffff #12345")


def test_colours_are_compared_in_cielab():
    known = {(1, 1, 1): (100, 0, 0), (0, 0, 0): (0, 0, 0), (1, 0, 0): (53.24, 80.09, 67.20), (0, 0, 1): (32.30, 79.19, -107.86)}
    for rgb, want in known.items():
        assert np.allclose(filament.lab(rgb), want, atol=0.05)
    some = np.random.default_rng(1).random((50, 3))
    assert np.allclose(filament.from_lab(filament.lab(some)), some, atol=1e-6)


def test_a_picture_in_four_colours_keeps_exactly_those_colours():
    p = Puzzle()
    done = filament.reduce(blocks(p), p, 4, dot=0.2)
    want = np.array(sorted([(20, 40, 90), (170, 40, 40), (220, 190, 120), (240, 240, 235)]))
    assert np.abs(np.array(sorted(map(tuple, done.palette.tolist()))) - want).max() <= 4  # the soft edges of resizing pull a little
    assert done.error < 3 and done.cleaned < 0.01  # about what can just be seen, all of it along the soft edges
    assert np.isclose(done.shares.sum(), 1)


def test_only_palette_colours_appear_on_the_sheet():
    p = SMALL
    done = filament.reduce(busy(p), p, 3, dot=0.2)
    seen = {tuple(rgb) for rgb in np.asarray(done.picture()).reshape(-1, 3).tolist()}
    assert seen == {tuple(rgb) for rgb in done.palette.tolist()} and len(seen) == 3


def test_colours_are_picked_darkest_first_and_the_same_every_time():
    p = SMALL
    one, two = (filament.reduce(busy(p), p, 4, dot=0.2) for _ in range(2))
    assert np.array_equal(one.palette, two.palette) and np.array_equal(one.faces, two.faces)
    lightness = filament.lab(one.palette / 255)[:, 0]
    assert np.all(np.diff(lightness) >= 0)


def test_more_colours_are_more_faithful():
    p = SMALL
    errors = [filament.reduce(busy(p), p, n, dot=0.2).error for n in (2, 4, 8)]
    assert errors[0] > errors[1] > errors[2] > 0


def test_your_own_filaments_are_used_as_they_are():
    p = Puzzle()
    mine = ["#101010", "#f0f0f0"]
    done = filament.reduce(blocks(p), p, 2, mine, dot=0.2)
    assert [filament.to_hex(rgb) for rgb in done.palette] == mine


def test_the_best_of_more_filaments_are_chosen():
    p = Puzzle()
    red_and_blue = blocks(p, colours=((200, 30, 30), (30, 40, 200)))
    done = filament.reduce(red_and_blue, p, 2, ["#ffffff", "#2233cc", "#00aa00", "#cc2222", "#000000"], dot=0.2)
    assert [filament.to_hex(rgb) for rgb in done.palette] == ["#2233cc", "#cc2222"]


def test_view_b_is_view_a_twisted_exactly():
    for p in (Puzzle(), SMALL, Puzzle(rows=3, cols=5, tile=30.0)):
        done = filament.reduce(busy(p, px=40), p, 3, dot=0.25)
        a, b = (np.asarray(done.picture(view)) for view in "ab")
        assert np.array_equal(b, twist(a, p.rows, p.cols))
        assert np.array_equal(done.turned()[0, 0], np.rot90(done.faces[0, 0], 1))
        assert np.array_equal(done.turned()[0, 1], np.rot90(done.faces[0, 1], -1))


def test_every_face_is_worked_out_from_its_own_tile_alone():
    """With the colours fixed, changing one tile of the picture changes nothing on the others."""
    p = SMALL
    picture = busy(p)
    changed = np.asarray(picture).copy()
    changed[:96, :96] = 255 - changed[:96, :96]  # tile 0, 0
    own = ["#000000", "#ffffff", "#cc2222", "#2233cc"]
    one, two = (filament.reduce(Image.fromarray(np.asarray(x)), p, 4, own, dot=0.2) for x in (picture, changed))
    assert not np.array_equal(one.faces[0, 0], two.faces[0, 0])
    keep = np.ones((p.rows, p.cols), bool)
    keep[0, 0] = False
    assert np.array_equal(one.faces[keep], two.faces[keep])


def test_faces_leave_out_the_gap_and_have_the_size_asked_for():
    p = Puzzle(tile=50.0, face_gap=0.4)
    done = filament.reduce(blocks(p), p, 2, dot=0.1)
    assert done.faces.shape == (4, 4, 496, 496) and np.isclose(done.dot, 0.1)
    assert done.picture().size == (4 * 500, 4 * 500)
    assert filament.dots(p, 0.3) == (165, 1)


def test_the_disc_is_never_narrower_than_the_narrowest_patch():
    for narrowest, dot in ((0.8, 0.1), (0.8, 0.2), (0.9, 0.1), (1.0, 0.25), (0.6, 0.2)):
        reach = filament.radius(narrowest, dot)
        across = 2 * int(reach) + 1  # dots a disc covers along a row
        assert narrowest <= across * dot + 1e-9 <= narrowest + dot + 1e-9
    assert filament.radius(0.1, 0.1) == 0


def lines(n, widths, colour=1, background=0):
    """Upright stripes of these widths, well apart."""
    face = np.full((n, n), background, np.uint8)
    x = 20
    for width in widths:
        face[:, x:x + width] = colour
        x += width + 30
    return face


def test_slivers_narrower_than_the_narrowest_patch_are_taken_out():
    reach = filament.radius(0.8, 0.1)  # 9 dots
    face = lines(200, (3, 6, 8, 9, 12))
    done = filament.clean(face, 2, reach)
    kept = [done[100, x:x + w].all() for x, w in ((20, 3), (53, 6), (89, 8), (127, 9), (166, 12))]
    gone = [not done[100, x:x + w].any() for x, w in ((20, 3), (53, 6), (89, 8))]
    assert kept == [False, False, False, True, True] and all(gone)


def test_specks_go_to_the_colour_around_them():
    rng = np.random.default_rng(0)
    face = np.zeros((160, 160), np.uint8)
    face[:, 80:] = 1
    specks = rng.random(face.shape) < 0.02
    face[specks] = rng.integers(0, 3, specks.sum())
    done = filament.clean(face, 3, filament.radius(0.8, 0.1))
    want = np.zeros_like(face)
    want[:, 80:] = 1
    moved = np.argwhere(done != want)[:, 1]
    assert ((moved >= 74) & (moved < 86)).all()  # the border between the two halves wobbles a little where specks touched it
    assert not (done == 2).any()


def test_a_strip_along_the_edge_of_a_face_must_be_wide_too_but_corners_stay_square():
    reach = filament.radius(0.8, 0.1)
    face = np.zeros((120, 120), np.uint8)
    face[:, :4] = 1  # a 0.4 mm strip at the edge
    face[60:, 100:] = 1  # a block in the corner
    done = filament.clean(face, 2, reach)
    assert not done[:, :4].any()
    assert done[60:, 100:].all() and done[119, 119] == 1 and not done[:60, 100:].any()


def test_a_face_in_one_colour_is_left_alone():
    face = np.full((100, 100), 2, np.uint8)
    assert np.array_equal(filament.clean(face, 3, 4.5), face)
    assert not filament.narrow(face, 3, 4.5).any()


def test_cleaning_does_not_depend_on_which_way_up_a_face_is():
    rng = np.random.default_rng(5)
    face = np.kron(rng.integers(0, 3, (12, 12)), np.ones((9, 9), np.uint8)).astype(np.uint8)
    noise = rng.random(face.shape) < 0.05
    face[noise] = rng.integers(0, 3, noise.sum())
    done = filament.clean(face, 3, 4.5)
    for k in (1, 2, 3):
        assert np.array_equal(filament.clean(np.rot90(face, k), 3, 4.5), np.rot90(done, k))


def test_hardly_anything_too_narrow_is_left_on_a_painting():
    p = Puzzle()
    done = filament.reduce(busy(p, px=128), p, 4)
    reach = filament.radius(0.8, done.dot)
    left = np.stack([[filament.narrow(face, len(done.palette), reach) for face in row] for row in done.faces])
    assert left.mean() < 0.001
    for row in left:
        for face in row:
            groups, count = ndimage.label(face, np.ones((3, 3)))
            assert count == 0 or np.bincount(groups.ravel())[1:].max() <= 20  # a few dots where colours meet in points


def test_the_report_says_how_faithful_it_is():
    p = SMALL
    done = filament.reduce(busy(p), p, 2, dot=0.2)
    report = done.report()
    assert report["colours"] == [filament.to_hex(rgb) for rgb in done.palette]
    assert report["error"] >= report["plain"] - 0.5 and 0 <= report["cleaned"] < 0.2 and report["seen"] == filament.JUST_SEEN


def test_a_plain_picture_needs_only_one_colour():
    p = SMALL
    done = filament.reduce(Image.new("RGB", (300, 200), "navy"), p, 4, dot=0.25)
    assert done.palette.tolist() == [[0, 0, 128]] and done.error < 0.5


def test_a_picture_must_fit_the_grid():
    with pytest.raises(ValueError, match="2 x 3"):
        filament.reduce(Image.new("RGB", (100, 100)), SMALL, 2)


def test_common_filaments_have_a_name_and_a_code_each_once():
    names, codes = zip(*filament.COMMON, strict=True)
    assert len(set(names)) == len(names) and len(set(codes)) == len(codes) >= filament.MOST_GIVEN
    assert filament.read_colours(" ".join(codes)) == list(codes)


def test_black_and_white_are_two_common_filaments_and_split_a_grey_ramp_at_mid_grey():
    named = {code: name for name, code in filament.COMMON}
    assert [named[code] for code in filament.BLACK_AND_WHITE] == ["Black", "White"]
    p = Puzzle(rows=1, cols=1, tile=20.0, face_gap=0.0)
    values = np.linspace(0, 255, 200).round().astype(np.uint8)
    ramp = Image.fromarray(np.tile(values, (200, 1))).convert("RGB")
    done = filament.reduce(ramp, p, 2, filament.read_colours(" ".join(filament.BLACK_AND_WHITE)), narrowest=0.8, dot=0.1)
    assert done.palette.tolist() == [[0, 0, 0], [255, 255, 255]]
    first_white = int(np.argmax(done.faces[0, 0, 0] == 1))
    middle = filament.from_lab([[50, 0, 0]])[0, 0] * 255  # mid-grey: the screen value with L* 50
    assert abs(int(values[first_white]) - middle) < 2.5 and (done.faces[0, 0] == done.faces[0, 0, :1]).all()


def test_the_common_filaments_that_suit_a_picture_best_are_found():
    p = Puzzle()
    named = dict(filament.COMMON)
    black_red_yellow = blocks(p, colours=tuple(tuple(int(named[name][i:i + 2], 16) for i in (1, 3, 5)) for name in ("Yellow", "Black", "Red")))
    assert filament.best_common(black_red_yellow, p, 3, dot=0.25) == [("Black", "#000000"), ("Red", "#c12e1f"), ("Yellow", "#f4ee2a")]
    with pytest.raises(ValueError, match="2 to 8"):
        filament.best_common(black_red_yellow, p, 9)
    with pytest.raises(ValueError, match="2 x 3"):
        filament.best_common(Image.new("RGB", (100, 100)), SMALL, 2)


@pytest.mark.parametrize("count", [2, 3, 4, 5])
def test_the_quick_search_finds_the_best_filaments_or_very_nearly(monkeypatch, count):
    p = Puzzle()
    options = filament.lab(filament.from_hex([code for _, code in filament.COMMON]) / 255)
    monkeypatch.setattr(filament, "TRY_ALL", 0)
    for picture in (blocks(p), busy(p, px=60)):
        faces = filament.cut_faces(picture, p, filament.dots(p, 0.8)[0]).reshape(-1, 3)
        points, weight = filament.gather(faces, filament.lab(faces / 255))
        far = np.linalg.norm(points[:, None] - options[None], axis=-1)

        def cost(some, far=far, weight=weight):
            return weight @ far[:, list(some)].min(axis=1)

        best = min(combinations(range(len(options)), count), key=cost)
        assert cost(filament.pick(points, weight, options, count)) <= 1.01 * cost(best)


# ---- V-ridges

V = [Puzzle(rows=2, cols=2, tile=20.0), Puzzle(rows=2, cols=2, tile=20.0, ridge_tip=0.8),
     Puzzle(rows=2, cols=2, tile=30.0, ridge_width=10.0, ridge_tip=0.8)]


def ridge_dots(p, done, r, c):
    """For every dot of a tile's printed top: across from the nearest tip, height above the plate, the middle of its
    layer, and whether it is on the side that carries A."""
    n = done.faces.shape[2]
    half = (p.tile - p.face_gap) / 2
    plan = (np.arange(n) + 0.5) * (2 * half / n) - half
    x, y = np.meshgrid(plan, plan[::-1])
    cos, sin = ridges.vaxes(r, c)
    across = x * cos + y * sin
    width = ridges.shape(p).width
    off = across - np.round(across / width) * width
    z = ridges.vheight(p, off)
    middle = np.minimum((np.floor(z / filament.LAYER + 1e-9) + 0.5) * filament.LAYER, ridges.top(p))
    inside = (np.abs(x) < half - 1.0) & (np.abs(y) < half - 1.0)  # away from the edges, where short runs are cleaned
    return x, y, off, z, middle, sign(r, c) * off > 0, inside


@pytest.mark.parametrize("p", V)
def test_the_v_ridge_profile_matches_the_solid(p):
    width = ridges.shape(p).width
    d = np.linspace(0, width / 2, 300)
    assert np.allclose(ridges.vhalf(p, ridges.vheight(p, d)), d, atol=1e-9)
    for r, c in ((0, 0), (0, 1)):
        mesh = to_mesh(ridges.build_vridges(r, c, p))
        up = mesh.face_normals[:, 2] > 0.05  # the faces and tips, not the ends cut off at the tile's edges
        cos, sin = ridges.vaxes(r, c)
        # Corners lie on the profile. A rounded tip is 8 straight pieces, so between them it sags up to 0.011 mm below
        for spots, close in ((mesh.vertices[mesh.vertices[:, 2] >= p.plate], 1e-5), (mesh.triangles_center[up], 0.015)):
            across = spots[:, 0] * cos + spots[:, 1] * sin
            off = across - np.round(across / width) * width
            assert len(spots) >= 10
            assert np.allclose(spots[:, 2] - p.plate, ridges.vheight(p, off), atol=close)


@pytest.mark.parametrize("p", V)
def test_v_ridges_split_their_colours_at_the_tips_where_they_are_wide_enough_for_two(p):
    a, b = Image.new("RGB", (64, 64), "black"), Image.new("RGB", (64, 64), "white")
    done = filament.reduce_ridged(a, b, p, 2, ["#ffffff", "#000000"], narrowest=0.8, dot=0.1)
    assert done.palette.tolist() == [[255, 255, 255], [0, 0, 0]]  # your own filaments, in your order
    for r, c in ((0, 0), (0, 1), (1, 0), (1, 1)):
        *_, middle, on_a, inside = ridge_dots(p, done, r, c)
        thin = ridges.vhalf(p, middle) < 0.8
        want = np.where(thin | on_a, 1, 0)  # black on A's side and on the tops, which take the darker colour
        assert (done.faces[r, c] == want)[inside].mean() > 0.999
    thinner = filament.reduce_ridged(a, b, p, 2, ["#ffffff", "#000000"], narrowest=0.4, dot=0.1)
    assert 0.02 < thinner.tops < done.tops < 0.5
    assert done.report()["ridged"] is True and done.report()["tops"] == round(done.tops, 4)
    assert done.picture().size == (p.cols * round(p.tile / 0.1), p.rows * round(p.tile / 0.1))


def test_each_side_of_a_v_ridge_takes_its_own_picture_where_the_seat_sees_it():
    p = Puzzle(rows=2, cols=2, tile=30.0, ridge_width=10.0, ridge_tip=0.8)
    a = np.zeros((96, 96, 3), np.uint8)
    a[:, 48:] = 255  # A: black on the left, white on the right
    b = np.zeros((96, 96, 3), np.uint8)
    b[:48] = 255     # B: white above, black below
    done = filament.reduce_ridged(Image.fromarray(a), Image.fromarray(b), p, 2, ["#000000", "#ffffff"], narrowest=0.4, dot=0.1)
    for r, c in ((0, 0), (0, 1), (1, 0), (1, 1)):
        x, y, _, _, middle, on_a, inside = ridge_dots(p, done, r, c)
        wide = inside & (ridges.vhalf(p, middle) >= 0.4)
        for degrees, picture, side in ((0, a, on_a), (90, b, ~on_a)):
            px, py, turn = pose(r, c, degrees, p)
            t = np.radians(turn)
            spots = np.column_stack([(x * np.cos(t) - y * np.sin(t) + px)[wide & side], (x * np.sin(t) + y * np.cos(t) + py)[wide & side],
                                     p.plate + middle[wide & side]])
            uv = ridges.seen_at(spots, p)
            row = np.clip(((1 - uv[:, 1]) * 96).astype(int), 0, 95)
            col = np.clip((uv[:, 0] * 96).astype(int), 0, 95)
            assert (done.faces[r, c][wide & side] == (picture[row, col, 0] > 127)).mean() > 0.98


def test_runs_too_short_to_print_take_the_nearer_colour_along_the_ridge():
    labels = np.array([[0, 0, 0, 0, 1, 0, 0, 0, 0, 2, 2, 2, 2, 2, 1, 1, 0, 0, 0, 0, 0]])
    inside = np.ones(labels.shape, bool)
    cleaned = filament._clean_runs(labels, inside, 4)
    assert cleaned.tolist() == [[0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 2, 2, 2, 2, 2, 0, 0, 0, 0, 0, 0]]
    inside[0, :2] = False  # outside the tile: kept as it is, and it ends the run beside it
    edge = filament._clean_runs(labels, inside, 3)
    assert edge[0, :2].tolist() == [0, 0] and edge[0, 2:4].tolist() == [0, 0] and edge[0, 4] == 0


def test_the_best_common_filaments_for_v_ridges_suit_both_pictures():
    p = Puzzle()
    named = dict(filament.COMMON)
    a, b = (Image.new("RGB", (200, 200), named[name]) for name in ("Black", "Yellow"))
    assert filament.best_common(a, p, 2, walls=b) == [("Black", "#000000"), ("Yellow", "#f4ee2a")]
    assert ("Black", "#000000") in filament.best_common(a, p, 2) and ("Yellow", "#f4ee2a") not in filament.best_common(a, p, 2)


def test_specks_go_and_larger_patches_stay_where_they_are():
    labels = np.zeros((100, 100), np.uint8)
    labels[20:60, 20:60] = 1       # 20 x 20 mm
    labels[80:84, 80:84] = 2       # 2 x 2 mm, on the background
    labels[38:42, 38:42] = 2       # and on the large patch
    out = filament.without_specks(labels, 3, .5)
    assert not (out == 2).any()
    assert (out[24:56, 24:56] == 1).all() and (out[70:, 70:] == 0).all()
    assert (out != labels).mean() < .01
    only = np.indices((8, 8)).sum(axis=0) % 2
    assert (filament.without_specks(only, 2, .5) == only).all()  # nothing but specks: left alone


def test_smoothing_leaves_fewer_pieces_to_print_in_the_same_colours():
    p = replace(SMALL, tile=50., ridge_width=10., ridge_tip=.8)
    rng = np.random.default_rng(5)
    a, b = (Image.fromarray(np.where(rng.random((128, 192, 1)) < .05, 255, np.asarray(blocks(p))).astype(np.uint8)) for _ in range(2))
    codes = ("#14285a", "#dcbe78", "#aa2828", "#f0f0eb")
    rough, tidy = (filament.reduce_ridged(a, b, p, 4, codes, .4, .2, on_printer=True, smooth=on) for on in (False, True))

    def pieces(done):
        return int((np.diff(done.strips.astype(int), axis=-1) != 0).sum())

    assert pieces(tidy) < pieces(rough) / 2
    assert (tidy.palette == rough.palette).all()

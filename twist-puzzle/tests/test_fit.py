"""Scaling, placing and toning the owner's pictures. None of this needs the image model."""
import io

import numpy as np
import pytest
from PIL import Image, ImageDraw

from core.config import Config, Picture
from core.params import Puzzle
from core.twist import twist
from generate import fit, inputs


def blob(size, centre, radius, colour="navy", background: str | tuple[int, ...] = "ivory", mode="RGB"):
    image = Image.new(mode, size, background)
    x, y = centre
    ImageDraw.Draw(image).ellipse([x - radius, y - radius, x + radius, y + radius], fill=colour)
    return image


def centre_and_width(image, dark=90):
    """Where the dark shape is, as shares of the picture."""
    mask = np.asarray(image.convert("L")) < dark
    rows, cols = np.flatnonzero(mask.any(1)), np.flatnonzero(mask.any(0))
    h, w = mask.shape
    return (cols[0] + cols[-1]) / 2 / w, (rows[0] + rows[-1]) / 2 / h, (cols[-1] - cols[0] + 1) / w


def test_subjects_of_different_sizes_and_places_end_up_alike():
    a = blob((900, 600), (250, 420), 90)             # small, low and to the left, in a wide picture
    b = blob((500, 800), (300, 260), 190, "maroon")  # large, high and to the right, in a tall one
    found = fit.fit(a, b, 4, 4, 64, evenness=0)
    (xa, ya, wa), (xb, yb, wb) = centre_and_width(found.a), centre_and_width(found.b)
    assert found.a.size == found.b.size == (256, 256)
    assert abs(xa - 0.5) < 0.12 and abs(xb - 0.5) < 0.12 and abs(ya - 0.5) < 0.2 and abs(yb - 0.5) < 0.2
    assert 0.7 < wa / wb < 1.4


def test_a_perfect_pair_is_recognised():
    """B made by twisting A can agree completely, so the search should find almost that."""
    rng = np.random.default_rng(3)
    a = Image.fromarray(rng.integers(0, 255, (8, 8, 3), np.uint8)).resize((512, 512), Image.Resampling.NEAREST)
    b = Image.fromarray(twist(np.asarray(a)))
    plain = fit.agreement(fit.pixels(a), fit.pixels(b), 4, 4)
    assert plain == pytest.approx(1, abs=1e-4)


@pytest.mark.parametrize("grid", [(4, 4), (3, 5), (2, 7), (6, 2)])
def test_every_fit_fills_the_sheet(grid: tuple[int, int]):
    a, b = blob((640, 480), (200, 200), 100), blob((480, 640), (240, 300), 120)
    for choice in range(4):
        found = fit.fit(a, b, *grid, 32, choice=choice)
        assert found.a.size == found.b.size == (grid[1] * 32, grid[0] * 32)
        assert np.isfinite(found.agreement)


def test_the_four_choices_are_different_but_repeatable():
    a, b = blob((640, 480), (200, 200), 100), blob((480, 640), (240, 300), 120)
    crops = [fit.fit(a, b, 4, 4, 32, choice=n).crops for n in range(4)]
    assert len(set(crops)) == 4
    assert crops[2] == fit.fit(a, b, 4, 4, 32, choice=2).crops


def test_evening_out_brings_the_tiles_colours_together():
    a, b = blob((256, 256), (128, 128), 80, "navy", "ivory"), blob((256, 256), (128, 128), 80, "orange", "teal")
    x, y = fit.pixels(a), fit.pixels(b)
    def gap(x, y):
        back = twist(y, 4, 4, back=True)
        return np.abs(x.reshape(4, 64, 4, 64, 3).mean((1, 3)) - back.reshape(4, 64, 4, 64, 3).mean((1, 3))).mean()
    gaps = [gap(*fit.even_out(x, y, 4, 4, amount)) for amount in (0, 0.5, 1)]
    assert gaps[0] > 1.5 * gaps[1] > 1.5 * gaps[2]
    assert np.allclose(fit.even_out(x, y, 4, 4, 0)[0], x, atol=1e-3)


def test_lifting_contrast_treats_both_views_the_same():
    dull = 0.4 + 0.2 * np.random.default_rng(0).random((128, 128, 3)).astype(np.float32)
    bright = fit.lift(dull)
    assert bright.std() > 1.5 * dull.std() and bright.min() >= 0 and bright.max() <= 1
    assert np.allclose(fit.lift(twist(dull)), twist(bright), atol=1e-5)
    assert np.allclose(fit.lift(dull, 0), dull, atol=1e-5)


def busy(seed, size=(400, 400), centre=(200, 200), radius=110):
    """A subject full of detail on a plain background."""
    speckles = np.random.default_rng(seed).integers(0, 255, (size[1] // 8, size[0] // 8, 3), np.uint8)
    image = Image.new("RGB", size, "ivory")
    mask = blob(size, centre, radius, "white", "black").convert("L")
    image.paste(Image.fromarray(speckles).resize(size, Image.Resampling.NEAREST), (0, 0), mask)
    return image


def joined(apart, balance=0.5, grid: tuple[int, int] = (4, 4)):
    found = fit.fit(busy(1), busy(2), *grid, 64, evenness=0, apart=apart)
    a, b = fit.pixels(found.a), fit.pixels(found.b)
    owner, kept = fit.share_out(a, b, *grid, balance)
    return a, b, owner, kept, fit.join(a, b, owner, *grid)


def test_placing_the_pictures_apart_keeps_more_of_both():
    together, apart = (min(joined(n)[3]) for n in (0, 6))
    assert apart > 0.8 and apart > together + 0.1


@pytest.mark.parametrize("apart", [0, 4])
def test_both_pictures_keep_the_same_share_unless_told_otherwise(apart):
    a, b = joined(apart)[3]
    assert 0 < a <= 1 and a == pytest.approx(b, abs=0.02)
    a, b = joined(apart, balance=0.7)[3]
    assert a > b


@pytest.mark.parametrize("grid", [(4, 4), (3, 5)])
def test_each_patch_shows_one_picture_exactly(grid):
    """Nothing is averaged: away from the borders between patches, a view is its own picture untouched."""
    a, b, owner, _, sheet = joined(4, grid=grid)
    assert owner.min() >= 0 and owner.max() <= 1
    assert np.allclose(fit.join(a, b, np.ones_like(owner), *grid), a, atol=1e-3)
    assert np.allclose(twist(fit.join(a, b, np.zeros_like(owner), *grid), *grid), b, atol=1e-3)
    mine = owner[..., 0] > 0.999
    off = np.abs(sheet - a).mean(2)
    assert mine.mean() > 0.2 and np.median(off[mine]) < 0.02 < off[~mine].mean()


@pytest.mark.parametrize("one, two", [("black", "black"), ("white", "navy")])
def test_joining_blank_pictures_does_not_break_anything(one, two):
    a, b = (fit.pixels(Image.new("RGB", (128, 128), c)) for c in (one, two))
    owner, kept = fit.share_out(a, b, 4, 4)
    assert np.isfinite(owner).all() and np.isfinite(kept).all() and np.isfinite(fit.join(a, b, owner, 4, 4)).all()


@pytest.mark.parametrize("picture", [np.zeros((200, 200, 3)), np.full((200, 200, 3), 255), np.full((200, 200, 3), 128)])
def test_a_blank_picture_does_not_break_anything(picture):
    blank = Image.fromarray(picture.astype(np.uint8))
    found = fit.fit(blank, blob((300, 300), (150, 150), 80), 4, 4, 32)
    assert np.isfinite(found.agreement)
    assert np.isfinite(fit.lift(fit.pixels(fit.blend(found.a, found.b, 4, 4)))).all()


# ---- Checking pictures in

def saved(image, kind="PNG", **options):
    out = io.BytesIO()
    image.save(out, kind, **options)
    return out.getvalue()


@pytest.mark.parametrize("kind", ["PNG", "JPEG", "WEBP", "GIF", "TIFF", "BMP"])
def test_common_kinds_are_read(kind):
    assert inputs.read(saved(blob((300, 200), (150, 100), 50), kind)).size == (300, 200)


def test_a_photo_taken_sideways_is_turned_upright():
    exif = Image.Exif()
    exif[0x0112] = 6  # "turn me a quarter turn to the right"
    assert inputs.read(saved(blob((300, 200), (150, 100), 50), "JPEG", exif=exif)).size == (200, 300)


@pytest.mark.parametrize("mode, kind", [("L", "PNG"), ("P", "PNG"), ("1", "PNG"), ("CMYK", "JPEG"), ("I;16", "PNG"), ("LA", "PNG")])
def test_unusual_colour_kinds_are_read(mode, kind):
    image = blob((300, 200), (150, 100), 50).convert("L" if mode == "I;16" else mode)
    if mode == "I;16":
        image = Image.fromarray(np.asarray(image).astype(np.uint16) * 257)
    found = inputs.read(saved(image, kind))
    assert found.mode in ("RGB", "RGBA")
    levels = np.asarray(found.convert("L"))
    assert levels.min() < 90 and levels.max() > 200  # still a dark shape on a light ground


@pytest.mark.parametrize("data, said", [
    (b"", "isn't a picture"), (b"hello", "isn't a picture"), (b"\x89PNG\r\n\x1a\n" + b"\0" * 50, "isn't a picture"),
    (saved(blob((300, 200), (150, 100), 50))[:400], "isn't a picture"),
    (saved(Image.new("RGB", (30, 30))), "too small"), (saved(Image.new("RGB", (2000, 100))), "long and thin"),
])
def test_bad_files_are_explained(data, said):
    with pytest.raises(ValueError, match=said):
        inputs.read(data)


def test_a_picture_built_to_fill_the_memory_is_refused():
    """20,000 x 20,000 plain pixels are a tiny file but over a gigabyte once opened."""
    with pytest.raises(ValueError, match="too many pixels|picture this app can read"):
        inputs.read(saved(Image.new("1", (20000, 20000))))


def test_a_huge_photo_is_kept_at_a_sensible_size():
    assert max(inputs.read(saved(blob((6000, 4000), (3000, 2000), 900), "JPEG")).size) == inputs.SIDE


def test_pictures_are_kept_by_their_contents(tmp_path):
    data = saved(blob((300, 200), (150, 100), 50))
    name = inputs.add(tmp_path, data)
    assert inputs.add(tmp_path, data) == name and len(list((tmp_path / "inputs").iterdir())) == 1
    assert Config(picture=Picture(image_a=name)).problems() == []
    assert inputs.get(tmp_path, name).size == (300, 200)


@pytest.mark.parametrize("name", ["../config.json", "/etc/passwd", "a.png", "0123456789abcdef.png/..", "0123456789ABCDEF.png"])
def test_only_kept_pictures_can_be_named(tmp_path, name):
    assert Config(picture=Picture(image_a=name)).problems()
    with pytest.raises(ValueError):
        inputs.get(tmp_path, name)


def test_a_see_through_background_takes_the_other_pictures_colour(tmp_path):
    clear = blob((300, 300), (150, 150), 90, "navy", (0, 0, 0, 0), "RGBA")
    solid = blob((300, 300), (150, 150), 90, "maroon", "orange")
    names = [inputs.add(tmp_path, saved(i)) for i in (clear, solid)]
    given, found = inputs.fitted(Config(picture=Picture(image_a=names[0], image_b=names[1], evenness=0, own="keep")), tmp_path)
    corner = np.asarray(given["a"])[3, 3].astype(int)
    assert np.abs(corner - [255, 165, 0]).max() < 12 and found["agreement"] > 0.2


def test_one_picture_alone_is_fitted_too(tmp_path):
    name = inputs.add(tmp_path, saved(blob((500, 300), (130, 150), 80)))
    given, found = inputs.fitted(Config(Puzzle(rows=3, cols=5), Picture(image_b=name)), tmp_path)
    assert set(given) == {"b"} and found == {} and given["b"].size == (5 * 136, 3 * 136)
    assert inputs.fitted(Config(), tmp_path) == ({}, {})

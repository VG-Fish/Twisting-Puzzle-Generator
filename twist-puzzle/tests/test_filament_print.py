"""Print files in filament colours: closed parts that fill each face exactly, face down on the bed; or for V-ridges, closed
parts that fill the ridges exactly, strip by strip, standing on their backs."""
import itertools
import zipfile

import numpy as np
import pytest
import trimesh
from manifold3d import Manifold, Mesh
from PIL import Image

from core import filament
from core.params import Puzzle
from core.ridges import vaxes
from core.tiles import build_tile
from export.filament import filament_changes, main, plates, ridge_parts, tile_parts, write_filament

P = Puzzle(rows=2, cols=3, tile=30.0)


def busy(p, px=96, seed=7):
    small = np.random.default_rng(seed).integers(0, 255, (p.rows * 3, p.cols * 3, 3), np.uint8)
    return Image.fromarray(small).resize((p.cols * px, p.rows * px), Image.Resampling.BICUBIC)


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    folder = tmp_path_factory.mktemp("filament")
    done = filament.reduce(busy(P), P, 3, dot=0.2)
    return done, folder, write_filament(P, done, folder, depth=0.6, bed=256.0)


def solid(mesh):
    return Manifold(Mesh(np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.uint32)))


def parts_of(path):
    """Each part of the one object in a file, as a mesh, by name."""
    scene = trimesh.load_scene(path)
    out = {}
    for node in scene.graph.nodes_geometry:
        move, geometry = scene.graph[node]
        mesh = scene.geometry[geometry].copy()
        mesh.apply_transform(move)
        out[geometry] = mesh
    return out


def on_the_bed(mesh, x, y):
    """Whether a part touches the bed at this point."""
    flat = mesh.triangles[np.all(np.abs(mesh.triangles[:, :, 2]) < 1e-4, axis=1)][:, :, :2]
    a, b, c = flat[:, 0], flat[:, 1], flat[:, 2]

    def cross(u, v):
        return u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]

    point = np.array([x, y])
    sides = np.stack([cross(b - a, point - a), cross(c - b, point - b), cross(a - c, point - c)], axis=1)
    return bool(np.any(np.all(sides > 0, axis=1) | np.all(sides < 0, axis=1)))


def test_every_tile_is_its_base_and_coloured_parts_with_nothing_missing_or_doubled():
    done = filament.reduce(busy(P), P, 3, dot=0.2)
    face = (P.tile - P.face_gap) ** 2 * 0.6
    for r, c in itertools.product(range(P.rows), range(P.cols)):
        base, colours = tile_parts(r, c, done.faces[r, c], 3, P, 0.6)
        colours = [part for part in colours if part is not None]
        assert np.isclose(sum(part.volume() for part in colours), face, rtol=1e-6)
        for one, two in itertools.combinations(colours, 2):
            assert (one ^ two).volume() < 1e-6
        whole = Manifold.batch_boolean([base, *colours], __import__("manifold3d").OpType.Add)
        assert np.isclose(whole.volume(), build_tile(r, c, P).volume(), rtol=1e-6)
        assert np.isclose(base.volume() + sum(part.volume() for part in colours), build_tile(r, c, P).volume(), rtol=1e-6)


def test_each_colour_covers_the_dots_it_should(made):
    done, *_ = made
    base, colours = tile_parts(1, 2, done.faces[1, 2], 3, P, 0.6)
    n = done.faces.shape[2]
    half = (P.tile - P.face_gap) / 2
    for row, col in ((3, 5), (n // 2, n // 3), (n - 2, n - 9)):
        x, y = -half + (col + 0.5) * 2 * half / n, half - (row + 0.5) * 2 * half / n
        dot = Manifold.cube([0.01, 0.01, 0.01], True).translate([x, y, P.plate - 0.3])
        inside = [k for k, part in enumerate(colours) if part is not None and (part ^ dot).volume() > 0]
        assert inside == [done.faces[1, 2, row, col]]


def test_one_plate_with_a_closed_part_for_the_base_and_each_colour(made):
    done, folder, files = made
    assert [f.name for f in files if f.suffix == ".3mf"] == ["tiles-1.3mf", "pins.3mf"]
    parts = parts_of(folder / "tiles-1.3mf")
    assert set(parts) == {"base", "colour 1", "colour 2", "colour 3"}
    assert all(mesh.is_watertight and mesh.volume > 0 for mesh in parts.values())
    faces = P.rows * P.cols * (P.tile - P.face_gap) ** 2 * 0.6
    assert np.isclose(sum(parts[f"colour {k}"].volume for k in (1, 2, 3)), faces, rtol=1e-4)
    shares = [parts[f"colour {k}"].volume / faces for k in (1, 2, 3)]
    assert np.allclose(shares, done.shares, atol=1e-4)


def test_the_tiles_lie_face_down_with_the_colours_on_the_bed(made):
    _, folder, _ = made
    parts = parts_of(folder / "tiles-1.3mf")
    for k in (1, 2, 3):
        assert np.allclose(parts[f"colour {k}"].bounds[:, 2], [0, 0.6], atol=1e-4)
    assert np.isclose(parts["base"].bounds[0, 2], 0.6, atol=1e-4)
    assert np.all(parts["base"].bounds[1, :2] <= 256 - 2)


def test_the_file_names_its_parts_and_their_colours_in_one_object(made):
    done, folder, _ = made
    model = zipfile.ZipFile(folder / "tiles-1.3mf").read("3D/3dmodel.model").decode()
    assert 'unit="millimeter"' in model and model.count("<component ") == 4 and model.count("<item ") == 1
    for code in (filament.to_hex(rgb) for rgb in done.palette):
        assert f'displaycolor="{code.upper()}FF"' in model


def test_the_picture_is_not_mirrored_on_the_bed(made):
    """Seen from below, through the bed, the face shows view A the right way round."""
    done, folder, _ = made
    parts = parts_of(folder / "tiles-1.3mf")
    tiles = plates(P, 256.0)[0]
    r, c, x, y = tiles[0]
    n = done.faces.shape[2]
    half = (P.tile - P.face_gap) / 2
    for row, col in ((4, n - 6), (n - 6, 4)):
        # A dot of the face in the tile's own frame, turned over about x: x stays, y changes sign.
        fx, fy = -half + (col + 0.5) * 2 * half / n, half - (row + 0.5) * 2 * half / n
        inside = [k for k in (1, 2, 3) if on_the_bed(parts[f"colour {k}"], x + fx, y - fy)]
        assert inside == [done.faces[r, c, row, col] + 1]


def test_tiles_are_shared_out_between_plates_that_fit_the_bed():
    p = Puzzle(rows=8, cols=8, tile=25.0)
    laid = plates(p, 256.0)
    assert len(laid) == 4 and sorted(len(tiles) for tiles in laid) == [16] * 4
    assert sorted((r, c) for tiles in laid for r, c, *_ in tiles) == list(itertools.product(range(8), range(8)))
    for tiles in laid:
        xs, ys = np.array([t[2] for t in tiles]), np.array([t[3] for t in tiles])
        assert xs.min() - 17.5 >= 0 and xs.max() + 17.5 <= 256 and ys.max() + 17.5 <= 256
    assert len(plates(Puzzle(), 256.0)) == 1 and len(plates(Puzzle(), 210.0)) == 4


def test_notes_masks_and_a_preview_come_with_it(made):
    done, folder, files = made
    notes = (folder / "print-notes.txt").read_text()
    for code in (filament.to_hex(rgb) for rgb in done.palette):
        assert code in notes
    assert "3 layers" in notes and "face down" in notes and "supports" in notes
    masks = sorted(folder.glob("colour-*.png"))
    assert len(masks) == 3
    total = np.sum([np.asarray(Image.open(mask)) > 0 for mask in masks], axis=0)  # how many colours cover each pixel
    assert total.max() == 1 and np.isclose((total > 0).mean(), 1, atol=0.03)  # all but the gaps
    assert (folder / "preview.png").exists()


def test_the_command_writes_files_for_a_candidate(tmp_path, capsys):
    from core.config import Config, Filament, save
    project = tmp_path / "project"
    folder = project / "candidates" / "5"
    folder.mkdir(parents=True)
    save(Config(P), folder / "config.json")
    save(Config(P, filament=Filament(colours=2)), project / "config.json")
    busy(P).save(folder / "a.png")
    main(["--project", str(project), "--candidate", "5"])
    assert (project / "exports" / "filament-5-2" / "tiles-1.3mf").exists()
    with pytest.raises(SystemExit, match="'#12' isn't a colour"):
        main(["--project", str(project), "--candidate", "5", "--filaments", "#12 #fff"])


# ---- V-ridges

V = Puzzle(rows=2, cols=2, tile=30.0, ridge_width=10.0, ridge_tip=0.8)


@pytest.fixture(scope="module")
def ridged(tmp_path_factory):
    folder = tmp_path_factory.mktemp("ridged")
    done = filament.reduce_ridged(busy(V), busy(V, seed=11), V, 2, ["#000000", "#ffffff"], narrowest=0.4, dot=0.2)
    return done, folder, write_filament(V, done, folder, bed=256.0, narrowest=0.4)


def test_every_v_ridged_tile_is_its_base_and_coloured_parts_with_nothing_missing_or_doubled(ridged):
    done, *_ = ridged
    for r, c in itertools.product(range(V.rows), range(V.cols)):
        base, colours = ridge_parts(r, c, done.strips[r, c], 2, V, done.laid)
        assert all(part is not None for part in colours)
        assert (colours[0] ^ colours[1]).volume() < 1e-6 and (base ^ colours[0]).volume() < 1e-6 and (base ^ colours[1]).volume() < 1e-6
        assert np.isclose(base.volume() + sum(part.volume() for part in colours), build_tile(r, c, V, "v").volume(), rtol=1e-6)
        assert np.isclose(base.bounding_box()[5], V.plate - filament.LAYER)  # the colours start one layer down in the face plate


def test_each_side_of_each_ridge_is_its_strips_colour_just_inside_the_face(ridged):
    done, *_ = ridged
    laid, half = done.laid, (V.tile - V.face_gap) / 2
    for r, c in ((0, 0), (0, 1)):
        _, colours = ridge_parts(r, c, done.strips[r, c], 2, V, laid)
        cos, sin = vaxes(r, c)
        rng, tried = np.random.default_rng(r * 2 + c), 0
        while tried < 40:
            tip, side, layer = rng.integers(1, 2 * laid.count), rng.integers(2), rng.integers(laid.layers - 1)
            at = rng.integers(2, done.strips.shape[-1] - 2)
            row = done.strips[r, c, tip, side, layer]
            X = (tip - laid.count) * laid.width + (2 * side - 1) * (laid.reach[layer] - 0.05)
            Y = (at + 0.5) * laid.dot - laid.length
            x, y = X * cos - Y * sin, X * sin + Y * cos
            if laid.reach[layer] < 0.2 or abs(x) > half - 0.5 or abs(y) > half - 0.5 or len(set(row[at - 1:at + 2])) > 1:
                continue  # too near a tip, the tile's edge or the end of a run
            dot = Manifold.cube([0.02, 0.02, 0.02], True).translate([x, y, V.plate + laid.middle[layer]])
            assert [k for k, part in enumerate(colours) if (part ^ dot).volume() > 0] == [row[at]]
            tried += 1


def test_v_ridged_tiles_stand_on_their_backs_in_closed_parts(ridged):
    done, folder, files = ridged
    assert [f.name for f in files if f.suffix == ".3mf"] == ["tiles-1.3mf", "pins.3mf"]
    parts = parts_of(folder / "tiles-1.3mf")  # loading joins corners in the same place, as a slicer may
    assert set(parts) == {"base", "colour 1", "colour 2"}
    assert all(mesh.is_watertight and mesh.volume > 0 for mesh in parts.values())
    start = 4 * V.layer + V.plate - filament.LAYER
    assert np.allclose(parts["base"].bounds[:, 2], [0, start], atol=1e-4)
    for k in (1, 2):
        assert np.isclose(parts[f"colour {k}"].bounds[0, 2], start, atol=1e-4)
    whole = sum(build_tile(r, c, V, "v").volume() for r, c in itertools.product(range(V.rows), range(V.cols)))
    assert np.isclose(sum(mesh.volume for mesh in parts.values()), whole, rtol=1e-4)
    assert np.all(parts["base"].bounds[1, :2] <= 256 - 2)


def test_v_ridged_tiles_lie_as_the_puzzle_looks_from_the_front(ridged):
    """Each tile in its place and the right way round: the top row at the back of the bed, the left column on the left.
    The four kinds of tile have their lugs at different heights, so a tile in the wrong place wouldn't fit."""
    done, folder, _ = ridged
    laid = plates(V, 256.0)[0]
    back = min(t[3] for t in laid) + max(t[3] for t in laid)
    whole = solid(parts_of(folder / "tiles-1.3mf")["base"])
    for r, c, x, y in laid:
        placed = ridge_parts(r, c, done.strips[r, c], 2, V, done.laid)[0].translate([x, back - y, 4 * V.layer])
        assert np.isclose((whole ^ placed).volume(), placed.volume(), rtol=1e-4)
    where = {(r, c): (x, back - y) for r, c, x, y in laid}
    assert where[(0, 0)][1] > where[(1, 0)][1] and where[(0, 0)][0] < where[(0, 1)][0]


def test_v_ridged_notes_masks_and_a_preview_of_both_views(ridged):
    done, folder, files = ridged
    notes = (folder / "print-notes.txt").read_text()
    assert notes.startswith("V-RIDGED PUZZLE IN 2 FILAMENT COLOURS")
    for words in ("#000000", "#ffffff", "on their backs", "supports", "prime tower", "0.4 mm wide", "filament changes",
                  f"from {4 * V.layer + V.plate - filament.LAYER:g} mm above the bed"):
        assert words in notes
    assert "not a whole number of layers" not in notes
    assert len(sorted(folder.glob("colour-*.png"))) == 2
    preview = np.asarray(Image.open(folder / "preview.png"))
    assert preview.shape == (V.rows * 300, 2 * V.cols * 300 + 40, 3)


def test_the_preview_shows_each_view_in_its_own_picture():
    p = V
    a, b = Image.new("RGB", (60, 60), "black"), Image.new("RGB", (60, 60), "white")
    done = filament.reduce_ridged(a, b, p, 2, ["#000000", "#ffffff"], narrowest=0.4, dot=0.2)
    seen_a, seen_b = filament.as_seen(done, p, (120, 120))
    assert (seen_a.mean(axis=-1) < 128).mean() > 0.97        # A is black
    assert 0.8 < (seen_b.mean(axis=-1) > 128).mean() < 0.999  # B is white, but for the tops both views see, which take black


def test_filament_changes_count_each_extra_colour_in_each_layer():
    strips = np.zeros((2, 3, 2, 4, 5), np.uint8)  # tiles x tips x sides x layers x along
    strips[0, 0, 0, 1, 2] = 1        # layer 1 has two colours
    strips[1, 2, 1, 3, :] = 2        # layer 3 has two
    strips[0, 1, 0, 3, 0] = 1        # and a third
    assert filament_changes(strips) == 1 + 2


def test_print_files_for_a_v_ridged_candidate_from_the_command_line(tmp_path):
    from core.config import Config, Picture, save
    project = tmp_path / "project"
    folder = project / "candidates" / "5"
    folder.mkdir(parents=True)
    then = Config(puzzle=V, picture=Picture(image_a="0123456789abcdef.png", image_b="fedcba9876543210.png", own="vridges"))
    save(then, folder / "config.json")
    busy(V).save(folder / "a.png")
    busy(V, seed=11).save(folder / "b.png")
    save(then, project / "config.json")
    main(["--project", str(project), "--candidate", "5", "--colours", "2", "--filaments", "#000000 #ffffff"])
    out = project / "exports" / "filament-5-2"
    assert (out / "tiles-1.3mf").is_file() and (out / "print-notes.txt").read_text().startswith("V-RIDGED")

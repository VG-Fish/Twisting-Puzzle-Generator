"""Print files in filament colours: closed parts that fill each face exactly, face down on the bed."""
import itertools
import zipfile

import numpy as np
import pytest
import trimesh
from manifold3d import Manifold, Mesh
from PIL import Image

from core import filament
from core.params import Puzzle
from core.tiles import build_tile
from export.filament import main, plates, tile_parts, write_filament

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

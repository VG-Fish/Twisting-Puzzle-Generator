import itertools
import re
import zipfile

import numpy as np
import pytest
import trimesh
from manifold3d import Manifold, Mesh

from core.params import Puzzle
from core.tiles import build_pin, build_tile
from core.twist import pose
from export.print3d import main, write_hinge_test


@pytest.fixture(scope="module")
def parts(tmp_path_factory):
    folder = tmp_path_factory.mktemp("exports")
    write_hinge_test(Puzzle(), folder)
    scene = trimesh.load_scene(folder / "hinge-test.3mf")
    out = {}
    for node in scene.graph.nodes_geometry:
        move, geometry = scene.graph[node]
        mesh = scene.geometry[geometry].copy()
        mesh.apply_transform(move)
        out[node] = mesh
    return folder, out


def solid(mesh):
    mesh = mesh.copy()
    mesh.merge_vertices()
    return Manifold(Mesh(np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.uint32)))


def centred(s):
    x0, y0, z0, x1, y1, _ = s.bounding_box()
    return s.translate([-(x0 + x1) / 2, -(y0 + y1) / 2, -z0])


def test_four_tiles_and_six_pins_all_watertight(parts):
    _, found = parts
    assert len([n for n in found if n.startswith("tile")]) == 4
    assert len([n for n in found if n.startswith("pin")]) == 6
    assert len(found) == 10
    assert all(m.is_watertight and m.volume > 0 for m in found.values())


def test_file_is_in_millimetres_at_the_right_size(parts):
    folder, found = parts
    model = zipfile.ZipFile(folder / "hinge-test.3mf").read("3D/3dmodel.model").decode()
    assert re.search(r'unit="millimeter"', model)
    for name, mesh in found.items():
        want = [60, 60, 15] if name.startswith("tile") else [7, 7, 5.4]
        assert np.allclose(mesh.extents, want, atol=0.02), name


def test_everything_sits_on_the_bed_without_touching(parts):
    _, found = parts
    assert all(abs(m.bounds[0][2]) < 1e-4 for m in found.values())
    for a, b in itertools.combinations(found.values(), 2):
        gap = np.maximum(a.bounds[0] - b.bounds[1], b.bounds[0] - a.bounds[1])[:2].max()
        assert gap >= 3


def test_tiles_are_picture_side_down_and_not_mirrored(parts):
    _, found = parts
    for r, c in itertools.product(range(2), range(2)):
        printed = centred(solid(found[f"tile_{r}_{c}"]))
        want = centred(build_tile(r, c, Puzzle()).rotate([180, 0, 0]))
        assert (printed - want).volume() + (want - printed).volume() < 0.1
        assert printed.slice(0.01).area() == pytest.approx(49.6**2, abs=0.1)  # the flat face


def test_bed_layout_is_the_sheet_seen_from_the_back(parts):
    """The assembly notes tell people to keep the tiles where they lay on the bed."""
    _, found = parts
    bed = {(r, c): found[f"tile_{r}_{c}"].bounds.mean(axis=0)[:2] for r in range(2) for c in range(2)}
    for (r, c), spot in bed.items():
        x, y, _ = pose(r, c, 0, Puzzle(rows=2, cols=2))
        seen_from_back = np.sign([x, -y])
        assert np.array_equal(np.sign(spot - np.mean(list(bed.values()), axis=0)), seen_from_back)


def test_pins_stand_on_their_heads(parts):
    _, found = parts
    want = centred(build_pin(Puzzle()))
    for name, mesh in found.items():
        if name.startswith("pin"):
            got = centred(solid(mesh))
            assert (got - want).volume() + (want - got).volume() < 0.01


def test_notes_record_the_settings_used(tmp_path):
    main(["hinge-test", "--out", str(tmp_path), "--set", "pin_slack=0.4"])
    notes = (tmp_path / "print-notes.txt").read_text()
    assert "pin_slack = 0.4" in notes and "supports" in notes.lower()


@pytest.mark.parametrize("bad,message", [("pin_slack=9", "Pin fit"), ("colour=3", "colour"), ("tile=big", "tile")])
def test_bad_settings_stop_the_export(tmp_path, bad, message):
    with pytest.raises(SystemExit) as stop:
        main(["hinge-test", "--out", str(tmp_path), "--set", bad])
    assert message in str(stop.value)
    assert not list(tmp_path.iterdir())

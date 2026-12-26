from dataclasses import replace
from io import BytesIO
from itertools import combinations
from zipfile import ZipFile

import numpy as np
import pytest
import trimesh
from manifold3d import CrossSection, OpType

from core.config import Config, Picture
from core.jigsaw import footprints, matching_bases, outlines, twist_contacts
from core.params import Puzzle
from core.tiles import place_tile
from core.twist import pose
from export.jigsaw import _piece_cuts, _ridged_sheet
from export.jigsaw_cura import cura_zip
from export.print3d import to_mesh


def test_shared_jigsaw_cuts_fill_the_board_with_tabs_and_sockets():
    p = Puzzle()
    plans = outlines(p, 944000)
    sections = [CrossSection([points]) for points in plans]
    assert len(sections) == 16
    assert all(section.num_contour() == 1 for section in sections)
    assert all((a ^ b).area() == pytest.approx(0, abs=1e-5) for a, b in combinations(sections, 2))
    merged = CrossSection.batch_boolean(sections, OpType.Add)
    assert merged.area() == pytest.approx((p.cols * p.tile)**2)
    assert len(merged.simplify().to_polygons()[0]) == 4
    assert all(len(points) > 4 for points in plans)
    assert sum((np.ptp(points, axis=0) > p.tile + 1).any() for points in plans) >= 12


def test_each_jigsaw_piece_is_one_closed_solid_with_clearance():
    p = Puzzle(ridge_width=10, ridge_tip=0.8)
    layout = replace(p, rows=1, cols=1, tile=p.tile * p.cols)
    sheet = _ridged_sheet(layout)
    solids = [sheet ^ cut for cut in _piece_cuts(layout, footprints(p, 944000))]
    assert all((a ^ b).is_empty() for a, b in combinations(solids, 2))
    for solid in solids:
        mesh = to_mesh(solid)
        assert mesh.volume > p.tile**2 * p.plate / 2
        assert mesh.bounds[0, 2] == pytest.approx(0)


def test_rigid_jigsaw_caps_block_the_pinned_twist():
    p = Puzzle(ridge_width=10, ridge_tip=0.8)
    cuts = footprints(p, 944000)
    frames = twist_contacts(p, cuts)
    assert len(frames) == 361
    assert not frames[0] and not frames[1]
    assert len(frames[2]) == 24
    assert not frames[180]
    assert len(frames[-1]) == 17

    layout = replace(p, rows=1, cols=1, tile=p.tile * p.cols)
    sheet = _ridged_sheet(layout)
    a, b = list(_piece_cuts(layout, cuts))[:2]

    def move(solid, col, degrees):
        x, y, _ = pose(0, col, 0, p)
        return place_tile((sheet ^ solid).translate([-x, -y, p.plate]), 0, col, degrees, p)

    for degrees in (0, 0.5, 45, 90):
        overlap = move(a, 0, degrees) ^ move(b, 1, degrees)
        marked = any(i == 0 and j == 1 for i, j, *_ in frames[round(degrees * 4)])
        assert marked == (overlap.volume() > 1e-4)


def test_matching_bases_follow_the_cap_outline_and_still_collide():
    p, seed = Puzzle(), 944000
    cuts = footprints(p, seed)
    bases = list(matching_bases(p, seed))
    for (r, c, solid), cut in zip(bases, cuts, strict=True):
        x, y, _ = pose(r, c, 0, p)
        section = solid.slice(p.plate / 2).translate([x, y])
        assert (section - cut).area() + (cut - section).area() < 1e-4
        assert len(solid.decompose()) == 1
        assert to_mesh(solid).is_watertight

    for degrees, count in ((0, 0), (0.25, 0), (0.5, 24), (45, 0), (90, 17)):
        moved = [place_tile(solid, r, c, degrees, p) for r, c, solid in bases]
        assert sum((a ^ b).volume() > 1e-4 for a, b in combinations(moved, 2)) == count


def test_cura_download_keeps_complete_tiles_as_closed_solids_on_the_bed():
    p = Puzzle(rows=2, cols=2, ridge_width=10, ridge_tip=0.8)
    config = Config(puzzle=p, picture=Picture(own="vridges", image_a="a.png", image_b="b.png"))
    with ZipFile(BytesIO(cura_zip(config, 944000, 220))) as bundle:
        assert set(bundle.namelist()) == {"tiles-1.3mf", "pins.3mf", "print-notes.txt"}
        for filename, count in (("tiles-1.3mf", 4), ("pins.3mf", 6)):
            scene = trimesh.load_scene(BytesIO(bundle.read(filename)), file_type="3mf")
            meshes = [mesh for mesh in scene.dump() if isinstance(mesh, trimesh.Trimesh)]
            assert len(meshes) == count
            assert all(mesh.is_volume and len(mesh.split()) == 1 for mesh in meshes)
            assert all(mesh.bounds[0, 2] == pytest.approx(0) for mesh in meshes)
            assert np.all(scene.bounds[0, :2] >= 5) and np.all(scene.bounds[1, :2] <= 215)
            for a, b in combinations(meshes, 2):
                assert np.any(np.maximum(a.bounds[0], b.bounds[0]) > np.minimum(a.bounds[1], b.bounds[1]))
        assert "supports on everywhere" in bundle.read("print-notes.txt").decode()

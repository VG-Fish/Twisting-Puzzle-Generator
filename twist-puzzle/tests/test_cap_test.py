"""Read back the two-cap research files. Check both the physical shape and the printed panel order."""
import itertools

import numpy as np
import pypdfium2
import trimesh
from PIL import Image
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm

from research import cap_test as trial


def test_pair_matches_the_unfolded_profile(tmp_path):
    path = tmp_path / 'pair.3mf'
    trial.caps().export(path)
    parts = trimesh.load_scene(path).dump()
    meshes = [part for part in parts if isinstance(part, trimesh.Trimesh)]
    assert len(meshes) == len(parts) == 2
    meshes.sort(key=lambda part: part.centroid[0])
    for c, part in enumerate(meshes):
        assert part.is_volume and part.euler_number == 2
        assert np.allclose(part.extents, [49.2, 49.2, 10.725])
        for ridge in trial.facets(c):
            for x, z in ridge:
                for edge in (0, 49.2):
                    corner = [x + 24.6 + c * 55.2, edge, z + 1.5]
                    # The upright wall merges with the base, so its foot may lie mid-edge.
                    points = np.tile(corner, (len(part.faces), 1))
                    near = trimesh.triangles.closest_point(part.triangles, points)
                    assert np.min(np.linalg.norm(near - corner, axis=1)) < 1e-4


def test_printed_panels_map_back_to_both_originals(tmp_path, monkeypatch):
    """Project sample points from the folded strips onto an independent flat target plane."""
    # Encode position and picture in RGB so a fold, flip or swap has an unambiguous error.
    y, x = np.indices((256, 256), dtype='uint8')
    targets = [np.stack((x, y, np.full_like(x, b)), axis=2) for b in (0, 255)]
    monkeypatch.setattr(trial, 'art', lambda: map(Image.fromarray, targets))
    path = tmp_path / 'strips.pdf'
    trial.page(path)
    scale = 300 / 72
    with pypdfium2.PdfDocument(path) as doc:
        assert len(doc) == 1 and doc[0].get_size() == letter
        raster = np.asarray(doc[0].render(scale=scale).to_pil().convert('RGB'))
    eye = 550 / np.sqrt(2)
    h = 9.225
    low = -25 - (eye - 25) * h / (2 * eye)
    high = 25 + (eye + 25) * h / (2 * (eye - h))
    errors = []
    for c in (0, 1):
        for i, ridge in enumerate(trial.facets(c)):
            left = 12 + 24.2 * i
            for start, end in itertools.pairwise(ridge):
                length = np.linalg.norm(end - start)
                for f in (.2, .5, .8):
                    x, z = start + f * (end - start)
                    for y in (-17, 0, 17):
                        # An even tile turns anticlockwise. An odd one turns clockwise.
                        wall = abs(end[0] - start[0]) < 2
                        u, v = ((-y, x) if c == 0 else (y, -x)) if wall else (x, y)
                        t = (eye - h / 2) / (eye - z)
                        u = .5 + (u + 50 * c - 25) * t / (2 * (high - low))
                        v = (high + eye - (v + eye) * t) / (high - low)
                        target = targets[int(wall)]
                        wanted = target[int(v * len(target)), int(u * target.shape[1])]
                        xx = (left + f * length) * mm
                        yy = letter[1] - (190 - 66 * c + y + 24.6) * mm
                        actual = raster[int(yy * scale), int(xx * scale)]
                        errors.append(abs(actual.astype(float) - wanted).max())
                left += length
    assert len(errors) == 288
    assert max(errors) <= 2


def test_optics_matches_viewer_and_accounts_for_flat_tops():
    from research.cap_optics import measure

    viewer = measure(0, gap=.4)
    assert np.allclose([viewer['wrong_before'], viewer['wrong_after']], [2.1, .9], atol=.1)
    clipped = measure(.5, cut=True)
    assert np.allclose([clipped['min_tip'], clipped['max_tip']], [.395, .605], atol=.001)
    assert clipped['best_worst'] > 5
    for fraction in (.375, .625):
        bands = measure(.8, count=4, lean=15, ratio=1.9, split=fraction, aside=4.7)
        assert max(bands['wrong_before'], bands['wrong_after']) < 5

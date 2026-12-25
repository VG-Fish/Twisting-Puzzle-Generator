"""The quick models of the release app must be the same models, with the right picture on each side."""
from io import BytesIO
from typing import cast

import numpy as np
import pytest
import trimesh
from PIL import Image
from trimesh.visual.material import PBRMaterial

from core.config import Config, Picture
from core.params import Puzzle
from core.project import png
from export import release_models
from export.glb import puzzle_glb
from export.jigsaw import model_glb

SEED = 1
CONFIG = Config(Puzzle(ridge_width=10, ridge_tip=0.8), Picture(own="vridges", image_a="a.png", image_b="b.png"))


def picture(red, blue):
    y, x = np.mgrid[:256, :256].astype(np.uint8)
    return Image.fromarray(np.dstack([np.full_like(x, red), x // 2 + y // 4, np.full_like(x, blue)]))


A, B = picture(220, 20), picture(20, 220)


def parts(glb):
    scene = trimesh.load_scene(BytesIO(glb), file_type="glb")
    return scene, {name: cast(trimesh.Trimesh, mesh) for name, mesh in scene.geometry.items()}


@pytest.mark.parametrize("kind", ["preview", "loose"])
def test_quick_models_match_the_ones_built_from_scratch(kind):
    quick, found = parts(release_models.model(kind, CONFIG, SEED, *(release_models.jpeg(png(image)) for image in (A, B))))
    slow, expected = parts(puzzle_glb(CONFIG.puzzle, A, walls=B, ridges="v") if kind == "preview"
                           else model_glb(CONFIG, SEED, png(A), png(B), full_color=True))
    assert found.keys() == expected.keys()
    assert quick.metadata == slow.metadata
    painted = 0
    for name, mesh in expected.items():
        np.testing.assert_array_equal(found[name].vertices, mesh.vertices)
        np.testing.assert_array_equal(found[name].faces, mesh.faces)
        material = cast(PBRMaterial, mesh.visual.material)
        if material.baseColorTexture is None:
            continue
        painted += 1
        np.testing.assert_array_equal(found[name].visual.uv, mesh.visual.uv)
        shown = np.asarray(cast(PBRMaterial, found[name].visual.material).baseColorTexture, dtype=int)
        assert np.abs(shown - np.asarray(material.baseColorTexture, dtype=int)).max() <= 12, name
    assert painted == 32


def test_shapes_are_built_once_for_every_pair_of_pictures(monkeypatch):
    built = []
    monkeypatch.setattr(release_models, "model_glb", lambda *a, **k: built.append(1) or model_glb(*a, **k))
    release_models._blank.cache_clear()
    first, second = (release_models.jpeg(png(image)) for image in (A, B))
    one = release_models.model("loose", CONFIG, SEED, first, second)
    other = release_models.model("loose", CONFIG, SEED, second, first)
    assert len(built) == 1
    assert one != other
    assert len(one) == len(other)

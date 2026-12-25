import shutil
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree
from zipfile import ZipFile

import numpy as np
import pytest
import trimesh
from fastapi.testclient import TestClient
from PIL import Image

from core import project
from core.config import load
from core.printer import PROFILES, PrintSettings
from export.release_print import palette, plates
from server import release
from tests.test_viewer import CHROME, use_page

EXAMPLE = {"a": {"source": "example-a"}, "b": {"source": "example-b"}}
BINARY = {"Content-Type": "application/octet-stream"}


def test_private_workspaces_and_restart(tmp_path, monkeypatch):
    fake = SimpleNamespace(now=0.)
    monkeypatch.setattr(release, "time", SimpleNamespace(monotonic=lambda: fake.now))
    app = release.create_app(tmp_path, hosted=True)
    with TestClient(app, base_url="https://example.test") as a, TestClient(app, base_url="https://example.test") as b:
        assert a.get("/api/release").json()["hosted"]
        assert b.get("/api/release").json()["project"] is None
        assert a.post("/api/release/create", json=EXAMPLE).status_code == 200
        picture = a.get("/api/candidates/1/a.png")
        assert picture.status_code == 200
        assert picture.headers["cache-control"] == "no-store, private"
        assert b.get("/api/candidates/1/a.png").status_code == 404
        assert b.get("/api/release/project.zip").status_code == 404
        assert b.get("/api/jigsaw/1.glb").status_code == 404
        backup = a.get("/api/release/project.zip").content
        assert b.post("/api/release/open", content=backup, headers=BINARY).status_code == 200
        assert b.get("/api/candidates/1/a.png").content == picture.content
        fake.now = release.TTL + 1
        assert a.get("/api/release").json()["project"] is None
    with TestClient(release.create_app(tmp_path, hosted=True), base_url="https://example.test") as fresh:
        assert fresh.get("/api/release").json()["project"] is None
        assert fresh.post("/api/release/open", content=backup, headers=BINARY).status_code == 200
        assert fresh.get("/api/candidates/1/a.png").content == picture.content


def test_creation_crops_portrait_and_landscape_and_keeps_good_revision(tmp_path):
    app = release.create_app(tmp_path)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        names = []
        for width, height in ((64, 128), (128, 64)):
            image = Image.new("RGB", (width, height), "red")
            image.paste("blue", (width // 2 if width > height else 0, height // 2 if height > width else 0, width, height))
            names.append(client.put("/api/release/input", content=project.png(image), headers=BINARY).json()["name"])
        request = {"a": {"source": names[0], "y": 0}, "b": {"source": names[1], "x": 1}}
        result = client.post("/api/release/create", json=request)
        assert result.status_code == 200, result.text
        folder = project.current(tmp_path / "project")
        assert folder is not None
        assert load(folder / "config.json").picture.ridges == "v"
        for side, expected in (("a", (255, 0, 0)), ("b", (0, 0, 255))):
            data = client.get(f"/api/candidates/1/{side}.png").content
            with Image.open(BytesIO(data)) as image:
                assert image.getpixel((512, 512)) == expected
        request["b"]["source"] = "a" * 16 + ".png"
        failed = client.post("/api/release/create", json=request)
        assert failed.status_code == 422
        assert project.current(tmp_path / "project") == folder
        assert client.post("/api/release/open", content=b"not a zip", headers=BINARY).status_code == 422


def test_palette_and_rectangular_print_envelope(tmp_path):
    a, b = Image.new("RGB", (128, 128), "#c04040"), Image.new("RGB", (128, 128), "#4040c0")
    path = project.create(tmp_path, (project.png(a), project.png(b)), ((.5, .5, 1), (.5, .5, 1)))
    config = load(path / "config.json")
    config = replace(config, puzzle=replace(config.puzzle, rows=2, cols=2))
    setup = PrintSettings(width=145, depth=90, height=70, confirmed=True, changer=True, capacity=4, layer=.28,
                          owned=["#000000", "#ffffff", "#c04040", "#4040c0", "#00ff00", "#00ffff", "#FFFFFF"],
                          locked=["#000000"])
    selected = palette(config, a, b, setup)
    assert len(selected.slots) == 4
    assert len(set(selected.slots)) == 4 and "#000000" in selected.slots
    assert selected.reduced.laid.layer_height == .28
    assert selected.reduced.laid.offset > 0
    assert set(selected.slots) <= set(setup.inventory)
    one = PrintSettings(owned=["#fffFFF", "#000000"])
    assert len(palette(config, a, b, one).slots) == 1
    files = plates(config, 1, setup, selected)
    assert "Slot 1  #000000" in files["print-notes.txt"].decode()
    assert len([name for name in files if name.startswith("tiles-")]) == 2
    assignments = {f"Slot {i + 1}": code.upper() + "FF" for i, code in enumerate(selected.slots)}
    for name, data in files.items():
        if name.endswith(".3mf"):
            scene = trimesh.load_scene(BytesIO(data), file_type="3mf")
            assert np.all(scene.bounds[0] >= [4.999, 4.999, -.001])
            assert np.all(scene.bounds[1] <= [140.001, 85.001, 70.001])
        if name.startswith("tiles-"):
            with ZipFile(BytesIO(data)) as archive:
                model = ElementTree.fromstring(archive.read("3D/3dmodel.model"))
            materials = {node.attrib["name"]: node.attrib["displaycolor"] for node in model.findall(".//{*}base")}
            assert materials.keys() <= assignments.keys()
            assert all(assignments[slot] == code for slot, code in materials.items())
    project.save_print(path, setup, list(selected.slots))
    project.save_print(path, setup, None)
    snapshot = project.print_snapshot(project.reopen(tmp_path, project.export_project(path)))
    assert snapshot == {"settings": setup.model_dump(), "slots": list(selected.slots)}
    with pytest.raises(ValueError, match="does not fit"):
        plates(config, 1, setup.model_copy(update={"height": 5}), None)
    with pytest.raises(ValueError, match="One tile needs"):
        plates(config, 1, setup.model_copy(update={"width": 30}), None)
    with pytest.raises(ValueError, match="Confirm"):
        plates(config, 1, setup.model_copy(update={"confirmed": False}), None)


def test_every_listed_printer_has_a_source_and_usable_settings():
    assert PROFILES[0]["id"] == "generic"
    assert len({row["id"] for row in PROFILES}) == len({str(row["name"]).lower() for row in PROFILES}) == len(PROFILES) > 300
    for row in PROFILES:
        PrintSettings.model_validate({"profile": row["id"], **{key: row[key] for key in ("width", "depth", "height")}})
        assert row["revision"] and (row["id"] == "generic" or str(row["source"]).startswith("https://"))


def test_archive_ignores_unrelated_files(tmp_path):
    a, b = ((project.EXAMPLES / name).read_bytes() for name in project.ART)
    folder = project.create(tmp_path, (a, b), ((.5, .5, 1), (.5, .5, 1)))
    (folder / "private.txt").write_text("private", encoding="utf-8")
    with ZipFile(BytesIO(project.export_project(folder))) as archive:
        assert set(archive.namelist()) == {"a.png", "b.png", "config.json", "seed"}


@pytest.mark.skipif(not (shutil.which("node") and Path(CHROME).is_file() and (release.PAGE / "create/index.html").is_file()),
                    reason="needs Node, Chrome, and a production web build")
def test_release_in_browser(tmp_path):
    result = use_page("release.browser.js", tmp_path, app_factory=release.create_app)
    assert result.returncode == 0, result.stdout + result.stderr

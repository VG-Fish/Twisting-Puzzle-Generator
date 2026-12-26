import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from functools import partial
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

from core import filament, project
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


def hosted_client(app):
    return TestClient(app, base_url="https://example.test")


class NoCookies(TestClient):
    """A phone that drops the cookie: it only has the token from GET /api/release, as in web/src/api.js."""

    def __init__(self, app):
        super().__init__(app, base_url="https://example.test")
        self.token = self.start().headers["x-workspace"]

    def request(self, *args, **more):
        self.cookies.clear()
        answer = super().request(*args, **more)
        self.cookies.clear()
        return answer

    def start(self, token=""):
        return self.get("/api/release", headers={"X-Workspace": token})

    def by_header(self, method, path, **more):
        return self.request(method, path, **{**more, "headers": {"X-Workspace": self.token, **more.get("headers", {})}})

    def by_address(self, path):
        return self.get(f"{path}{'&' if '?' in path else '?'}workspace={self.token}")


def test_workspace_without_cookies(tmp_path):
    app = release.create_app(tmp_path, hosted=True)
    with NoCookies(app) as a, NoCookies(app) as b:
        assert a.token != b.token
        made = a.by_header("POST", "/api/release/create", json=EXAMPLE)
        assert made.status_code == 200, made.text
        revision = made.json()["revision"]
        paths = [f"/api/candidates/1/a.png?r={revision}", f"/api/release/project.zip?r={revision}", f"/api/jigsaw/1.glb?r={revision}"]
        for path, start in zip(paths, (b"\xff\xd8", b"PK", b"glTF"), strict=True):
            answer = a.by_address(path)
            assert answer.status_code == 200 and answer.content.startswith(start)
            assert answer.headers["cache-control"] == "no-store, private"
            assert answer.headers["referrer-policy"] == "same-origin"
            assert a.by_header("GET", path).status_code == 200
            assert b.by_address(path).status_code == b.by_header("GET", path).status_code == 404
            assert a.get(path).status_code == 404
        assert a.by_address("/api/example/a").status_code == 200
        name = a.by_header("PUT", "/api/release/input", content=(project.EXAMPLES / project.ART[0]).read_bytes(), headers=BINARY).json()["name"]
        assert a.by_address(f"/api/release/input/{name}").status_code == 200
        assert b.by_address(f"/api/release/input/{name}").status_code == 404
        # Coming back keeps the workspace, and starts no second one.
        again = a.start(a.token)
        assert again.json()["project"]["revision"] == revision and again.headers["x-workspace"] == a.token
        assert len(list(tmp_path.glob("session-*"))) == 2


def test_a_first_visit_to_play_is_not_called_expired(tmp_path):
    with hosted_client(release.create_app(tmp_path, hosted=True)) as visitor:
        answer = visitor.get("/api/project")
        assert (answer.status_code, answer.json()["detail"]) == (404, "There is no puzzle here yet. Create one first.")
        answer = visitor.get("/api/project", headers={"X-Workspace": "made-up"})
        assert answer.status_code == 404 and "expired" in answer.json()["detail"]


def test_deleted_workspaces_leave_no_pictures_in_memory(tmp_path, monkeypatch):
    fake = SimpleNamespace(now=0.)
    monkeypatch.setattr(release, "time", SimpleNamespace(monotonic=lambda: fake.now))
    project._example_square.cache_clear()
    release.shown.cache_clear()
    picture = BytesIO()
    Image.effect_noise((300, 300), 60).convert("RGB").save(picture, "PNG")
    with hosted_client(release.create_app(tmp_path, hosted=True)) as visitor:
        visitor.get("/api/release")
        own = {"source": visitor.put("/api/release/input", content=picture.getvalue(), headers=BINARY).json()["name"]}
        made = visitor.post("/api/release/create", json={"a": own, "b": {"source": "example-b"}}).json()
        assert visitor.get(f"/api/candidates/{made['seed']}/a.png").status_code == 200
        assert release.shown.cache_info().currsize == 1
        assert project._example_square.cache_info().currsize == 1  # the example, not the visitor's picture
        fake.now = release.TTL + 1
        visitor.get("/api/release")
        assert release.shown.cache_info().currsize == 0


def test_unknown_and_expired_tokens_start_again(tmp_path, monkeypatch):
    fake = SimpleNamespace(now=0.)
    monkeypatch.setattr(release, "time", SimpleNamespace(monotonic=lambda: fake.now))
    with NoCookies(release.create_app(tmp_path, hosted=True)) as client:
        old = client.token
        assert client.by_header("POST", "/api/release/create", json=EXAMPLE).status_code == 200
        client.token = "made-up"
        assert client.by_header("GET", "/api/project").status_code == client.by_address("/api/project").status_code == 404
        assert client.start("made-up").headers["x-workspace"] not in ("made-up", old)
        fake.now = release.TTL + 1
        client.token = old
        assert client.by_header("GET", "/api/project").status_code == client.by_address("/api/project").status_code == 404
        fresh = client.start(old)
        assert fresh.status_code == 200 and fresh.json()["project"] is None
        assert fresh.headers["x-workspace"] != old


def test_token_protection(tmp_path):
    app = release.create_app(tmp_path, hosted=True)
    with NoCookies(app) as client, hosted_client(app) as visitor:
        other_site = client.by_header("POST", "/api/release/create", json=EXAMPLE, headers={"Sec-Fetch-Site": "cross-site"})
        assert other_site.status_code == 403
        # An address can only read, and opening somebody's address must not move a visitor into that workspace.
        assert client.post(f"/api/release/create?workspace={client.token}", json=EXAMPLE).status_code == 404
        assert "set-cookie" not in visitor.get(f"/api/release?workspace={client.token}").headers
        assert not visitor.cookies
        assert "set-cookie" in client.start(client.token).headers  # In case the browser starts to accept it.


def test_cookie_clients_never_see_their_token_again(tmp_path):
    app = release.create_app(tmp_path / "hosted", hosted=True)
    with hosted_client(app) as client, NoCookies(app) as other:
        first = client.get("/api/release")
        assert first.json() == {"hosted": True, "project": None, "quit": False}
        assert first.headers["x-workspace"] == client.cookies[release.COOKIE]
        for flag in ("Secure", "HttpOnly", "SameSite=None", "Partitioned"):
            assert flag in first.headers["set-cookie"]
        assert "x-workspace" not in client.get("/api/release").headers
        assert client.post("/api/release/create", json=EXAMPLE).status_code == 200
        # The cookie wins over a token.
        mixed = client.get("/api/release", headers={"X-Workspace": other.token})
        assert mixed.json()["project"] and "x-workspace" not in mixed.headers
        assert client.get("/").headers["referrer-policy"] == "same-origin"
    with TestClient(release.create_app(tmp_path / "local"), base_url="http://127.0.0.1") as local:
        headers = local.get("/api/release").headers
        assert not {"x-workspace", "set-cookie", "referrer-policy"} & set(headers)


def test_a_full_space_makes_room(tmp_path, monkeypatch):
    fake = SimpleNamespace(now=0.)
    monkeypatch.setattr(release, "time", SimpleNamespace(monotonic=lambda: fake.now))
    monkeypatch.setattr(release, "MAX_WORKSPACES", 3)
    app = release.create_app(tmp_path, hosted=True)
    looker, maker, uploader = (hosted_client(app) for _ in range(3))
    for client in (maker, looker, uploader):
        fake.now += 1
        client.get("/api/release")
    assert maker.post("/api/release/create", json=EXAMPLE).status_code == 200
    art = (project.EXAMPLES / project.ART[0]).read_bytes()
    assert uploader.put("/api/release/input", content=art, headers=BINARY).status_code == 200
    fake.now += 1
    # Somebody who only opened the page goes first, although the others came back less recently.
    looker.get("/api/release")
    assert hosted_client(app).get("/api/release").status_code == 200
    assert looker.get("/api/catalog").status_code == 404
    assert maker.get("/api/project").status_code == 200
    # Work is safe for a while. After that the longest unused goes.
    last = hosted_client(app)
    last.get("/api/release")
    last.post("/api/release/create", json=EXAMPLE)
    assert hosted_client(app).get("/api/release").status_code == 503
    fake.now += release.KEEP + 1
    maker.get("/api/project")
    assert hosted_client(app).get("/api/release").status_code == 200
    assert uploader.get("/api/catalog").status_code == 404
    assert maker.get("/api/project").status_code == last.get("/api/project").status_code == 200


def test_a_full_disk_counts_as_a_full_space(tmp_path, monkeypatch):
    monkeypatch.setattr(release.shutil, "disk_usage", lambda _: SimpleNamespace(free=release.MIN_DISK - 1))
    assert hosted_client(release.create_app(tmp_path, hosted=True)).get("/api/release").status_code == 503


def test_usual_models_skip_the_queue(tmp_path, monkeypatch):
    built, busy, finish = [], threading.Event(), threading.Event()

    def model(kind, config, seed, a, b):
        built.append(kind)
        if seed != 1:
            busy.set()
            finish.wait(20)
        return b"glTF"

    monkeypatch.setattr(release, "example_model", bytes)  # it asks for a model of its own the first time
    monkeypatch.setattr(release, "model", model)
    app = release.create_app(tmp_path, hosted=True, warm=True)
    with hosted_client(app) as client, ThreadPoolExecutor() as pool:
        for _ in range(100):
            if len(built) == 4:
                break
            time.sleep(.05)
        assert sorted(built) == sorted(release.KINDS)
        client.get("/api/release")
        revision = client.post("/api/release/create", json=EXAMPLE).json()["revision"]
        path = project.current(next(tmp_path.glob("session-*")))
        assert path is not None and release.usual(load(path / "config.json"), 1)
        other = hosted_client(app)
        other.get("/api/release")
        other.post("/api/release/create", json=EXAMPLE)
        for folder in tmp_path.glob("session-*"):
            found = project.current(folder)
            if found is not None and found.name != revision:
                (found / "seed").write_text("2", encoding="ascii")
        waiting = pool.submit(other.get, "/api/jigsaw/2.glb")
        try:
            assert busy.wait(20)
            for query in ("", "&clearance=true", "&bases=true"):
                assert client.get(f"/api/jigsaw/1.glb?r={revision}{query}").status_code == 200
            assert client.post(f"/api/model?r={revision}", json={}).status_code == 200
            assert not waiting.done()
        finally:
            finish.set()
        assert waiting.result().status_code == 200


def test_a_slow_model_does_not_hold_up_new_puzzles(tmp_path, monkeypatch):
    busy, finish = threading.Event(), threading.Event()

    def model(*_):
        busy.set()
        finish.wait(20)
        return b"glTF"

    monkeypatch.setattr(release, "model", model)
    with hosted_client(release.create_app(tmp_path, hosted=True)) as client, ThreadPoolExecutor() as pool:
        client.get("/api/release")
        assert client.post("/api/release/create", json=EXAMPLE).status_code == 200
        waiting = pool.submit(client.get, "/api/jigsaw/1.glb")
        try:
            assert busy.wait(20)
            assert client.post("/api/release/create", json=EXAMPLE).status_code == 200
            assert not waiting.done()
        finally:
            finish.set()
        assert waiting.result().status_code == 200


def test_unusual_models_wait_their_turn():
    config = release.USUAL
    assert release.usual(config, 1)
    assert not release.usual(config, 2)
    assert not release.usual(replace(config, puzzle=replace(config.puzzle, rows=5, cols=5)), 1)


def test_compression_and_caching(tmp_path):
    (tmp_path / "page/assets").mkdir(parents=True)
    (tmp_path / "page/create").mkdir()
    (tmp_path / "page/create/index.html").write_text("<p>" + "Create " * 200)
    (tmp_path / "page/assets/a-1234.js").write_text("let a;" * 1000)
    app = release.create_app(tmp_path / "data", hosted=True, page=tmp_path / "page")
    with hosted_client(app) as client:
        client.get("/api/release")
        client.post("/api/release/create", json=EXAMPLE)
        script = client.get("/assets/a-1234.js")
        assert script.headers["cache-control"] == "public, max-age=31536000, immutable"
        assert client.get("/").headers["cache-control"] == client.get("/assets/gone.js").headers["cache-control"] == "no-cache"
        catalog = client.get("/api/catalog")
        assert catalog.headers["cache-control"] == "no-store, private"
        for answer in (script, catalog, client.get("/")):
            assert answer.headers["content-encoding"] == "gzip"
        for path in ("/api/candidates/1/a.png", "/api/release/project.zip", "/api/example/a"):
            assert "content-encoding" not in client.get(path).headers
        front = client.get("/api/example.glb")
        assert front.content.startswith(b"glTF") and front.headers["content-encoding"] == "gzip"  # by the app itself, once
        assert int(front.headers["content-length"]) < 1.3e6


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
                assert image.format == "JPEG"
                assert np.abs(np.asarray(image, int)[512, 512] - expected).max() <= 2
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
    smooth = setup.model_copy(update={"smooth": True})
    assert "specks" in plates(config, 1, smooth, palette(config, a, b, smooth))["print-notes.txt"].decode()
    assert "specks" not in files["print-notes.txt"].decode()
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


@pytest.mark.skipif(not (shutil.which("node") and Path(CHROME).is_file() and (release.PAGE / "create/index.html").is_file()),
                    reason="needs Node, Chrome, and a production web build")
def test_hosted_sessions_in_a_frame(tmp_path):
    result = use_page("session.browser.js", tmp_path, app_factory=partial(release.create_app, hosted=True))
    assert result.returncode == 0, result.stdout + result.stderr


def test_colors_found_for_the_preview_are_used_for_the_plates(tmp_path, monkeypatch):
    tried = []
    real = filament.reduce_ridged

    def reduce_ridged(*args, **kwargs):
        tried.append(args[4])
        return real(*args, **kwargs)

    monkeypatch.setattr(filament, "reduce_ridged", reduce_ridged)
    monkeypatch.setattr(release, "plates", lambda config, seed, setup, colors: {"slots.txt": ",".join(colors.slots).encode()})
    owned = ["#000000", "#ffffff", "#c04040", "#4040c0", "#00ae42", "#ffcc00"]
    setup = {"owned": owned, "capacity": 4}
    with hosted_client(release.create_app(tmp_path, hosted=True)) as client:
        client.get("/api/release")
        client.post("/api/release/create", json=EXAMPLE)

        def plates(changes):
            tried.clear()
            made = client.post("/api/release/print/multicolor", json=setup | {"confirmed": True} | changes)
            assert made.status_code == 200
            return ZipFile(BytesIO(made.content)).read("slots.txt").decode().split(",")

        slots = client.post("/api/release/print/preview", json=setup).json()["slots"]
        assert len(tried) == 8 and len(slots) == 4  # the best 8 of 15 sets
        assert plates({}) == slots and len(tried) == 1
        assert len(plates({"capacity": 2})) == 2 and len(tried) > 1  # other settings, so the search starts again

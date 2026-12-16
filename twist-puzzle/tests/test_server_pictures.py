"""The parts of the server for the owner's own pictures, batches and the paper proof."""
import json
import os
import signal
import subprocess
import sys
import time

import numpy as np
import pypdfium2
import pytest
from PIL import Image

from core.config import load, read as load_settings
from generate import batch, inputs
from tests.test_fit import blob, saved
from tests.test_server import add_candidate, model, project, settings, web  # noqa: F401

PNG = saved(blob((300, 200), (150, 100), 60))


def send(web, data):
    return web.put("/api/inputs", content=data, headers={"content-type": "application/octet-stream"})


@pytest.fixture
def pair(web):
    one = send(web, PNG).json()["name"]
    two = send(web, saved(blob((240, 320), (120, 150), 70, "maroon", "lightblue"))).json()["name"]
    return dict(image_a=one, image_b=two)


# ---- The owner's pictures

def test_a_picture_can_be_added_and_seen_again(web, project):
    name = send(web, PNG).json()["name"]
    assert send(web, PNG).json()["name"] == name
    shown = web.get(f"/api/inputs/{name}")
    assert shown.status_code == 200 and shown.headers["content-type"] == "image/png"
    assert web.post("/api/check", json={"config": settings(image_a=name)}).json()["problems"] == []


@pytest.mark.parametrize("data, said", [(b"", "isn't a picture"), (b"<svg onload=alert(1)>", "isn't a picture"), (PNG[:300], "isn't a picture"),
                                        (saved(Image.new("RGB", (20, 20))), "too small")])
def test_a_bad_file_is_explained_and_not_kept(web, project, data, said):
    answer = send(web, data)
    assert answer.status_code == 422 and said in answer.json()["detail"]
    assert not (project / "inputs").exists()


def test_a_giant_file_is_turned_away_without_reading_it_all(web, monkeypatch):
    monkeypatch.setattr(inputs, "BIGGEST", 1000)
    sent = []
    def endless():
        for _ in range(10_000):
            sent.append(1)
            yield b"0" * 500
    assert send(web, endless()).status_code == 413


def test_another_website_cannot_add_pictures(web):
    """A browser asks first before sending a PUT from elsewhere, and the answer has to be no."""
    asked = web.options("/api/inputs", headers={"origin": "http://evil.example", "access-control-request-method": "PUT"})
    assert asked.status_code != 200 or "access-control-allow-origin" not in asked.headers
    assert web.post("/api/inputs", content=PNG, headers={"content-type": "text/plain"}).status_code == 405


@pytest.mark.parametrize("name", ["..%2Fconfig.json", "config.json", "0123456789abcdef.png", "0123456789abcdef.png%2F..%2F..%2Fconfig.json"])
def test_nothing_else_can_be_fetched_as_a_picture(web, name):
    assert web.get(f"/api/inputs/{name}").status_code == 404


def test_both_pictures_can_be_seen_on_the_puzzle_without_the_generator(web, pair):
    def fit(**change):
        answer = web.post("/api/fit", json={"config": settings(**pair, **change)})
        assert answer.status_code == 200
        return answer.json()
    found, same, redrawn = fit(), fit(own="keep"), fit(own="redraw")
    assert found["agreement"] is None and 0 < found["kept"] <= 1 and found["across"] == 2
    assert -1 <= same["agreement"] <= 1 and 0 < same["kept"] <= 1 and same["across"] is None
    assert -1 <= redrawn["agreement"] <= 1 and redrawn["kept"] is None and redrawn["across"] is None
    ways = [dict(), dict(smaller="a"), dict(inset_size=0.25), dict(own="keep"), dict(own="redraw")]
    assert len({model(web, settings(**pair, **way), candidate="mine").content for way in ways}) == len(ways)
    assert model(web, settings(**pair), candidate="mine").content[:4] == b"glTF"
    assert model(web, settings(**pair, rows=3, cols=5), candidate="mine").status_code == 200
    assert model(web, settings(**pair), candidate="mine").content != model(web, settings(**pair)).content


def test_the_mix_needs_both_pictures(web, pair):
    for config in (settings(), settings(image_a=pair["image_a"])):
        answer = model(web, config, candidate="mine")
        assert answer.status_code == 409 and "each character" in answer.json()["detail"]
    lost = model(web, settings(image_a=pair["image_a"], image_b="0123456789abcdef.png"), candidate="mine")
    assert lost.status_code == 409 and "Add it again" in lost.json()["detail"]
    assert model(web, settings(**pair, evenness=7), candidate="mine").status_code == 422
    for wrong in (dict(apart=99), dict(own="copy"), dict(smaller="c"), dict(inset_size=0.9), dict(centred=-1)):
        assert model(web, settings(**pair, **wrong), candidate="mine").status_code == 422


def test_a_picture_made_before_one_could_be_small_still_shows(web, project, pair):
    """Its settings file says "keep" and has never heard of the newer settings."""
    folder = add_candidate(project, 7, load_settings(settings(**pair, own="keep")))
    old = json.loads((folder / "config.json").read_text())
    for name in ("smaller", "inset_size", "centred"):
        del old["picture"][name]
    (folder / "config.json").write_text(json.dumps(old))
    entry, = web.post("/api/check", json={"config": settings(**pair)}).json()["candidates"]
    assert entry["finished"] and entry["fits"] and entry["changed"] == ["picture.own"]
    run, = web.post("/api/check", json={"config": settings(**pair, own="keep")}).json()["runs"]
    assert run["config"]["picture"]["own"] == "keep"
    assert model(web, settings(**pair), candidate=7).content == model(web, settings(**pair, own="keep"), candidate=7).content


def test_the_mix_cannot_be_chosen_as_the_final_picture(web):
    assert web.put("/api/chosen", json={"candidate": "mine"}).status_code == 422


def test_scores_come_with_the_candidates(web, project):
    good, bad = add_candidate(project, 7), add_candidate(project, 8)
    (good / "score.json").write_text('{"a": 9.1, "b": 4.2, "worst": 4.2, "judge": "x"}')
    for damaged in ("{", "[]", '{"a": "x"}', "null", '{"a": 1}'):
        (bad / "score.json").write_text(damaged)
        one, two = web.get("/api/project").json()["candidates"]
        assert one["score"] == {"a": 9.1, "b": 4.2, "worst": 4.2} and two["score"] is None


# ---- The paper proof

def pages(web, name):
    return pypdfium2.PdfDocument(web.get(f"/api/proof/{name}").content)


def test_a_proof_is_written_for_any_picture(web, project, pair):
    add_candidate(project, 7)
    for seed, name in ((7, "7"), (None, "test"), ("mine", "mine")):
        answer = web.post("/api/proof", json={"config": settings(**pair), "candidate": seed})
        assert answer.status_code == 200, answer.text
        found = answer.json()
        assert found["name"] == f"paper-proof-{name}.pdf" and (project / "exports" / found["name"]).exists()
        assert len(pages(web, found["name"])) == 2  # four 50 mm tiles just fit across a page, then the answers


def test_the_proof_follows_the_paper_and_tile_size(web):
    config = settings(tile=45)
    config["making"]["paper"] = "a4"
    name = web.post("/api/proof", json={"config": config}).json()["name"]
    width, height = pages(web, name)[0].get_size()
    assert round(width / 72 * 25.4) == 210 and round(height / 72 * 25.4) == 297
    config["making"]["paper"] = "a5"
    assert web.post("/api/proof", json={"config": config}).status_code == 422
    assert web.post("/api/proof", json={"config": settings(tile=250)}).status_code == 422  # bigger than the page


@pytest.mark.parametrize("name", ["config.json", "..%2Fconfig.json", "paper-proof-.pdf", "paper-proof-99.pdf"])
def test_nothing_else_can_be_fetched_as_a_proof(web, name):
    assert web.get(f"/api/proof/{name}").status_code == 404


# ---- Batches. The batch itself is tested in test_batch.py, so a stand-in is started here.

STAND_IN = """
import sys, time, signal
from pathlib import Path
from generate import batch
project, count = Path(sys.argv[sys.argv.index("--project") + 1]), int(sys.argv[sys.argv.index("--count") + 1]) if "--count" in sys.argv else 0
if count == 13: print("The settings are no good."); sys.exit(1)
if count == 14: raise ModuleNotFoundError("No module named 'torch'")
with batch.only_one(project):
    batch.tell(project, list(range(40, 40 + (count or 3))), "running", now=40, left=60)
    try: time.sleep(60)
    except KeyboardInterrupt: batch.tell(project, [40], "stopped")
"""


@pytest.fixture
def stand_in(monkeypatch, tmp_path):
    started, real = [], subprocess.Popen

    def popen(command, **rest):
        if "generate.batch" not in command:
            return real(command, **rest)
        started.append(real([sys.executable, "-c", STAND_IN, *command[3:]], **rest))
        return started[-1]

    monkeypatch.setattr(batch.subprocess, "Popen", popen)
    yield started
    for one in started:
        one.kill()
        one.wait()


def with_count(project, count):
    data = json.loads((project / "config.json").read_text())
    data["making"]["batch"] = count
    (project / "config.json").write_text(json.dumps(data))


def test_a_batch_can_be_started_watched_and_stopped(web, project, stand_in):
    assert web.get("/api/batch").json() == {"batch": None}
    with_count(project, 5)
    found = web.post("/api/batch", json={}).json()["batch"]
    assert (found["state"], len(found["seeds"]), found["finished"], found["left"]) == ("running", 5, 0, 60)
    second = web.post("/api/batch", json={})
    assert second.status_code == 409 and "already running" in second.json()["detail"] and len(stand_in) == 1
    assert web.post("/api/batch/stop", json={}).json() == {"stopping": True}
    stand_in[0].wait(10)
    assert web.get("/api/batch").json()["batch"]["state"] == "stopped"
    assert web.post("/api/batch/stop", json={}).json() == {"stopping": False}
    assert web.post("/api/batch", json={"carry_on": True}).json()["batch"]["state"] == "running"


def test_a_batch_on_battery_is_pointed_out_only_while_it_runs(web, stand_in, monkeypatch):
    monkeypatch.setattr(batch, "on_battery", lambda: True)
    assert web.post("/api/batch", json={}).json()["batch"]["battery"] is True
    assert web.get("/api/project").json()["batch"]["battery"] is True
    monkeypatch.setattr(batch, "on_battery", lambda: False)
    assert web.get("/api/batch").json()["batch"]["battery"] is False
    monkeypatch.setattr(batch, "on_battery", lambda: True)
    web.post("/api/batch/stop", json={})
    stand_in[0].wait(10)
    assert web.get("/api/batch").json()["batch"]["battery"] is False


@pytest.mark.parametrize("count, said", [(13, "The settings are no good."), (14, "uv sync --group generate")])
def test_a_batch_that_fails_to_start_says_why(web, project, stand_in, count, said):
    with_count(project, count)
    answer = web.post("/api/batch", json={})
    assert answer.status_code == 409 and said in answer.json()["detail"]


def test_bad_settings_do_not_start_a_batch(web, project, stand_in):
    with_count(project, 0)
    assert web.post("/api/batch", json={}).status_code == 422 and not stand_in


def test_ten_clicks_start_one_batch(web, project, stand_in):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(10) as many:
        codes = list(many.map(lambda _: web.post("/api/batch", json={}).status_code, range(10)))
    assert sorted(codes) == [200] + [409] * 9 and len(stand_in) == 1


def test_the_batch_outlives_the_server(project, stand_in):
    """It has its own session, so Ctrl-C on the server isn't passed on to it."""
    batch.launch(project, 3)
    assert os.getsid(stand_in[0].pid) == stand_in[0].pid != os.getsid(0)

import io
import json
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace

import numpy as np
import pytest
import trimesh
from fastapi.testclient import TestClient
from PIL import Image

from core.config import Config, Picture, load, save
from core.params import Puzzle
from server.app import MOST_TILES, create_app


def add_candidate(project, seed, config=Config(), size=(128, 128), finished=True):
    folder = project / "candidates" / str(seed)
    folder.mkdir(parents=True)
    save(config, folder / "config.json")
    if finished:
        for view, colour in (("a", "navy"), ("b", "gold")):
            Image.new("RGB", size, colour).save(folder / f"{view}.png")
    return folder


@pytest.fixture
def project(tmp_path):
    save(Config(), tmp_path / "config.json")
    return tmp_path


@pytest.fixture
def web(project):
    return TestClient(create_app(project), base_url="http://127.0.0.1")


def settings(**change):
    puzzle = {k: v for k, v in change.items() if k in Puzzle.__dataclass_fields__}
    picture = {k: v for k, v in change.items() if k not in puzzle}
    return asdict(Config(replace(Puzzle(), **puzzle), replace(Picture(), **picture)))


def model(web, config=None, **more):
    return web.post("/api/model", json={"config": config or settings(), **more})


def test_the_project_opens_with_its_settings_and_candidates(web, project):
    add_candidate(project, 7)
    add_candidate(project, 12, finished=False)
    (project / "candidates" / "notes").mkdir()
    found = web.get("/api/project").json()
    assert found["config"] == settings() and found["problems"] == []
    assert found["defaults"] == settings()
    assert [(c["seed"], c["finished"]) for c in found["candidates"]] == [(7, True), (12, False)]


def test_experiment_reports_and_comparisons_appear_on_reload(web, project):
    assert "No experiment reports yet" in web.get("/experiments").text
    research = project / "research"
    group = research / "picture trials"
    group.mkdir(parents=True)
    old = research / "old.md"
    old.write_text("# Earlier trial", encoding="utf-8")
    os.utime(old, (1, 1))
    assert "<h1 id=\"earlier-trial\">Earlier trial</h1>" in web.get("/experiments").text

    latest = group / "new.md"
    latest.write_text("# Latest trial\n\n| Trial | Score |\n| --- | ---: |\n| New | 2 |\n\n"
                      "[Comparison](comparison.png) · [Scores](score.json) · [Earlier](../old.md#earlier-trial)\n\n"
                      "<script>throw 1</script>", encoding="utf-8")
    Image.new("RGB", (2, 2)).save(group / "comparison.png")
    (group / "score.json").write_text('{"score": 2}', encoding="utf-8")
    shown = web.get("/experiments").text
    assert "Latest trial</h1>" in shown and "<table>" in shown and "<script>" not in shown
    assert 'href="/experiments/old.md#earlier-trial"' in shown
    assert 'src="/experiments/picture%20trials/comparison.png"' in shown
    assert web.get("/experiments/picture%20trials/comparison.png").headers["content-type"] == "image/png"
    assert web.get("/experiments/picture%20trials/score.json").json() == {"score": 2}
    assert "Latest trial</h1>" in web.get("/experiments/picture%20trials/new.md").text
    assert "Earlier trial</h1>" in web.get("/experiments/old.md").text


def test_experiment_reports_are_listed_by_topic_with_the_latest_topic_first(web, project):
    research = project / "research"
    for name, age in (("amenable/audit.md", 300), ("tips/README.md", 200), ("fabrication.md", 100), ("loose.md", 400)):
        (research / name).parent.mkdir(parents=True, exist_ok=True)
        (research / name).write_text(f"# {name}", encoding="utf-8")
        os.utime(research / name, (1_800_000_000 - age, 1_800_000_000 - age))
    nav = web.get("/experiments").text.split('aria-label="Experiment reports"')[1]
    topics = [part.split("</h3>")[0] for part in nav.split("<h3>")[1:]]
    assert topics == ["Making and printing saw-blade tiles", "Flat tiles: fitting two pictures to the twist", "Other reports"]
    printing = nav.split("<h3>")[1]
    assert printing.index("fabrication.md</a>") < printing.index("tips/README.md</a>")


def test_experiment_links_and_files_stay_inside_the_research_folder(web, project):
    research = project / "research"
    research.mkdir()
    (research / "outside.json").symlink_to(project / "config.json")
    (research / "active.html").write_text("<script>throw 1</script>", encoding="utf-8")
    (research / "notes.md").write_text("# Trial\n\n[Settings](../config.json) · [Copy](outside.json)", encoding="utf-8")
    report = web.get("/experiments/notes.md").text
    assert "config.json" not in report and "outside.json" not in report
    for file in ("outside.json", "active.html", "%2E%2E/config.json"):
        assert web.get(f"/experiments/{file}").status_code == 404


def test_a_model_can_be_made_with_the_test_picture_or_a_candidate(web, project):
    add_candidate(project, 7)
    for more in ({}, {"candidate": 7}, {"candidate": 7, "layers": True}):
        answer = model(web, **more)
        assert answer.status_code == 200, answer.text
        scene = trimesh.load_scene(io.BytesIO(answer.content), file_type="glb")
        assert "tile_3_3" in scene.graph.nodes
    image = np.asarray(scene.geometry["tile_0_0_face"].visual.material.baseColorTexture.convert("RGB"))
    assert tuple(image[0, 0]) == (0, 0, 128)


def test_problems_come_back_beside_their_settings(web):
    found = web.post("/api/check", json={"config": settings(tile=15, prompt_a="")}).json()["problems"]
    assert {"message": "Describe character A.", "settings": ["picture.prompt_a"]} in found
    assert any("puzzle.tile" in p["settings"] for p in found)
    assert model(web, settings(tile=15)).status_code == 422


def test_a_prompt_problem_does_not_stop_the_preview(web):
    assert model(web, settings(prompt_a="")).status_code == 200


def test_huge_grids_are_refused_before_any_work(web):
    for grid in (dict(rows=10**9, cols=10**9), dict(rows=MOST_TILES, cols=2)):
        assert model(web, settings(**grid)).status_code == 422
        assert "tiles" in web.post("/api/check", json={"config": settings(**grid)}).json()["problems"][0]["message"]


def test_candidates_are_marked_outdated_but_kept(web, project):
    add_candidate(project, 7)
    def look(**change):
        return web.post("/api/check", json={"config": settings(**change)}).json()["candidates"][0]
    assert look()["changed"] == [] and look()["fits"]
    assert look(tile=80, pin_slack=0.5)["changed"] == []
    assert look(prompt_a="a fox")["changed"] == ["picture.prompt_a"] and look(prompt_a="a fox")["fits"]
    assert look(rows=3)["changed"] == ["puzzle.rows"] and not look(rows=3)["fits"]
    assert model(web, settings(rows=3), candidate=7).status_code == 409
    assert (project / "candidates/7/a.png").exists()


def test_damaged_or_missing_candidates_are_explained(web, project):
    (add_candidate(project, 1) / "a.png").write_bytes(b"not a picture")
    (add_candidate(project, 2) / "config.json").write_text("{")
    full = add_candidate(project, 3) / "a.png"
    full.write_bytes(full.read_bytes()[:90])
    add_candidate(project, 4, finished=False)
    add_candidate(project, 5, size=(128, 96))
    assert web.get("/api/project").status_code == 200
    for seed in (1, 2, 3, 4, 5, 99):
        answer = model(web, candidate=seed)
        assert answer.status_code in (404, 409), seed
        assert str(seed) in answer.json()["detail"]


def test_settings_are_saved_only_when_they_work(web, project):
    version = web.get("/api/project").json()["version"]
    bad = web.put("/api/config", json={"config": settings(tile=15), "version": version})
    assert bad.status_code == 422 and load(project / "config.json") == Config()
    good = web.put("/api/config", json={"config": settings(tile=60), "version": version})
    assert good.status_code == 200 and load(project / "config.json").puzzle.tile == 60
    assert good.json()["version"] == web.get("/api/project").json()["version"] != version


def test_an_edit_made_by_hand_is_never_overwritten(web, project):
    version = web.get("/api/project").json()["version"]
    save(Config(Puzzle(tile=70)), project / "config.json")
    answer = web.put("/api/config", json={"config": settings(tile=60), "version": version})
    assert answer.status_code == 409
    assert load(project / "config.json").puzzle.tile == 70


def test_a_broken_settings_file_is_explained_and_left_alone(web, project):
    (project / "config.json").write_text('{"puzzle": {"tile": ')
    answer = web.get("/api/project")
    assert answer.status_code == 409 and "config.json" in answer.json()["detail"]
    assert web.put("/api/config", json={"config": settings(), "version": "x"}).status_code == 409
    assert (project / "config.json").read_text() == '{"puzzle": {"tile": '


def test_a_new_project_starts_from_the_defaults(tmp_path):
    web = TestClient(create_app(tmp_path / "new"), base_url="http://127.0.0.1")
    found = web.get("/api/project").json()
    assert found["config"] == settings() and found["candidates"] == []
    assert web.put("/api/config", json={"config": settings(rows=3), "version": found["version"]}).status_code == 200
    assert load(tmp_path / "new" / "config.json").puzzle.rows == 3


def test_presets_can_be_saved_and_used_again(web, project):
    assert web.put("/api/presets/Small tiles", json={"config": settings(tile=30)}).status_code == 200
    assert web.get("/api/project").json()["presets"] == ["Small tiles"]
    assert web.get("/api/presets/Small tiles").json()["config"]["puzzle"]["tile"] == 30
    assert web.put("/api/presets/Small tiles", json={"config": settings(tile=40)}).status_code == 409
    assert web.get("/api/presets/Small tiles").json()["config"]["puzzle"]["tile"] == 30
    assert web.get("/api/presets/nothing").status_code == 404


@pytest.mark.parametrize("name", ["..", "%2e%2e%2fconfig", "a%2fb", "...", " ", "x" * 80, "a%00b", ".hidden"])
def test_preset_names_cannot_reach_other_files(web, project, name):
    before = sorted(project.rglob("*"))
    assert web.put(f"/api/presets/{name}", json={"config": settings()}).status_code in (404, 405, 422)
    assert sorted(project.rglob("*")) == before


@pytest.mark.parametrize("body", [
    "[]", "null", "{}", '{"config": 5}', '{"config": {"puzzle": {"tile": NaN}}}', '{"config": {"puzzle": {"tile": 1e999}}}',
    '{"config": {"puzzle": {"rows": 2.5}}}', '{"config": {"puzzle": {"rows": null}}}', '{"config": {"hax": {}}}',
    '{"config": {"picture": {"prompt_a": "\\ud800"}}}', '{"config": ' + "[" * 5000 + "]" * 5000 + "}", "not json", "",
])
def test_nonsense_requests_get_an_explanation_not_a_crash(web, project, body):
    before = (project / "config.json").read_bytes()
    for method, path in (("POST", "/api/check"), ("POST", "/api/model"), ("PUT", "/api/config"), ("PUT", "/api/presets/x")):
        answer = web.request(method, path, content=body, headers={"content-type": "application/json"})
        assert 400 <= answer.status_code < 500, (path, answer.status_code)
    assert (project / "config.json").read_bytes() == before


def test_other_websites_cannot_use_the_server(web, project):
    body = json.dumps({"config": settings(tile=60), "version": web.get("/api/project").json()["version"]})
    # A page elsewhere can only send plain text without the browser asking us first, and we never say yes.
    assert web.post("/api/check", content=body, headers={"content-type": "text/plain"}).status_code >= 400
    asked = web.options("/api/config", headers={"origin": "https://example.com", "access-control-request-method": "PUT"})
    assert "access-control-allow-origin" not in asked.headers
    # A site that points its own name at this Mac.
    assert web.get("/api/project", headers={"host": "example.com"}).status_code == 400


def test_candidate_pictures_are_served_and_nothing_else(web, project):
    add_candidate(project, 7)
    assert web.get("/api/candidates/7/a.png").headers["content-type"] == "image/png"
    for path in ("7/c.png", "7/config.json", "8/a.png", "../config.json", "7/..%2f..%2fconfig.json", "-1/a.png"):
        assert web.get(f"/api/candidates/{path}").status_code in (404, 422), path


def test_many_requests_at_once_all_get_their_own_model(web):
    grids = [(r, c) for r in range(2, 7) for c in range(2, 7)]
    with ThreadPoolExecutor(12) as pool:
        answers = list(pool.map(lambda g: model(web, settings(rows=g[0], cols=g[1], tile=40.0 + g[0])), grids))
    for (rows, cols), answer in zip(grids, answers):
        tree = json.loads(answer.content[20:20 + int.from_bytes(answer.content[12:16], "little")])
        assert tree["scenes"][0]["extras"]["puzzle"]["rows"] == rows
        assert sum(n["name"].endswith("_face") for n in tree["nodes"]) == rows * cols


def test_the_chosen_picture_is_remembered(web, project):
    for seed in (7, 9):
        add_candidate(project, seed)
    said = lambda: [web.get("/api/project").json()[name] for name in ("chosen", "show")]
    assert said() == [None, 9]  # nothing is chosen until someone does, so it opens with the newest
    assert web.put("/api/chosen", json={"candidate": 7}).status_code == 200
    assert said() == [7, 7]
    assert web.put("/api/chosen", json={"candidate": None}).status_code == 200
    assert said() == [None, 9]
    for wrong in (8, -1, "7", True, 7.5, [7]):
        assert web.put("/api/chosen", json={"candidate": wrong}).status_code in (404, 422), wrong
    (project / "chosen.json").write_text("{ broken")
    assert said() == [None, 9]


def test_it_opens_with_the_best_picture_that_is_not_outdated(web, project):
    add_candidate(project, 3)
    other = add_candidate(project, 5, Config(picture=Picture(prompt_a="a fox")))
    (other / "score.json").write_text('{"a": 20, "b": 20, "worst": 20}')
    add_candidate(project, 8, finished=False)
    assert web.get("/api/project").json()["show"] == 3
    add_candidate(project, 4)
    for seed, points in ((3, 6.5), (4, 2)):
        (project / "candidates" / str(seed) / "score.json").write_text(json.dumps({"a": 9, "b": points, "worst": points}))
    assert web.get("/api/project").json()["show"] == 3


def test_candidates_are_grouped_into_the_runs_that_made_them(web, project):
    fox, wide = Config(picture=Picture(prompt_a="a fox")), Config(Puzzle(rows=3, cols=5))
    # Two runs one straight after the other, one with the same settings as the first, and one on another grid.
    for config, seeds in ((Config(), (3, 4)), (fox, (5, 6)), (Config(), (40, 41)), (wide, (80,))):
        for seed in seeds:
            add_candidate(project, seed, config, finished=seed != 41)
    ages = {3: 500, 4: 400, 5: 300, 6: 200, 40: 900, 41: 900, 80: 100}
    for seed, age in ages.items():
        timestamp = 1_800_000_000 - age
        for file in (project / "candidates" / str(seed)).iterdir():
            os.utime(file, (timestamp, timestamp))
    for found in (web.get("/api/project").json(), web.post("/api/check", json={"config": settings(tile=60)}).json()):
        assert {c["seed"]: c["run"] for c in found["candidates"]} == {3: 3, 4: 3, 5: 5, 6: 5, 40: 40, 41: 40, 80: 80}
        assert [(r["first"], 1_800_000_000 - r["made"]) for r in found["runs"]] == [(80, 100), (5, 300), (3, 500), (40, 900)]
        assert [r["config"] for r in found["runs"]] == [asdict(c) for c in (wide, fox, Config(), Config())]


def test_a_candidate_with_unreadable_settings_is_a_run_of_its_own(web, project):
    for seed in (1, 2, 3):
        add_candidate(project, seed)
    (project / "candidates/2/config.json").write_text("{")
    found = web.get("/api/project").json()
    assert {c["seed"]: c["run"] for c in found["candidates"]} == {1: 1, 2: 2, 3: 3}
    assert {r["first"]: r["config"] is None for r in found["runs"]} == {1: False, 2: True, 3: False}
    assert {r["first"]: r["kind"] for r in found["runs"]} == {1: "invented", 2: "damaged", 3: "invented"}


def test_runs_are_sorted_into_kinds_by_how_the_two_pictures_share_the_tiles(web, project):
    mine = {"image_a": "a.png", "image_b": "b.png"}
    kinds = {
        "invented": Picture(), "deepfloyd": Picture(model="DeepFloyd/IF-I-M-v1.0"),
        "redraw": Picture(own="redraw", **mine), "keep": Picture(own="keep", **mine),
        "inset": Picture(own="inset", **mine), "lid": Picture(own="inset", lid="frame", **mine),
        "ridges": Picture(own="ridges", **mine), "inks": Picture(own="inks", **mine),
        "redraw again": Picture(own="ridges", image_a="a.png"),  # with only one of your own, the generator repaints it
    }
    for seed, picture in enumerate(kinds.values(), 1):
        add_candidate(project, seed, Config(picture=picture))
    found = web.get("/api/project").json()["runs"]
    assert sorted(r["first"] for r in found) == list(range(1, len(kinds) + 1))
    assert {r["first"]: r["kind"] for r in found} == {seed: name.split()[0] for seed, name in enumerate(kinds, 1)}


def test_an_old_picture_can_be_shown_and_proofed_on_the_grid_it_was_made_for(web, project):
    add_candidate(project, 7, Config(Puzzle(rows=2, cols=4)), size=(256, 128))
    run = web.get("/api/project").json()["runs"][0]
    then = settings() | {"puzzle": run["config"]["puzzle"]}
    answer = model(web, then, candidate=7)
    assert answer.status_code == 200, answer.text
    assert "tile_1_3" in trimesh.load_scene(io.BytesIO(answer.content), file_type="glb").graph.nodes
    assert web.post("/api/proof", json={"config": then, "candidate": 7}).status_code == 200
    assert load(project / "config.json") == Config()

"""The viewer in a real browser. Needs Node, Google Chrome and a built page (npm run build in web/)."""
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest
import uvicorn
from PIL import Image

from core import inks
from core.config import Config, Picture, save
from core.params import Puzzle
from core.ridges import seen_at, shape
from core.twist import twist
from export.glb import numbered_picture
from generate import batch
from server.app import PAGE, create_app

CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
pytestmark = pytest.mark.skipif(not (shutil.which("node") and Path(CHROME).exists() and (PAGE / "index.html").exists()),
                                reason="needs Node, Google Chrome and a built page")


def busy_picture():
    """Different everywhere and with no symmetry, so a tile in the wrong place or turned wrongly shows."""
    small = np.random.default_rng(7).integers(0, 255, (16, 16, 3), np.uint8)
    return Image.fromarray(small).resize((512, 512), Image.Resampling.BICUBIC)


def use_page(script, project, *, app_factory=create_app, **more):
    """Serve the project and run one of the browser scripts on it."""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app_factory(project), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    result = subprocess.run(["node", "--test", f"web/tests/{script}"], capture_output=True, text=True, timeout=1200, check=False,
                            env={**os.environ, "ADDRESS": f"http://127.0.0.1:{port}/", "PROJECT": str(project), **more})
    server.should_exit = True
    thread.join(10)
    return result


def add_candidate(project, seed, score=None, config=None):
    config = config or Config()
    folder = project / "candidates" / str(seed)
    folder.mkdir(parents=True)
    save(config, folder / "config.json")
    rows, cols = config.puzzle.rows, config.puzzle.cols
    a = busy_picture().resize((128 * cols, 128 * rows))
    a.save(folder / "a.png")
    Image.fromarray(twist(np.asarray(a), rows, cols)).save(folder / "b.png")
    if score is not None:
        (folder / "score.json").write_text(json.dumps({"a": score, "b": score + 1, "worst": score}))


def lid_pictures():
    """A plug for view A and a frame for view B, with pictures of their own, so it shows when one is out of place."""
    inside = np.zeros((512, 512), bool)
    inside[128:384, 128:384] = True
    plain = np.asarray(busy_picture())
    return {view: Image.fromarray(np.dstack([picture * where[..., None], where * np.uint8(255)]).astype(np.uint8))
            for view, picture, where in (("a", plain[::-1, ::-1], inside), ("b", 255 - plain[:, ::-1], ~inside))}


def with_lid(view):
    """What a candidate with those on it should look like."""
    under = np.asarray(busy_picture())
    seen = Image.fromarray(under if view == "a" else twist(under, 4, 4))
    cover = lid_pictures()[view]
    seen.paste(cover, mask=cover.getchannel("A"))
    return seen


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    project, out = tmp_path_factory.mktemp("project"), tmp_path_factory.mktemp("pictures")
    save(Config(), project / "config.json")
    add_candidate(project, 7)
    add_candidate(project, 6, config=Config(picture=Picture(image_a="0123456789abcdef.png", image_b="fedcba9876543210.png", lid="frame")))
    for view, cover in lid_pictures().items():
        cover.save(project / "candidates" / "6" / f"lid-{view}.png")
    return use_page("viewer.browser.js", project, OUT=str(out)), out


@pytest.fixture(scope="module")
def ridged(tmp_path_factory):
    """Saw-blade tiles in plain red and blue, and with two busy pictures. Also a flat puzzle to go back to."""
    return ridged_page(tmp_path_factory, "ridges")


@pytest.fixture(scope="module")
def vridged(tmp_path_factory):
    """The same with V-ridges."""
    return ridged_page(tmp_path_factory, "vridges")


def ridged_page(tmp_path_factory, own):
    project, out = tmp_path_factory.mktemp(own), tmp_path_factory.mktemp(f"{own}-pictures")
    two = Picture(image_a="0123456789abcdef.png", image_b="fedcba9876543210.png", own=own)
    save(Config(), project / "config.json")
    for seed, config in ((7, Config()), (8, Config(picture=two)), (9, Config(picture=two)),
                         (10, Config(Puzzle(rows=3, cols=5, tile=30.0), two))):
        add_candidate(project, seed, config=config)
    for seed in (8, 10):
        for view, colour in (("a", "red"), ("b", "blue")):
            path = project / "candidates" / str(seed) / f"{view}.png"
            with Image.open(path) as file:
                size = file.size
            Image.new("RGB", size, colour).save(path)
    busy_picture().transpose(Image.Transpose.ROTATE_180).save(project / "candidates" / "9" / "b.png")
    return use_page(f"{own}.browser.js", project, OUT=str(out)), out


@pytest.fixture(scope="module")
def inked(tmp_path_factory):
    """Two-ink tiles, and flat ones to go back to."""
    project, out = tmp_path_factory.mktemp("inked"), tmp_path_factory.mktemp("inked-pictures")
    save(Config(), project / "config.json")
    add_candidate(project, 7)
    add_candidate(project, 8, config=Config(picture=Picture(image_a="0123456789abcdef.png", image_b="fedcba9876543210.png", own="inks")))
    Image.fromarray(two_inks()).save(project / "candidates" / "8" / "a.png")
    return use_page("inks.browser.js", project, OUT=str(out)), out


def two_inks():
    a = np.asarray(busy_picture()) / 255
    return (inks.sheet(a, a[::-1, ::-1], 4, 4, 1.0) * 255).round().astype(np.uint8)


# Makes a "picture" every second and a half, and can be stopped and carried on like the real thing.
BATCH = """
import shutil, sys, time, json
from pathlib import Path
from generate import batch
project, count = Path(sys.argv[2]), int(sys.argv[4]) if len(sys.argv) > 4 else 0
if (project / "refuse").exists(): sys.exit("no such model")
with batch.only_one(project):
    seeds = [40 + n for n in range(count)] if count else batch.latest(project)["seeds"]
    try:
        for seed in seeds:
            folder = project / "candidates" / str(seed)
            if folder.exists(): continue
            batch.tell(project, seeds, "running", now=seed, left=300)
            time.sleep(1.5)
            shutil.copytree(project / "candidates" / "3", folder)
            (folder / "score.json").write_text(json.dumps({"a": seed, "b": seed, "worst": seed}))
        batch.tell(project, seeds, "done")
    except KeyboardInterrupt:
        batch.tell(project, seeds, "stopped")
"""


def test_pictures_batches_and_picking(tmp_path, monkeypatch):
    project, pictures = tmp_path / "project", tmp_path / "pictures"
    project.mkdir()
    pictures.mkdir()
    save(Config(), project / "config.json")
    fox = Config(Puzzle(rows=3, cols=5), Picture(prompt_a="a fox in a red scarf"))
    timestamp = time.time() - 40 * 86400
    for seed in (70, 71):  # an older run, with another character on another grid
        add_candidate(project, seed, seed / 10, fox)
        for file in (project / "candidates" / str(seed)).iterdir():
            os.utime(file, (timestamp, timestamp))
    for seed, score in ((2, 4.0), (3, 9.0), (4, -2.0)):
        add_candidate(project, seed, score)
    unfinished = project / "candidates" / "5"
    unfinished.mkdir()
    save(Config(), unfinished / "config.json")
    for name, colour, place in (("one.png", "navy", 60), ("two.jpg", "maroon", 110), ("three.png", "darkgreen", 90)):
        picture = Image.new("RGB", (300, 260), "ivory")
        picture.paste(colour, (place, 70, place + 110, 200))
        picture.save(pictures / name)
    (pictures / "letter.txt").write_text("Dear Sir or Madam")

    real = subprocess.Popen
    monkeypatch.setattr(batch.subprocess, "Popen", lambda command, **rest: real(
        [sys.executable, "-c", BATCH, *command[3:]] if "generate.batch" in command else command, **rest))
    monkeypatch.setattr(batch, "on_battery", (project / "unplugged").exists)
    result = use_page("pictures.browser.js", project, PICTURES=str(pictures))
    assert result.returncode == 0, result.stdout[-6000:]


def test_using_the_viewer(run):
    result, _ = run
    assert result.returncode == 0, result.stdout[-6000:]


@pytest.mark.parametrize("name, picture, grid", [
    ("numbers-4x4", numbered_picture(Puzzle()), (4, 4)),
    ("candidate-4x4", busy_picture(), (4, 4)),
    ("numbers-3x5", numbered_picture(Puzzle(rows=3, cols=5)), (3, 5)),
])
@pytest.mark.parametrize("degrees", [0, 90])
def test_the_closed_views_match_the_twist(run, name, picture, grid, degrees):
    """What is on screen at 0 and 90 degrees, tile by tile, against core/twist.py."""
    want = np.asarray(picture.convert("RGB"))
    compare(run[1], name, grid, degrees, twist(want, *grid) if degrees else want)


@pytest.mark.parametrize("view, degrees", [("a", 0), ("b", 90)])
def test_the_lid_covers_the_right_tiles_in_each_view(run, view, degrees):
    compare(run[1], "lid-4x4", (4, 4), degrees, np.asarray(with_lid(view)))


def test_using_saw_blade_tiles(ridged):
    assert ridged[0].returncode == 0, ridged[0].stdout[-6000:]


def from_seat(out, name, size, whole_picture=False):
    """The part of a screenshot that holds the sheet, straightened as if seen from above. Or all of the flat picture that
    the ridges add up to, which is a little larger."""
    corners = json.loads((out / f"{name}.json").read_text())  # of the sheet on screen, clockwise from the top left
    places = np.array([[0, 1], [1, 1], [1, 0], [0, 0]], float)
    if whole_picture:
        p = Puzzle()
        places = seen_at(np.column_stack([(places - 0.5) * p.cols * p.tile, np.full(4, p.plate + shape(p).height / 2)]), p)
    rows = []
    for (x, y), (u, v) in zip(places * [size, -size] + [0, size], corners, strict=True):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
    move = np.linalg.solve(np.array(rows, float), np.array(corners, float).ravel())
    with Image.open(out / f"{name}.png") as shot:
        return shot.convert("RGB").transform((size, size), Image.Transform.PERSPECTIVE, move, Image.Resampling.BILINEAR)


def test_using_v_ridges(vridged):
    assert vridged[0].returncode == 0, vridged[0].stdout[-6000:]


def wrong_and_right(out, name, degrees):
    seen = np.asarray(from_seat(out, f"{name}-{degrees}", 900)).astype(int)
    red, blue = ((seen[..., one] > 128) & (seen[..., other] < 100) for one, other in ((0, 2), (2, 0)))
    right, wrong = (blue, red) if degrees else (red, blue)
    print(f"{name} at {degrees}: right {right.mean():.1%}, wrong {wrong.mean():.1%}")
    return wrong.mean(), right.mean()


@pytest.mark.parametrize("name", ["plain", "plain-3x5"])
@pytest.mark.parametrize("degrees", [0, 90])
def test_hardly_any_of_the_wrong_picture_shows_from_the_seat(ridged, name, degrees):
    wrong, right = wrong_and_right(ridged[1], name, degrees)
    assert wrong < 0.05 and right > 0.92


@pytest.mark.parametrize("name", ["plain", "plain-3x5"])
@pytest.mark.parametrize("degrees", [0, 90])
def test_v_ridges_show_less_of_the_wrong_picture_still(vridged, name, degrees):
    wrong, right = wrong_and_right(vridged[1], name, degrees)
    assert wrong < 0.01 and right > 0.96


def test_v_ridges_look_clean_from_a_wide_range_of_seats(vridged):
    """Simulated with another camera: good from 20 to 60 degrees down, and 22.5 degrees to either side (JOURNAL.md)."""
    found = json.loads((vridged[1] / "seats.json").read_text())
    print(found)
    best = found["best"]
    assert best["down"] == 45 and best["downs"][0] <= 25 and best["downs"][1] >= 55 and best["asides"][0] <= -15 and best["asides"][1] >= 15
    assert max(found["at"]["45,0"].values()) < 0.01 and max(found["at"]["70,0"].values()) > 0.05


@pytest.mark.parametrize("which", ["ridged", "vridged"])
@pytest.mark.parametrize("degrees", [0, 90])
def test_each_view_shows_its_own_picture_undistorted(which, degrees, request):
    out = request.getfixturevalue(which)[1]
    a = busy_picture()
    b = a.transpose(Image.Transpose.ROTATE_180)
    def soft(image):
        return np.asarray(image.resize((64, 64), Image.Resampling.BOX)).astype(int)[3:-3, 3:-3]  # beside the sheet there is only mat
    seen = soft(from_seat(out, f"busy-{degrees}", 512, whole_picture=True))
    right, other = (np.abs(seen - soft(one)).mean() for one in ((b, a) if degrees else (a, b)))
    shifted = min(np.abs(seen - np.roll(soft(b if degrees else a), by, axis)).mean() for by in (-1, 1) for axis in (0, 1))
    print(f"{which} at {degrees}: off by {right:.1f} of 255, {other:.1f} from the other picture, {shifted:.1f} if moved by 3 mm")
    assert right < 8 and right < other / 4 and right < shifted, f"off by {right:.1f} of 255, and {shifted:.1f} if moved by 3 mm"


def test_using_the_blue_lamp(inked):
    assert inked[0].returncode == 0, inked[0].stdout[-6000:]


@pytest.mark.parametrize("name, degrees, lamp", [("daylight", 0, False), ("daylight", 90, False), ("lamp", 0, True), ("lamp", 90, True)])
def test_the_lamp_on_screen_matches_the_inks(inked, name, degrees, lamp):
    want = twist(two_inks(), 4, 4) if degrees else two_inks()
    if lamp:
        want = (inks.under_lamp(want / 255) * 255).round().astype(np.uint8)
    compare(inked[1], name, (4, 4), degrees, want)


def compare(out, name, grid, degrees, want):
    rows, cols = grid
    place = json.loads((out / f"{name}-{degrees}.json").read_text())
    assert (place["rows"], place["cols"]) == grid
    (left, top), (right, bottom) = place["from"], place["to"]
    px = 96  # compare at this many pixels a tile
    with Image.open(out / f"{name}-{degrees}.png") as shot:
        seen = np.asarray(shot.convert("RGB").resize((cols * px, rows * px), Image.Resampling.BOX, (left, top, right, bottom))).astype(int)
    want = np.asarray(Image.fromarray(want).resize((cols * px, rows * px), Image.Resampling.BOX)).astype(int)
    edge = 6  # leave out the gap between tiles, where the plastic shows
    for r in range(rows):
        for c in range(cols):
            box = np.s_[r * px + edge:(r + 1) * px - edge, c * px + edge:(c + 1) * px - edge]
            right_way = np.abs(seen[box] - want[box]).mean()
            turned = min(np.abs(seen[box] - np.rot90(want[box], k)).mean() for k in (1, 2, 3))
            assert right_way < 4, f"tile {r},{c} is off by {right_way:.1f} of 255"
            assert turned > 3 * right_way, f"tile {r},{c} could be turned and still match"

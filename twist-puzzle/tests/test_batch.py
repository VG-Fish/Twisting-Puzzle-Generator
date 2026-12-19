"""Batches, with the tiny stand-in for the image model from test_generate.py."""
import json
import os
import signal
import subprocess
import sys
import time

import numpy as np
import pytest
from PIL import Image

from core.config import Config, load, save
from core.params import Puzzle

torch = pytest.importorskip("torch")  # the generator needs it, so it is only imported once torch is known to be there

from generate import batch, run  # noqa: E402
from tests.test_generate import FakeModel, small, with_pictures  # noqa: E402


class FakeJudge:
    """Scores by how red view A is and how blue view B is."""

    def words(self, text):
        return torch.tensor([1.0, 0, 0] if text.startswith("red") else [0.0, 0, 1.0])

    def picture(self, image):
        return torch.nn.functional.normalize(torch.from_numpy(np.asarray(image, np.float32).mean((0, 1))), dim=0)


class Tidy(FakeModel):
    def tidy(self):
        pass


def quiet(*_):
    pass


def progress(project):
    """What the batch is doing, when the test knows there is one."""
    found = batch.progress(project)
    assert found is not None
    return found


@pytest.fixture
def project(tmp_path):
    save(small(), tmp_path / "config.json")
    return tmp_path


def test_a_batch_finishes_and_scores_every_candidate(project):
    seeds = batch.plan(project, 4)
    assert seeds[0] % 4 == 0 and seeds == list(range(seeds[0], seeds[0] + 4))
    assert batch.progress(project) is None
    assert batch.run_batch(project, seeds, Tidy(), FakeJudge(), quiet) == {}
    found = progress(project)
    assert (found["state"], found["finished"], found["left"]) == ("done", 4, 0)
    for seed in seeds:
        marks = json.loads((project / "candidates" / str(seed) / "score.json").read_text())
        assert marks["worst"] == min(marks["a"], marks["b"])


def test_kept_pictures_are_scored_against_themselves_not_the_words(project):
    class LayoutJudge(FakeJudge):
        def picture(self, image):
            return torch.nn.functional.normalize(torch.from_numpy(np.asarray(image, np.float32).ravel() - 128), dim=0)

        def words(self, text):
            raise AssertionError("The words shouldn't matter here.")

    save(with_pictures(project, own="keep", touch_up=0.0), project / "config.json")
    seed, = batch.plan(project, 1)
    assert batch.run_batch(project, [seed], Tidy(), LayoutJudge(), quiet) == {}
    folder = project / "candidates" / str(seed)
    marks = json.loads((folder / "score.json").read_text())
    def look(name):
        return LayoutJudge().picture(Image.open(folder / name).convert("RGB"))
    assert marks["against"] == "pictures"
    assert marks["a"] == pytest.approx(100 * float(look("a.png") @ look("given-a.png") - look("a.png") @ look("given-b.png")), abs=0.01)


@pytest.mark.parametrize("smaller", ["a", "b"])
def test_a_small_picture_is_scored_only_where_it_shows(project, monkeypatch, smaller):
    monkeypatch.setattr("core.config.SHARP", 192)
    seen = []

    class Watching(FakeJudge):
        def picture(self, image):
            seen.append(image.size)
            return super().picture(image)

    config = with_pictures(project, own="inset", touch_up=0.0, smaller=smaller)
    save(Config(Puzzle(rows=4, cols=4), config.picture), project / "config.json")
    seed, = batch.plan(project, 1)
    assert batch.run_batch(project, [seed], Tidy(), Watching(), quiet) == {}
    folder, other = project / "candidates" / str(seed), "b" if smaller == "a" else "a"
    where = Image.open(folder / f"given-{smaller}.png").getchannel("A").getbbox()
    assert where is not None
    size = (where[2] - where[0], where[3] - where[1])
    assert max(size) <= 96 and sorted(seen) == sorted([(192, 192)] * 2 + [size] * 2)  # both the view and the given picture
    marks = json.loads((folder / "score.json").read_text())
    def look(name, box=None):
        return FakeJudge().picture(Image.open(folder / name).convert("RGB").crop(box))
    view, own = look(f"{smaller}.png", where), look(f"given-{smaller}.png", where)
    assert marks["against"] == "pictures" and marks["worst"] == min(marks["a"], marks["b"])
    assert marks[smaller] == pytest.approx(100 * float(view @ own - view @ look(f"given-{other}.png")), abs=0.01)


def test_the_whole_batch_keeps_the_settings_it_started_with(project):
    seeds = batch.plan(project, 2)
    save(Config(Puzzle(rows=3, cols=3)), project / "config.json")
    batch.run_batch(project, seeds, Tidy(), None, quiet)
    assert all(load(project / "candidates" / str(s) / "config.json") == small() for s in seeds)


def test_one_bad_picture_does_not_stop_the_rest(project):
    seeds = batch.plan(project, 3)

    class Fails(Tidy):
        def embed(self, text):
            self.count = getattr(self, "count", 0) + 1
            if self.count == 4:  # the first prompt of the second candidate
                raise RuntimeError("out of memory")
            return super().embed(text)

    failed = batch.run_batch(project, seeds, Fails(), FakeJudge(), quiet)
    assert list(failed) == [str(seeds[1])] and "out of memory" in failed[str(seeds[1])]
    assert progress(project)["finished"] == 2 and progress(project)["state"] == "done"
    assert batch.run_batch(project, seeds, Tidy(), FakeJudge(), quiet) == {}  # running it again mends it
    assert progress(project)["finished"] == 3


def test_a_stopped_batch_carries_on_without_repeating_work(project, monkeypatch):
    seeds, works, made = batch.plan(project, 3), run.work, []

    def stops(folder, model, **rest):
        made.append(int(folder.name))
        if len(made) == 2:
            return works(folder, model, stop_at=5, **rest)
        return works(folder, model, **rest)

    monkeypatch.setattr(run, "work", stops)
    with pytest.raises(KeyboardInterrupt):
        batch.run_batch(project, seeds, Tidy(), FakeJudge(), quiet)
    assert progress(project)["state"] == "stopped" and progress(project)["finished"] == 1
    batch.run_batch(project, seeds, Tidy(), FakeJudge(), quiet)
    assert progress(project)["finished"] == 3
    assert made == [seeds[0], seeds[1], seeds[1], seeds[2]]


def test_bad_counts_and_settings_are_refused_before_anything_is_made(project):
    for count in (0, -1, 101):
        with pytest.raises(ValueError, match="1 to 100"):
            batch.plan(project, count)
    save(small(prompt_a=""), project / "config.json")
    with pytest.raises(ValueError, match="Describe character A"):
        batch.plan(project, 2)
    assert not (project / "candidates").exists()


def test_a_damaged_progress_file_is_ignored(project):
    for text in ("", "{", "[]", '{"seeds": 4}', "null"):
        (project / "batch.json").write_text(text)
        assert batch.progress(project) is None


# A real process, so the lock, the signals and a sudden death are the real thing.
SLOW = """
import sys, time
sys.path.insert(0, ".")
from generate import batch, model, score
from tests.test_batch import FakeJudge, Tidy
class Slow(Tidy):
    def __init__(self, name): super().__init__()
    def predict(self, *a):
        time.sleep(0.05)
        return super().predict(*a)
model.Model = Slow
score.Judge = lambda device: FakeJudge()
batch.main(sys.argv[1:])
"""


def launch(project, *more):
    return subprocess.Popen([sys.executable, "-c", SLOW, "--project", str(project), *more], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def wait_for(check, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        if check():
            return
        time.sleep(0.05)
    raise AssertionError("gave up waiting")


@pytest.mark.parametrize("how", [signal.SIGKILL, signal.SIGINT, signal.SIGTERM])
def test_a_real_batch_can_be_killed_and_carried_on(project, how):
    first = launch(project, "--count", "12")
    wait_for(lambda: (batch.progress(project) or {}).get("now") and progress(project)["state"] == "running")
    assert batch.running(project) == first.pid
    second = launch(project, "--count", "2")  # two at once would fight over the graphics memory
    said, _ = second.communicate(timeout=60)
    assert second.returncode != 0 and "already running" in said
    wait_for(lambda: progress(project)["finished"] >= 1)
    first.send_signal(how)
    first.communicate(timeout=60)
    assert not batch.running(project) and progress(project)["state"] == "stopped"
    assert 1 <= progress(project)["finished"] < 12
    again = launch(project)
    said, _ = again.communicate(timeout=120)
    assert again.returncode == 0, said
    assert progress(project)["state"] == "done" and progress(project)["finished"] == 12
    done = launch(project)
    said, _ = done.communicate(timeout=60)
    assert done.returncode != 0 and "no stopped batch" in said


def test_stopping_a_batch_by_its_project(project):
    assert not batch.stop(project)  # nothing to stop
    first = launch(project, "--count", "12")
    wait_for(lambda: (batch.progress(project) or {}).get("now"))
    assert batch.stop(project)
    first.communicate(timeout=60)
    assert progress(project)["state"] == "stopped" and not batch.running(project)


def test_a_batch_that_cannot_start_says_why(project):
    broken = SLOW.replace("model.Model = Slow", "def Broken(name): raise OSError('no such model')\nmodel.Model = Broken")
    said = subprocess.run([sys.executable, "-c", broken, "--project", str(project), "--count", "2"], capture_output=True, text=True, timeout=60, check=False)
    assert said.returncode != 0
    found = progress(project)
    assert found["state"] == "stopped" and "no such model" in found["error"]
    again = launch(project)  # and it can be carried on once that is put right
    said, _ = again.communicate(timeout=60)
    assert again.returncode == 0, said
    assert progress(project)["state"] == "done" and not progress(project).get("error")


def test_asking_about_a_batch_never_stops_one_from_starting(project):
    """The app asks every second or two, and asking takes the lock for a moment."""
    import threading
    over = threading.Event()
    def ask():
        while not over.is_set():
            batch.running(project)
            time.sleep(0.001)
    askers = [threading.Thread(target=ask) for _ in range(3)]
    (project / ".batch.lock").touch()
    [a.start() for a in askers]
    try:
        for _ in range(100):
            with batch.only_one(project):
                assert batch.running(project) == os.getpid()
    finally:
        over.set()
        [a.join() for a in askers]


def test_a_picture_finished_but_not_scored_is_scored_when_carrying_on(project):
    class Interrupted(FakeJudge):
        def picture(self, image):
            raise KeyboardInterrupt

    seeds = batch.plan(project, 1)
    with pytest.raises(KeyboardInterrupt):
        batch.run_batch(project, seeds, Tidy(), Interrupted(), quiet)
    assert progress(project)["state"] == "stopped" and progress(project)["finished"] == 0
    again = launch(project)
    said, _ = again.communicate(timeout=60)
    assert again.returncode == 0, said
    assert (project / "candidates" / str(seeds[0]) / "score.json").exists()
    assert progress(project)["state"] == "done" and progress(project)["finished"] == 1


@pytest.mark.parametrize("command", [["generate.run"], ["generate.batch", "--count", "2"]])
def test_a_lost_input_picture_is_explained_in_plain_words(project, command):
    save(small(image_a="0123456789abcdef.png"), project / "config.json")
    said = subprocess.run([sys.executable, "-m", *command, "--project", str(project)], capture_output=True, text=True, timeout=60, check=False)
    assert said.returncode == 1 and "inputs folder. Add it again." in said.stderr and "Traceback" not in said.stderr
    assert not (project / "candidates").exists()


@pytest.mark.parametrize("said, battery", [
    ("echo \"Now drawing from 'Battery Power'\"", True),
    ("echo \"Now drawing from 'AC Power'\"", False),
    ("exit 1", False),
    (None, False),  # not a Mac
])
def test_telling_whether_the_mac_is_on_battery(tmp_path, monkeypatch, said, battery):
    if said:
        (tmp_path / "pmset").write_text(f"#!/bin/sh\n{said}\n")
        (tmp_path / "pmset").chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert batch.on_battery() is battery

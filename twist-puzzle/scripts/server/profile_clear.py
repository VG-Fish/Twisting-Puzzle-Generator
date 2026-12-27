import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import cProfile, pstats, signal, sys, tempfile
from pathlib import Path
from dataclasses import replace

from core import project
from core.config import Filament, load
from export.jigsaw_clearance import clearance_model

data = tuple((project.EXAMPLES / n).read_bytes() for n in project.ART)
with tempfile.TemporaryDirectory() as d:
    path = project.create(Path(d), data, ((0.5, 0.5, 1), (0.5, 0.5, 1)))
    config = replace(load(path / "config.json"), filament=Filament())
    a, b = (path / "a.png").read_bytes(), (path / "b.png").read_bytes()


class Stop(Exception):
    pass


def stop(*_):
    raise Stop


signal.signal(signal.SIGALRM, stop)
signal.alarm(40)
pr = cProfile.Profile()
try:
    pr.enable()
    clearance_model(config, 1, a, b)
    print("finished")
except Stop:
    print("stopped at 40 s")
finally:
    pr.disable()
pstats.Stats(pr).sort_stats("cumulative").print_stats(16)

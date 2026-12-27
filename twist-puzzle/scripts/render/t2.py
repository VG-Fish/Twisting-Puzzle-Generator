import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from render import *

os.chdir(HERE)
P = Puzzle()
sc = scene(P.shapes(0))
d = np.array([0, -1, 1]) / 2**0.5


def near(at, dist, fov, w, h, spp, name):
    at = np.array(at, float)
    shoot(sc, camera(tuple(at + d * dist), tuple(at), fov, w, h), spp, name, 1.2)


near((-10, 8, 8), 220, 14, 1400, 1000, 128, "c1.png")
near((-10, 8, 8), 120, 8, 1400, 1000, 128, "c2.png")

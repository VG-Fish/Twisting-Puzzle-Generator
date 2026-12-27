import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from render import *

os.chdir(HERE)
t = time.time()
P = Puzzle()
print("sweep", time.time() - t)
sh = P.shapes(0)
print("mesh", time.time() - t)
sc = scene(sh)
print("scene", time.time() - t)
shoot(sc, camera(SEAT, (0, 0, 0), 20, 1200, 900), 64, "t1.png")
shoot(sc, camera((0, -1, 560), (0, 0, 0), 18, 1000, 1000), 64, "t2.png")
sc = scene(P.shapes(90))
shoot(sc, camera(SEAT, (0, 0, 0), 20, 1200, 900), 64, "t3.png")

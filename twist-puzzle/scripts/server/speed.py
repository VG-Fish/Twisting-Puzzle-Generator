import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import time
from io import BytesIO
from PIL import Image
from core import project
from core.filament import COMMON, as_seen
from core.printer import PrintSettings
from export.release_print import palette
from server.release import USUAL
import cProfile, pstats

A, B = [Image.open(BytesIO(x)).convert("RGB") for x in project.example()]
for n, cap in ((2, 2), (4, 4), (6, 4), (12, 4), (20, 8)):
    for s in (False, True):
        su = PrintSettings(owned=[c for _, c in COMMON[:n]], capacity=cap, smooth=s)
        t = time.time()
        r = palette(USUAL, A, B, su)
        u = time.time()
        as_seen(r.reduced, USUAL.puzzle, (480, 480))
        print(n, cap, s, "palette %.2fs views %.2fs" % (u - t, time.time() - u))
su = PrintSettings(owned=[c for _, c in COMMON[:12]], capacity=4, smooth=True)
p = cProfile.Profile()
p.enable()
palette(USUAL, A, B, su)
p.disable()
pstats.Stats(p).sort_stats("tottime").print_stats(8)

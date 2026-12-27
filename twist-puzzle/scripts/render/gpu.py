import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import mitsuba as mi, time

mi.set_variant("metal_ad_rgb")
s = mi.load_dict(mi.cornell_box())
t = time.time()
im = mi.render(s, spp=256)
import numpy as np

a = np.array(im)
print(a.shape, a.mean(), time.time() - t)

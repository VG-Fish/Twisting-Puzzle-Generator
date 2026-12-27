import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys
import numpy as np, inspect
from server import release
from core import config as C, twist, ridges, tiles
from export import filament as F

src = inspect.getsource(release)
i = src.find("def info")
print(src[i : i + 500])
import re

print([l for l in src.splitlines() if "tile" in l or "Config(" in l or "load(" in l][:20])
print(inspect.getsource(twist)[:3500])

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import sys, time, tempfile
from pathlib import Path
from io import BytesIO
from PIL import Image
from core import project
from generate import inputs

ex = tuple((project.EXAMPLES / n).read_bytes() for n in project.ART)
crops = ((0.5, 0.5, 1),) * 2


def t(f, n=5):
    s = time.perf_counter()
    [f() for _ in range(n)]
    return (time.perf_counter() - s) / n * 1000


print("create", t(lambda: project.create(Path(tempfile.mkdtemp()), ex, crops)))
im = inputs.read(ex[0])
c = im.resize((1024, 1024), 3)
print("read", t(lambda: inputs.read(ex[0])), "resize", t(lambda: im.resize((1024, 1024), 1)))
for lvl in (6, 3, 2, 1):

    def f():
        o = BytesIO()
        c.save(o, "PNG", compress_level=lvl)
        return o

    print("png", lvl, round(t(f)), "ms", len(f().getvalue()) // 1024, "KB")

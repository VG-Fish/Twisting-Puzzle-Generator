import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import WORK

import tempfile, time
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
from PIL import Image
from core import project
from core.config import load
from core.printer import PrintSettings
from export.release_print import palette, plates
from export.release_models import model

out = Path(WORK) / "models"
a, b = ((project.EXAMPLES / n).read_bytes() for n in project.ART)
path = project.create(Path(tempfile.mkdtemp()), (a, b), ((0.5, 0.5, 1), (0.5, 0.5, 1)))
c = load(path / "config.json")
A, B = (Image.open(BytesIO(d)).convert("RGB") for d in (a, b))
print(c.puzzle.tile, c.puzzle.rows)
for name, s in {
    "fit": PrintSettings(confirmed=True),
    "multi": PrintSettings(
        confirmed=True, changer=True, capacity=4, owned=["#000000", "#ffffff", "#a8442b", "#3b6ea5"]
    ),
}.items():
    t = time.time()
    files = plates(c, 1, s, palette(c, A, B, s) if name == "multi" else None)
    with ZipFile(out / f"{name}.zip", "w", ZIP_DEFLATED) as z:
        for n, d in files.items():
            z.writestr(n, d)
            print(name, n, len(d), [i.file_size for i in ZipFile(BytesIO(d)).infolist()] if n.endswith("3mf") else "")
    print(name, round(time.time() - t, 1), "s", (out / f"{name}.zip").stat().st_size)

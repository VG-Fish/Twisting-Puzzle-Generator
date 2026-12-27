import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys, json

sys.path.insert(0, sys.argv[1])
from core.config import load
from core.params import Puzzle
from core import jigsaw, project
from export import jigsaw_clearance as jc
from manifold3d import CrossSection
from pathlib import Path
from tempfile import TemporaryDirectory

root = Path(sys.argv[1])
saved = json.loads((root / "clearance.json").read_text())
pics = tuple((project.EXAMPLES / n).read_bytes() for n in project.ART)
with TemporaryDirectory() as d:
    r = project.create(Path(d), pics, ((0.5, 0.5, 1),) * 2)
    cfg = load(r / "config.json")
    a, b = (r / "a.png").read_bytes(), (r / "b.png").read_bytes()
assert cfg.puzzle == Puzzle(**saved["puzzle"])
jigsaw.verify_hardware = lambda p, c: {
    k: saved["report"][k] for k in ("continuous", "checked_pairs", "press_fit_pairs")
}
one = jc.clearance_model.__wrapped__(cfg, 1, a, b)[0]
cuts = [CrossSection(c) for c in saved["outlines"]]
jc.clearance_design = lambda p, s: (cuts, saved["report"])
two = jc.clearance_model.__wrapped__(cfg, 1, a, b)[0]
print("model from shipped outlines identical to freshly computed one:", one == two, len(one), len(two))

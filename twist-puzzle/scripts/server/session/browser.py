"""Run the session browser test against another build of the pages: browser.py DIST"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from workdir import WORK

import os, sys, tempfile
from pathlib import Path

from server import release
from tests.test_viewer import use_page

out = Path(WORK) / "shots"
out.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as root:
    r = use_page(
        sys.argv[2] if len(sys.argv) > 2 else "session.browser.js",
        Path(root),
        OUT=str(out),
        app_factory=lambda folder: release.create_app(folder, hosted=True, page=Path(sys.argv[1])),
    )
print(r.stdout[-6000:], r.stderr[-2000:])

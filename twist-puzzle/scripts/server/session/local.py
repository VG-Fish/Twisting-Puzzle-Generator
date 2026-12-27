"""Run release.browser.js on the local app with another build of the pages: local.py DIST"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import os, sys, tempfile
from functools import partial
from pathlib import Path

from server import release
from tests.test_viewer import use_page

with tempfile.TemporaryDirectory() as root:
    r = use_page("release.browser.js", Path(root), app_factory=partial(release.create_app, page=Path(sys.argv[1])))
print(r.returncode, r.stdout[-3000:], r.stderr[-1000:])

"""Run tests/test_release.py with another build of the pages: tests.py DIST"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import os, sys
from pathlib import Path

import pytest
from server import release

release.PAGE = release.create_app.__kwdefaults__["page"] = Path(sys.argv[1])
sys.exit(pytest.main(["tests/test_release.py", "tests/test_release_models.py", "-q", "-rs"]))

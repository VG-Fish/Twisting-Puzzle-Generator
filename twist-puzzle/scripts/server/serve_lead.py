import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys, uvicorn, tempfile
from pathlib import Path
from server import release
from tests.test_phone import without_cookies
import functools

release.create_app = functools.partial(release.create_app, page=Path(sys.argv[1]))
uvicorn.run(without_cookies(Path(tempfile.mkdtemp())), host="127.0.0.1", port=int(sys.argv[2]), log_level="warning")

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import sys
from pathlib import Path
from server import release
import functools

release.PAGE = Path(sys.argv[1])
release.create_app = functools.partial(release.create_app, page=release.PAGE)
from tests import test_phone
import tempfile

r = test_phone.use_page(
    sys.argv[2] if len(sys.argv) > 2 else "phone.browser.js",
    Path(tempfile.mkdtemp()),
    app_factory=test_phone.without_cookies,
    PHOTO=str(test_phone.photo(Path(tempfile.mkdtemp()) / "photo.jpg")),
)
print(r.stdout[-9000:], r.stderr[-1500:])

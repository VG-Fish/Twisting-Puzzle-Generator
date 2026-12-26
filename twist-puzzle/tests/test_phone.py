"""The release app on phone screens, in a real browser. Needs Node, Google Chrome and a built page."""
import shutil
from pathlib import Path

import numpy as np
import pytest
from PIL import ExifTags, Image

from server import release
from tests.test_viewer import CHROME, use_page


def without_cookies(root):
    """The hosted app as an iPhone sees it inside Hugging Face's frame: cookies never arrive and never stick."""
    app = release.create_app(root, hosted=True)

    async def filtered(scope, receive, send):
        if scope["type"] != "http":
            return await app(scope, receive, send)

        async def answer(message):
            if message["type"] == "http.response.start":
                message = {**message, "headers": [pair for pair in message["headers"] if pair[0].lower() != b"set-cookie"]}
            await send(message)

        await app({**scope, "headers": [pair for pair in scope["headers"] if pair[0].lower() != b"cookie"]}, receive, answer)

    return filtered


def photo(path, size=(6000, 8000)):
    """48 megapixels unless told otherwise, and stored on its side with a note to turn it, as phones do."""
    half = size[1] // 2
    pixels = np.random.default_rng(1).integers(0, 90, (*size, 3), np.uint8)
    pixels[:, :half, 0] += 160  # red on the left, which is the top once it is turned
    pixels[:, half:, 2] += 160
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = 6
    Image.fromarray(pixels).save(path, quality=90, exif=exif)
    return path


@pytest.mark.skipif(not (shutil.which("node") and Path(CHROME).is_file() and (release.PAGE / "create/index.html").is_file()),
                    reason="needs Node, Chrome, and a production web build")
def test_release_on_phones(tmp_path):
    taken = photo(tmp_path / "photo.jpg")
    assert taken.stat().st_size > release.UPLOAD_LIMIT
    result = use_page("phone.browser.js", tmp_path, app_factory=without_cookies, PHOTO=str(taken))
    assert result.returncode == 0, result.stdout + result.stderr

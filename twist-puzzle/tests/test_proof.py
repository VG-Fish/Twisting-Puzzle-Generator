import itertools

import numpy as np
import pypdfium2
import pytest
from PIL import Image

from core.params import Puzzle
from core.twist import twist
from export.glb import numbered_picture
from export.proof import PAPERS, pages_needed, write_proof

DPI = 300


def pages(path, dpi=DPI):
    pdf = pypdfium2.PdfDocument(path)
    return [np.asarray(page.render(scale=dpi / 72).to_pil().convert("RGB")).astype(int) for page in pdf]


def proof(tmp_path, p, paper="letter", picture=None):
    path = tmp_path / "paper-proof.pdf"
    write_proof(p, picture or numbered_picture(p, 128), path, paper)
    return pages(path)


def mm(pixels, dpi=DPI):
    return pixels / dpi * 25.4


def ruler_length(page):
    """The ruler is the only pure magenta on the page. Its end marks are at its exact ends."""
    magenta = (page[..., 0] > 200) & (page[..., 1] < 60) & (page[..., 2] > 200)
    columns = np.flatnonzero(magenta.any(0))
    return mm(columns[-1] - columns[0] + 1)


@pytest.mark.parametrize("paper, size", [("letter", (215.9, 279.4)), ("a4", (210, 297))])
def test_the_page_and_ruler_are_exact_sizes(tmp_path, paper, size):
    found = proof(tmp_path, Puzzle(), paper)
    for page in found:
        assert (mm(page.shape[1]), mm(page.shape[0])) == pytest.approx(size, abs=0.2)
    assert ruler_length(found[0]) == pytest.approx(50, abs=0.3)  # the line itself is 0.2 mm thick


def longest_run(flags):
    """The start and end of the longest unbroken stretch, which skips stray pixels on the edges."""
    edges = np.flatnonzero(np.diff(np.concatenate([[0], flags.astype(int), [0]])))
    runs = list(zip(edges[::2], edges[1::2], strict=True))
    return max(runs, key=lambda run: run[1] - run[0], default=None)


def squares(page, count):
    """Where each printed tile is, found from the solid colours used below."""
    out = {}
    for n in range(count):
        mask = np.abs(page - colour(n)).max(2) < 12
        rows, cols = longest_run(mask.sum(1) > 100), longest_run(mask.sum(0) > 100)
        if rows and cols:
            out[n] = (cols[0], rows[0], cols[1], rows[1])
    return out


def colour(n):
    """All different, and none close to the grey of the words and lines."""
    return np.array([60 + 30 * (n % 6), 200 - 25 * (n // 6), 30])


@pytest.mark.parametrize("p, paper", [
    (Puzzle(), "letter"), (Puzzle(), "a4"), (Puzzle(rows=3, cols=5, tile=42.0), "letter"), (Puzzle(rows=6, cols=7), "letter"),
    (Puzzle(rows=2, cols=2, tile=180.0), "a4"), (Puzzle(rows=2, cols=9, tile=20.0), "letter"),
])
def test_every_tile_is_printed_once_at_exact_size(tmp_path, p, paper):
    px = round(p.tile / 25.4 * DPI)  # already as sharp as the print, so no colours get blended
    picture = np.zeros((p.rows * px, p.cols * px, 3), np.uint8)
    for r, c in itertools.product(range(p.rows), range(p.cols)):
        picture[r * px:(r + 1) * px, c * px:(c + 1) * px] = colour(r * p.cols + c)
    found = proof(tmp_path, p, paper, Image.fromarray(picture))
    assert len(found) == pages_needed(p, paper) + 1  # the last page shows both answers
    seen = {}
    for page in found[:-1]:
        here = squares(page, p.rows * p.cols)
        assert not set(here) & set(seen)
        seen |= here
        margin = round(5 / 25.4 * DPI)
        assert all(x0 >= margin and y0 >= margin and x1 <= page.shape[1] - margin and y1 <= page.shape[0] - margin
                   for x0, y0, x1, y1 in here.values())
    assert len(seen) == p.rows * p.cols
    for x0, y0, x1, y1 in seen.values():
        assert (mm(x1 - x0), mm(y1 - y0)) == pytest.approx((p.tile, p.tile), abs=0.5)


def test_the_cut_page_is_view_a_and_the_answers_show_both(tmp_path):
    p = Puzzle()
    picture = np.asarray(numbered_picture(p, 128).convert("RGB"))
    cut, answers = proof(tmp_path, p)

    def find(page, want, side):
        """Is this picture on the page, at this size in mm, anywhere? Looks for its exact box."""
        coloured = (page.max(2) - page.min(2) > 25) & (page[..., 1] > 20)
        rows, cols = np.flatnonzero(coloured.mean(1) > 0.2), np.flatnonzero(coloured.mean(0) > 0.1)
        return rows, cols

    rows, cols = find(cut, picture, 200)
    region = Image.fromarray(cut[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1].astype(np.uint8)).resize((512, 512))
    assert np.abs(np.asarray(region).astype(int) - picture).mean() < 12
    rows, cols = find(answers, picture, 0)
    middle = np.flatnonzero(np.diff(rows) > 20)
    top = (rows[0], rows[middle[0]])
    low = (rows[middle[0] + 1], rows[-1])
    for (y0, y1), want in ((top, picture), (low, twist(picture))):
        region = Image.fromarray(answers[y0:y1 + 1, cols[0]:cols[-1] + 1].astype(np.uint8)).resize((512, 512))
        assert np.abs(np.asarray(region).astype(int) - want).mean() < 12


def test_a_tile_too_big_for_the_paper_is_explained(tmp_path):
    with pytest.raises(ValueError, match="too big for Letter paper"):
        write_proof(Puzzle(tile=220.0), numbered_picture(Puzzle()), tmp_path / "x.pdf", "letter")
    assert list(tmp_path.iterdir()) == []


def test_unknown_paper_is_refused(tmp_path):
    assert set(PAPERS) == {"letter", "a4"}
    with pytest.raises(ValueError, match="letter"):
        write_proof(Puzzle(), numbered_picture(Puzzle()), tmp_path / "x.pdf", "napkin")

"""The paper proof: the picture at exact size, ready to cut into tiles and test by hand.

    uv run python -m export.proof                     # the chosen candidate of projects/default
    uv run python -m export.proof --candidate 7 --paper a4
"""
import argparse
import io
import json
import math
import os
from pathlib import Path

import numpy as np
from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from core.config import load
from core.twist import sign, twist

MM = 72 / 25.4
PAPERS = {"letter": ("Letter", 215.9, 279.4), "a4": ("A4", 210.0, 297.0)}
MARGIN = 6.5      # mm most home printers can't print on
HEAD, FOOT = 11, 18  # mm kept for the title, and for the ruler and its words
DPI = 300
NO_RIDGES = "There is no paper proof of saw-blade tiles or V-ridges. Paper squares are flat, and can't show both pictures."


def _room(p, paper):
    """How many columns and rows of tiles fit on one page."""
    if paper not in PAPERS:
        raise ValueError(f"The paper must be one of: {', '.join(PAPERS)}.")
    name, width, height = PAPERS[paper]
    across, down = int((width - 2 * MARGIN) // p.tile), int((height - 2 * MARGIN - HEAD - FOOT) // p.tile)
    if not across or not down:
        raise ValueError(f"A {p.tile:g} mm tile is too big for {name} paper.")
    return across, down


def pages_needed(p, paper):
    across, down = _room(p, paper)
    return math.ceil(p.cols / across) * math.ceil(p.rows / down)


def write_proof(p, picture, path, paper="letter"):
    """Cutting pages at exact size, then one page with both answers. `picture` is view A."""
    across, down = _room(p, paper)
    if picture.width * p.rows != picture.height * p.cols:
        raise ValueError(f"This picture doesn't divide into {p.rows} x {p.cols} square tiles.")
    name, width, height = PAPERS[paper]
    # Enlarge the whole picture once and cut from that, so the tiles still match each other.
    px = max(picture.width // p.cols, round(min(p.tile / 25.4 * DPI, 6000 / max(p.rows, p.cols))))
    a = picture.convert("RGB").resize((p.cols * px, p.rows * px), Image.Resampling.LANCZOS)
    b = Image.fromarray(twist(np.asarray(a), p.rows, p.cols))

    out = io.BytesIO()
    page = canvas.Canvas(out, pagesize=(width * MM, height * MM))
    page.setTitle("Twist puzzle paper proof")
    page.setViewerPreference("PrintScaling", "None")  # asks the print window not to shrink it

    def words(x, y, text, size=9, middle=False):
        page.setFont("Helvetica", size)
        page.setFillGray(0.15)
        (page.drawCentredString if middle else page.drawString)(x * MM, (height - y) * MM, text)

    def image(img, x, y, w, h):
        """x and y are the top left corner, in mm from the top left of the page."""
        page.drawImage(ImageReader(img), x * MM, (height - y - h) * MM, w * MM, h * MM)

    def lines(grey, thick, spots):
        page.setStrokeGray(grey)
        page.setLineWidth(thick * MM)
        for x0, y0, x1, y1 in spots:
            page.line(x0 * MM, (height - y0) * MM, x1 * MM, (height - y1) * MM)

    total, n = pages_needed(p, paper), 0
    for top in range(0, p.rows, down):
        for first in range(0, p.cols, across):
            n += 1
            rows, cols = min(down, p.rows - top), min(across, p.cols - first)
            w, h = cols * p.tile, rows * p.tile
            x, y = (width - w) / 2, MARGIN + HEAD
            where = f"Page {n} of {total}: rows {top + 1} to {top + rows}, columns {first + 1} to {first + cols}. " if total > 1 else ""
            words(MARGIN, MARGIN + 5, f"{where}Cut along the thin lines into {rows * cols} squares.")
            image(a.crop((first * px, top * px, (first + cols) * px, (top + rows) * px)), x, y, w, h)
            edge = 3  # mm the cut lines stick out, so the first cuts have something to follow
            lines(0.75, 0.1, [(x + c * p.tile, y, x + c * p.tile, y + h) for c in range(cols + 1)]
                  + [(x, y + r * p.tile, x + w, y + r * p.tile) for r in range(rows + 1)])
            lines(0.2, 0.15, [(x + c * p.tile, y + s, x + c * p.tile, y + e) for c in range(cols + 1) for s, e in ((-edge, 0), (h, h + edge))]
                  + [(x + s, y + r * p.tile, x + e, y + r * p.tile) for r in range(rows + 1) for s, e in ((-edge, 0), (w, w + edge))])
            _ruler(page, MARGIN, height - MARGIN - 8, height)
            words(MARGIN + 54, height - MARGIN - 5, "This line must measure exactly 50 mm. If it doesn't, print again at 100% or")
            words(MARGIN + 54, height - MARGIN - 1, "“Actual size”, with “Fit to page” off.")
            page.showPage()

    words(MARGIN, MARGIN + 5, "Both answers. Lay the squares out as A, then turn every one a quarter turn on the spot to get B.")
    words(MARGIN, MARGIN + 9.5, "Neighbours turn opposite ways, like gears. The small arrows on A show which way.")
    side = min((width - 2 * MARGIN) / p.cols, (height - 2 * MARGIN - 32) / 2 / p.rows)
    w, h = side * p.cols, side * p.rows
    y = MARGIN + 18
    for letter, img in (("A", a), ("B", b)):
        small = img.copy()
        small.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        words(width / 2, y - 1.5, letter, 11, middle=True)
        image(small, (width - w) / 2, y, w, h)
        if letter == "A":
            for r in range(p.rows):
                for c in range(p.cols):
                    _arrow(page, (width - w) / 2 + (c + 0.5) * side, height - y - (r + 0.5) * side, min(side * 0.11, 3.2), sign(r, c))
        y += h + 8
    page.showPage()
    page.save()

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f".{path.name}.part")
    part.write_bytes(out.getvalue())
    os.replace(part, path)
    return path


def _ruler(page, x, y, height):
    """50 mm, with a mark every 10. The end marks sit inside the 50 mm, so the outside edges are exact."""
    page.setFillColorRGB(1, 0, 1)
    thick = 0.2
    page.rect(x * MM, (height - y - thick / 2) * MM, 50 * MM, thick * MM, stroke=0, fill=1)
    for n in range(6):
        left = min(max(x + n * 10 - thick / 2, x), x + 50 - thick)
        tall = 5 if n in (0, 5) else 2.5
        page.rect(left * MM, (height - y - tall / 2) * MM, thick * MM, tall * MM, stroke=0, fill=1)


def _arrow(page, x, y, size, way):
    """Most of a circle with a head on it. way is 1 for anticlockwise, -1 for clockwise."""
    for grey, thick in ((1, 0.28), (0.1, 0.12)):  # a pale edge, so it shows on any picture
        page.setStrokeGray(grey)
        page.setLineWidth(thick * size * MM)
        page.setLineCap(1)
        start, sweep = (200, 250) if way > 0 else (340, -250)
        page.arc((x - size) * MM, (y - size) * MM, (x + size) * MM, (y + size) * MM, start, sweep)
        end = math.radians(start + sweep)
        tip = (x + size * math.cos(end), y + size * math.sin(end))
        ahead = end + way * math.pi / 2
        for side in (-1, 1):
            back = ahead + math.pi + side * 0.6
            page.line(tip[0] * MM, tip[1] * MM, (tip[0] + size * 0.75 * math.cos(back)) * MM, (tip[1] + size * 0.75 * math.sin(back)) * MM)


def main(argv=None):
    ask = argparse.ArgumentParser(description="Write the paper proof of a candidate.")
    ask.add_argument("--project", default="projects/default", help="folder that holds config.json")
    ask.add_argument("--candidate", type=int, help="its number; the one chosen in the app if left out")
    ask.add_argument("--paper", choices=list(PAPERS), help="the project's setting if left out")
    args = ask.parse_args(argv)
    project, seed = Path(args.project), args.candidate
    try:
        if seed is None:
            chosen = project / "chosen.json"
            seed = json.loads(chosen.read_text())["candidate"] if chosen.exists() else None
        if seed is None:
            raise ValueError("No candidate has been chosen yet. Add --candidate and its number.")
        folder = project / "candidates" / str(seed)
        if not (folder / "a.png").exists():
            raise ValueError(f"There is no finished candidate {seed} in {project}.")
        then, now = load(folder / "config.json"), load(project / "config.json")
        if then.picture.ridged:
            raise ValueError(NO_RIDGES)
        puzzle = then.puzzle
        # The grid comes from the picture. The tile size is whatever the project uses now.
        p = now.puzzle if (now.puzzle.rows, now.puzzle.cols) == (puzzle.rows, puzzle.cols) else puzzle
        with Image.open(folder / "a.png") as picture:
            print(write_proof(p, picture.convert("RGB"), project / "exports" / f"paper-proof-{seed}.pdf", args.paper or now.making.paper))
    except (ValueError, OSError) as e:
        raise SystemExit(str(e)) from None


if __name__ == "__main__":
    main()

"""A two-cap experiment, independent of the app. Run python -m research.cap_test from twist-puzzle."""
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import Manifold
from PIL import Image
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from core.params import Puzzle
from core.ridges import build_ridges, seen_at, shape
from core.twist import pose, sign
from export.print3d import to_mesh

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "projects/default/exports/cap-test"
# A single row is just a viewing window for this unhinged pair.
P = Puzzle(rows=1, cols=2, plate=1.5, face_gap=0.8)
SIDE = P.tile - P.face_gap
HALF = SIDE / 2
COUNT, PITCH, HEIGHT, UNDER = shape(P)
DENSITY = 300 / 25.4  # samples/mm


def caps():
    base = Manifold.cube([SIDE, SIDE, P.plate]).translate([-HALF, -HALF, 0])
    scene = trimesh.Scene()
    for c, name in enumerate("LR"):
        mesh = to_mesh(base + build_ridges(0, c, P))
        mesh.apply_translation([HALF + c * (SIDE + 6), HALF, 0])
        scene.add_geometry(mesh, node_name=name, geom_name=name)
    return scene


def facets(c):
    """Left foot, peak, right foot in x,z, in reading order on each cap."""
    direction = sign(0, c)
    for i in (range(COUNT) if direction == 1 else reversed(range(COUNT))):
        x = -HALF + i * PITCH
        start = x + (UNDER if i else 0)
        end = x + PITCH + (UNDER if i + 1 < COUNT else 0)
        yield np.array([[start, 0], [x, HEIGHT], [end, 0]])[::direction] * [direction, 1]


def art():
    # Two contrasting 2:1 details from the public-domain examples.
    crops = [("girl-with-a-pearl-earring", (162, 300, 762, 600)),
             ("summer", (190, 206, 890, 556))]
    for name, box in crops:
        with Image.open(ROOT / "examples" / (name + ".jpg")) as original:
            yield original.convert("RGB").crop(box)


def sample(image, c, x, y, z, after):
    """Sample the flat target through the eye point, including perspective on each face."""
    x, y, z = np.broadcast_arrays(x, y, z)
    dx, dy, angle = pose(0, c, 90 if after else 0, P)
    if after:
        s = np.sign(angle)
        x, y = -s * y, s * x
    xyz = np.stack((x + dx, y + dy, z + P.plate), axis=-1)
    u, v = seen_at(xyz.reshape(-1, 3), P).T
    xy = np.stack((u, 1 - v), axis=1) * image.size - .5
    xy = np.clip(xy, 0, np.array(image.size) - 1)
    i, j = xy.astype(int).T
    a, b = (xy - np.floor(xy)).T[:, :, None]
    p = np.pad(np.asarray(image), ((0, 1), (0, 1), (0, 0)), mode="edge")
    top = (1 - a) * p[j, i] + a * p[j, i + 1]
    bottom = (1 - a) * p[j + 1, i] + a * p[j + 1, i + 1]
    return np.rint((1 - b) * top + b * bottom).astype("uint8").reshape(*z.shape, 3)


def centres(length):
    n = round(length * DENSITY)
    return (np.arange(n) + .5) / n


def strips(c, pictures):
    y = HALF - centres(SIDE)[:, None] * SIDE
    for points in facets(c):
        lengths = np.linalg.norm(np.diff(points, axis=0), axis=1)
        parts = []
        for k, length in enumerate(lengths):
            start, end = points[k:k + 2]
            x, z = start[:, None] + (end - start)[:, None] * centres(length)
            wall = k == c
            parts.append(sample(pictures[wall], c, x, y, z, wall))
        yield Image.fromarray(np.hstack(parts)), *lengths


def page(path):
    pictures = list(art())
    doc = Canvas(str(path), pagesize=letter)
    doc.setTitle("Twisting Squares   /   Two-cap colour test")
    doc.scale(mm, mm)

    def label(x, y, text, size=9., bold=False):
        doc.setFont("Helvetica-Bold" if bold else "Helvetica", size / mm)
        doc.drawString(x, y, text)

    def photo(im, x, y, w, h):
        doc.drawImage(ImageReader(im), x, y, w, h)

    label(12, 261, "Twisting Squares   /   Two-cap colour test", 16, True)
    label(12, 254, "Letter paper or printable adhesive vinyl. Print at actual size. Check the line at right before cutting.")
    doc.setLineWidth(.18)
    doc.line(153, 263, 203, 263)
    for x in (153, 203):
        doc.line(x, 262, x, 264)
    label(171, 265, "50 mm", 8)
    for c, name in enumerate("LR"):
        y = 190 - c * 66
        label(12, y + 56, ["L   /   Upright wall on left", "R   /   Upright wall on right"][c], 10, True)
        for i, (im, left, right) in enumerate(strips(c, pictures)):
            x = 12 + i * 24.2
            photo(im, x, y, left + right, SIDE)
            for edge in (y, y + SIDE):
                doc.line(x - .9, edge, x - .15, edge)
                doc.line(x + left + right + .15, edge, x + left + right + .9, edge)
            for edge, d in ((y, -1), (y + SIDE, 1)):
                doc.line(x + left, edge + d * .15, x + left, edge + d * 1.9)
            label(x, y - 3.8, f"{name}{i+1}", 8, True)
    label(12, 111, "Front edges   /   Optional. Cut around the teeth.", 9, True)
    for c, name in enumerate("LR"):
        x0, y0 = 12 + c * 57, 96
        x = centres(SIDE) * SIDE - HALF
        z = HEIGHT * (1 - centres(HEIGHT)[:, None])
        im = Image.fromarray(sample(pictures[0], c, x, -HALF, z, False))
        cut = doc.beginPath()
        cut.moveTo(x0, y0 - P.plate)
        for ridge in facets(c):
            for xx, zz in ridge:
                cut.lineTo(x0 + xx + HALF, y0 + zz)
        cut.lineTo(x0 + SIDE, y0 - P.plate)
        cut.close()
        doc.saveState()
        doc.clipPath(cut, stroke=0)
        doc.rect(x0, y0 - P.plate, SIDE, P.plate, stroke=0, fill=1)
        photo(im, x0, y0, SIDE, HEIGHT)
        doc.restoreState()
        doc.setLineWidth(.09)
        doc.drawPath(cut)
        label(x0, y0 - 5.5, name, 8, True)
    label(12, 81, "Assembly   /   Keep the numbered ends toward you", 10, True)
    lines = [
        "1   Print cap-pair.3mf flat side down at 100%. Mark L and R underneath before lifting.",
        "2   Score between the vertical ticks. Cut at the picture edges. Keep each row in order.",
        "3   Fold ink outward over each peak. Start at the left of each cap and work right.",
        "     The narrower panel covers the steep wall. Trim at the valleys if needed.",
        "4   Set L beside R with a 0.8 mm gap. Look along the ridges from 45 degrees up,",
        "     550 mm from the midpoint. Check the eyes and the join against picture A.",
        "5   Lift the caps. Looking down, turn L anticlockwise and R clockwise a quarter turn.",
        "     Set them back in the same spots. Check B for stripes and fragments of A.",
        "6   Try the front edges last. Check whether they improve A or catch on a corner.",
    ]
    for i, line in enumerate(lines):
        label(12, 74 - 6.5 * i, line, 8.5)
    for i, (image, caption) in enumerate(zip(pictures, ["A    /    Before", "B    /    After"], strict=True)):
        label(148, 88 - 42 * i, caption, 9, True)
        photo(image, 148, 56 - 42 * i, 56, 28)
    doc.showPage()
    doc.save()


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    caps().export(OUT / "cap-pair.3mf")
    page(OUT / "cap-art.pdf")

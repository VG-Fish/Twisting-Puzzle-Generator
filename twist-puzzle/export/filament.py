"""Print files for a puzzle in filament colours, for a printer that changes filament (an AMS or an MMU): flat tiles, or
V-ridges with a picture for each view.

    uv run python -m export.filament                         # the chosen candidate, with the filament settings in config.json
    uv run python -m export.filament --candidate 920102 --colours 2
    uv run python -m export.filament --candidate 918731 --colours 4 --filaments "#ffffff #1a1a1a #c8102e #0033a0 #f2c75c"

Tiles print face down, as in the hinge test, so the picture is the first few layers on the bed. Each plate is one object
with one part for each filament: the coloured parts are the top `depth` mm of every face, cut along the colour patches of
core/filament.py, and the base is the rest of every tile. Every part is closed, and the coloured parts fill the face
exactly, with nothing doubled. The pins are one colour, in a file of their own.

V-ridged tiles print the other way up, standing on their backs, because the ridges can't lie on their tips. Each layer
then cuts across every ridge, and each side of each ridge is one colour along each run in each layer, as
core.filament.reduce_ridged works them out. The coloured parts are the ridges, cut along those strips, and the base is the
face plate and hinges.
"""
import argparse
import json
import zipfile
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import trimesh
from manifold3d import CrossSection, Manifold, OpType
from PIL import Image

from core import filament
from core.config import load
from core.ridges import shape
from core.ridges import top as ridge_top
from core.tiles import build_pin, build_tile, hinges
from core.twist import sign
from export.print3d import SPARE_PINS, to_mesh

SPACING = 4.0  # mm between parts on the bed
EDGE = 2.0     # mm kept clear around the edge of the bed
LAYER = 0.2    # mm, the layer height the notes assume


def patches(labels, colour, p):
    """The patches of one colour on one face, as a flat shape in the tile's own frame (mm, y up, picture side up).

    They are built from whole dots, so the shapes of all the colours meet exactly and fill the face between them."""
    n = labels.shape[0]
    half = (p.tile - p.face_gap) / 2
    edges = -half + np.arange(n + 1) * (2 * half / n)
    boxes = []
    for top, bottom, left, right in _boxes(labels == colour):
        x0, x1, y0, y1 = edges[left], edges[right], -edges[bottom], -edges[top]  # row 0 is the top of the face
        boxes.append(np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]))
    return CrossSection(boxes) if boxes else None


def _boxes(mask):
    """Rectangles (top, bottom, left, right; bottom and right not included) that cover the mask without overlapping.
    Runs along each row, joined with the same run in the rows below."""
    open_runs, out = {}, []
    for row in range(mask.shape[0] + 1):
        line = mask[row] if row < mask.shape[0] else np.zeros(mask.shape[1], bool)
        change = np.flatnonzero(np.diff(np.concatenate([[False], line, [False]]).astype(np.int8)))
        runs = set(zip(change[::2].tolist(), change[1::2].tolist(), strict=True))
        for run in list(open_runs):
            if run not in runs:
                out.append((open_runs.pop(run), row, *run))
        for run in runs:
            open_runs.setdefault(run, row)
    return out


def tile_parts(r, c, labels, count, p, depth):
    """The base of one tile and its coloured parts (None where a colour isn't used), in the tile's own frame."""
    base = _base(r % 2, c % 2, replace(p, rows=2, cols=2), depth)
    colours = []
    for k in range(count):
        shape = patches(labels, k, p)
        colours.append(None if shape is None else Manifold.extrude(shape, depth).translate([0, 0, p.plate - depth]))
    return base, colours


@lru_cache(maxsize=16)
def _base(r, c, p, depth):
    """Every tile is one of four kinds, by whether its row and column are odd."""
    return build_tile(r, c, p).split_by_plane([0, 0, 1], p.plate - depth)[1]


def ridge_parts(r, c, strips, count, p, laid):
    """The base of one V-ridged tile and the coloured parts of its ridges (None where a colour isn't used), in the tile's
    own frame.

    Each strip of core.filament.Strips is solid plastic of its colour, from the ridge's tip line out to its valley, so
    the colours meet in walls inside the ridge and the face shows each strip's colour. The last colour is what the others
    leave, so between them the parts fill the ridges exactly. The bottom layer of strips reaches one layer down into the
    face plate, where it joins the ridges beside it: above the plate they only touch along the bottoms of the valleys."""
    base, ridges = _ridged(r % 2, c % 2, replace(p, rows=2, cols=2), laid.layer_height + laid.offset)
    return base, ridge_colours(ridges, strips, count, p, laid, -45 * sign(r, c))


def ridge_colours(ridges, strips, count, p, laid, turn):
    """Divide a V-ridged solid into filament parts using the strips in its ridge frame."""
    parts = []
    for k in range(count - 1):
        slabs = []
        for layer in range(laid.layers):
            shape = _strips_in(strips[:, :, layer] == k, laid, layer)
            if shape is not None:
                low = p.plate + (layer - 1 if layer == 0 else layer) * laid.layer_height - laid.offset
                high = p.plate + (layer + 1) * laid.layer_height - laid.offset if layer < laid.layers - 1 else p.plate + ridge_top(p) + 1  # past the tips
                slabs.append(Manifold.extrude(shape.rotate(turn), high - low).translate([0, 0, low]))
        part = Manifold.batch_boolean(slabs, OpType.Add) ^ ridges if slabs else None
        parts.append(None if part is None or part.is_empty() else part)
    rest = Manifold.batch_boolean([ridges, *[part for part in parts if part is not None]], OpType.Subtract)
    return [*parts, None if rest.is_empty() else rest]


@lru_cache(maxsize=8)
def _ridged(r, c, p, layer_height=filament.LAYER):
    """The tile below the coloured parts, and the part they fill: the ridges and the top layer of the face plate. Every
    tile is one of four kinds, by whether its row and column are odd."""
    cut = p.plate - layer_height
    return build_tile(r, c, p).split_by_plane([0, 0, 1], cut)[1], build_tile(r, c, p, "v").split_by_plane([0, 0, 1], cut)[0]


def _strips_in(mask, laid, layer):
    """The strips of one layer marked in `mask` (tips x sides x along), as a flat shape in the ridge frame (X across the
    ridges, Y along them), or None. Each reaches from its tip line to the valley beside it; the first and last dots along
    each ridge reach on past the tile's corners.

    Where two strips of one colour met only along an edge, the part would not be closed: a slicer that joins corners in
    the same place would find an edge shared by four faces. So where one strip ends along the ridge is moved a little,
    differently on each side and in odd and even layers, and so is the tip line in odd layers. Then strips either share
    a face or don't touch. Nothing moves by more than half a dot, and the faces keep their colours."""
    nudge = laid.dot / 8
    tip_line = 2 * nudge * (layer % 2)
    boxes = []
    for tip, side in zip(*np.nonzero(mask.any(axis=-1)), strict=True):
        middle = (tip - laid.count) * laid.width
        x0, x1 = (middle - laid.width / 2, middle + tip_line) if side == 0 else (middle + tip_line, middle + laid.width / 2)
        ends = np.arange(mask.shape[-1] + 1) * laid.dot - laid.length + nudge * (side + 2 * (layer % 2))
        ends[0], ends[-1] = -laid.length - 1, laid.length + 1
        change = np.flatnonzero(np.diff(np.concatenate([[False], mask[tip, side], [False]]).astype(np.int8)))
        for start, end in zip(change[::2], change[1::2], strict=True):
            boxes.append(np.array([[x0, ends[start]], [x1, ends[start]], [x1, ends[end]], [x0, ends[end]]]))
    return CrossSection(boxes) if boxes else None


def face_down(solid, x, y, p):
    """Turned over so the face lies on the bed. Turning over is a rotation, so the picture isn't mirrored."""
    return solid.rotate([180, 0, 0]).translate([x, y, p.plate])


def on_bed(solid, x, y, p, ridged):
    """A part of a tile in its place on the bed. Flat tiles lie face down. Ridged ones stand on their backs with the
    ridges up, because the tips can't be printed against the bed, and each layer then cuts across every ridge."""
    return solid.translate([x, y, 4 * p.layer]) if ridged else face_down(solid, x, y, p)  # the hinges end 4 layers below the face plate


def plates(p, bed):
    """Which tiles go on each plate, and where: lists of (row, column, x, y). On a plate the tiles lie as the puzzle does
    seen from the back: the top row of the picture nearest you, and its left column on the left. Plates hold blocks of
    rows and columns of about the same size."""
    size = 2 * (p.tile / 2 + p.lug_radius)  # the lugs stick out at the corners
    fit = max(1, int((bed - 2 * EDGE + SPACING) // (size + SPACING)))

    def blocks(total):
        return np.array_split(np.arange(total), -(-total // fit))

    return [[(int(r), int(c), EDGE + size / 2 + (c - cols[0]) * (size + SPACING), EDGE + size / 2 + (r - rows[0]) * (size + SPACING))
             for r in rows for c in cols] for rows in blocks(p.rows) for cols in blocks(p.cols)]


def mesh_of(solids):
    """One mesh from separate solids, kept as they are, so that solids touching at a point or along an edge stay closed."""
    vertices, triangles, start = [], [], 0
    for solid in solids:
        m = solid.to_mesh()
        vertices.append(m.vert_properties[:, :3])
        triangles.append(m.tri_verts + start)
        start += len(m.vert_properties)
    mesh = trimesh.Trimesh(np.concatenate(vertices), np.concatenate(triangles), process=False)
    if not mesh.is_watertight:
        raise ValueError("A part isn't closed.")
    return mesh


def write_filament(p, done, folder, depth=0.6, bed=256.0, narrowest=0.8, title="Twist puzzle"):
    """Print files, masks, a preview and notes for a puzzle in filament colours: flat tiles (a core.filament.Reduced),
    or V-ridges (a core.filament.OnRidges). Returns the files."""
    ridged = isinstance(done, filament.OnRidges)
    if not ridged and depth >= p.plate:
        raise ValueError("The colours must go less deep than the face plate is thick.")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for old in [*folder.glob("tiles-*.3mf"), *folder.glob("colour-*.png")]:  # from an earlier export, perhaps with more plates
        old.unlink()
    count, written, changes = len(done.palette), [], []
    names = [f"colour {k + 1}" for k in range(count)]
    for number, tiles in enumerate(plates(p, bed), 1):
        back = min(t[3] for t in tiles) + max(t[3] for t in tiles)
        bases, colours = [], [[] for _ in range(count)]
        for r, c, x, y in tiles:
            if ridged:
                base, parts = ridge_parts(r, c, done.strips[r, c], count, p, done.laid)
            else:
                base, parts = tile_parts(r, c, done.faces[r, c], count, p, depth)
            bases.append(on_bed(base, x, back - y if ridged else y, p, ridged))
            for k, part in enumerate(parts):
                if part is not None:
                    colours[k].append(on_bed(part, x, back - y if ridged else y, p, ridged))
        if ridged:
            changes.append(filament_changes(np.stack([done.strips[r, c] for r, c, *_ in tiles])))
        bodies = [("base", None, mesh_of(bases))] + [(names[k], filament.to_hex(done.palette[k]), mesh_of(colours[k]))
                                                    for k in range(count) if colours[k]]
        path = folder / f"tiles-{number}.3mf"
        write_3mf(path, bodies, f"{title}, plate {number}")
        written.append(path)
    written.append(write_pins(p, folder / "pins.3mf", bed))
    sheet = done.picture() if ridged else done.picture("a")
    for k in range(count):
        mask = Image.fromarray(np.all(np.asarray(sheet) == done.palette[k], axis=-1).astype(np.uint8) * 255)
        path = folder / f"colour-{k + 1}-{filament.to_hex(done.palette[k])[1:]}.png"
        mask.save(path)
        written.append(path)
    views = [Image.fromarray(view) for view in filament.as_seen(done, p, (p.cols * 300, p.rows * 300))] if ridged \
        else [sheet, done.picture("b")]
    preview = Image.new("RGB", (2 * views[0].width + 40, views[0].height), "white")
    preview.paste(views[0], (0, 0))
    preview.paste(views[1], (views[0].width + 40, 0))
    preview.save(folder / "preview.png")
    notes = folder / "print-notes.txt"
    notes.write_text(ridged_notes(p, done, bed, narrowest, changes) if ridged else print_notes(p, done, depth, bed, narrowest))
    return [*written, folder / "preview.png", notes]


def filament_changes(strips):
    """At least how many times the printer must change filament for these tiles' ridges (tiles x tips x sides x layers x
    along): once for each colour after the first in each layer, if each layer starts with the filament the last one ended with."""
    layers = np.moveaxis(strips, 3, 0).reshape(strips.shape[3], -1)
    return int(sum(len(np.unique(layer)) - 1 for layer in layers))


def pin_plate(p, bed, *, columns=None):
    """The pins in one colour, standing on their heads, as separate objects."""
    pin, scene = to_mesh(build_pin(p)), trimesh.Scene()
    step = p.head + SPACING
    across = max(1, int((bed - 2 * EDGE + SPACING) // step))
    if columns is not None:
        across = min(across, columns)
    for n in range(len(hinges(p)) + SPARE_PINS):
        mesh = pin.copy()
        mesh.apply_translation([EDGE + p.head / 2 + (n % across) * step, EDGE + p.head / 2 + (n // across) * step, 0])
        scene.add_geometry(mesh, node_name=f"pin_{n + 1}", geom_name=f"pin_{n + 1}")
    return scene


def write_pins(p, path, bed):
    pin_plate(p, bed).export(path)
    return path


def write_3mf(path, bodies, title):
    """A 3MF file with one object made of several parts, one for each (name, colour or None, mesh). Slicers load the parts
    of one object together, and each can be given its own filament. The colours are only for show."""
    shown = [colour or "#d9d4c7" for _, colour, _ in bodies]
    objects = []
    for n, (name, _, mesh) in enumerate(bodies):
        vertices = "".join(f'<vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}"/>' for x, y, z in np.asarray(mesh.vertices, float))
        triangles = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in np.asarray(mesh.faces))
        objects.append(f'<object id="{n + 2}" type="model" name="{escape(name)}" pid="1" pindex="{n}"><mesh>'
                       f"<vertices>{vertices}</vertices><triangles>{triangles}</triangles></mesh></object>\n")
    whole = len(bodies) + 2
    parts = "".join(f'<component objectid="{n + 2}"/>' for n in range(len(bodies)))
    materials = "".join(f'<base name="{escape(name)}" displaycolor="{colour.upper()}FF"/>' for (name, _, _), colour in zip(bodies, shown, strict=True))
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
             f'<metadata name="Title">{escape(title)}</metadata>\n<metadata name="Application">Twist puzzle</metadata>\n'
             f'<resources>\n<basematerials id="1">{materials}</basematerials>\n{"".join(objects)}'
             f'<object id="{whole}" type="model" name="{escape(title)}"><components>{parts}</components></object>\n'
             f'</resources>\n<build><item objectid="{whole}"/></build>\n</model>\n')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as out:
        out.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
                     '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                     '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        out.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?>\n'
                     '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                     '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
                     '</Relationships>')
        out.writestr("3D/3dmodel.model", model)


def print_notes(p, done, depth, bed, narrowest):
    report = done.report()
    count = len(plates(p, bed))
    colours = "\n".join(f'  Part "colour {k + 1}"   {code}   {share:.0%} of the picture'
                        for k, (code, share) in enumerate(zip(report["colours"], report["shares"], strict=True)))
    layers = depth / LAYER
    whole = abs(layers - round(layers)) < 1e-6
    laid = plates(p, bed)
    where = "\n".join(f"  tiles-{n}.3mf: rows {min(t[0] for t in tiles) + 1}-{max(t[0] for t in tiles) + 1}, "
                      f"columns {min(t[1] for t in tiles) + 1}-{max(t[1] for t in tiles) + 1}" for n, tiles in enumerate(laid, 1))
    return f"""PUZZLE IN {len(done.palette)} FILAMENT COLOURS

{p.rows} x {p.cols} tiles of {p.tile:g} mm on {count} plate{'s' if count != 1 else ''}, for a bed at least {bed:g} mm across,
and {len(hinges(p)) + SPARE_PINS} pins ({SPARE_PINS} are spares) in pins.3mf.
{where}

FILAMENTS
{colours}
  Part "base"       the rest of every tile. Any filament will do, and it can share one with a
                    colour. Colour 1, the darkest, hides the gaps between tiles best.

How close it is to the picture: on average {report['error']:.1f} apart in CIELAB, where {filament.JUST_SEEN} can just be
seen side by side. Making every patch at least as wide as set changed {report['cleaned']:.1%} of it.
preview.png shows both views. colour-*.png show where each filament goes, as seen from the front.

PRINT
1. Open tiles-1.3mf. If the slicer asks whether to load it as one object with several
   parts, say yes.
2. Give each part its filament. Bambu Studio and OrcaSlicer: click the part in the object
   list and pick its filament. PrusaSlicer: set the part's extruder in the right-hand list.
3. Use layers of {LAYER:g} mm, the first one too. The colours are the first {depth:g} mm, {layers:g} layers,
   so the filament only changes there.{'' if whole else ' That is not a whole number of layers: set how deep the colours go to a multiple of the layer height and export again.'}
4. Keep the parts as they load: the tiles lie face down, so the picture is printed
   against the bed. It comes out as smooth, or as textured, as the bed.
5. Turn supports on everywhere, not only from the bed. The lugs overhang the face.
6. Print at 100% size. Don't mirror anything.
7. Do the same with the other plates, and print pins.3mf in any one filament.

ON THE BED
Each plate holds the tiles as the puzzle looks from the back: the top row of the picture
is nearest you, and its left column is on the left.

PUT IT TOGETHER
As in the notes of the hinge test (uv run python -m export.print3d hinge-test), which is
worth printing first.

SETTINGS USED
  narrowest patch {narrowest:g} mm, dots of {done.dot:g} mm, colours {depth:g} mm deep
"""


def ridged_notes(p, done, bed, narrowest, changes):
    report = done.report()
    laid = plates(p, bed)
    colours = "\n".join(f'  Part "colour {k + 1}"   {code}   {share:.0%} of the ridge faces'
                        for k, (code, share) in enumerate(zip(report["colours"], report["shares"], strict=True)))
    where = "\n".join(f"  tiles-{n}.3mf: rows {min(t[0] for t in tiles) + 1}-{max(t[0] for t in tiles) + 1}, "
                      f"columns {min(t[1] for t in tiles) + 1}-{max(t[1] for t in tiles) + 1}, "
                      f"at least {changes[n - 1]} filament changes" for n, tiles in enumerate(laid, 1))
    start, tall = 4 * p.layer + p.plate - LAYER, 4 * p.layer + p.plate + ridge_top(p)
    whole = abs(start / LAYER - round(start / LAYER)) < 1e-6
    count, width = shape(p)[:2]
    return f"""V-RIDGED PUZZLE IN {len(done.palette)} FILAMENT COLOURS

{p.rows} x {p.cols} tiles of {p.tile:g} mm on {len(laid)} plate{'s' if len(laid) != 1 else ''}, for a bed at least {bed:g} mm across,
and {len(hinges(p)) + SPARE_PINS} pins ({SPARE_PINS} are spares) in pins.3mf. Each tile stands {tall:.1f} mm tall.
{where}

FILAMENTS
{colours}
  Part "base"       the face plate and hinges of every tile, below the colours. Any
                    filament will do, and it can share one with a colour. Colour 1, the
                    darkest, hides the gaps between tiles best.

How close it is to the pictures: on average {report['error']:.1f} apart in CIELAB, where {filament.JUST_SEEN} can just be
seen side by side. Near each tip a ridge is too thin for two colours side by side, so both
of its sides take the darker one there: {report['tops']:.1%} of the ridges' faces. Both views see
those, so a little of each picture shows in the other. Making every patch long enough to
print changed {report['cleaned']:.1%} of the faces.
preview.png shows both views as the seat would see the printed tiles: before the twist, then
after. colour-*.png show where each filament goes, seen from straight above.

PRINT
1. Open tiles-1.3mf. If the slicer asks whether to load it as one object with several
   parts, say yes.
2. Give each part its filament. Bambu Studio and OrcaSlicer: click the part in the object
   list and pick its filament. PrusaSlicer: set the part's extruder in the right-hand list.
3. Use layers of {LAYER:g} mm, the first one too, and leave adaptive or variable layer height
   off. The colours change in every layer from {start:g} mm above the bed to the tops of the
   ridges, so the slicer's layers must fall where the colours change.{'' if whole else f' {start:g} mm is not a whole number of layers: make the face plate and the hinge layers multiples of {LAYER:g} mm and export again.'}
4. Keep the parts as they load: the tiles stand on their backs with the ridges up, so
   each layer cuts across every ridge.
5. The narrowest patches of colour, near the ridge tips, are {narrowest:g} mm wide. Use a nozzle
   no wider than that, and check the sliced preview: near the tips, each side of a ridge
   should keep its own colour.
6. Turn supports on everywhere, not only from the bed. The lugs and the corners of the
   face plate overhang. The ridges need none.
7. Use a prime tower, so that each colour starts clean.
8. Print at 100% size. Don't mirror anything.
9. Do the same with the other plates, and print pins.3mf in any one filament.
10. Remove every bit of support from around the lugs and inside the holes.

ON THE BED
Each plate holds the tiles as the puzzle looks from the front: the top row of the picture
is at the back, and its left column is on the left.

PUT IT TOGETHER
Turn every tile over, top edge towards you, so that it lies face down. Lay them out with
the picture's top row nearest you and its left column still on the left. Then follow the
notes of the hinge test (uv run python -m export.print3d hinge-test), which is worth
printing first.

SETTINGS USED
  {count} ridges of {width:g} mm, tips rounded to {p.ridge_tip:g} mm, narrowest patch {narrowest:g} mm,
  dots of {done.laid.dot:g} mm along the ridges, layers of {LAYER:g} mm
"""


def main(argv=None):
    ask = argparse.ArgumentParser(description="Write print files for a puzzle in filament colours: flat tiles or V-ridges.")
    ask.add_argument("--project", default="projects/default", help="folder that holds config.json")
    ask.add_argument("--candidate", type=int, help="picture number; the chosen one if left out")
    ask.add_argument("--colours", type=int, help="how many filament colours; from config.json if left out")
    ask.add_argument("--filaments", help='your filament colours, such as "#ffffff #1a1a1a"')
    args = ask.parse_args(argv)
    project = Path(args.project)
    now = load(project / "config.json")
    seed = args.candidate
    if seed is None:
        try:
            seed = json.loads((project / "chosen.json").read_text())["candidate"]
        except (OSError, ValueError, KeyError):
            raise SystemExit("No picture has been chosen. Use --candidate.") from None
    folder = project / "candidates" / str(seed)
    then = load(folder / "config.json")
    v = then.picture.ridges == "v"
    if then.picture.ridges == "saw" or then.picture.inked or then.picture.lidded:
        raise SystemExit(filament.FLAT_ONLY["ridges" if then.picture.ridged else "inks" if then.picture.inked else "lid"])
    f = replace(now.filament, **{k: v for k, v in (("colours", args.colours), ("filaments", args.filaments)) if v is not None})
    if not f.on:
        raise SystemExit("Choose how many filament colours, with --colours or in the app.")
    problems = [m for m, names in replace(now, puzzle=then.puzzle, picture=then.picture, filament=f).checks()
                if any(n.startswith(("filament.", "puzzle.")) for n in names)]
    if problems:
        raise SystemExit("These settings can't be used:\n- " + "\n- ".join(problems))
    given = filament.read_colours(f.filaments)
    with Image.open(folder / "a.png") as picture:
        if v:  # B is the picture on the faces that view B sees
            with Image.open(folder / "b.png") as walls:
                done = filament.reduce_ridged(picture.convert("RGB"), walls.convert("RGB"), then.puzzle, f.colours, given, f.narrowest, f.dot)
        else:
            done = filament.reduce(picture.convert("RGB"), then.puzzle, f.colours, given, f.narrowest, f.dot)
    folder = project / "exports" / f"filament-{seed}-{f.colours}"
    for path in write_filament(then.puzzle, done, folder, f.depth, f.bed, f.narrowest, f"Twist puzzle no. {seed}"):
        print(path)


if __name__ == "__main__":
    main()

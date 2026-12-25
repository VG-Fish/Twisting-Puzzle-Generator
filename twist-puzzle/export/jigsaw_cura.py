"""Lay out closed, single-filament hinged jigsaw pieces for Cura."""

import math
from functools import lru_cache
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import trimesh

from core.tiles import hinges
from export.filament import pin_plate
from export.jigsaw_clearance import adjusted_pieces
from export.print3d import SPARE_PINS, to_mesh

DEFAULT_BED = 220.0
MARGIN = 5.0
SPACING = 8.0


def _tile_plates(pieces, p, bed):
    meshes = {(r, c): to_mesh(solid) for r, c, _, solid in pieces}
    for mesh in meshes.values():
        if not mesh.is_volume:
            raise ValueError("An adjusted tile is not a closed solid with outward-facing normals.")
        mesh.apply_translation(-mesh.bounds[0])

    width, depth, _ = np.max([mesh.extents for mesh in meshes.values()], axis=0)
    across, down = (int((bed - 2 * MARGIN + SPACING) // (size + SPACING)) for size in (width, depth))
    if not across or not down:
        raise ValueError("A jigsaw piece and its margins do not fit on the requested bed.")

    for rows in np.array_split(np.arange(p.rows), math.ceil(p.rows / down)):
        for cols in np.array_split(np.arange(p.cols), math.ceil(p.cols / across)):
            scene = trimesh.Scene()
            left = (bed - (len(cols) - 1) * (width + SPACING) - width) / 2
            front = (bed - (len(rows) - 1) * (depth + SPACING) - depth) / 2
            for i, r in enumerate(rows[::-1]):
                for j, c in enumerate(cols):
                    mesh = meshes[r, c]
                    mesh.apply_translation([left + j * (width + SPACING), front + i * (depth + SPACING), 0])
                    name = f"row-{r + 1}-col-{c + 1}"
                    scene.add_geometry(mesh, node_name=name, geom_name=name)
            yield scene, f"rows {rows[0] + 1}-{rows[-1] + 1}, columns {cols[0] + 1}-{cols[-1] + 1}"


@lru_cache(maxsize=2)
def cura_files(config, seed, bed):
    """3MF plates with separate models at their print positions, in millimetres."""
    if not math.isfinite(bed) or bed <= 2 * MARGIN:
        raise ValueError("Enter a positive bed size in millimetres, including room for the plate margins.")
    p = config.puzzle
    pieces, _ = adjusted_pieces(config, seed)
    files, layout = [], []
    for i, (scene, where) in enumerate(_tile_plates(pieces, p, bed), 1):
        name = f"tiles-{i}.3mf"
        files.append((name, scene.export(file_type="3mf")))
        layout.append(f"{name}   {where}")
    pin_count = len(hinges(p)) + SPARE_PINS
    pins = pin_plate(p, bed - 2 * MARGIN, columns=math.ceil(math.sqrt(pin_count)))
    if np.any(pins.extents[:2] > bed - 2 * MARGIN):
        raise ValueError("The pin plate does not fit on the requested bed.")
    offset = [*(bed / 2 - pins.bounds[:, :2].mean(axis=0)), 0]
    pins.apply_transform(trimesh.transformations.translation_matrix(offset))
    files.append(("pins.3mf", pins.export(file_type="3mf")))
    placement = "\n".join(layout)
    notes = f"""TWISTING JIGSAW • CURA PRINT PLATES

Candidate {seed}. {p.rows} x {p.cols} tiles of {p.tile:g} mm and {pin_count} pins ({SPARE_PINS} spares).
Plates are laid out on a {bed:g} x {bed:g} mm bed.

Open each 3MF as models in Cura, one plate at a time. Keep the ridges facing up
and the pins standing on their heads. Use 100% scale. Turn supports on everywhere
for the tile plates, especially beneath the hinge lugs and their recesses. The
pin plate is separate. Preview the layers before printing, and clean support from
the lugs and pin holes before assembling.

Each tile prints as one solid with its ridge face and hinged base joined. The
plates are for single-filament printing and checking the fit and twist. The two
picture textures are visible in the website preview.

TILE PLACEMENT AT PICTURE A
Within a plate, the highest row on the bed is the first row listed below. Columns
increase from left to right. Keep track of this orientation when lifting the tiles.
{placement}
"""
    return (*files, ("print-notes.txt", notes.encode()))


@lru_cache(maxsize=2)
def cura_zip(config, seed, bed):
    out = BytesIO()
    with ZipFile(out, "w", ZIP_DEFLATED) as archive:
        for name, data in cura_files(config, seed, bed):
            archive.writestr(name, data)
    return out.getvalue()
